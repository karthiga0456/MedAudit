import { useEffect, useState } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { analysisApi } from "@/services/api";
import { Card, Badge, Spinner } from "@/components/ui";
import { Brain, CheckCircle, XCircle, Clock } from "lucide-react";

const AGENT_COLORS: Record<string, string> = {
  PerceptionAgent: "#00E5FF",
  RiskIntelligenceAgent: "#FF3D57",
  InsuranceReasoningAgent: "#8B5CF6",
  DecisionNegotiationAgent: "#FFB800",
};

export default function AgentReasoning() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const billId = params.get("id");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!billId) { navigate("/history"); return; }
    analysisApi.result(billId).then(r => setResult(r.data)).finally(() => setLoading(false));
  }, [billId]);

  if (loading) return <div className="flex justify-center items-center h-full"><Spinner size="lg" /></div>;
  if (!result) return <div className="p-8 text-text-muted">No analysis found.</div>;

  const messages: any[] = result.agent_messages || [];

  return (
    <div className="p-8 space-y-6 max-w-4xl mx-auto">
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="font-display font-bold text-2xl text-text-primary flex items-center gap-3">
          <Brain className="text-accent-purple" size={24} /> Agent Reasoning Trace
        </h1>
        <p className="text-text-muted text-sm mt-1">{messages.length} agents executed • {result.pipeline_latency_ms?.toFixed(0)}ms total</p>
      </motion.div>

      <div className="space-y-4">
        {messages.map((msg, i) => {
          const color = AGENT_COLORS[msg.agent_name] || "#8899AA";
          return (
            <motion.div key={msg.message_id} initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.1 }}>
              <Card className="overflow-hidden">
                <div className="flex items-center justify-between px-6 py-4 border-b border-border">
                  <div className="flex items-center gap-3">
                    <div className="w-2 h-2 rounded-full" style={{ backgroundColor: color, boxShadow: `0 0 6px ${color}` }} />
                    <span className="font-mono font-semibold text-sm" style={{ color }}>{msg.agent_name}</span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-text-muted text-xs font-mono flex items-center gap-1">
                      <Clock size={11} />{msg.latency_ms?.toFixed(1)}ms
                    </span>
                    {msg.status === "success"
                      ? <CheckCircle size={15} className="text-accent-green" />
                      : <XCircle size={15} className="text-accent-red" />
                    }
                  </div>
                </div>
                <div className="px-6 py-4 space-y-1.5">
                  {(msg.reasoning_steps || []).map((step: string, j: number) => (
                    <div key={j} className="flex gap-3 text-sm">
                      <span className="text-text-muted font-mono text-xs mt-0.5 flex-shrink-0">{String(j + 1).padStart(2, "0")}</span>
                      <span className="text-text-secondary">{step}</span>
                    </div>
                  ))}
                </div>
              </Card>
            </motion.div>
          );
        })}
      </div>

      {result.debate && (
        <Card className="p-6 space-y-4">
          <h3 className="font-display font-semibold text-text-primary">Decision Debate</h3>
          {[
            { label: "Advocate", text: result.debate.advocate, color: "text-accent-green" },
            { label: "Devil's Advocate", text: result.debate.devil_advocate, color: "text-accent-red" },
            { label: "Arbitrator", text: result.debate.arbitrator, color: "text-accent-gold" },
          ].map(({ label, text, color }) => (
            <div key={label} className="bg-bg-overlay rounded-xl p-4">
              <p className={`text-xs font-mono uppercase tracking-widest mb-2 ${color}`}>{label}</p>
              <p className="text-text-secondary text-sm leading-relaxed">{text}</p>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
