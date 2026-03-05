"""
InsuranceReasoningAgent
=======================
Stage 3 of the pipeline.

Responsibilities
----------------
* Match the patient's insurer from the bill text against a pre-configured
  database of 5 major Indian insurers
* Load (or build) a FAISS index over policy document chunks
* Retrieve the top-k most relevant policy clauses via semantic similarity
* Detect policy violations (sub-limits, exclusions, pre-auth requirements)
* Estimate eligible claim amount after deductibles / co-pays / sub-limits
* Compute claim approval probability
* Write insurance_data into AgentContext

Indian-healthcare specifics
---------------------------
* Ayushman Bharat / PMJAY scheme handled as a special insurer
* CGHS (Central Govt Health Scheme) support
* INR sub-limit tables for 5 major commercial insurers
* GST treatment (typically not claimable under most policies)
"""
from __future__ import annotations

import logging
import os
import re
from typing import Any

import numpy as np

from .base import BaseAgent, AgentContext

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Insurer database
# ---------------------------------------------------------------------------

_INSURERS: dict[str, dict] = {
    "star_health": {
        "display_name": "Star Health & Allied Insurance",
        "keywords": ["star health", "star allied"],
        "deductible_inr": 5_000,
        "co_pay_pct": 0.10,
        "room_rent_limit_inr": 3_000,   # per day
        "pre_auth_required_above_inr": 50_000,
        "exclusions": [
            "cosmetic surgery",
            "dental treatment",
            "hearing aids",
            "spectacles",
            "maternity (first year)",
        ],
        "sub_limits": {
            "cataract surgery": 12_000,
            "knee replacement": 1_10_000,
            "dialysis": 1_500,
        },
        "base_approval_rate": 0.72,
    },
    "hdfc_ergo": {
        "display_name": "HDFC ERGO Health Insurance",
        "keywords": ["hdfc ergo", "hdfc health", "ergo"],
        "deductible_inr": 3_000,
        "co_pay_pct": 0.0,
        "room_rent_limit_inr": 4_000,
        "pre_auth_required_above_inr": 75_000,
        "exclusions": [
            "obesity treatment",
            "experimental procedures",
            "ayurvedic treatment",
        ],
        "sub_limits": {
            "cataract surgery": 15_000,
            "dialysis": 2_000,
        },
        "base_approval_rate": 0.78,
    },
    "max_bupa": {
        "display_name": "Niva Bupa Health Insurance (Max Bupa)",
        "keywords": ["max bupa", "niva bupa", "bupa"],
        "deductible_inr": 0,
        "co_pay_pct": 0.0,
        "room_rent_limit_inr": 5_000,
        "pre_auth_required_above_inr": 1_00_000,
        "exclusions": [
            "pre-existing conditions (first 2 years)",
            "cosmetic treatment",
        ],
        "sub_limits": {
            "knee replacement": 1_50_000,
        },
        "base_approval_rate": 0.80,
    },
    "icici_lombard": {
        "display_name": "ICICI Lombard Health Insurance",
        "keywords": ["icici lombard", "icici health"],
        "deductible_inr": 2_500,
        "co_pay_pct": 0.10,
        "room_rent_limit_inr": 3_500,
        "pre_auth_required_above_inr": 60_000,
        "exclusions": [
            "dental", "spectacles", "congenital diseases",
        ],
        "sub_limits": {
            "cataract surgery": 10_000,
        },
        "base_approval_rate": 0.70,
    },
    "new_india": {
        "display_name": "New India Assurance",
        "keywords": ["new india", "new india assurance"],
        "deductible_inr": 0,
        "co_pay_pct": 0.05,
        "room_rent_limit_inr": 2_500,
        "pre_auth_required_above_inr": 40_000,
        "exclusions": [
            "plastic surgery",
            "hearing aids",
            "convalescence",
        ],
        "sub_limits": {
            "dialysis": 1_200,
            "cataract surgery": 8_000,
        },
        "base_approval_rate": 0.65,
    },
    "pmjay": {
        "display_name": "Ayushman Bharat – PMJAY",
        "keywords": ["ayushman", "pmjay", "ab-pmjay", "pradhan mantri"],
        "deductible_inr": 0,
        "co_pay_pct": 0.0,
        "room_rent_limit_inr": 99_999,  # fully covered
        "pre_auth_required_above_inr": 0,
        "exclusions": ["OPD treatment", "cosmetic surgery"],
        "sub_limits": {},
        "base_approval_rate": 0.60,  # administrative delays
    },
    "cghs": {
        "display_name": "Central Government Health Scheme (CGHS)",
        "keywords": ["cghs", "central government health"],
        "deductible_inr": 0,
        "co_pay_pct": 0.0,
        "room_rent_limit_inr": 99_999,
        "pre_auth_required_above_inr": 0,
        "exclusions": [],
        "sub_limits": {},
        "base_approval_rate": 0.75,
    },
}

# ---------------------------------------------------------------------------
# Minimal policy chunks for FAISS retrieval
# ---------------------------------------------------------------------------

_POLICY_CHUNKS: list[dict] = [
    {
        "id": "room_rent_limit",
        "text": (
            "Room rent sub-limit: Most health insurance policies cap room rent "
            "at 1-2% of the Sum Insured per day. Exceeding this limit proportionally "
            "reduces all associated charges including doctor fees, nursing, etc."
        ),
        "category": "sub_limit",
    },
    {
        "id": "pre_auth",
        "text": (
            "Pre-authorisation: Planned hospitalisation exceeding ₹50,000 requires "
            "prior approval from the insurer. Non-compliance may result in 20-30% "
            "claim reduction or outright rejection."
        ),
        "category": "process",
    },
    {
        "id": "gst_exclusion",
        "text": (
            "GST on medical services: Goods and Services Tax components (CGST, SGST, IGST) "
            "charged on hospital bills are generally not reimbursable under standard "
            "Mediclaim and indemnity health policies."
        ),
        "category": "exclusion",
    },
    {
        "id": "duplicate_charges",
        "text": (
            "Duplicate billing: Insurance companies reject claims containing duplicate "
            "charge entries for the same procedure or consumable within the same "
            "admission period."
        ),
        "category": "fraud",
    },
    {
        "id": "reasonable_customary",
        "text": (
            "Reasonable and Customary: Insurers reimburse only the 'reasonable and "
            "customary' amount for each procedure, benchmarked against CGHS rates or "
            "local area rates. Charges above this level may be partially disallowed."
        ),
        "category": "eligibility",
    },
    {
        "id": "waiting_period",
        "text": (
            "Waiting period exclusions: Pre-existing diseases have a 2-4 year waiting "
            "period under most policies. Specific illnesses like hernia, cataracts, "
            "and sinusitis may have a 1-2 year waiting period."
        ),
        "category": "exclusion",
    },
    {
        "id": "ab_pmjay_cap",
        "text": (
            "Ayushman Bharat PMJAY: Covers up to ₹5 lakh per family per year for "
            "hospitalisation. Rate caps (HBP 2.0 package rates) apply for each "
            "procedure. Hospitals must be PMJAY-empanelled."
        ),
        "category": "scheme",
    },
    {
        "id": "co_payment",
        "text": (
            "Co-payment: Certain policies require the insured to bear a fixed percentage "
            "(typically 10-20%) of the admissible claim amount. Senior citizen plans "
            "often have higher co-pay obligations."
        ),
        "category": "co_pay",
    },
]

# ---------------------------------------------------------------------------
# FAISS index (lazy-loaded)
# ---------------------------------------------------------------------------

_FAISS_INDEX = None
_CHUNK_EMBEDDINGS: np.ndarray | None = None
_FAISS_INDEX_PATH = os.environ.get("FAISS_INDEX_PATH", "data/policy_index.faiss")


def _simple_tfidf_embed(text: str, vocab_size: int = 128) -> np.ndarray:
    """
    Lightweight deterministic embedding for environments without
    sentence-transformers.  Uses character-level hashing into a fixed vector.
    Production: swap for SentenceTransformer("all-MiniLM-L6-v2").
    """
    vec = np.zeros(vocab_size, dtype=np.float32)
    tokens = re.findall(r"[a-z]+", text.lower())
    for tok in tokens:
        h = hash(tok) % vocab_size
        vec[h] += 1.0
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def _get_faiss_index():
    global _FAISS_INDEX, _CHUNK_EMBEDDINGS

    if _FAISS_INDEX is not None:
        return _FAISS_INDEX, _CHUNK_EMBEDDINGS

    try:
        import faiss  # type: ignore

        embed_dim = 128

        # Try loading persisted index
        if os.path.exists(_FAISS_INDEX_PATH):
            _FAISS_INDEX = faiss.read_index(_FAISS_INDEX_PATH)
            _CHUNK_EMBEDDINGS = np.vstack(
                [_simple_tfidf_embed(c["text"]) for c in _POLICY_CHUNKS]
            )
            logger.info("Loaded FAISS index from %s", _FAISS_INDEX_PATH)
        else:
            logger.info("Building in-memory FAISS index for policy chunks")
            embeddings = np.vstack(
                [_simple_tfidf_embed(c["text"]) for c in _POLICY_CHUNKS]
            )
            index = faiss.IndexFlatIP(embed_dim)  # inner product = cosine if normalised
            faiss.normalize_L2(embeddings)
            index.add(embeddings)
            _FAISS_INDEX = index
            _CHUNK_EMBEDDINGS = embeddings

            # Persist for future runs
            os.makedirs(os.path.dirname(_FAISS_INDEX_PATH) or ".", exist_ok=True)
            faiss.write_index(index, _FAISS_INDEX_PATH)

        return _FAISS_INDEX, _CHUNK_EMBEDDINGS

    except ImportError:
        logger.warning("faiss-cpu not installed – using brute-force cosine search")
        _CHUNK_EMBEDDINGS = np.vstack(
            [_simple_tfidf_embed(c["text"]) for c in _POLICY_CHUNKS]
        )
        _FAISS_INDEX = None  # sentinel = use numpy fallback
        return None, _CHUNK_EMBEDDINGS


def _retrieve_policy_chunks(query: str, top_k: int = 3) -> list[dict]:
    """Return top-k policy chunks most relevant to the query."""
    faiss_index, chunk_embs = _get_faiss_index()
    q_emb = _simple_tfidf_embed(query).reshape(1, -1)

    if faiss_index is not None:
        import faiss  # type: ignore
        faiss.normalize_L2(q_emb)
        _, indices = faiss_index.search(q_emb, top_k)
        return [_POLICY_CHUNKS[i] for i in indices[0] if i < len(_POLICY_CHUNKS)]
    else:
        # Numpy cosine fallback
        dots = chunk_embs @ q_emb.T
        top_indices = np.argsort(-dots.flatten())[:top_k]
        return [_POLICY_CHUNKS[i] for i in top_indices]


# ---------------------------------------------------------------------------
# Insurer detection
# ---------------------------------------------------------------------------

def _detect_insurer(bill_text: str, bill_data: dict) -> dict | None:
    """
    Try to identify which insurer is mentioned in the bill/patient record.
    Ayushman Bharat flag from PerceptionAgent takes priority.
    """
    if bill_data.get("ayushman_bharat_eligible"):
        return _INSURERS["pmjay"]

    lower = bill_text.lower()
    for insurer_data in _INSURERS.values():
        for kw in insurer_data["keywords"]:
            if kw in lower:
                return insurer_data
    return None


# ---------------------------------------------------------------------------
# Violation detection
# ---------------------------------------------------------------------------

def _detect_violations(
    bill: dict,
    risk_data: dict,
    insurer: dict,
) -> list[dict]:
    violations: list[dict] = []
    total = bill.get("grand_total_inr", 0)
    items = bill.get("items", [])
    gst_total = bill.get("gst_total_inr", 0)

    # V1: GST not claimable
    if gst_total > 0:
        violations.append(
            {
                "description": (
                    f"GST component (₹{gst_total:,.0f}) is typically not covered "
                    "under standard health indemnity policies."
                ),
                "amount_inr": round(gst_total, 2),
                "severity": "medium",
                "policy_clause": "gst_exclusion",
            }
        )

    # V2: Pre-auth threshold breached
    pre_auth_threshold = insurer.get("pre_auth_required_above_inr", 50_000)
    if total > pre_auth_threshold:
        violations.append(
            {
                "description": (
                    f"Bill total ₹{total:,.0f} exceeds pre-authorisation threshold "
                    f"(₹{pre_auth_threshold:,.0f}). Claim may be reduced by 20-30% "
                    "without prior approval."
                ),
                "amount_inr": round(total * 0.25, 2),
                "severity": "high",
                "policy_clause": "pre_auth",
            }
        )

    # V3: Room rent sub-limit
    for item in items:
        if "ward" in item.get("item_name", "").lower() or "room" in item.get("item_name", "").lower():
            room_limit = insurer.get("room_rent_limit_inr", 99_999)
            if item.get("total_price_inr", 0) > room_limit * 3:  # assume 3-day stay
                violations.append(
                    {
                        "description": (
                            f"Room/ward charges ₹{item['total_price_inr']:,.0f} "
                            f"may exceed the room-rent sub-limit (₹{room_limit:,.0f}/day), "
                            "proportionally reducing all associated charges."
                        ),
                        "amount_inr": round(
                            item["total_price_inr"] - room_limit * 3, 2
                        ),
                        "severity": "medium",
                        "policy_clause": "room_rent_limit",
                    }
                )

    # V4: Duplicate charges
    dup_count = bill.get("duplicate_count", 0)
    if dup_count > 0:
        dup_names = bill.get("duplicate_item_names", [])
        violations.append(
            {
                "description": (
                    f"Duplicate billing detected for: {', '.join(dup_names)}. "
                    "Insurers reject duplicate charge entries."
                ),
                "amount_inr": 0,
                "severity": "high",
                "policy_clause": "duplicate_charges",
            }
        )

    # V5: Sub-limit breaches (from insurer policy)
    sub_limits = insurer.get("sub_limits", {})
    for item in items:
        item_lower = item.get("item_name", "").lower()
        for proc, limit in sub_limits.items():
            if proc in item_lower:
                charged = item.get("total_price_inr", 0)
                if charged > limit:
                    violations.append(
                        {
                            "description": (
                                f"'{item['item_name']}' (₹{charged:,.0f}) exceeds "
                                f"the policy sub-limit of ₹{limit:,.0f}."
                            ),
                            "amount_inr": round(charged - limit, 2),
                            "severity": "high",
                            "policy_clause": "sub_limit",
                        }
                    )

    return violations


# ---------------------------------------------------------------------------
# Eligible claim calculator
# ---------------------------------------------------------------------------

def _calculate_eligible_claim(
    bill: dict,
    risk_data: dict,
    insurer: dict,
    violations: list[dict],
) -> float:
    total = bill.get("grand_total_inr", 0)

    # Deduct GST
    gst = bill.get("gst_total_inr", 0)
    eligible = total - gst

    # Deduct overcharge if confirmed
    eligible -= risk_data.get("total_overcharge_inr", 0) * 0.5  # conservative

    # Deduct sub-limit excesses
    sub_limit_deductions = sum(
        v["amount_inr"] for v in violations if v["policy_clause"] == "sub_limit"
    )
    eligible -= sub_limit_deductions

    # Apply deductible
    eligible -= insurer.get("deductible_inr", 0)

    # Apply co-pay
    co_pay_pct = insurer.get("co_pay_pct", 0)
    eligible *= (1 - co_pay_pct)

    return max(round(eligible, 2), 0)


def _approval_probability(
    insurer: dict,
    violations: list[dict],
    risk_score: float,
) -> float:
    base = insurer.get("base_approval_rate", 0.70)

    # Deduct for each high-severity violation
    high_violations = sum(1 for v in violations if v["severity"] == "high")
    medium_violations = sum(1 for v in violations if v["severity"] == "medium")

    penalty = high_violations * 0.12 + medium_violations * 0.05
    risk_penalty = risk_score * 0.15

    prob = base - penalty - risk_penalty
    return round(max(min(prob, 0.98), 0.05), 3)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class InsuranceReasoningAgent(BaseAgent):
    """
    RAG-powered policy compliance check and eligible claim estimation.
    """

    name = "InsuranceReasoningAgent"

    def _execute(self, ctx: AgentContext) -> dict[str, Any]:
        steps: list[str] = []
        bill = ctx.bill_data
        risk = ctx.risk_data

        if not bill:
            raise ValueError("bill_data missing – run PerceptionAgent first")
        if not risk:
            raise ValueError("risk_data missing – run RiskIntelligenceAgent first")

        # ── 1. Detect insurer ────────────────────────────────────────────────
        steps.append("Identifying insurance provider from bill text")
        insurer = _detect_insurer(ctx.raw_text, bill)
        if insurer:
            steps.append(f"Insurer identified: {insurer['display_name']}")
        else:
            steps.append("No insurer identified – producing generic analysis")

        # ── 2. RAG retrieval ─────────────────────────────────────────────────
        steps.append("Retrieving relevant policy clauses via FAISS RAG")
        query = (
            f"{bill.get('hospital_name', '')} "
            + " ".join(a["item_name"] for a in risk.get("anomalies", []))
        )
        relevant_chunks = _retrieve_policy_chunks(query, top_k=3)
        retrieved_clauses = [c["id"] for c in relevant_chunks]
        steps.append(f"Retrieved policy clauses: {retrieved_clauses}")

        if insurer is None:
            # Return a graceful no-insurer result
            insurance_data: dict[str, Any] = {
                "provider": None,
                "eligible_claim_inr": None,
                "policy_violations": [],
                "approval_probability": None,
                "retrieved_clauses": retrieved_clauses,
                "notes": "No insurance provider detected in bill.",
            }
            ctx.insurance_data = insurance_data
            return {**insurance_data, "_reasoning_steps": steps}

        # ── 3. Violation detection ───────────────────────────────────────────
        steps.append(
            f"Checking policy compliance for {insurer['display_name']}"
        )
        violations = _detect_violations(bill, risk, insurer)
        steps.append(
            f"Policy violations: {len(violations)} "
            f"({sum(1 for v in violations if v['severity']=='high')} high, "
            f"{sum(1 for v in violations if v['severity']=='medium')} medium)"
        )

        # ── 4. Eligible claim ────────────────────────────────────────────────
        steps.append("Calculating eligible claim amount")
        eligible_claim = _calculate_eligible_claim(bill, risk, insurer, violations)
        steps.append(f"Eligible claim: ₹{eligible_claim:,.2f}")

        # ── 5. Approval probability ──────────────────────────────────────────
        steps.append("Estimating claim approval probability")
        approval_prob = _approval_probability(
            insurer, violations, risk.get("final_risk_score", 0)
        )
        steps.append(f"Estimated approval probability: {approval_prob:.1%}")

        insurance_data = {
            "provider": insurer["display_name"],
            "eligible_claim_inr": eligible_claim,
            "total_bill_inr": bill.get("grand_total_inr", 0),
            "deductible_inr": insurer.get("deductible_inr", 0),
            "co_pay_pct": insurer.get("co_pay_pct", 0),
            "policy_violations": violations,
            "approval_probability": approval_prob,
            "retrieved_clauses": retrieved_clauses,
            "ayushman_eligible": bill.get("ayushman_bharat_eligible", False),
        }

        ctx.insurance_data = insurance_data
        steps.append(
            f"Insurance analysis complete – "
            f"eligible=₹{eligible_claim:,.2f}, approval={approval_prob:.1%}"
        )

        return {**insurance_data, "_reasoning_steps": steps}
