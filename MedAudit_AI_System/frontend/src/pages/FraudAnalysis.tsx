import { useEffect, useState } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, Cell } from "recharts";
import { analysisApi } from "@/services/api";
import { Card, RiskGauge, RiskBadge, Badge, Button, ProgressBar, Spinner } from "@/components/ui";
import { formatINR, formatINRFull } from "@/lib/utils";
import type { AnalysisResult } from "@/types";
import { AlertTriangle, Copy, CheckCircle, ChevronDown, ChevronRight, Shield } from "lucide-react";

const AGENT_COLORS: Record<string, string> = {
  PerceptionAgent: "#00E5FF", RiskIntelligenceAgent: "#FF3D57",
  InsuranceReasoningAgent: "#8B5CF6", DecisionNegotiationAgent: "#FFB800",
};

function AnomalyRow({ anomaly, i }: { anomaly: any; i: number }) {
  const [open, setOpen] = useState(false);
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}>
      <div className="border border-border rounded-xl overflow-hidden">
        <button onClick={() => setOpen(!open)}
          className="w-full flex items-center justify-between px-5 py-3.5 hover:bg-bg-overlay transition-colors text-left">
          <div className="flex items-center gap-3">
            <AlertTriangle className="text-accent-red flex-shrink-0" size={15} />
            <span className="text-text-primary text-sm font-medium">{anomaly.item_name}</span>
          </div>
          <div className="flex items-center gap-4">
            <span className="font-mono text-accent-red text-sm">+{anomaly.overcharge_percentage?.toFixed(0)}%</span>
            <span className="font-mono text-sm text-text-secondary">{formatINR(anomaly.charged_price_inr)}</span>
            {open ? <ChevronDown size={15} className="text-text-muted" /> : <ChevronRight size={15} className="text-text-muted" />}
          </div>
        </button>
        <AnimatePresence>
          {open && (
            <motion.div initial={{ height: 0 }} animate={{ height: "auto" }} exit={{ height: 0 }} className="overflow-hidden">
              <div className="px-5 py-4 bg-bg-overlay border-t border-border grid grid-cols-4 gap-4">
                {[
                  { label: "Charged", value: formatINRFull(anomaly.charged_price_inr), color: "text-accent-red" },
                  { label: "Expected Median", value: formatINRFull(anomaly.expected_median_inr), color: "text-accent-green" },
                  { label: "Overcharge", value: formatINRFull(anomaly.overcharge_amount_inr), color: "text-accent-gold" },
                  { label: "Z-Score", value: anomaly.zscore?.toFixed(2), color: "text-accent-purple" },
                ].map(({ label, value, color }) => (
                  <div key={label}>
                    <p className="text-text-muted text-[10px] font-mono uppercase mb-1">{label}</p>
                    <p className={`font-mono font-semibold text-sm ${color}`}>{value}</p>
                  </div>
                ))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.div>
  );
}

export default function FraudAnalysis() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const billId = params.get("id");
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<"overview"|"items"|"insurance"|"letter">("overview");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!billId) { navigate("/history"); return; }
    analysisApi.result(billId).then(r => setResult(r.data)).finally(() => setLoading(false));
  }, [billId]);

  const copyLetter = () => {
    if (result?.dispute_letter) {
      navigator.clipboard.writeText(result.dispute_letter);
      setCopied(true); setTimeout(() => setCopied(false), 2000);
    }
  };

  if (loading) return (
    <div className="flex items-center justify-center h-full">
      <div className="text-center space-y-4">
        <Spinner size="lg" />
        <p className="text-text-muted text-sm font-mono">Loading analysis…</p>
      </div>
    </div>
  );

  if (!result) return (
    <div className="flex items-center justify-center h-full">
      <div className="text-center">
        <p className="text-text-muted">No analysis found. <button onClick={() => navigate("/history")} className="text-accent-cyan underline">Go back</button></p>
      </div>
    </div>
  );

  const radarData = [
    { subject: "Fraud Prob", A: result.fraud_probability * 100 },
    { subject: "Stat Anomaly", A: (result as any).statistical_anomaly_score * 100 || 0 },
    { subject: "Baseline Dev", A: (result as any).baseline_deviation_score * 100 || 0 },
    { subject: "Duplicates", A: Math.min(result.duplicate_count * 20, 100) },
    { subject: "Violations", A: Math.min((result.insurance.policy_violations?.length ?? 0) * 25, 100) },
  ];

  const TABS = ["overview", "items", "insurance", "letter"] as const;

  return (
    <div className="p-8 space-y-6 max-w-6xl mx-auto">
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="flex items-start justify-between">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="font-display font-bold text-2xl text-text-primary">{result.hospital_name}</h1>
            <RiskBadge level={result.risk_level} />
          </div>
          <p className="text-text-muted text-sm">{result.patient_name} · Bill #{billId?.slice(0, 8)}</p>
        </div>
        <Button onClick={() => navigate("/reasoning?id=" + billId)} variant="outline" size="sm">
          View Agent Reasoning →
        </Button>
      </motion.div>

      {/* Top metrics */}
      <div className="grid grid-cols-5 gap-4">
        <motion.div initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.05 }}
          className="col-span-1 flex flex-col items-center justify-center">
          <RiskGauge score={result.final_risk_score} level={result.risk_level} size={130} />
          <p className="text-text-muted text-xs font-mono mt-2 uppercase tracking-widest">Final Risk</p>
        </motion.div>
        <div className="col-span-4 grid grid-cols-2 gap-4">
          {[
            { label: "Total Bill", value: formatINRFull(result.total_inr), color: "text-text-primary" },
            { label: "Overcharge Detected", value: formatINRFull(result.total_overcharge_inr), color: "text-accent-red", sub: `${result.anomaly_count} anomalous items` },
            { label: "Insurance Eligible", value: result.insurance.eligible_claim_inr ? formatINRFull(result.insurance.eligible_claim_inr) : "N/A", color: "text-accent-green", sub: result.insurance.provider ?? "No insurer" },
            { label: "Model Confidence", value: `${(result.model_confidence * 100).toFixed(0)}%`, color: "text-accent-purple", sub: `${result.duplicate_count} duplicate charges` },
          ].map(({ label, value, color, sub }, i) => (
            <motion.div key={label} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 + i * 0.05 }}>
              <Card className="p-4">
                <p className="text-text-muted text-[10px] font-mono uppercase tracking-widest mb-1">{label}</p>
                <p className={`font-display font-bold text-xl ${color}`}>{value}</p>
                {sub && <p className="text-text-muted text-xs mt-0.5">{sub}</p>}
              </Card>
            </motion.div>
          ))}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-bg-elevated rounded-xl p-1 border border-border w-fit">
        {TABS.map(tab => (
          <button key={tab} onClick={() => setActiveTab(tab)}
            className={`px-5 py-2 rounded-lg text-sm font-medium capitalize transition-all ${
              activeTab === tab ? "bg-bg-overlay text-text-primary shadow-sm" : "text-text-muted hover:text-text-secondary"
            }`}>
            {tab === "letter" ? "Dispute Letter" : tab.charAt(0).toUpperCase() + tab.slice(1)}
          </button>
        ))}
      </div>

      {/* Tab content */}
      <AnimatePresence mode="wait">
        <motion.div key={activeTab} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>

          {/* Overview */}
          {activeTab === "overview" && (
            <div className="grid grid-cols-2 gap-6">
              {/* Radar chart */}
              <Card className="p-6">
                <h3 className="font-display font-semibold text-text-primary mb-4">Risk Dimensions</h3>
                <ResponsiveContainer width="100%" height={240}>
                  <RadarChart data={radarData} cx="50%" cy="50%" outerRadius={80}>
                    <PolarGrid stroke="#1E2A3A" />
                    <PolarAngleAxis dataKey="subject" tick={{ fill: "#8899AA", fontSize: 11 }} />
                    <Radar name="Risk" dataKey="A" stroke="#FF3D57" fill="#FF3D57" fillOpacity={0.2} strokeWidth={2} />
                  </RadarChart>
                </ResponsiveContainer>
              </Card>

              {/* Recommended actions */}
              <Card className="p-6">
                <h3 className="font-display font-semibold text-text-primary mb-4">Recommended Actions</h3>
                <div className="space-y-3">
                  {result.recommended_actions.slice(0, 4).map((action, i) => (
                    <div key={i} className="flex gap-3">
                      <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold flex-shrink-0 mt-0.5 ${
                        i === 0 ? "bg-accent-red/20 text-accent-red" : "bg-bg-overlay text-text-muted"
                      }`}>{action.priority}</div>
                      <div>
                        <p className="text-text-primary text-sm font-medium">{action.action}</p>
                        <p className="text-text-muted text-xs mt-0.5">{action.details}</p>
                        {action.expected_saving_inr > 0 && (
                          <span className="text-accent-green text-xs font-mono">Save {formatINR(action.expected_saving_inr)}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </Card>

              {/* Score breakdown */}
              <Card className="p-6 col-span-2">
                <h3 className="font-display font-semibold text-text-primary mb-5">Score Breakdown</h3>
                <div className="grid grid-cols-3 gap-6">
                  {[
                    { label: "XGBoost ML Score (50%)", value: result.fraud_probability, color: "#FF3D57" },
                    { label: "Statistical Anomaly (30%)", value: (result as any).statistical_anomaly_score ?? 0, color: "#FFB800" },
                    { label: "Baseline Deviation (20%)", value: (result as any).baseline_deviation_score ?? 0, color: "#8B5CF6" },
                  ].map(s => (
                    <div key={s.label} className="space-y-2">
                      <ProgressBar value={s.value} color={s.color} label={s.label} />
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          )}

          {/* Items */}
          {activeTab === "items" && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-text-muted text-sm">{result.anomaly_count} anomalous items detected</p>
                <Badge variant="red">{formatINR(result.total_overcharge_inr)} estimated overcharge</Badge>
              </div>
              {result.anomalies.length === 0 ? (
                <Card className="p-12 text-center">
                  <CheckCircle className="mx-auto text-accent-green mb-3" size={32} />
                  <p className="text-text-primary font-medium">No anomalies detected</p>
                  <p className="text-text-muted text-sm mt-1">Prices are within expected ranges</p>
                </Card>
              ) : result.anomalies.map((a, i) => <AnomalyRow key={i} anomaly={a} i={i} />)}
            </div>
          )}

          {/* Insurance */}
          {activeTab === "insurance" && (
            <div className="grid grid-cols-2 gap-6">
              <Card className="p-6 space-y-5">
                <h3 className="font-display font-semibold text-text-primary">Coverage Summary</h3>
                <div className="flex items-center gap-4">
                  <Shield className="text-accent-purple" size={32} />
                  <div>
                    <p className="text-text-primary font-semibold">{result.insurance.provider ?? "No Insurance"}</p>
                    <p className="text-text-muted text-xs">Insurance Provider</p>
                  </div>
                </div>
                <ProgressBar
                  value={result.insurance.approval_probability ?? 0}
                  color="#8B5CF6"
                  label="Claim Approval Probability" />
                {[
                  { label: "Eligible Claim", value: result.insurance.eligible_claim_inr ? formatINRFull(result.insurance.eligible_claim_inr) : "—" },
                  { label: "Total Bill", value: formatINRFull(result.total_inr) },
                ].map(({ label, value }) => (
                  <div key={label} className="flex justify-between py-2 border-b border-border last:border-0">
                    <span className="text-text-muted text-sm">{label}</span>
                    <span className="text-text-primary text-sm font-mono">{value}</span>
                  </div>
                ))}
              </Card>

              <Card className="p-6">
                <h3 className="font-display font-semibold text-text-primary mb-4">Policy Violations</h3>
                {(result.insurance.policy_violations?.length ?? 0) === 0 ? (
                  <div className="flex flex-col items-center justify-center h-32 text-text-muted">
                    <CheckCircle className="mb-2 text-accent-green" size={24} />
                    <p className="text-sm">No policy violations detected</p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {result.insurance.policy_violations!.map((v, i) => (
                      <div key={i} className={`rounded-xl p-4 border ${
                        v.severity === "high" ? "bg-accent-red/5 border-accent-red/20" : "bg-accent-gold/5 border-accent-gold/20"
                      }`}>
                        <div className="flex items-start gap-2">
                          <AlertTriangle size={14} className={v.severity === "high" ? "text-accent-red mt-0.5" : "text-accent-gold mt-0.5"} />
                          <div>
                            <p className="text-text-primary text-sm">{v.description}</p>
                            <p className="font-mono text-xs mt-1 text-text-muted">Amount: {formatINR(v.amount_inr)}</p>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          )}

          {/* Dispute Letter */}
          {activeTab === "letter" && (
            <Card className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-display font-semibold text-text-primary">Auto-Generated Dispute Letter</h3>
                <Button onClick={copyLetter} variant="outline" size="sm">
                  {copied ? <><CheckCircle size={14} /> Copied!</> : <><Copy size={14} /> Copy Letter</>}
                </Button>
              </div>
              <div className="bg-bg-base rounded-xl border border-border p-6 font-mono text-sm text-text-secondary leading-relaxed whitespace-pre-wrap max-h-[500px] overflow-y-auto">
                {result.dispute_letter || "No dispute letter generated."}
              </div>
              <p className="text-text-muted text-xs mt-3">
                This letter is AI-generated. Review and personalize before sending. Add your contact details and signature.
              </p>
            </Card>
          )}

        </motion.div>
      </AnimatePresence>
    </div>
  );
}
