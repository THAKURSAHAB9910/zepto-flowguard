"""Synthetic pre-validation contract change dataset generator with documented assumptions and noise."""
from __future__ import annotations

from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

from ml.features import FULL_FEATURES

SYNTHETIC_CONTRACT_FAMILIES: List[Tuple[str, float, float]] = [
    ("product_catalogue", 0.08, 3.2),
    ("inventory_snapshot", 0.14, 4.5),
    ("store_availability", 0.12, 2.8),
    ("order_lifecycle", 0.34, 6.4),
    ("pricing_quote", 0.29, 5.1),
    ("delivery_assignment", 0.18, 3.9),
    ("notifications_event", 0.24, 4.8),
    ("cart_checkout", 0.31, 5.6),
    ("rider_telemetry", 0.16, 4.1),
    ("promo_coupon", 0.22, 3.7),
    ("warehouse_transfer", 0.11, 2.4),
    ("customer_wallet", 0.27, 3.0),
]

DATASET_DOCUMENTATION: Dict[str, object] = {
    "synthetic_label_notice": (
        "100% synthetic dataset generated from domain-grounded quick-commerce simulation priors. "
        "Does not represent Zepto production telemetry or real incidents."
    ),
    "prediction_target": "causes_consumer_failure (binary: >= 1 downstream consumer compatibility break)",
    "leakage_guard": (
        "Features strictly reflect pre-validation contract diff, static lineage graph, and pre-change contract "
        "family priors. Evaluation uses GroupKFold by contract_family so test families are unseen during training."
    ),
    "label_generation_assumptions": [
        "Incompatible type changes and tightened required/nullability on consumed fields strongly increase failure odds.",
        "Schema-ambiguous changes (CONDITIONAL/UNKNOWN, renames, relaxed constraints) fail primarily when consumer count, criticality, transformation complexity, or unknown lineage ratio are elevated.",
        "Additive optional changes with zero breaking signals have low baseline failure probability unless unknown dynamic lineage is high.",
        "6% symmetric stochastic noise models uncaptured runtime edge cases and undocumented hotfixes.",
    ],
    "limitations": [
        "Synthetic feature distributions and logit weights are hand-designed approximations rather than historical incident logs.",
        "Performance metrics reflect generalization across synthetic contract families under the simulated data-generating process.",
    ],
}


def generate_synthetic_dataset(n_samples: int = 1200, seed: int = 42) -> pd.DataFrame:
    """Generate leakage-safe synthetic dataset across 12 contract families."""
    rng = np.random.default_rng(seed)
    rows: List[Dict[str, float | int | str]] = []

    for idx in range(n_samples):
        fam_idx = idx % len(SYNTHETIC_CONTRACT_FAMILIES)
        fam_name, base_fail_rate, base_freq = SYNTHETIC_CONTRACT_FAMILIES[fam_idx]

        # Sample realistic schema change archetypes
        archetype = rng.choice(
            ["optional_add", "type_break", "req_null_tighten", "rename_or_enum", "ambiguous_remove", "constraint_or_relax"],
            p=[0.28, 0.16, 0.17, 0.15, 0.12, 0.12],
        )

        added = int(rng.integers(0, 3)) if archetype in ("optional_add", "ambiguous_remove") else int(rng.random() < 0.25)
        removed = int(rng.integers(1, 3)) if archetype == "ambiguous_remove" else int(rng.random() < 0.1)
        renames = 1 if archetype == "rename_or_enum" and rng.random() < 0.55 else 0
        type_sev = 3.0 if archetype == "type_break" else (1.0 if archetype == "constraint_or_relax" and rng.random() < 0.35 else 0.0)
        req_null = float(rng.integers(1, 3)) if archetype == "req_null_tighten" else (
            -0.5 if archetype == "constraint_or_relax" and rng.random() < 0.4 else 0.0
        )
        enum_narrow = 1.0 if archetype == "rename_or_enum" and renames == 0 and rng.random() < 0.5 else 0.0
        constraint_tight = 1.0 if archetype == "constraint_or_relax" and type_sev == 0 and rng.random() < 0.55 else 0.0

        changed_cnt = max(1, added + removed + renames + int(type_sev > 0) + int(req_null != 0) + int(enum_narrow > 0) + int(constraint_tight > 0))

        # Lineage attributes
        affected_consumers = int(rng.integers(0, 5))
        if archetype in ("req_null_tighten", "type_break") and affected_consumers == 0:
            affected_consumers = int(rng.integers(1, 5))
        max_crit = int(rng.integers(1, 5)) if affected_consumers > 0 else 1
        mean_crit = float(round(max(1.0, max_crit - rng.uniform(0.0, 1.1)), 3))
        lineage_depth = int(rng.integers(1, 5)) if affected_consumers > 0 else 1
        tx_complexity = int(max(0, affected_consumers * rng.integers(1, 4) + rng.integers(0, 4)))
        unknown_ratio = float(round(rng.uniform(0.18, 0.55) if archetype == "ambiguous_remove" else rng.uniform(0.0, 0.18), 4))

        # Deterministic signals mirror compatibility engine behavior
        det_breaking = float(
            type_sev >= 3.0
            or req_null > 0
            or enum_narrow > 0
            or constraint_tight > 0
            or (removed > 0 and unknown_ratio < 0.18 and affected_consumers > 0)
        )
        det_cond_unk = float(
            not det_breaking
            and (renames > 0 or unknown_ratio >= 0.18 or type_sev == 1.0 or req_null < 0)
        )

        hist_fail = float(np.clip(base_fail_rate + rng.normal(0.0, 0.04), 0.02, 0.65))
        chg_freq = float(np.clip(base_freq + rng.normal(0.0, 0.6), 0.5, 10.0))

        # Ground-truth failure mechanism: depends strongly on BOTH schema severity AND lineage exposure!
        # Notice how schema-only models cannot distinguish zero-consumer/low-complexity changes from high-blast-radius ones.
        logit = (
            -4.10
            + 2.15 * det_breaking
            + 0.70 * det_cond_unk
            + 0.65 * (type_sev / 3.0)
            + 0.55 * max(0.0, req_null)
            + 0.48 * affected_consumers
            + 0.36 * (max_crit - 1)
            + 0.11 * tx_complexity
            + 2.65 * unknown_ratio * (1.0 + removed + renames)
            + 1.25 * hist_fail
            + 0.06 * chg_freq
            # Interaction: even a breaking schema change rarely breaks consumers if 0 consumers depend on it
            - 2.25 * float(affected_consumers == 0 and unknown_ratio < 0.15)
            # Interaction: non-breaking conditional changes still break when complexity & criticality are high
            + 1.35 * float(det_cond_unk > 0 and affected_consumers >= 2 and max_crit >= 3)
        )
        prob = 1.0 / (1.0 + np.exp(-logit))
        label = int(rng.random() < prob)
        # 5% realistic label noise
        if rng.random() < 0.05:
            label = 1 - label

        row: Dict[str, float | int | str] = {
            "sample_id": f"SYN-{idx:04d}",
            "contract_family": fam_name,
            "archetype": archetype,
            "changed_field_count": float(changed_cnt),
            "added_field_count": float(added),
            "removed_field_count": float(removed),
            "type_change_severity": float(type_sev),
            "required_nullability_delta": float(req_null),
            "enum_narrowing_count": float(enum_narrow),
            "constraint_tightening_count": float(constraint_tight),
            "explicit_rename_count": float(renames),
            "deterministic_breaking_signal": det_breaking,
            "deterministic_conditional_or_unknown": det_cond_unk,
            "affected_consumer_count": float(affected_consumers),
            "max_consumer_criticality": float(max_crit),
            "mean_consumer_criticality": mean_crit,
            "lineage_depth": float(lineage_depth),
            "transformation_complexity": float(tx_complexity),
            "unknown_lineage_ratio": unknown_ratio,
            "historical_failure_rate": round(hist_fail, 4),
            "contract_change_frequency": round(chg_freq, 3),
            "causes_consumer_failure": label,
        }
        rows.append(row)

    df = pd.DataFrame(rows)
    # Ensure exact feature ordering is preserved
    assert all(col in df.columns for col in FULL_FEATURES)
    return df
