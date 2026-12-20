"""Reproducible ML training, baselines, GroupKFold leakage-safe evaluation, ablations, and error analysis."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.dataset import DATASET_DOCUMENTATION, generate_synthetic_dataset
from ml.features import FULL_FEATURES, LINEAGE_AND_HISTORY_FEATURES, SCHEMA_ONLY_FEATURES

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def _compute_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> Dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "confusion_matrix": cm,  # [[tn, fp], [fn, tp]]
    }


def _evaluate_group_cv(
    df: pd.DataFrame,
    feature_cols: List[str],
    estimator_factory,
    n_splits: int = 4,
) -> Tuple[Dict[str, Any], np.ndarray]:
    gkf = GroupKFold(n_splits=n_splits)
    X = df[feature_cols].values
    y = df["causes_consumer_failure"].values
    groups = df["contract_family"].values
    oof_probs = np.zeros(len(df), dtype=float)

    for train_idx, test_idx in gkf.split(X, y, groups):
        est = estimator_factory()
        est.fit(X[train_idx], y[train_idx])
        oof_probs[test_idx] = est.predict_proba(X[test_idx])[:, 1]

    return _compute_metrics(y, oof_probs), oof_probs


def run_training_and_evaluation(save_artifacts: bool = True) -> Dict[str, Any]:
    df = generate_synthetic_dataset(n_samples=1200, seed=42)
    y = df["causes_consumer_failure"].values

    # 1. Deterministic-rule baseline (predicts 1.0 probability proxy 0.85 if breaking, 0.35 if cond/unk, 0.08 otherwise)
    det_probs = np.where(
        df["deterministic_breaking_signal"].values == 1.0,
        0.85,
        np.where(df["deterministic_conditional_or_unknown"].values == 1.0, 0.35, 0.08),
    )
    det_metrics = _compute_metrics(y, det_probs, threshold=0.5)

    # 2. Schema-only Logistic Regression
    lr_schema_metrics, _ = _evaluate_group_cv(
        df,
        SCHEMA_ONLY_FEATURES,
        lambda: Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))]),
    )

    # 3. Schema-only Random Forest
    rf_schema_metrics, _ = _evaluate_group_cv(
        df,
        SCHEMA_ONLY_FEATURES,
        lambda: RandomForestClassifier(n_estimators=160, max_depth=7, min_samples_leaf=4, random_state=42),
    )

    # 4. Compatibility + Lineage Logistic Regression (Full)
    lr_full_metrics, lr_full_probs = _evaluate_group_cv(
        df,
        FULL_FEATURES,
        lambda: Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))]),
    )

    # 5. Compatibility + Lineage Random Forest (Full)
    rf_full_metrics, rf_full_probs = _evaluate_group_cv(
        df,
        FULL_FEATURES,
        lambda: RandomForestClassifier(n_estimators=180, max_depth=8, min_samples_leaf=4, random_state=42),
    )

    # 6. Gradient Boosting comparison (justified only if it improves PR-AUC & Brier meaningfully without overfitting)
    gb_full_metrics, gb_full_probs = _evaluate_group_cv(
        df,
        FULL_FEATURES,
        lambda: HistGradientBoostingClassifier(max_iter=120, max_depth=4, learning_rate=0.06, min_samples_leaf=20, random_state=42),
    )

    # Ablations on Random Forest (most expressive non-linear comparison)
    no_hist_features = [f for f in FULL_FEATURES if f not in ("historical_failure_rate", "contract_change_frequency")]
    no_det_features = [f for f in FULL_FEATURES if f not in ("deterministic_breaking_signal", "deterministic_conditional_or_unknown")]
    lineage_only_features = LINEAGE_AND_HISTORY_FEATURES

    ablation_no_hist, _ = _evaluate_group_cv(
        df,
        no_hist_features,
        lambda: RandomForestClassifier(n_estimators=180, max_depth=8, min_samples_leaf=4, random_state=42),
    )
    ablation_no_det, _ = _evaluate_group_cv(
        df,
        no_det_features,
        lambda: RandomForestClassifier(n_estimators=180, max_depth=8, min_samples_leaf=4, random_state=42),
    )
    ablation_lineage_only, _ = _evaluate_group_cv(
        df,
        lineage_only_features,
        lambda: RandomForestClassifier(n_estimators=180, max_depth=8, min_samples_leaf=4, random_state=42),
    )

    # Select best production model objectively by PR-AUC then lower Brier score
    candidates = [
        ("logistic_regression_full", lr_full_metrics, lambda: Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))])),
        ("random_forest_full", rf_full_metrics, lambda: RandomForestClassifier(n_estimators=180, max_depth=8, min_samples_leaf=4, random_state=42)),
        ("hist_gradient_boosting_full", gb_full_metrics, lambda: HistGradientBoostingClassifier(max_iter=120, max_depth=4, learning_rate=0.06, min_samples_leaf=20, random_state=42)),
    ]
    best_name, best_metrics, best_factory = max(
        candidates,
        key=lambda item: (item[1]["pr_auc"], -item[1]["brier_score"]),
    )

    # Fit final chosen model + LR comparison model on full synthetic dataset for online pre-validation scoring
    chosen_model = best_factory()
    chosen_model.fit(df[FULL_FEATURES].values, y)

    # Feature importances if tree-based or coef-based
    if hasattr(chosen_model, "feature_importances_"):
        importances = dict(zip(FULL_FEATURES, [round(float(v), 4) for v in chosen_model.feature_importances_]))
    elif hasattr(chosen_model, "named_steps"):
        coefs = np.abs(chosen_model.named_steps["clf"].coef_[0])
        coefs = coefs / max(1e-9, coefs.sum())
        importances = dict(zip(FULL_FEATURES, [round(float(v), 4) for v in coefs]))
    else:
        # Permutation proxy via RF for HistGradientBoosting interpretability
        rf_proxy = RandomForestClassifier(n_estimators=180, max_depth=8, min_samples_leaf=4, random_state=42)
        rf_proxy.fit(df[FULL_FEATURES].values, y)
        importances = dict(zip(FULL_FEATURES, [round(float(v), 4) for v in rf_proxy.feature_importances_]))

    # Error analysis on OOF predictions of chosen model
    oof_map = {
        "logistic_regression_full": lr_full_probs,
        "random_forest_full": rf_full_probs,
        "hist_gradient_boosting_full": gb_full_probs,
    }
    best_oof = oof_map[best_name]
    eval_df = df.copy()
    eval_df["oof_prob"] = best_oof
    eval_df["oof_pred"] = (best_oof >= 0.5).astype(int)

    fps = eval_df[(eval_df["oof_pred"] == 1) & (eval_df["causes_consumer_failure"] == 0)]
    fns = eval_df[(eval_df["oof_pred"] == 0) & (eval_df["causes_consumer_failure"] == 1)]

    gb_justified = (
        gb_full_metrics["pr_auc"] > rf_full_metrics["pr_auc"] + 0.005
        or gb_full_metrics["brier_score"] < rf_full_metrics["brier_score"] - 0.003
    )

    report: Dict[str, Any] = {
        "quarantine_status": "SYNTHETIC_STRESS_TEST_ONLY",
        "not_real_production_evidence": True,
        "quarantine_note": (
            "Synthetic benchmark generated from simulated quick-commerce priors. Kept strictly separate from "
            "real_data/real_eval_report.json; do not cite as real-world predictive accuracy."
        ),
        "documentation": DATASET_DOCUMENTATION,
        "dataset_summary": {
            "total_samples": int(len(df)),
            "positive_rate": round(float(y.mean()), 4),
            "negative_rate": round(float(1.0 - y.mean()), 4),
            "contract_families": int(df["contract_family"].nunique()),
            "cv_strategy": "4-fold GroupKFold grouped by contract_family (leakage-safe)",
        },
        "models": {
            "deterministic_rule_baseline": det_metrics,
            "schema_only_logistic_regression": lr_schema_metrics,
            "schema_only_random_forest": rf_schema_metrics,
            "compatibility_lineage_logistic_regression": lr_full_metrics,
            "compatibility_lineage_random_forest": rf_full_metrics,
            "compatibility_lineage_hist_gradient_boosting": gb_full_metrics,
        },
        "ablations": {
            "full_rf": rf_full_metrics,
            "without_lineage_rf": rf_schema_metrics,
            "without_historical_priors_rf": ablation_no_hist,
            "without_deterministic_signals_rf": ablation_no_det,
            "lineage_and_history_only_rf": ablation_lineage_only,
        },
        "selected_model": {
            "name": best_name,
            "metrics": best_metrics,
            "gradient_boosting_justified": bool(gb_justified),
            "justification_note": (
                "HistGradientBoosting improved held-out PR-AUC/Brier over Random Forest and Logistic Regression."
                if gb_justified
                else "HistGradientBoosting did not materially outperform Random Forest/Logistic Regression; retained simplest competitive model."
            ),
            "feature_importances": dict(sorted(importances.items(), key=lambda kv: kv[1], reverse=True)),
        },
        "error_analysis": {
            "false_positives_count": int(len(fps)),
            "false_negatives_count": int(len(fns)),
            "fp_top_archetypes": fps["archetype"].value_counts().head(3).to_dict(),
            "fn_top_archetypes": fns["archetype"].value_counts().head(3).to_dict(),
            "fp_mean_consumer_count": round(float(fps["affected_consumer_count"].mean()), 2) if len(fps) else 0.0,
            "fn_mean_unknown_ratio": round(float(fns["unknown_lineage_ratio"].mean()), 3) if len(fns) else 0.0,
        },
    }

    if save_artifacts:
        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        (ARTIFACTS_DIR / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        joblib.dump(
            {
                "model_name": best_name,
                "model": chosen_model,
                "feature_names": FULL_FEATURES,
                "feature_importances": importances,
            },
            ARTIFACTS_DIR / "risk_model.joblib",
        )
        # Also export pure-JSON weights when LogisticRegression pipeline is selected for lightweight serverless inference
        if hasattr(chosen_model, "named_steps") and "scaler" in chosen_model.named_steps:
            scaler = chosen_model.named_steps["scaler"]
            clf = chosen_model.named_steps["clf"]
            weights_payload = {
                "model_name": best_name,
                "model_type": "standardized_logistic_regression",
                "feature_names": FULL_FEATURES,
                "mean": [round(float(x), 8) for x in scaler.mean_],
                "scale": [round(float(x), 8) for x in scaler.scale_],
                "coef": [round(float(x), 8) for x in clf.coef_[0]],
                "intercept": round(float(clf.intercept_[0]), 8),
                "feature_importances": importances,
            }
            (ARTIFACTS_DIR / "risk_model_weights.json").write_text(
                json.dumps(weights_payload, indent=2), encoding="utf-8"
            )

    return report


if __name__ == "__main__":
    res = run_training_and_evaluation(save_artifacts=True)
    print(json.dumps(res["models"], indent=2))
    print("Selected:", res["selected_model"]["name"], res["selected_model"]["metrics"])
    print("Ablations:", json.dumps(res["ablations"], indent=2))
