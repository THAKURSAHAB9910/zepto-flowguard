"""Pre-validation ML risk scorer supporting lightweight JSON weights and joblib artifacts."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.flowguard.models import (
    CompatibilityReport,
    LineageGraph,
    RiskPrediction,
    SchemaDiffResult,
)
from ml.features import FULL_FEATURES, extract_prevalidation_features

ARTIFACTS_DIR = Path(__file__).resolve().parents[2] / "ml" / "artifacts"
DEFAULT_WEIGHTS_PATH = ARTIFACTS_DIR / "risk_model_weights.json"
DEFAULT_MODEL_PATH = ARTIFACTS_DIR / "risk_model.joblib"


def _risk_band(prob: float) -> str:
    if prob >= 0.80:
        return "CRITICAL"
    if prob >= 0.55:
        return "HIGH"
    if prob >= 0.25:
        return "MEDIUM"
    return "LOW"


class RiskScorer:
    """Loads pre-validation ML risk weights/model and produces calibrated failure risk scores."""

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        weights_path: Path = DEFAULT_WEIGHTS_PATH,
    ) -> None:
        self.model_path = model_path
        self.weights_path = weights_path
        self._weights: Optional[Dict[str, Any]] = None
        self._bundle: Optional[Dict[str, Any]] = None

        if weights_path.is_file():
            self._weights = json.loads(weights_path.read_text(encoding="utf-8"))
        elif model_path.is_file():
            import joblib

            self._bundle = joblib.load(model_path)

    def score(
        self,
        contract_name: str,
        diff_result: SchemaDiffResult,
        lineage: LineageGraph,
        compatibility: CompatibilityReport,
        data_origin: str = "SYNTHETIC",
    ) -> RiskPrediction:
        feats = extract_prevalidation_features(contract_name, diff_result, lineage, compatibility)

        if data_origin in ("REAL_OSS", "CUSTOM"):
            contribs = [
                {
                    "feature": fname,
                    "value": round(feats[fname], 4),
                    "importance": 0.0,
                    "signal_score": 0.0,
                }
                for fname in FULL_FEATURES
                if feats[fname] != 0
            ][:6]
            return RiskPrediction(
                model_name="PHASE_9_GATED_NO_REAL_ML_MODEL",
                failure_probability=0.0,
                risk_band="GATED",
                predicted_failure=False,
                gated=True,
                feature_vector=feats,
                top_contributors=contribs,
                pre_validation_only=True,
                disclaimer=(
                    "PHASE 9 GATED: Supervised ML failure prediction is disabled for real and custom contracts "
                    "(n=10 verified real outcomes < 50 threshold). Synthetic ML weights are never applied outside "
                    "quarantined synthetic simulations; deterministic compatibility rules remain authoritative."
                ),
            )

        if self._weights is not None:
            w = self._weights
            names = w["feature_names"]
            z = float(w["intercept"])
            for idx, fname in enumerate(names):
                mean = float(w["mean"][idx])
                scale = float(w["scale"][idx]) or 1.0
                coef = float(w["coef"][idx])
                z += ((feats[fname] - mean) / scale) * coef
            prob = 1.0 / (1.0 + math.exp(-max(-40.0, min(40.0, z))))
            model_name = str(w.get("model_name", "logistic_regression_full"))
            importances = w.get("feature_importances", {})
        elif self._bundle is not None:
            import numpy as np

            vec = np.array([[feats[k] for k in FULL_FEATURES]], dtype=float)
            model = self._bundle["model"]
            model_name = str(self._bundle.get("model_name", "ml_model"))
            prob = float(model.predict_proba(vec)[0, 1])
            importances = self._bundle.get("feature_importances", {})
        else:
            model_name = "deterministic_fallback_scorer"
            prob = min(
                0.95,
                max(
                    0.05,
                    0.10
                    + 0.45 * feats["deterministic_breaking_signal"]
                    + 0.20 * feats["deterministic_conditional_or_unknown"]
                    + 0.06 * feats["affected_consumer_count"]
                    + 0.35 * feats["unknown_lineage_ratio"],
                ),
            )
            importances = {k: round(1.0 / len(FULL_FEATURES), 4) for k in FULL_FEATURES}

        contribs: List[Dict[str, Any]] = []
        for fname in FULL_FEATURES:
            val = feats[fname]
            imp = float(importances.get(fname, 0.05))
            if val != 0:
                contribs.append({
                    "feature": fname,
                    "value": round(val, 4),
                    "importance": round(imp, 4),
                    "signal_score": round(abs(val) * imp, 4),
                })
        contribs.sort(key=lambda d: d["signal_score"], reverse=True)

        return RiskPrediction(
            model_name=model_name,
            failure_probability=round(prob, 4),
            risk_band=_risk_band(prob),
            predicted_failure=prob >= 0.5,
            feature_vector=feats,
            top_contributors=contribs[:6],
            pre_validation_only=True,
        )
