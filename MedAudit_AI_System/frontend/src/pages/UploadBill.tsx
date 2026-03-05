import { useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { billsApi, analysisApi } from "@/services/api";
import { Card, Button, Spinner } from "@/components/ui";
import { Upload, FileText, CheckCircle, AlertTriangle } from "lucide-react";

type Stage = "idle" | "uploading" | "analysing" | "done" | "error";

export default function UploadBill() {
  const navigate = useNavigate();
  const [stage, setStage] = useState<Stage>("idle");
  const [billId, setBillId] = useState<string | null>(null);
  const [fileName, setFileName] = useState("");
  const [dragOver, setDragOver] = useState(false);

  const processFile = useCallback(async (file: File) => {
    setFileName(file.name);
    setStage("uploading");
    try {
      const up = await billsApi.upload(file);
      const id = up.data.bill_id;
      setBillId(id);
      setStage("analysing");
      await analysisApi.analyze(id);
      setStage("done");
    } catch {
      setStage("error");
    }
  }, []);

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault(); setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) processFile(file);
  }, [processFile]);

  const onInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) processFile(file);
  };

  return (
    <div className="p-8 max-w-2xl mx-auto space-y-6">
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="font-display font-bold text-2xl text-text-primary">Upload Medical Bill</h1>
        <p className="text-text-muted text-sm mt-1">Supports PDF and image files (JPG, PNG, TIFF)</p>
      </motion.div>

      <Card className="p-8">
        {stage === "idle" && (
          <div
            onDrop={onDrop}
            onDragOver={e => { e.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
            className={`border-2 border-dashed rounded-2xl p-12 text-center transition-all ${
              dragOver ? "border-accent-cyan bg-accent-cyan/5" : "border-border hover:border-accent-cyan/50"
            }`}
          >
            <Upload className="mx-auto text-text-muted mb-4" size={40} />
            <p className="text-text-primary font-medium mb-1">Drag & drop your bill here</p>
            <p className="text-text-muted text-sm mb-6">or click to browse files</p>
            <label className="cursor-pointer">
              <input type="file" accept=".pdf,.jpg,.jpeg,.png,.tiff" className="hidden" onChange={onInput} />
              <span className="bg-accent-cyan text-bg-base px-6 py-2.5 rounded-xl text-sm font-medium hover:bg-accent-cyan/90 transition-colors">
                Browse Files
              </span>
            </label>
          </div>
        )}

        {(stage === "uploading" || stage === "analysing") && (
          <div className="text-center py-12 space-y-4">
            <Spinner size="lg" />
            <div>
              <p className="text-text-primary font-medium">
                {stage === "uploading" ? "Uploading bill…" : "AI agents analysing…"}
              </p>
              <p className="text-text-muted text-sm mt-1">{fileName}</p>
              {stage === "analysing" && (
                <p className="text-accent-cyan text-xs font-mono mt-2">
                  PerceptionAgent → RiskAgent → InsuranceAgent → DecisionAgent
                </p>
              )}
            </div>
          </div>
        )}

        {stage === "done" && (
          <div className="text-center py-12 space-y-4">
            <CheckCircle className="mx-auto text-accent-green" size={48} />
            <div>
              <p className="text-text-primary font-medium text-lg">Analysis Complete!</p>
              <p className="text-text-muted text-sm">{fileName}</p>
            </div>
            <Button onClick={() => navigate(`/analysis?id=${billId}`)}>View Full Analysis →</Button>
          </div>
        )}

        {stage === "error" && (
          <div className="text-center py-12 space-y-4">
            <AlertTriangle className="mx-auto text-accent-red" size={48} />
            <p className="text-text-primary font-medium">Upload failed. Please try again.</p>
            <Button onClick={() => setStage("idle")} variant="outline">Try Again</Button>
          </div>
        )}
      </Card>
    </div>
  );
}
