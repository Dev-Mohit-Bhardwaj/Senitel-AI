import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, ExternalLink, Play, Search, Upload } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import { soundManager } from "../sounds/soundManager";

export const DatasetLabPage: React.FC = () => {
  const qc = useQueryClient();
  const [inspection, setInspection] = useState<any>(null);
  const [compat, setCompat] = useState<any>(null);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [imbalanceStrategy, setImbalanceStrategy] = useState("smote");
  const [sampleTotal, setSampleTotal] = useState(140000);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const datasetsQ = useQuery({
    queryKey: ["datasets"],
    queryFn: api.listDatasets,
    refetchInterval: 4000,
  });

  const trainStatusQ = useQuery({
    queryKey: ["training-status"],
    queryFn: api.trainingStatus,
    refetchInterval: 3000,
  });

  const extractMut = useMutation({
    mutationFn: (id: string) => api.extractDataset(id),
    onSuccess: () => {
      soundManager.play("success", 500);
      setStatusMsg("Dataset archive extracted and verified.");
      qc.invalidateQueries({ queryKey: ["datasets"] });
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const inspectMut = useMutation({
    mutationFn: (id: string) => api.inspectDataset(id, 25000),
    onSuccess: (res) => {
      setInspection(res);
      soundManager.play("notification", 500);
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const compatMut = useMutation({
    mutationFn: () => api.compatibilityReport("cicids2017", "cicids2018"),
    onSuccess: (res) => setCompat(res),
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const uploadMut = useMutation({
    mutationFn: async () => {
      if (!uploadFile) throw new Error("Choose a CSV or ZIP dataset first.");
      return api.uploadDataset(uploadFile);
    },
    onSuccess: (res) => {
      setInspection(res.inspection);
      setStatusMsg(`Uploaded ${res.filename} successfully.`);
      soundManager.play("success", 500);
      qc.invalidateQueries({ queryKey: ["datasets"] });
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const trainMut = useMutation({
    mutationFn: () => api.startTraining(sampleTotal, imbalanceStrategy),
    onSuccess: () => {
      setStatusMsg("Supervised ML training pipeline started.");
      qc.invalidateQueries({ queryKey: ["training-status"] });
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const distChart = inspection?.class_distribution
    ? Object.entries(inspection.class_distribution).map(([label, count]) => ({ label, count }))
    : [];

  const job = trainStatusQ.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight">Dataset Laboratory & Training Pipeline</h1>
        <p className="text-sm text-slate-400">
          Inspect authentic cybersecurity datasets, validate feature schemas, run leakage-safe preprocessing, and train supervised models.
        </p>
      </div>

      {statusMsg && (
        <div className="soc-panel rounded-xl p-3.5 border-[#00D4FF]/40 text-xs text-[#00D4FF]">{statusMsg}</div>
      )}

      {/* Authentic Datasets Catalog */}
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {(datasetsQ.data?.datasets || []).map((ds: any) => (
          <div key={ds.id} className="soc-panel rounded-xl p-4 flex flex-col justify-between space-y-3">
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-bold text-white flex items-center gap-2">
                  <Database className="w-4 h-4 text-[#00D4FF]" /> {ds.name}
                </span>
                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                    ds.status === "EXTRACTED_READY"
                      ? "bg-[#22C55E]/15 text-[#22C55E]"
                      : ds.status === "ARCHIVE_AVAILABLE"
                      ? "bg-[#F59E0B]/15 text-[#F59E0B]"
                      : "bg-slate-700/40 text-slate-400"
                  }`}
                >
                  {ds.status}
                </span>
              </div>
              <div className="text-[11px] text-[#7C5CFF] font-medium">{ds.role}</div>
              <p className="text-xs text-slate-400">{ds.notes}</p>
              <a
                href={ds.official_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-[11px] text-[#00D4FF] hover:underline"
              >
                Official Source <ExternalLink className="w-3 h-3" />
              </a>
            </div>

            <div className="flex flex-wrap gap-2 pt-2 border-t border-[#1E2D4A]">
              {ds.local_zip_archives_found?.length > 0 && (
                <button
                  onClick={() => extractMut.mutate(ds.id)}
                  disabled={extractMut.isPending}
                  className="px-3 py-1.5 rounded-lg bg-[#111B2E] border border-[#1E2D4A] hover:border-[#00D4FF]/50 text-xs text-white"
                >
                  Extract ZIP
                </button>
              )}
              <button
                onClick={() => inspectMut.mutate(ds.id)}
                disabled={inspectMut.isPending}
                className="px-3 py-1.5 rounded-lg bg-[#00D4FF]/15 border border-[#00D4FF]/40 text-xs text-[#00D4FF] flex items-center gap-1"
              >
                <Search className="w-3 h-3" /> Inspect
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Upload + Train Controls */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="soc-panel rounded-xl p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Upload className="w-4 h-4 text-[#00D4FF]" /> Upload Local Dataset (.csv or .zip)
          </h2>
          <div className="flex flex-wrap items-center gap-3">
            <input
              type="file"
              accept=".csv,.zip"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              className="text-xs text-slate-300 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-[#111B2E] file:text-[#00D4FF]"
            />
            <button
              onClick={() => uploadMut.mutate()}
              disabled={!uploadFile || uploadMut.isPending}
              className="px-4 py-2 rounded-lg bg-[#00D4FF] text-[#070B14] text-xs font-bold disabled:opacity-50"
            >
              {uploadMut.isPending ? "Uploading..." : "Upload & Inspect"}
            </button>
            <button
              onClick={() => compatMut.mutate()}
              className="px-3 py-2 rounded-lg bg-[#111B2E] border border-[#1E2D4A] text-xs text-slate-200"
            >
              Check CICIDS2017 vs 2018 Compatibility
            </button>
          </div>
          {compat && (
            <div className="p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs space-y-1">
              <div className="font-semibold text-white">
                Schema Overlap: {(compat.jaccard_similarity * 100).toFixed(1)}% ({compat.exact_matching_features_count} exact matches)
              </div>
              <div className="text-[#F59E0B]">{compat.recommendation}</div>
            </div>
          )}
        </div>

        <div className="soc-panel rounded-xl p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Play className="w-4 h-4 text-[#22C55E]" /> Preprocess & Train Supervised Models (CICIDS2017)
          </h2>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Imbalance Strategy</label>
              <select
                value={imbalanceStrategy}
                onChange={(e) => setImbalanceStrategy(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
              >
                <option value="smote">SMOTE</option>
                <option value="class_weight">Class Weighted</option>
                <option value="random_oversample">Random Oversampling</option>
                <option value="random_undersample">Random Undersampling</option>
                <option value="original">Original (No Resampling)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Stratified Sample Budget</label>
              <input
                type="number"
                min={20000}
                max={400000}
                step={20000}
                value={sampleTotal}
                onChange={(e) => setSampleTotal(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
              />
            </div>
          </div>

          <div className="flex items-center justify-between gap-4">
            <button
              onClick={() => trainMut.mutate()}
              disabled={job?.status === "RUNNING" || trainMut.isPending}
              className="px-4 py-2 rounded-lg bg-[#22C55E] hover:bg-[#16A34A] text-[#070B14] text-xs font-bold disabled:opacity-50"
            >
              {job?.status === "RUNNING" ? "Training Running..." : "Start Preprocessing & Model Training"}
            </button>
            {job && (
              <span className="text-xs font-mono text-slate-300">
                {job.status} · {job.stage}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Inspection Result */}
      {inspection && (
        <div className="soc-panel rounded-xl p-5 space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
            {[
              { label: "CSV Files", val: inspection.file_count },
              { label: "Total Size", val: `${inspection.total_size_mb} MB` },
              { label: "Inspected Rows", val: inspection.total_rows.toLocaleString() },
              { label: "Features", val: inspection.feature_count },
              { label: "Missing Values", val: inspection.missing_values.toLocaleString() },
              { label: "Duplicate Rows", val: inspection.duplicate_rows.toLocaleString() },
            ].map((s) => (
              <div key={s.label} className="p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A]">
                <div className="text-[11px] text-slate-400">{s.label}</div>
                <div className="text-base font-mono font-bold text-white mt-1">{s.val}</div>
              </div>
            ))}
          </div>

          {distChart.length > 0 && (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={distChart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E2D4A" />
                  <XAxis dataKey="label" stroke="#94A3B8" fontSize={10} />
                  <YAxis stroke="#94A3B8" fontSize={10} />
                  <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A" }} />
                  <Bar dataKey="count" fill="#00D4FF" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
