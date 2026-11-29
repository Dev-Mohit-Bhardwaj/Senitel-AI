import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Activity, Download } from "lucide-react";
import { api } from "../services/api";
import { PlotlyChart } from "../components/PlotlyChart";

export const ModelAnalyticsPage: React.FC = () => {
  const [selectedModelIdx, setSelectedModelIdx] = useState(0);

  const perfQ = useQuery({ queryKey: ["model-performance"], queryFn: api.modelPerformance });
  const compQ = useQuery({ queryKey: ["model-comparison"], queryFn: api.modelComparison });

  if (perfQ.isLoading || compQ.isLoading) {
    return <div className="soc-panel rounded-xl h-80 animate-pulse" />;
  }

  if (!perfQ.data?.model_loaded) {
    return (
      <div className="soc-panel rounded-xl p-10 text-center space-y-2">
        <Activity className="w-8 h-8 text-[#00D4FF] mx-auto" />
        <div className="text-base font-semibold text-white">No Trained ML Model Found Yet</div>
        <p className="text-xs text-slate-400 max-w-lg mx-auto">
          Open Dataset Laboratory or run <code>scripts/train_models.py</code> to train Random Forest, XGBoost, and Decision Tree on authentic CICIDS2017 telemetry.
        </p>
      </div>
    );
  }

  const models: any[] = compQ.data?.models || [];
  const activeEval = models[selectedModelIdx] || perfQ.data.best_model_evaluation;
  const cm = activeEval?.confusion_matrix;
  const perClass: any[] = activeEval?.per_class_metrics || [];
  const featImp: any[] = activeEval?.feature_importance || [];
  const imbBench: any[] = compQ.data?.imbalance_comparison?.comparison || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Model Evaluation & Academic Analytics</h1>
          <p className="text-sm text-slate-400">
            Authentic test-set metrics computed on held-out CICIDS2017 data (Selected by Macro F1:{" "}
            <span className="text-[#00D4FF] font-semibold">{perfQ.data.selected_model_name}</span>).
          </p>
        </div>

        <a
          href="/api/model/report/download"
          className="px-4 py-2 rounded-xl bg-[#00D4FF]/15 border border-[#00D4FF]/40 text-[#00D4FF] text-xs font-semibold flex items-center gap-2"
        >
          <Download className="w-4 h-4" /> Download Evaluation Report
        </a>
      </div>

      {/* Model Selector Tabs */}
      {models.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {models.map((m, idx) => (
            <button
              key={m.model_name}
              onClick={() => setSelectedModelIdx(idx)}
              className={`px-4 py-2 rounded-xl text-xs font-semibold border transition-all ${
                idx === selectedModelIdx
                  ? "bg-[#00D4FF] text-[#070B14] border-[#00D4FF]"
                  : "bg-[#111B2E] text-slate-300 border-[#1E2D4A] hover:border-[#00D4FF]/40"
              }`}
            >
              {m.model_name} (Macro F1: {(m.metrics.macro_f1 * 100).toFixed(2)}%)
            </button>
          ))}
        </div>
      )}

      {/* Key Metric Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-3">
        {[
          { label: "Macro F1", val: `${(activeEval.metrics.macro_f1 * 100).toFixed(2)}%`, accent: "text-[#00D4FF]" },
          { label: "Weighted F1", val: `${(activeEval.metrics.weighted_f1 * 100).toFixed(2)}%`, accent: "text-[#7C5CFF]" },
          { label: "Accuracy", val: `${(activeEval.metrics.accuracy * 100).toFixed(2)}%`, accent: "text-white" },
          { label: "Macro Precision", val: `${(activeEval.metrics.macro_precision * 100).toFixed(2)}%`, accent: "text-[#22C55E]" },
          { label: "Macro Recall", val: `${(activeEval.metrics.macro_recall * 100).toFixed(2)}%`, accent: "text-[#F59E0B]" },
          { label: "Train Time", val: `${activeEval.training_time_sec}s`, accent: "text-slate-200" },
          { label: "Latency / 1k", val: `${activeEval.inference_latency_ms_per_1k} ms`, accent: "text-slate-200" },
        ].map((k) => (
          <div key={k.label} className="soc-panel rounded-xl p-3.5">
            <div className="text-[11px] text-slate-400">{k.label}</div>
            <div className={`text-lg font-mono font-bold mt-1 ${k.accent}`}>{k.val}</div>
          </div>
        ))}
      </div>

      {/* Interactive Plotly Confusion Matrix + Model Comparison Bar */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-2">
            Normalized Confusion Matrix — {activeEval.model_name}
          </h2>
          {cm && (
            <PlotlyChart
              className="w-full h-[460px]"
              data={[
                {
                  z: cm.normalized,
                  x: cm.labels,
                  y: cm.labels,
                  customdata: cm.counts,
                  type: "heatmap",
                  colorscale: [
                    [0, "#070B14"],
                    [0.35, "#1E3A5F"],
                    [0.7, "#00D4FF"],
                    [1, "#7C5CFF"],
                  ],
                  hovertemplate:
                    "Actual: %{y}<br>Predicted: %{x}<br>Rate: %{z:.2%}<br>Count: %{customdata}<extra></extra>",
                },
              ]}
              layout={{
                xaxis: { title: "Predicted Class", tickangle: -35, automargin: true },
                yaxis: { title: "Actual Class", autorange: "reversed", automargin: true },
                margin: { t: 24, r: 24, b: 110, l: 140 },
              }}
            />
          )}
        </div>

        <div className="lg:col-span-5 soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-2">Algorithm Comparison (Macro vs Weighted F1)</h2>
          <PlotlyChart
            className="w-full h-[460px]"
            data={[
              {
                x: models.map((m) => m.model_name),
                y: models.map((m) => m.metrics.macro_f1),
                name: "Macro F1",
                type: "bar",
                marker: { color: "#00D4FF" },
              },
              {
                x: models.map((m) => m.model_name),
                y: models.map((m) => m.metrics.weighted_f1),
                name: "Weighted F1",
                type: "bar",
                marker: { color: "#7C5CFF" },
              },
              {
                x: models.map((m) => m.model_name),
                y: models.map((m) => m.metrics.accuracy),
                name: "Accuracy",
                type: "bar",
                marker: { color: "#22C55E" },
              },
            ]}
            layout={{
              barmode: "group",
              yaxis: { range: [0, 1.05], title: "Score" },
              legend: { orientation: "h", y: -0.2 },
            }}
          />
        </div>
      </div>

      {/* Per-Class F1 Table & Feature Importance */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-3">Per-Class Classification Report</h2>
          <div className="overflow-x-auto max-h-96 overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-[#1E2D4A]">
                <tr>
                  <th className="py-2 pr-3">Class</th>
                  <th className="py-2 pr-3">Precision</th>
                  <th className="py-2 pr-3">Recall</th>
                  <th className="py-2 pr-3">F1-Score</th>
                  <th className="py-2">Support</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E2D4A]/60">
                {perClass.map((row) => (
                  <tr key={row.class_name}>
                    <td className="py-2 pr-3 font-medium text-white">{row.class_name}</td>
                    <td className="py-2 pr-3 font-mono">{(row.precision * 100).toFixed(2)}%</td>
                    <td className="py-2 pr-3 font-mono">{(row.recall * 100).toFixed(2)}%</td>
                    <td className="py-2 pr-3 font-mono text-[#00D4FF] font-semibold">
                      {(row.f1_score * 100).toFixed(2)}%
                    </td>
                    <td className="py-2 font-mono text-slate-400">{row.support.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-6 soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-2">Top Feature Importances</h2>
          <PlotlyChart
            className="w-full h-[360px]"
            data={[
              {
                x: featImp.slice(0, 15).map((f) => f.importance).reverse(),
                y: featImp.slice(0, 15).map((f) => f.feature).reverse(),
                type: "bar",
                orientation: "h",
                marker: { color: "#00D4FF" },
              },
            ]}
            layout={{
              margin: { t: 16, r: 20, b: 40, l: 175 },
              xaxis: { title: "Normalized Importance" },
            }}
          />
        </div>
      </div>

      {/* Imbalance Strategy Benchmark */}
      {imbBench.length > 0 && (
        <div className="soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-3">
            Class Imbalance Handling Benchmark (Training Split Only)
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-[#1E2D4A]">
                <tr>
                  <th className="py-2 pr-4">Strategy</th>
                  <th className="py-2 pr-4">Train Rows Before → After</th>
                  <th className="py-2 pr-4">Imbalance Ratio Before → After</th>
                  <th className="py-2 pr-4">Val Macro F1</th>
                  <th className="py-2 pr-4">Val Weighted F1</th>
                  <th className="py-2">Time (s)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E2D4A]/60">
                {imbBench.map((row) => (
                  <tr key={row.strategy}>
                    <td className="py-2.5 pr-4 font-semibold text-white uppercase">{row.strategy}</td>
                    <td className="py-2.5 pr-4 font-mono">
                      {row.train_rows_before.toLocaleString()} → {row.train_rows_after.toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-4 font-mono">
                      {row.imbalance_ratio_before}:1 → {row.imbalance_ratio_after}:1
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-[#00D4FF] font-semibold">
                      {(row.macro_f1 * 100).toFixed(2)}%
                    </td>
                    <td className="py-2.5 pr-4 font-mono">{(row.weighted_f1 * 100).toFixed(2)}%</td>
                    <td className="py-2.5 font-mono text-slate-400">{row.training_time_sec}s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
