export interface Anomaly {
  item_name: string;
  charged_price_inr: number;
  expected_median_inr: number;
  overcharge_amount_inr: number;
  overcharge_percentage: number;
  zscore: number;
  benchmark_key: string;
  ab_cap_inr?: number;
}

export interface PolicyViolation {
  description: string;
  amount_inr: number;
  severity: "high" | "medium" | "low";
  policy_clause: string;
}

export interface InsuranceData {
  provider: string | null;
  eligible_claim_inr: number | null;
  policy_violations: PolicyViolation[];
  approval_probability: number | null;
  ayushman_eligible: boolean;
}

export interface RecommendedAction {
  priority: number;
  action: string;
  details: string;
  expected_saving_inr: number;
}

export interface AgentMessage {
  agent_name: string;
  status: string;
  payload: Record<string, unknown>;
  reasoning_steps: string[];
  latency_ms: number;
  message_id: string;
  timestamp: number;
}

export interface AnalysisResult {
  bill_id: string;
  hospital_name: string;
  patient_name: string;
  total_inr: number;
  total_overcharge_inr: number;
  final_risk_score: number;
  fraud_probability: number;
  risk_level: "minimal" | "low" | "medium" | "high" | "critical";
  model_confidence: number;
  anomalies: Anomaly[];
  anomaly_count: number;
  duplicate_count: number;
  insurance: InsuranceData;
  recommended_actions: RecommendedAction[];
  negotiation_strategy: "accept" | "negotiate" | "escalate";
  dispute_letter: string;
  total_potential_saving_inr: number;
  agent_messages: AgentMessage[];
  debate: { advocate: string; devil_advocate: string; arbitrator: string };
}
