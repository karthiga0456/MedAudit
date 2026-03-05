import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { billsApi, analysisApi, userApi } from "@/services/api";
import { Card, StatCard, RiskBadge, Button, Spinner } from "@/components/ui";
import { formatINR } from "@/lib/utils";
import { useAuth } from "@/hooks/useAuth";
import { Upload, Activity, TrendingUp, AlertTriangle } from "lucide-react";

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [bills, setBills] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState<any>({});

  useEffect(() => {
    Promise.all([
      billsApi.list().then(r => setBills(r.data)),
      userApi.stats().then(r => setStats(r.data))
    ]).finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen p-8 space-y-8 bg-gradient-to-br from-bg-base via-bg-surface to-bg-elevated">
      <motion.div 
        initial={{ opacity: 0, y: -20 }} 
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        className="text-center"
      >
        <h1 className="font-display font-bold text-4xl gradient-text mb-2">
          Good morning, {user?.full_name?.split(" ")[0] || "there"} 👋
        </h1>
        <p className="text-text-muted text-lg">Here's your medical bill audit overview</p>
      </motion.div>
      
      <motion.div 
        initial={{ opacity: 0, y: 20 }} 
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, delay: 0.2 }}
        className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6"
      >
        <StatCard label="Total Bills" value={String(stats.total_bills || 0)} icon={<Upload size={24} />} accent="blue" />
        <StatCard label="Analysed" value={String(stats.analyzed_bills || 0)} icon={<Activity size={24} />} accent="purple" />
        <StatCard label="High Risk" value={String(stats.high_risk_bills || 0)} icon={<AlertTriangle size={24} />} accent="red" />
        <StatCard label="Savings Found" value={formatINR(stats.total_savings_inr || 0)} icon={<TrendingUp size={24} />} accent="green" sub="Upload bills to detect" />
      </motion.div>

      <motion.div 
        initial={{ opacity: 0, y: 20 }} 
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, delay: 0.4 }}
      >
        <Card className="p-6">
          <div className="flex items-center justify-between mb-6">
            <h3 className="font-display font-semibold text-xl text-text-primary">Recent Bills</h3>
            <Button onClick={() => navigate("/upload")} size="md" className="shadow-medium">
              <Upload size={16} />Upload New
            </Button>
          </div>
          {loading ? (
            <div className="flex justify-center py-16">
              <Spinner size="lg" />
            </div>
          ) : bills.length === 0 ? (
            <div className="text-center py-16">
              <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-r from-accent-cyan to-accent-blue flex items-center justify-center">
                <Upload className="text-white" size={32} />
              </div>
              <p className="text-text-primary font-semibold text-lg mb-2">No bills uploaded yet</p>
              <p className="text-text-muted text-base">Upload your first medical bill to get started</p>
              <Button onClick={() => navigate("/upload")} className="mt-4 mx-auto">Upload Bill</Button>
            </div>
          ) : (
            <div className="space-y-4">
              {bills.slice(0, 5).map((bill, i) => (
                <motion.div 
                  key={bill.id} 
                  initial={{ opacity: 0, x: -20 }} 
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.4, delay: i * 0.1 }}
                  className="flex items-center justify-between p-4 bg-bg-elevated/50 rounded-xl hover:bg-bg-elevated transition-colors"
                >
                  <div>
                    <p className="font-medium text-text-primary">{bill.original_filename}</p>
                    <p className="text-sm text-text-muted">{bill.hospital_name || 'Unknown Hospital'}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-semibold text-text-primary">{formatINR(bill.total_inr || 0)}</p>
                    {bill.analyzed ? (
                      <Button onClick={() => navigate(`/analysis?id=${bill.id}`)} size="sm" variant="outline">View Analysis</Button>
                    ) : (
                      <Button onClick={() => analysisApi.analyze(bill.id)} size="sm">Analyse</Button>
                    )}
                  </div>
                </motion.div>
              ))}
            </div>
          )}
        </Card>
      </motion.div>
    </div>
  );
}
