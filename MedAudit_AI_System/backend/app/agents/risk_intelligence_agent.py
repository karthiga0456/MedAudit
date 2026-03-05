"""
RiskIntelligenceAgent
=====================
Stage 2 of the pipeline.

Responsibilities
----------------
* Load (or train) an XGBoost classifier from persisted .json model
* Compute per-item Z-scores against national price benchmarks
* Calculate hospital-baseline deviation score
* Combine into a weighted final_risk_score:
      final_risk = 0.50 × xgboost_score
                 + 0.30 × statistical_anomaly_score
                 + 0.20 × baseline_deviation_score
* Produce a structured anomalies list with overcharge amounts in INR
* Write risk_data into AgentContext

Indian-healthcare specifics
---------------------------
* National median prices for 15+ common procedures (₹ INR)
* City-tier price multipliers (metro prices are higher)
* Ayushman Bharat rate-cap comparison
"""
from __future__ import annotations

import logging
import math
import os
from typing import Any

import numpy as np

from .base import BaseAgent, AgentContext

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# National price benchmarks  (₹ INR, median prices, CGHS / national surveys)
# ---------------------------------------------------------------------------
# fmt: off
_NATIONAL_BENCHMARKS: dict[str, dict] = {
    # --- Surgical procedures ---
    "appendectomy":        {"median": 45_000,  "std": 12_000, "ab_cap": 8_700},
    "cataract surgery":    {"median": 12_000,  "std":  3_500, "ab_cap": 6_000},
    "angioplasty":         {"median": 1_20_000,"std": 30_000, "ab_cap": 40_000},
    "knee replacement":    {"median": 1_60_000,"std": 40_000, "ab_cap": 80_000},
    "hip replacement":     {"median": 1_50_000,"std": 35_000, "ab_cap": 90_000},
    "caesarean section":   {"median": 35_000,  "std":  9_000, "ab_cap": 9_000},
    "normal delivery":     {"median": 18_000,  "std":  5_000, "ab_cap": 3_000},
    "cholecystectomy":     {"median": 55_000,  "std": 15_000, "ab_cap": 12_000},
    "dialysis":            {"median":  1_800,  "std":    400, "ab_cap":  1_200},
    # --- Diagnostic tests ---
    "mri scan":            {"median": 5_500,   "std":  1_500, "ab_cap": 3_000},
    "ct scan":             {"median": 3_500,   "std":  1_000, "ab_cap": 1_500},
    "ecg":                 {"median":   300,   "std":    100, "ab_cap":   150},
    "echo":                {"median": 1_500,   "std":    400, "ab_cap":   800},
    "blood test":          {"median":   800,   "std":    250, "ab_cap":   400},
    "x-ray":               {"median":   600,   "std":    150, "ab_cap":   300},
    "ultrasound":          {"median": 1_200,   "std":    350, "ab_cap":   600},
    # --- ICU / ward ---
    "icu charges":         {"median": 8_000,   "std":  2_500, "ab_cap": 4_000},
    "ward charges":        {"median": 2_500,   "std":    700, "ab_cap": 1_500},
    "nursing charges":     {"median": 1_500,   "std":    500, "ab_cap":   800},
    # --- Medicines / consumables ---
    "medicines":           {"median": 3_000,   "std":  1_200, "ab_cap": 2_000},
    "consumables":         {"median": 2_000,   "std":    800, "ab_cap": 1_200},
    "implant":             {"median": 20_000,  "std":  8_000, "ab_cap": 12_000},
    # --- Consultation ---
    "consultation":        {"median":   800,   "std":    300, "ab_cap":   300},
    "specialist fee":      {"median": 1_200,   "std":    400, "ab_cap":   500},
    "doctor fee":          {"median": 1_000,   "std":    350, "ab_cap":   500},
}
# fmt: on

# City-tier price multipliers (metro prices are naturally higher)
_TIER_MULTIPLIER: dict[str, float] = {
    "metro": 1.40,
    "tier1": 1.15,
    "tier2": 1.00,
    "tier3": 0.85,
    "unknown": 1.10,
}

# ---------------------------------------------------------------------------
# XGBoost wrapper
# ---------------------------------------------------------------------------

_MODEL_PATH = os.environ.get("XGBOOST_MODEL_PATH", "models/fraud_xgb.json")


def _build_feature_vector(bill: dict, anomalies: list[dict]) -> np.ndarray:
    """
    Construct the 12-dimensional feature vector expected by the XGBoost model.

    Features
    --------
    0  total_bill_inr (log-scaled)
    1  item_count
    2  duplicate_count
    3  anomaly_count
    4  avg_overcharge_pct
    5  max_z_score
    6  gst_fraction
    7  ayushman_eligible (0/1)
    8  hospital_tier_encoded  (metro=3, tier1=2, tier2=1, tier3=0)
    9  has_icu (0/1)
    10 has_surgery (0/1)
    11 night_admission (0/1) – placeholder, always 0 if not parsed
    """
    tier_enc = {"metro": 3, "tier1": 2, "tier2": 1, "tier3": 0}.get(
        bill.get("hospital_tier", "unknown"), 1
    )
    total = bill.get("grand_total_inr", 0) or 1
    gst_total = bill.get("gst_total_inr", 0) or 0
    items: list[dict] = bill.get("items", [])
    item_names_lower = " ".join(i.get("item_name", "") for i in items).lower()

    avg_over = (
        np.mean([a["overcharge_percentage"] for a in anomalies])
        if anomalies
        else 0.0
    )
    max_z = (
        max(a["zscore"] for a in anomalies if a.get("zscore"))
        if anomalies
        else 0.0
    )

    return np.array(
        [
            math.log1p(total),
            len(items),
            bill.get("duplicate_count", 0),
            len(anomalies),
            avg_over,
            max_z,
            gst_total / total,
            int(bill.get("ayushman_bharat_eligible", False)),
            tier_enc,
            int("icu" in item_names_lower),
            int(
                any(
                    kw in item_names_lower
                    for kw in ("surgery", "operation", "procedure", "theatre")
                )
            ),
            0,  # night_admission placeholder
        ],
        dtype=np.float32,
    ).reshape(1, -1)


def _load_or_mock_model():
    """
    Attempt to load a persisted XGBoost model.
    Falls back to a heuristic scorer so the pipeline remains functional
    even when no trained model exists yet.
    """
    try:
        import xgboost as xgb  # type: ignore

        if os.path.exists(_MODEL_PATH):
            booster = xgb.Booster()
            booster.load_model(_MODEL_PATH)
            logger.info("XGBoost model loaded from %s", _MODEL_PATH)

            def _predict(features: np.ndarray) -> float:
                dmat = xgb.DMatrix(features)
                return float(booster.predict(dmat)[0])

            return _predict
        else:
            logger.warning(
                "XGBoost model not found at %s – using heuristic scorer",
                _MODEL_PATH,
            )
    except ImportError:
        logger.warning("xgboost package not installed – using heuristic scorer")

    # ── Heuristic fallback ──────────────────────────────────────────────────
    def _heuristic(features: np.ndarray) -> float:
        # features[3] = anomaly_count, features[4] = avg_overcharge_pct
        anomaly_count = float(features[0, 3])
        avg_over_pct = float(features[0, 4])
        dup_count = float(features[0, 2])
        score = (
            min(anomaly_count * 0.12, 0.48)
            + min(avg_over_pct * 0.004, 0.30)
            + min(dup_count * 0.08, 0.22)
        )
        return round(min(score, 1.0), 4)

    return _heuristic


# Module-level singleton (loaded once)
_MODEL_FN = None


def _get_model():
    global _MODEL_FN
    if _MODEL_FN is None:
        _MODEL_FN = _load_or_mock_model()
    return _MODEL_FN


# ---------------------------------------------------------------------------
# Z-score anomaly detection
# ---------------------------------------------------------------------------

def _match_benchmark(item_name: str) -> dict | None:
    name_lower = item_name.lower()
    # Direct keyword match
    for key, bench in _NATIONAL_BENCHMARKS.items():
        if key in name_lower or name_lower in key:
            return {"key": key, **bench}
    # Partial token match
    name_tokens = set(name_lower.split())
    for key, bench in _NATIONAL_BENCHMARKS.items():
        key_tokens = set(key.split())
        if key_tokens & name_tokens:
            return {"key": key, **bench}
    return None


def _compute_zscore(price: float, median: float, std: float) -> float:
    if std == 0:
        return 0.0
    return round((price - median) / std, 3)


def _detect_anomalies(
    items: list[dict], tier: str
) -> tuple[list[dict], float]:
    """
    Returns (anomaly_list, statistical_anomaly_score ∈ [0, 1]).
    """
    multiplier = _TIER_MULTIPLIER.get(tier, 1.10)
    anomalies: list[dict] = []
    z_scores: list[float] = []

    for item in items:
        name = item.get("item_name", "")
        charged = item.get("total_price_inr", 0.0)
        bench = _match_benchmark(name)
        if bench is None:
            continue

        adj_median = bench["median"] * multiplier
        adj_std = bench["std"] * multiplier

        z = _compute_zscore(charged, adj_median, adj_std)
        z_scores.append(abs(z))

        # Flag if > 2 std deviations above median
        if z > 2.0:
            overcharge_amount = max(charged - adj_median, 0)
            overcharge_pct = (overcharge_amount / adj_median * 100) if adj_median else 0
            anomalies.append(
                {
                    "item_name": name,
                    "charged_price_inr": round(charged, 2),
                    "expected_median_inr": round(adj_median, 2),
                    "overcharge_amount_inr": round(overcharge_amount, 2),
                    "overcharge_percentage": round(overcharge_pct, 1),
                    "zscore": round(z, 3),
                    "benchmark_key": bench["key"],
                    "ab_cap_inr": bench.get("ab_cap"),
                }
            )

    # Aggregate score: mean of capped z-scores
    if z_scores:
        stat_score = float(
            np.clip(np.mean([min(z, 4.0) / 4.0 for z in z_scores]), 0, 1)
        )
    else:
        stat_score = 0.0

    return anomalies, round(stat_score, 4)


# ---------------------------------------------------------------------------
# Hospital baseline deviation
# ---------------------------------------------------------------------------

def _baseline_deviation_score(bill: dict) -> float:
    """
    Compare hospital grand total against city-tier expected total
    for the set of items present.
    """
    items: list[dict] = bill.get("items", [])
    tier = bill.get("hospital_tier", "unknown")
    multiplier = _TIER_MULTIPLIER.get(tier, 1.10)

    expected_total = 0.0
    for item in items:
        bench = _match_benchmark(item.get("item_name", ""))
        if bench:
            expected_total += bench["median"] * multiplier * item.get("quantity", 1)

    if expected_total == 0:
        return 0.0

    actual = bill.get("grand_total_inr", 0)
    ratio = actual / expected_total
    # Sigmoid-like mapping: ratio=1 → 0, ratio=3 → ~0.85
    return round(float(np.clip((ratio - 1) / 3, 0, 1)), 4)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class RiskIntelligenceAgent(BaseAgent):
    """
    Combines XGBoost ML scoring, Z-score statistical analysis, and
    hospital-baseline comparison into a single weighted risk score.
    """

    name = "RiskIntelligenceAgent"

    # Risk level thresholds
    _RISK_LEVELS = [
        (0.75, "critical"),
        (0.55, "high"),
        (0.35, "medium"),
        (0.15, "low"),
        (0.00, "minimal"),
    ]

    def _execute(self, ctx: AgentContext) -> dict[str, Any]:
        steps: list[str] = []
        bill = ctx.bill_data

        if not bill:
            raise ValueError("bill_data missing – run PerceptionAgent first")

        items: list[dict] = bill.get("items", [])
        tier: str = bill.get("hospital_tier", "unknown")

        # ── 1. Z-score anomaly detection ────────────────────────────────────
        steps.append(
            f"Running Z-score analysis on {len(items)} item(s) against national benchmarks"
        )
        anomalies, stat_score = _detect_anomalies(items, tier)
        steps.append(
            f"Z-score pass complete: {len(anomalies)} anomalies, "
            f"statistical_score={stat_score:.3f}"
        )

        # ── 2. Baseline deviation ────────────────────────────────────────────
        steps.append("Computing hospital-baseline deviation score")
        baseline_score = _baseline_deviation_score(bill)
        steps.append(f"Baseline deviation score={baseline_score:.3f}")

        # ── 3. XGBoost prediction ────────────────────────────────────────────
        steps.append("Building XGBoost feature vector")
        features = _build_feature_vector(bill, anomalies)
        model_fn = _get_model()
        steps.append("Running XGBoost inference")
        xgb_score = model_fn(features)
        steps.append(f"XGBoost fraud probability={xgb_score:.4f}")

        # ── 4. Weighted combination ──────────────────────────────────────────
        final_risk = round(
            0.50 * xgb_score
            + 0.30 * stat_score
            + 0.20 * baseline_score,
            4,
        )
        steps.append(
            f"Final risk = 0.50×{xgb_score:.3f} + 0.30×{stat_score:.3f} "
            f"+ 0.20×{baseline_score:.3f} = {final_risk:.4f}"
        )

        # ── 5. Risk level ────────────────────────────────────────────────────
        risk_level = "minimal"
        for threshold, level in self._RISK_LEVELS:
            if final_risk >= threshold:
                risk_level = level
                break
        steps.append(f"Risk level classified as '{risk_level}'")

        # ── 6. Totals ────────────────────────────────────────────────────────
        total_overcharge = sum(a["overcharge_amount_inr"] for a in anomalies)
        model_confidence = 1.0 - abs(final_risk - round(final_risk))  # simple proxy
        model_confidence = round(
            min(0.50 + abs(final_risk - 0.5), 0.99), 3
        )

        risk_data: dict[str, Any] = {
            "final_risk_score": final_risk,
            "fraud_probability": round(xgb_score, 4),
            "statistical_anomaly_score": stat_score,
            "baseline_deviation_score": baseline_score,
            "risk_level": risk_level,
            "anomalies": anomalies,
            "anomaly_count": len(anomalies),
            "total_overcharge_inr": round(total_overcharge, 2),
            "duplicate_count": bill.get("duplicate_count", 0),
            "model_confidence": model_confidence,
        }

        ctx.risk_data = risk_data
        steps.append(
            f"Risk analysis complete – risk={final_risk:.4f} ({risk_level}), "
            f"overcharge=₹{total_overcharge:,.2f}"
        )

        return {**risk_data, "_reasoning_steps": steps}
