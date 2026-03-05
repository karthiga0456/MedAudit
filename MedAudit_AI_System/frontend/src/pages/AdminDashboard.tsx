import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { adminApi } from "@/services/api";
import { Card, StatCard, Spinner } from "@/components/ui";
import { formatINR } from "@/lib/utils";
import { Users, FileText, Activity, TrendingUp } from "lucide-react";

export default function AdminDashboard() {
  const [stats, setStats] = useState<any>(null);
  const [pricing, setPricing] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([adminApi.stats(), adminApi.hospitalPricing()])
      .then(([s, p]) => { setStats(s.data); setPricing(p.data.benchmarks); })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="flex justify-center items-center h-full"><Spinner size="lg" /></div>;

  return (
    <div className="p-8 space-y-6">
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="font-display font-bold text-2xl text-text-primary">Admin Dashboard</h1>
        <p className="text-text-muted text-sm mt-1">Platform-wide statistics and benchmark data</p>
      </motion.div>

      <div className="grid grid-cols-4 gap-4">
        <StatCard label="Total Users" value={String(stats?.total_users ?? 0)} icon={<Users size={18} />} accent="cyan" />
        <StatCard label="Bills Processed" value={String(stats?.total_bills ?? 0)} icon={<FileText size={18} />} accent="purple" />
        <StatCard label="Analyses Run" value={String(stats?.total_analyses ?? 0)} icon={<Activity size={18} />} accent="gold" />
        <StatCard label="Overcharge Found" value={formatINR(stats?.total_overcharge_detected_inr ?? 0)} icon={<TrendingUp size={18} />} accent="red" />
      </div>

      <Card>
        <div className="px-6 py-4 border-b border-border">
          <h3 className="font-display font-semibold text-text-primary">National Procedure Benchmarks</h3>
        </div>
        <div className="divide-y divide-border">
          {pricing.map((row) => (
            <div key={row.procedure} className="flex items-center justify-between px-6 py-4">
              <span className="text-text-primary text-sm">{row.procedure}</span>
              <div className="flex gap-8 text-sm font-mono">
                <div><p className="text-text-muted text-xs">CGHS</p><p className="text-accent-green">{formatINR(row.cghs_rate)}</p></div>
                <div><p className="text-text-muted text-xs">Avg Private</p><p className="text-accent-gold">{formatINR(row.avg_private)}</p></div>
                <div><p className="text-text-muted text-xs">Max Recorded</p><p className="text-accent-red">{formatINR(row.max_recorded)}</p></div>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
