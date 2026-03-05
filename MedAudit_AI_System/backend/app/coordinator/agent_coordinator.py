"""
AgentCoordinator
================
Orchestrates the four-agent pipeline in sequence and assembles the
final AnalysisResult payload that maps 1-to-1 with the frontend types.

Pipeline order
--------------
PerceptionAgent
  → RiskIntelligenceAgent
    → InsuranceReasoningAgent
      → DecisionNegotiationAgent

The coordinator also builds a lightweight NetworkX reasoning graph
(node per agent + edges representing data flow) that is returned
alongside the analysis result for the AgentReasoning view.
"""
from __future__ import annotations

import logging
import time
from typing import Any

from app.agents import (
    AgentContext,
    DecisionNegotiationAgent,
    InsuranceReasoningAgent,
    PerceptionAgent,
    RiskIntelligenceAgent,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# NetworkX reasoning graph helper
# ---------------------------------------------------------------------------

def _build_reasoning_graph(ctx: AgentContext) -> dict:
    """
    Return a lightweight dict representation of the agent pipeline graph.
    Falls back to a plain dict if networkx is not installed.
    """
    nodes = []
    edges = []

    for i, msg in enumerate(ctx.messages):
        nodes.append(
            {
                "id": msg.agent_name,
                "status": msg.status.value,
                "latency_ms": msg.latency_ms,
                "step_count": len(msg.reasoning_steps),
            }
        )
        if i > 0:
            edges.append(
                {
                    "source": ctx.messages[i - 1].agent_name,
                    "target": msg.agent_name,
                    "weight": 1.0,
                }
            )

    try:
        import networkx as nx  # type: ignore

        G = nx.DiGraph()
        for n in nodes:
            G.add_node(n["id"], **n)
        for e in edges:
            G.add_edge(e["source"], e["target"], weight=e["weight"])

        return {
            "nodes": nodes,
            "edges": edges,
            "is_dag": nx.is_directed_acyclic_graph(G),
            "critical_path": list(nx.dag_longest_path(G)) if nx.is_directed_acyclic_graph(G) else [],
        }
    except ImportError:
        return {"nodes": nodes, "edges": edges}


# ---------------------------------------------------------------------------
# Result assembler
# ---------------------------------------------------------------------------

def _assemble_result(ctx: AgentContext) -> dict[str, Any]:
    """
    Flatten AgentContext sub-dicts into the unified AnalysisResult shape
    expected by the React frontend.
    """
    bill = ctx.bill_data
    risk = ctx.risk_data
    insurance = ctx.insurance_data
    decision = ctx.decision_data

    return {
        # ── Identity ────────────────────────────────────────────────────────
        "bill_id": ctx.bill_id,
        "hospital_name": bill.get("hospital_name", "Unknown"),
        "patient_name": bill.get("patient_name", "Unknown"),
        "admission_date": bill.get("admission_date"),
        "discharge_date": bill.get("discharge_date"),
        # ── Financials ──────────────────────────────────────────────────────
        "total_inr": bill.get("grand_total_inr", 0),
        "total_overcharge_inr": risk.get("total_overcharge_inr", 0),
        # ── Risk ─────────────────────────────────────────────────────────────
        "final_risk_score": risk.get("final_risk_score", 0),
        "fraud_probability": risk.get("fraud_probability", 0),
        "statistical_anomaly_score": risk.get("statistical_anomaly_score", 0),
        "baseline_deviation_score": risk.get("baseline_deviation_score", 0),
        "risk_level": risk.get("risk_level", "unknown"),
        "model_confidence": risk.get("model_confidence", 0),
        # ── Anomalies ────────────────────────────────────────────────────────
        "anomalies": risk.get("anomalies", []),
        "anomaly_count": risk.get("anomaly_count", 0),
        "duplicate_count": bill.get("duplicate_count", 0),
        # ── Insurance ────────────────────────────────────────────────────────
        "insurance": {
            "provider": insurance.get("provider"),
            "eligible_claim_inr": insurance.get("eligible_claim_inr"),
            "policy_violations": insurance.get("policy_violations", []),
            "approval_probability": insurance.get("approval_probability"),
            "ayushman_eligible": insurance.get("ayushman_eligible", False),
        },
        # ── Decision ─────────────────────────────────────────────────────────
        "recommended_actions": decision.get("recommended_actions", []),
        "negotiation_strategy": decision.get("negotiation_strategy", "accept"),
        "dispute_letter": decision.get("dispute_letter", ""),
        "total_potential_saving_inr": decision.get("total_potential_saving_inr", 0),
        "debate": decision.get("debate", {}),
        # ── Pipeline metadata ─────────────────────────────────────────────────
        "agent_messages": [m.to_dict() for m in ctx.messages],
        "reasoning_graph": _build_reasoning_graph(ctx),
    }


# ---------------------------------------------------------------------------
# Coordinator
# ---------------------------------------------------------------------------

PIPELINE: list = [
    PerceptionAgent(),
    RiskIntelligenceAgent(),
    InsuranceReasoningAgent(),
    DecisionNegotiationAgent(),
]


def run_pipeline(
    bill_id: str,
    user_id: str,
    raw_text: str = "",
    file_path: str | None = None,
) -> dict[str, Any]:
    """
    Execute the full four-agent pipeline and return the assembled result dict.

    Parameters
    ----------
    bill_id:   Database ID of the uploaded bill.
    user_id:   ID of the requesting user.
    raw_text:  Pre-extracted text (skip OCR if provided).
    file_path: Path to uploaded PDF / image for OCR.
    """
    t_start = time.perf_counter()
    logger.info("Pipeline start: bill_id=%s user_id=%s", bill_id, user_id)

    ctx = AgentContext(
        bill_id=bill_id,
        user_id=user_id,
        raw_text=raw_text,
        metadata={"file_path": file_path} if file_path else {},
    )

    failed_at: str | None = None
    for agent in PIPELINE:
        msg = agent.run(ctx)
        if msg.status.value == "failed":
            logger.error(
                "Pipeline aborted at %s: %s",
                agent.name,
                msg.payload.get("error"),
            )
            failed_at = agent.name
            break

    elapsed = (time.perf_counter() - t_start) * 1000
    logger.info(
        "Pipeline %s: bill_id=%s total_latency=%.1fms",
        "FAILED at " + failed_at if failed_at else "complete",
        bill_id,
        elapsed,
    )

    result = _assemble_result(ctx)
    result["pipeline_latency_ms"] = round(elapsed, 1)
    result["pipeline_failed_at"] = failed_at
    return result
