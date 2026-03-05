#!/usr/bin/env python3
"""
test_pipeline.py
Runs the full 4-agent pipeline on the sample bill text and prints results.

Usage:
    cd MedAudit_AI_System
    python scripts/test_pipeline.py
"""
import sys, os, json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

SAMPLE_TEXT_PATH = os.path.join(os.path.dirname(__file__), "..", "datasets", "sample_bill_text.txt")

def main():
    with open(SAMPLE_TEXT_PATH) as f:
        raw_text = f.read()

    from app.coordinator.agent_coordinator import run_pipeline

    print("🚀 Running MedAudit AI pipeline on sample bill...\n")
    result = run_pipeline(
        bill_id="test-001",
        user_id="test-user",
        raw_text=raw_text,
    )

    print(f"Hospital      : {result['hospital_name']}")
    print(f"Patient       : {result['patient_name']}")
    print(f"Total Bill    : ₹{result['total_inr']:,.2f}")
    print(f"Risk Score    : {result['final_risk_score']:.4f} ({result['risk_level'].upper()})")
    print(f"XGBoost Score : {result['fraud_probability']:.4f}")
    print(f"Stat Anomaly  : {result['statistical_anomaly_score']:.4f}")
    print(f"Anomalies     : {result['anomaly_count']}")
    print(f"Overcharge    : ₹{result['total_overcharge_inr']:,.2f}")
    print(f"Duplicates    : {result['duplicate_count']}")
    print(f"Insurer       : {result['insurance'].get('provider') or 'None detected'}")
    print(f"Strategy      : {result['negotiation_strategy'].upper()}")
    print(f"Pipeline Time : {result['pipeline_latency_ms']:.1f}ms")

    print("\n📋 Agent Trace:")
    for msg in result["agent_messages"]:
        status_icon = "✅" if msg["status"] == "success" else "❌"
        print(f"  {status_icon} {msg['agent_name']} — {msg['latency_ms']:.1f}ms — {len(msg['reasoning_steps'])} steps")

    print("\n🎯 Recommended Actions:")
    for a in result["recommended_actions"][:3]:
        saving = f" (save ₹{a['expected_saving_inr']:,.0f})" if a["expected_saving_inr"] > 0 else ""
        print(f"  [{a['priority']}] {a['action']}{saving}")

    if result.get("dispute_letter"):
        preview = result["dispute_letter"][:300].replace("\n", " ")
        print(f"\n📝 Letter preview: {preview}…")

    print(f"\n✅ Pipeline complete!")


if __name__ == "__main__":
    main()
