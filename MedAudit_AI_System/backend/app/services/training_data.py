"""
training_data.py
================
Generates synthetic Indian medical bill training data and trains
the XGBoost fraud-detection classifier.

Run inside the container:
    python -m app.services.training_data

Model is saved to:  models/fraud_xgb.json
"""
from __future__ import annotations

import json
import logging
import os
import random
import math
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

MODEL_OUTPUT_PATH = os.environ.get("XGBOOST_MODEL_PATH", "models/fraud_xgb.json")

# ---------------------------------------------------------------------------
# Synthetic data generation
# ---------------------------------------------------------------------------

_TIER_MULTIPLIER = {"metro": 1.40, "tier1": 1.15, "tier2": 1.00, "tier3": 0.85}

_NATIONAL_MEDIANS: dict[str, float] = {
    "consultation": 800,
    "blood test": 800,
    "x-ray": 600,
    "ultrasound": 1200,
    "mri scan": 5500,
    "ct scan": 3500,
    "ecg": 300,
    "medicines": 3000,
    "consumables": 2000,
    "ward charges": 2500,
    "icu charges": 8000,
    "dialysis": 1800,
    "appendectomy": 45000,
    "angioplasty": 120000,
    "knee replacement": 160000,
    "cataract surgery": 12000,
    "caesarean section": 35000,
}

_PROCEDURES = list(_NATIONAL_MEDIANS.keys())


def _generate_sample(is_fraud: bool, rng: random.Random) -> dict[str, float]:
    """
    Generate one feature vector + label.

    Features (same order as _build_feature_vector):
    0  log(total_bill_inr + 1)
    1  item_count
    2  duplicate_count
    3  anomaly_count
    4  avg_overcharge_pct
    5  max_z_score
    6  gst_fraction
    7  ayushman_eligible
    8  tier_encoded  (0-3)
    9  has_icu
    10 has_surgery
    11 night_admission
    """
    tier_enc = rng.randint(0, 3)
    multiplier = list(_TIER_MULTIPLIER.values())[3 - tier_enc]

    n_items = rng.randint(3, 15)
    selected = rng.choices(_PROCEDURES, k=n_items)

    total = 0.0
    anomaly_count = 0
    overcharge_pcts: list[float] = []
    z_scores: list[float] = []

    for proc in selected:
        median = _NATIONAL_MEDIANS[proc] * multiplier
        std = median * 0.25

        if is_fraud:
            # Inflate some items significantly
            if rng.random() < 0.45:
                z = rng.uniform(2.1, 6.0)
                price = median + z * std
                anomaly_count += 1
                overcharge_pcts.append((price - median) / median * 100)
                z_scores.append(z)
            else:
                price = rng.gauss(median, std * 0.5)
        else:
            # Legitimate: mostly within ±1.5σ
            price = rng.gauss(median, std * 0.6)
            if price < 0:
                price = median * rng.uniform(0.7, 1.1)

        total += max(price, 0)

    dup_count = rng.randint(1, 3) if is_fraud and rng.random() < 0.40 else 0
    gst_frac = rng.uniform(0.05, 0.18)
    ayushman = 1.0 if rng.random() < 0.15 else 0.0
    has_icu = 1.0 if "icu charges" in selected else 0.0
    has_surgery = 1.0 if any(
        kw in p for p in selected for kw in ("replacement", "appendectomy", "section", "angioplasty")
    ) else 0.0

    features = [
        math.log1p(total),
        float(n_items),
        float(dup_count),
        float(anomaly_count),
        float(np.mean(overcharge_pcts)) if overcharge_pcts else 0.0,
        float(max(z_scores)) if z_scores else 0.0,
        gst_frac,
        ayushman,
        float(tier_enc),
        has_icu,
        has_surgery,
        0.0,  # night_admission placeholder
    ]

    return {"features": features, "label": 1 if is_fraud else 0}


def generate_dataset(
    n_samples: int = 5_000,
    fraud_rate: float = 0.35,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    rng = random.Random(seed)
    n_fraud = int(n_samples * fraud_rate)
    n_legit = n_samples - n_fraud

    samples = (
        [_generate_sample(True, rng) for _ in range(n_fraud)]
        + [_generate_sample(False, rng) for _ in range(n_legit)]
    )
    rng.shuffle(samples)

    X = np.array([s["features"] for s in samples], dtype=np.float32)
    y = np.array([s["label"] for s in samples], dtype=np.float32)
    return X, y


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------

def train_and_save(
    n_samples: int = 5_000,
    output_path: str = MODEL_OUTPUT_PATH,
) -> dict[str, Any]:
    try:
        import xgboost as xgb  # type: ignore
        from sklearn.model_selection import train_test_split  # type: ignore
        from sklearn.metrics import roc_auc_score, classification_report  # type: ignore
    except ImportError as e:
        logger.error("Required package missing: %s. Install xgboost and scikit-learn.", e)
        raise

    logger.info("Generating %d synthetic samples…", n_samples)
    X, y = generate_dataset(n_samples)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    dtrain = xgb.DMatrix(X_train, label=y_train)
    dtest = xgb.DMatrix(X_test, label=y_test)

    params = {
        "objective": "binary:logistic",
        "eval_metric": ["auc", "logloss"],
        "max_depth": 6,
        "learning_rate": 0.05,
        "n_estimators": 300,
        "subsample": 0.80,
        "colsample_bytree": 0.80,
        "min_child_weight": 5,
        "gamma": 0.1,
        "scale_pos_weight": (1 - 0.35) / 0.35,  # class imbalance correction
        "seed": 42,
    }

    logger.info("Training XGBoost model…")
    booster = xgb.train(
        params,
        dtrain,
        num_boost_round=300,
        evals=[(dtest, "test")],
        verbose_eval=50,
        early_stopping_rounds=30,
    )

    # Evaluate
    y_pred_prob = booster.predict(dtest)
    y_pred = (y_pred_prob >= 0.50).astype(int)
    auc = roc_auc_score(y_test, y_pred_prob)
    report = classification_report(y_test, y_pred, output_dict=True)

    logger.info("Test AUC: %.4f", auc)
    logger.info("Classification report:\n%s", classification_report(y_test, y_pred))

    # Save model
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    booster.save_model(output_path)
    logger.info("Model saved to %s", output_path)

    metrics = {
        "auc": round(auc, 4),
        "precision": round(report.get("1.0", report.get("1", {})).get("precision", 0), 4),
        "recall": round(report.get("1.0", report.get("1", {})).get("recall", 0), 4),
        "f1": round(report.get("1.0", report.get("1", {})).get("f1-score", 0), 4),
        "n_estimators": booster.num_boosted_rounds(),
        "model_path": output_path,
    }

    # Save metrics alongside model
    metrics_path = output_path.replace(".json", "_metrics.json")
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    logger.info("Metrics saved to %s", metrics_path)

    return metrics


if __name__ == "__main__":
    metrics = train_and_save()
    print("\n=== Training complete ===")
    for k, v in metrics.items():
        print(f"  {k}: {v}")
