import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertCircle, Cpu, Download, FileSpreadsheet, Play } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import { soundManager } from "../sounds/soundManager";

const DEFAULT_SAMPLE_FLOW = {
  flow_id: "MANUAL-TEST-001",
  source_ip: "172.16.0.1",
  destination_ip: "192.168.10.50",
  destination_port: 80,
  protocol: "6",
  features: {
    "Destination Port": 80,
    "Flow Duration": 85000000,
    "Total Fwd Packets": 8,
    "Total Backward Packets": 6,
    "Total Length of Fwd Packets": 560,
    "Total Length of Bwd Packets": 11595,
    "Flow Bytes/s": 143.0,
    "Flow Packets/s": 0.16,
    "SYN Flag Count": 1,
    "ACK Flag Count": 1,
  },
};

export const ClassificationPage: React.FC = () => {
  const [flowJson, setFlowJson] = useState(JSON.stringify(DEFAULT_SAMPLE_FLOW, null, 2));
  const [singleResult, setSingleResult] = useState<any>(null);
  const [batchResult, setBatchResult] = useState<any>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: historyData, refetch: refetchHistory } = useQuery({
    queryKey: ["prediction-history"],
    queryFn: () => api.predictionHistory(40),
  });

  const { data: modelPerf } = useQuery({
    queryKey: ["model-performance-brief"],
    queryFn: api.modelPerformance,
  });

  const singleMut = useMutation({
    mutationFn: async () => {
      const parsed = JSON.parse(flowJson);
      return api.predictSingle(parsed);
    },
    onSuccess: (res) => {
      setErrorMsg(null);
      setSingleResult(res);
      soundManager.play(res.status === "MALICIOUS" ? "high" : "success", 500);
      refetchHistory();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const batchMut = useMutation({
    mutationFn: async () => {
      if (!selectedFile) throw new Error("Select a compatible CSV file first.");
      return api.predictBatch(selectedFile, 300);
    },
    onSuccess: (res) => {
      setErrorMsg(null);
      setBatchResult(res);
      soundManager.play("success", 500);
      refetchHistory();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const downloadBatchCsv = () => {
    if (!batchResult?.results) return;
    const header = ["flow_id", "prediction", "status", "severity", "confidence", "source_ip", "destination_ip", "timestamp"];
    const rows = batchResult.results.map((r: any) =>
      [r.flow_id, r.prediction, r.status, r.severity, r.confidence, r.source_ip || "", r.destination_ip || "", r.timestamp].join(",")
    );
    const blob = new Blob([[header.join(","), ...rows].join("\n")], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "sentinel_batch_predictions.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const probData = singleResult?.class_probabilities
    ? Object.entries(singleResult.class_probabilities).map(([name, prob]) => ({
        category: name,
        probability: Math.round(Number(prob) * 1000) / 10,
      }))
    : [];

  const featureImp = modelPerf?.best_model_evaluation?.feature_importance?.slice(0, 10) || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight">Attack Classification Engine</h1>
        <p className="text-sm text-slate-400">
          Supervised multiclass flow prediction using the persisted preprocessing pipeline and trained model.
        </p>
      </div>

      {errorMsg && (
        <div className="soc-panel rounded-xl p-4 border-[#EF4444]/40 text-xs text-[#EF4444] flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Single Flow Classifier */}
        <div className="lg:col-span-6 soc-panel rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#00D4FF]" /> Single Flow Classification
            </h2>
            <button
              onClick={() => singleMut.mutate()}
              disabled={singleMut.isPending}
              className="px-4 py-2 rounded-lg bg-[#00D4FF] hover:bg-[#38BDF8] text-[#070B14] text-xs font-bold flex items-center gap-1.5"
            >
              <Play className="w-3.5 h-3.5" />
              {singleMut.isPending ? "Scoring..." : "Classify Flow"}
            </button>
          </div>

          <textarea
            value={flowJson}
            onChange={(e) => setFlowJson(e.target.value)}
            rows={12}
            className="w-full p-3 rounded-xl bg-[#070B14] border border-[#1E2D4A] font-mono text-xs text-slate-200 focus:border-[#00D4FF] outline-none"
          />

          {singleResult && (
            <div className="p-4 rounded-xl bg-[#070B14] border border-[#1E2D4A] space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-[11px] text-slate-400">Predicted Category</div>
                  <div className="text-lg font-bold text-white">{singleResult.prediction}</div>
                </div>
                <div className="text-right">
                  <div className="text-[11px] text-slate-400">Model Likelihood Score</div>
                  <div className="text-lg font-mono font-bold text-[#00D4FF]">
                    {(singleResult.confidence * 100).toFixed(2)}%
                  </div>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2 rounded bg-[#111B2E]">
                  <span className="text-slate-400 block text-[10px]">Severity</span>
                  <span className="font-semibold text-white">{singleResult.severity}</span>
                </div>
                <div className="p-2 rounded bg-[#111B2E]">
                  <span className="text-slate-400 block text-[10px]">Status</span>
                  <span className={singleResult.status === "MALICIOUS" ? "text-[#EF4444] font-semibold" : "text-[#22C55E] font-semibold"}>
                    {singleResult.status}
                  </span>
                </div>
                <div className="p-2 rounded bg-[#111B2E]">
                  <span className="text-slate-400 block text-[10px]">Flow ID</span>
                  <span className="font-mono text-white truncate block">{singleResult.flow_id}</span>
                </div>
              </div>
              <p className="text-[11px] text-slate-400">{singleResult.confidence_interpretation}</p>
              {singleResult.confidence_warning && (
                <div className="p-2.5 rounded-lg bg-[#F59E0B]/15 border border-[#F59E0B]/40 text-xs text-[#F59E0B]">
                  {singleResult.confidence_warning}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Batch CSV Classifier + Confidence / Feature Importance */}
        <div className="lg:col-span-6 space-y-6">
          <div className="soc-panel rounded-xl p-5 space-y-4">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <FileSpreadsheet className="w-4 h-4 text-[#7C5CFF]" /> Batch CSV Classification
            </h2>
            <p className="text-xs text-slate-400">
              Upload a CICIDS2017-compatible CSV file. The backend validates schema compatibility before scoring.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className="text-xs text-slate-300 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-[#111B2E] file:text-[#00D4FF] file:font-semibold"
              />
              <button
                onClick={() => batchMut.mutate()}
                disabled={!selectedFile || batchMut.isPending}
                className="px-4 py-2 rounded-lg bg-[#7C5CFF] hover:bg-[#6D4AFF] disabled:opacity-50 text-white text-xs font-bold"
              >
                {batchMut.isPending ? "Classifying..." : "Run Batch Prediction"}
              </button>
              {batchResult && (
                <button
                  onClick={downloadBatchCsv}
                  className="px-3 py-2 rounded-lg bg-[#111B2E] border border-[#1E2D4A] text-xs text-[#00D4FF] flex items-center gap-1"
                >
                  <Download className="w-3.5 h-3.5" /> Download CSV
                </button>
              )}
            </div>

            {batchResult && (
              <div className="p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs space-y-2">
                <div className="text-white font-semibold">
                  Scored {batchResult.total_predicted} flows successfully.
                </div>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(batchResult.category_summary || {}).map(([cat, cnt]) => (
                    <span key={cat} className="px-2 py-1 rounded bg-[#111B2E] text-slate-200 font-mono">
                      {cat}: {String(cnt)}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="soc-panel rounded-xl p-5">
            <h2 className="text-sm font-semibold text-white mb-3">
              {probData.length > 0 ? "Prediction Class Probability Breakdown (%)" : "Top Model Feature Importances"}
            </h2>
            <div className="h-52">
              {probData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={probData} layout="vertical" margin={{ left: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E2D4A" />
                    <XAxis type="number" domain={[0, 100]} stroke="#64748B" fontSize={11} />
                    <YAxis dataKey="category" type="category" stroke="#CBD5E1" fontSize={11} width={110} />
                    <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A" }} />
                    <Bar dataKey="probability" fill="#00D4FF" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : featureImp.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={featureImp} layout="vertical" margin={{ left: 30 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E2D4A" />
                    <XAxis type="number" stroke="#64748B" fontSize={11} />
                    <YAxis dataKey="feature" type="category" stroke="#CBD5E1" fontSize={10} width={130} />
                    <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A" }} />
                    <Bar dataKey="importance" fill="#7C5CFF" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-xs text-slate-500">
                  Classify a flow or train a model to inspect probability & feature weights.
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Classification History Table */}
      <div className="soc-panel rounded-xl p-5">
        <h2 className="text-sm font-semibold text-white mb-4">Recent Classification History</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-[#1E2D4A]">
              <tr>
                <th className="py-2 pr-4">Flow ID</th>
                <th className="py-2 pr-4">Prediction</th>
                <th className="py-2 pr-4">Confidence</th>
                <th className="py-2 pr-4">Severity</th>
                <th className="py-2 pr-4">Endpoints</th>
                <th className="py-2 pr-4">Source</th>
                <th className="py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E2D4A]/60">
              {(historyData?.items || []).map((item: any) => (
                <tr key={item.id} className="hover:bg-[#111B2E]/50">
                  <td className="py-2.5 pr-4 font-mono text-slate-300">{item.flow_id}</td>
                  <td className="py-2.5 pr-4 font-semibold text-white">{item.prediction}</td>
                  <td className="py-2.5 pr-4 font-mono text-[#00D4FF]">{(item.confidence * 100).toFixed(1)}%</td>
                  <td className="py-2.5 pr-4">{item.severity}</td>
                  <td className="py-2.5 pr-4 font-mono text-slate-400">
                    {item.source_ip || "N/A"} → {item.destination_ip || "N/A"}
                  </td>
                  <td className="py-2.5 pr-4 text-slate-400">{item.traffic_source}</td>
                  <td className="py-2.5 font-mono text-slate-400">{item.timestamp || item.created_at}</td>
                </tr>
              ))}
              {(!historyData?.items || historyData.items.length === 0) && (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-500">
                    No classification records stored yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
