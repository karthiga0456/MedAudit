// BillHistory.tsx
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { billsApi, analysisApi } from "@/services/api";
import { Card, RiskBadge, Button, Badge, Spinner } from "@/components/ui";
import { formatINR } from "@/lib/utils";
import { FileText, Activity } from "lucide-react";

export default function BillHistory() {
  const navigate = useNavigate();
  const [bills, setBills] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    billsApi.list().then(r => setBills(r.data)).finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="flex justify-center items-center h-full"><Spinner size="lg" /></div>;

  return (
    <div className="p-8 space-y-6">
      <div>
        <h1 className="font-display font-bold text-2xl text-text-primary">Bill History</h1>
        <p className="text-text-muted text-sm mt-1">{bills.length} bills uploaded</p>
      </div>
      <Card>
        {bills.length === 0 ? (
          <div className="text-center py-16">
            <FileText className="mx-auto text-text-muted mb-3" size={32} />
            <p className="text-text-muted">No bills yet. Upload your first bill.</p>
          </div>
        ) : (
          <div className="divide-y divide-border">
            {bills.map(b => (
              <div key={b.id} className="flex items-center justify-between px-6 py-4">
                <div className="flex items-center gap-4">
                  <FileText className="text-text-muted" size={18} />
                  <div>
                    <p className="text-text-primary text-sm font-medium">{b.hospital_name || b.original_filename}</p>
                    <p className="text-text-muted text-xs">{new Date(b.created_at).toLocaleDateString("en-IN")}</p>
                  </div>
                </div>
                <div className="flex items-center gap-4">
                  {b.total_inr > 0 && <span className="font-mono text-sm text-text-secondary">{formatINR(b.total_inr)}</span>}
                  <Badge variant={b.status === "done" ? "green" : b.status === "processing" ? "gold" : "gray"}>{b.status}</Badge>
                  {b.analyzed ? (
                    <>
                      <Button
                        onClick={() => navigate(`/analysis?id=${b.id}`)}
                        size="sm"
                        variant="outline"
                      >
                        View →
                      </Button>

                      <Button
                        onClick={() => navigate(`/reasoning?id=${b.id}`)}
                        size="sm"
                        variant="outline"
                      >
                        Reasoning
                      </Button>
                    </>
                  ) : (
                    <Button onClick={() => analysisApi.analyze(b.id)} size="sm">
                      <Activity size={12} /> Analyse
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
