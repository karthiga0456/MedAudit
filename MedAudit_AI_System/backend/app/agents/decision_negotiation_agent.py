"""
DecisionNegotiationAgent
========================
Stage 4 (final) of the pipeline.

Responsibilities
----------------
* Run an internal multi-perspective "debate" to stress-test conclusions:
    - Advocate:  argues in favour of the patient's dispute claim
    - Devil's Advocate:  challenges the anomalies and weaknesses
    - Arbitrator:  synthesises both into a balanced final verdict
* Produce prioritised recommended_actions list (with expected INR savings)
* Generate a personalised, ready-to-send dispute letter in English
  (formally structured for Indian healthcare disputes)
* Assign a final negotiation_strategy (escalate / negotiate / accept)
* Write decision_data into AgentContext

The "debate" pattern forces the agent to surface hidden assumptions
before committing to recommendations, improving calibration especially
on borderline-risk cases.
"""
from __future__ import annotations

import logging
import textwrap
from datetime import date
from typing import Any

from .base import BaseAgent, AgentContext

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Action templates
# ---------------------------------------------------------------------------

_ACTION_TEMPLATES: list[dict] = [
    {
        "trigger": lambda r, i: r.get("anomaly_count", 0) > 0,
        "priority": 1,
        "action": "Dispute overcharged line items",
        "details": (
            "Request itemised bill clarification for all flagged charges. "
            "Cite national CGHS benchmark rates as reference."
        ),
        "saving_fn": lambda r, _: r.get("total_overcharge_inr", 0),
    },
    {
        "trigger": lambda r, i: r.get("duplicate_count", 0) > 0,
        "priority": 2,
        "action": "Challenge duplicate charge entries",
        "details": (
            "Duplicate billing is a CGHS/IMA guideline violation. "
            "Request written justification or immediate credit note."
        ),
        "saving_fn": lambda r, _: 0,  # amount depends on duplicate items
    },
    {
        "trigger": lambda _, i: bool(i.get("provider")) and i.get("eligible_claim_inr", 0) > 0,
        "priority": 3,
        "action": "File insurance claim immediately",
        "details": (
            "Submit cashless / reimbursement claim with all supporting documents: "
            "original bills, discharge summary, investigation reports, and doctor's prescriptions."
        ),
        "saving_fn": lambda _, i: i.get("eligible_claim_inr", 0),
    },
    {
        "trigger": lambda _, i: len(i.get("policy_violations", [])) > 0,
        "priority": 4,
        "action": "Address policy violations before claim submission",
        "details": (
            "Resolve each policy violation (pre-auth, room rent, sub-limits) "
            "to maximise reimbursement."
        ),
        "saving_fn": lambda _, i: sum(
            v.get("amount_inr", 0) for v in i.get("policy_violations", [])
        ),
    },
    {
        "trigger": lambda _, i: i.get("ayushman_eligible"),
        "priority": 5,
        "action": "Verify Ayushman Bharat PMJAY eligibility",
        "details": (
            "Present ABHA ID / PMJAY e-card at the hospital. "
            "Eligible families receive up to ₹5 lakh cover at no cost. "
            "Hospital must be a PMJAY-empanelled provider."
        ),
        "saving_fn": lambda r, _: min(r.get("total_inr", 0), 5_00_000),
    },
    {
        "trigger": lambda r, _: r.get("final_risk_score", 0) > 0.7,
        "priority": 6,
        "action": "Lodge formal complaint with hospital billing department",
        "details": (
            "Escalate to the Medical Superintendent / CEO with a written complaint. "
            "Reference IRDA / NMC guidelines on transparent billing."
        ),
        "saving_fn": lambda _, __: 0,
    },
    {
        "trigger": lambda r, _: r.get("final_risk_score", 0) > 0.85,
        "priority": 7,
        "action": "File complaint with State Medical Council / Consumer Court",
        "details": (
            "If the hospital does not resolve within 15 days, file with: "
            "(1) State Medical Council, (2) District Consumer Forum, "
            "(3) National Consumer Helpline 1800-11-4000."
        ),
        "saving_fn": lambda _, __: 0,
    },
]


def _build_actions(risk: dict, insurance: dict) -> list[dict]:
    actions = []
    for tpl in _ACTION_TEMPLATES:
        try:
            triggered = tpl["trigger"](risk, insurance)
        except Exception:
            triggered = False

        if triggered:
            try:
                saving = tpl["saving_fn"](risk, insurance)
            except Exception:
                saving = 0

            actions.append(
                {
                    "priority": tpl["priority"],
                    "action": tpl["action"],
                    "details": tpl["details"],
                    "expected_saving_inr": round(float(saving), 2),
                }
            )

    # Sort by priority
    actions.sort(key=lambda a: a["priority"])
    return actions


# ---------------------------------------------------------------------------
# Debate engine
# ---------------------------------------------------------------------------

def _run_debate(
    bill: dict,
    risk: dict,
    insurance: dict,
) -> dict[str, str]:
    """
    Simulate a structured debate between three internal perspectives.
    Returns a dict with keys: advocate, devil_advocate, arbitrator.
    """
    hospital = bill.get("hospital_name", "the hospital")
    total = bill.get("grand_total_inr", 0)
    overcharge = risk.get("total_overcharge_inr", 0)
    anomaly_count = risk.get("anomaly_count", 0)
    risk_level = risk.get("risk_level", "unknown")
    final_risk = risk.get("final_risk_score", 0)
    provider = insurance.get("provider", "no insurer")
    eligible = insurance.get("eligible_claim_inr", 0) or 0
    violations_count = len(insurance.get("policy_violations", []))
    dup_count = bill.get("duplicate_count", 0)

    # ── Advocate ─────────────────────────────────────────────────────────────
    advocate_points: list[str] = []
    if anomaly_count > 0:
        advocate_points.append(
            f"{anomaly_count} item(s) are statistically overpriced "
            f"(Z-score > 2σ) totalling ₹{overcharge:,.0f} above CGHS benchmarks."
        )
    if dup_count > 0:
        advocate_points.append(
            f"{dup_count} duplicate charge(s) detected — a clear billing error."
        )
    if violations_count > 0:
        advocate_points.append(
            f"{violations_count} insurance policy violation(s) reduce valid coverage."
        )
    if eligible > 0:
        advocate_points.append(
            f"Patient is eligible to recover at least ₹{eligible:,.0f} through {provider}."
        )

    advocate = (
        f"This bill warrants dispute. "
        + " ".join(advocate_points)
        + f" Risk score of {final_risk:.2f} ({risk_level}) justifies formal action."
        if advocate_points
        else "Bill appears broadly compliant but review of anomalous items is recommended."
    )

    # ── Devil's Advocate ──────────────────────────────────────────────────────
    devil_points: list[str] = []
    if risk_level in ("low", "minimal"):
        devil_points.append(
            "Overall risk is low; most charges may reflect legitimate premium-tier care."
        )
    if not insurance.get("provider"):
        devil_points.append(
            "Without insurance, recovery of overcharges depends entirely on the hospital's goodwill."
        )
    if total < 10_000:
        devil_points.append(
            "Dispute costs (time, legal fees) may outweigh the recoverable amount."
        )
    devil_points.append(
        "Price variance alone does not constitute fraud; specialty hospitals in metro cities "
        "routinely charge above CGHS rates."
    )

    devil = " ".join(devil_points)

    # ── Arbitrator (synthesis) ────────────────────────────────────────────────
    if final_risk >= 0.6:
        verdict = (
            f"The weight of evidence supports disputing this bill. "
            f"Estimated overcharges (₹{overcharge:,.0f}) and {violations_count} policy "
            f"violations are actionable. Proceed with phased escalation: "
            "first written dispute, then insurer, then consumer forum if unresolved in 30 days."
        )
        strategy = "escalate"
    elif final_risk >= 0.35:    
        verdict = (
            f"Some charges warrant negotiation. "
            f"Focus on the {anomaly_count} flagged item(s) and insurance claim filing. "
            "Seek itemised bill and written explanation; accept if hospital provides "
            "reasonable justification."
        )
        strategy = "negotiate"
    else:
        verdict = (
            "Risk indicators are within acceptable bounds. "
            "Proceed with insurance claim filing and verify no duplicate entries. "
            "No escalation required at this stage."
        )
        strategy = "accept"

    return {
        "advocate": advocate,
        "devil_advocate": devil,
        "arbitrator": verdict,
        "negotiation_strategy": strategy,
    }


# ---------------------------------------------------------------------------
# Dispute letter generator
# ---------------------------------------------------------------------------

_LETTER_TEMPLATE = """\
Date: {date}

To,
The Medical Superintendent / Billing Manager,
{hospital_name},
{city}.

Subject: Formal Dispute of Medical Bill – {patient_name} (Bill Reference: {bill_ref})

Dear Sir / Madam,

I, {patient_name}, am writing to formally dispute the medical bill issued by your \
hospital amounting to ₹{total_inr} (Rupees {total_words} only).

Upon careful review of the itemised bill, the following discrepancies have been \
identified:

1. OVERCHARGED LINE ITEMS
{anomaly_section}

2. DUPLICATE CHARGES
{duplicate_section}

3. POLICY / GUIDELINE VIOLATIONS
{violation_section}

Based on the above, the estimated overcharge amounts to approximately ₹{overcharge_inr} \
as benchmarked against CGHS / national median rates for comparable procedures.

I request the following:
  (a) A revised, itemised bill correcting all overcharged and duplicate entries.
  (b) Written justification for any charges exceeding national benchmark rates.
  (c) Credit note / refund of the overcharged amount within 15 working days.

Please note that if this matter is not resolved satisfactorily within the stipulated \
period, I reserve the right to escalate to:
  • {insurer_line}
  • The State Medical Council / National Medical Commission
  • The District Consumer Disputes Redressal Forum
  • National Consumer Helpline (1800-11-4000)

I trust this matter will be resolved amicably and in the spirit of transparent, \
patient-centred healthcare.

Yours sincerely,

{patient_name}
[Contact Number]
[Email Address]
[ABHA ID: {abha_id}]

Enclosures:
  1. Copy of original medical bill
  2. Discharge summary
  3. Supporting investigation reports
  4. Insurance policy details (if applicable)
"""


def _num_to_words(n: float) -> str:
    """Very simplified Indian-style number-to-words for amounts up to 10 crore."""
    n = int(n)
    if n >= 1_00_00_000:
        return f"{n // 1_00_00_000} Crore {_num_to_words(n % 1_00_00_000)}".strip()
    if n >= 1_00_000:
        return f"{n // 1_00_000} Lakh {_num_to_words(n % 1_00_000)}".strip()
    if n >= 1_000:
        return f"{n // 1_000} Thousand {_num_to_words(n % 1_000)}".strip()
    hundreds = n // 100
    remainder = n % 100
    parts = []
    if hundreds:
        parts.append(f"{hundreds} Hundred")
    if remainder:
        parts.append(str(remainder))
    return " ".join(parts) if parts else "Zero"


def _generate_dispute_letter(
    bill: dict,
    risk: dict,
    insurance: dict,
    bill_ref: str = "N/A",
) -> str:
    anomalies = risk.get("anomalies", [])
    if anomalies:
        anomaly_lines = "\n".join(
            f"   • {a['item_name']}: charged ₹{a['charged_price_inr']:,.0f}, "
            f"expected ₹{a['expected_median_inr']:,.0f} "
            f"(overcharge ₹{a['overcharge_amount_inr']:,.0f}, Z-score {a['zscore']:.2f})"
            for a in anomalies[:6]
        )
    else:
        anomaly_lines = "   No specific item-level overcharges flagged by automated analysis."

    dup_names = bill.get("duplicate_item_names", [])
    duplicate_section = (
        "\n".join(f"   • '{n}' appears multiple times in the bill." for n in dup_names)
        if dup_names
        else "   No duplicate entries identified."
    )

    violations = insurance.get("policy_violations", [])
    if violations:
        violation_lines = "\n".join(
            f"   • {v['description']}" for v in violations[:4]
        )
    else:
        violation_lines = "   No specific policy violations identified."

    provider = insurance.get("provider")
    insurer_line = (
        f"Your insurance provider: {provider}"
        if provider
        else "The Insurance Regulatory and Development Authority of India (IRDAI)"
    )

    return _LETTER_TEMPLATE.format(
        date=date.today().strftime("%d %B %Y"),
        hospital_name=bill.get("hospital_name", "The Hospital"),
        city=bill.get("city", ""),
        patient_name=bill.get("patient_name", "The Patient"),
        bill_ref=bill_ref,
        total_inr=f"{bill.get('grand_total_inr', 0):,.2f}",
        total_words=_num_to_words(bill.get("grand_total_inr", 0)),
        anomaly_section=anomaly_lines,
        duplicate_section=duplicate_section,
        violation_section=violation_lines,
        overcharge_inr=f"{risk.get('total_overcharge_inr', 0):,.2f}",
        insurer_line=insurer_line,
        abha_id=bill.get("abha_id") or "N/A",
    )


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class DecisionNegotiationAgent(BaseAgent):
    """
    Synthesises all upstream signals into final recommendations,
    a debate-validated verdict, and a personalised dispute letter.
    """

    name = "DecisionNegotiationAgent"

    def _execute(self, ctx: AgentContext) -> dict[str, Any]:
        steps: list[str] = []
        bill = ctx.bill_data
        risk = ctx.risk_data
        insurance = ctx.insurance_data

        if not bill:
            raise ValueError("bill_data missing")
        if not risk:
            raise ValueError("risk_data missing")
        if not insurance:
            raise ValueError("insurance_data missing")

        # ── 1. Build recommended actions ─────────────────────────────────────
        steps.append("Building prioritised recommended actions list")
        actions = _build_actions(risk, insurance)
        steps.append(f"Generated {len(actions)} recommended action(s)")

        # ── 2. Internal debate ───────────────────────────────────────────────
        steps.append(
            "Running internal multi-perspective debate "
            "(Advocate ↔ Devil's Advocate → Arbitrator)"
        )
        debate = _run_debate(bill, risk, insurance)
        strategy = debate.pop("negotiation_strategy")
        steps.append(f"Debate complete – strategy: '{strategy}'")
        steps.append(f"Arbitrator verdict: {debate['arbitrator'][:120]}…")

        # ── 3. Dispute letter ─────────────────────────────────────────────────
        steps.append("Generating personalised dispute letter")
        letter = _generate_dispute_letter(
            bill, risk, insurance, bill_ref=ctx.bill_id
        )
        steps.append(
            f"Dispute letter generated ({len(letter)} chars, "
            f"addressed to {bill.get('hospital_name', 'hospital')})"
        )

        # ── 4. Assemble final result ──────────────────────────────────────────
        decision_data: dict[str, Any] = {
            "negotiation_strategy": strategy,
            "debate": debate,
            "recommended_actions": actions,
            "dispute_letter": letter,
            "total_potential_saving_inr": round(
                sum(a["expected_saving_inr"] for a in actions), 2
            ),
        }

        ctx.decision_data = decision_data
        steps.append(
            f"Decision complete – strategy='{strategy}', "
            f"potential saving=₹{decision_data['total_potential_saving_inr']:,.2f}"
        )

        return {**decision_data, "_reasoning_steps": steps}
