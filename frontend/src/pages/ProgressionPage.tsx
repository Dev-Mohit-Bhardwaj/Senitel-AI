import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { ArrowRight, Clock, GitBranch, Info, ShieldAlert } from "lucide-react";
import { api, ProgressionCase } from "../services/api";

const STATUS_STYLE: Record<string, string> = {
  HIGH_RISK_PROGRESSION: "bg-[#EF4444]/15 text-[#EF4444] border-[#EF4444]/40",
  POTENTIAL_PROGRESSION: "bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40",
  SUSPICIOUS: "bg-[#00D4FF]/15 text-[#00D4FF] border-[#00D4FF]/40",
  NORMAL: "bg-[#22C55E]/15 text-[#22C55E] border-[#22C55E]/40",
};

export const ProgressionPage: React.FC = () => {
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [selectedCase, setSelectedCase] = useState<ProgressionCase | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["progression", statusFilter],
    queryFn: () => api.listProgression(statusFilter),
    refetchInterval: 8000,
  });

  const cases = data?.items || [];
  const activeCase = selectedCase || cases[0] || null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Temporal Attack Progression Intelligence</h1>
          <p className="text-sm text-slate-400">
            Sliding-window correlation of suspicious events by endpoint and attack stage transition rules.
          </p>
        </div>

        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setSelectedCase(null);
          }}
          className="px-3 py-2 rounded-xl bg-[#111B2E] border border-[#1E2D4A] text-xs text-white"
        >
          <option value="ALL">All Progression Statuses</option>
          <option value="HIGH_RISK_PROGRESSION">HIGH_RISK_PROGRESSION</option>
          <option value="POTENTIAL_PROGRESSION">POTENTIAL_PROGRESSION</option>
          <option value="SUSPICIOUS">SUSPICIOUS</option>
        </select>
      </div>

      {isLoading ? (
        <div className="soc-panel rounded-xl h-72 animate-pulse" />
      ) : cases.length === 0 ? (
        <div className="soc-panel rounded-xl p-10 text-center space-y-2">
          <GitBranch className="w-8 h-8 text-[#7C5CFF] mx-auto" />
          <div className="text-sm font-semibold text-white">No correlated progression cases yet</div>
          <p className="text-xs text-slate-400 max-w-md mx-auto">
            Run a simulated replay in Live Network Monitor or classify related suspicious flows to inspect temporal correlations.
          </p>
        </div>
      ) : (
        <div className="grid lg:grid-cols-12 gap-6">
          {/* Case List */}
          <div className="lg:col-span-4 space-y-3 max-h-[680px] overflow-y-auto pr-1">
            {cases.map((c) => {
              const isSelected = activeCase?.case_id === c.case_id;
              return (
                <button
                  key={c.case_id}
                  onClick={() => setSelectedCase(c)}
                  className={`w-full text-left soc-panel rounded-xl p-4 transition-all ${
                    isSelected ? "border-[#00D4FF] shadow-glow" : "hover:border-[#7C5CFF]/50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-[#00D4FF]">{c.case_id}</span>
                    <span className={`px-2 py-0.5 rounded border text-[10px] font-bold ${STATUS_STYLE[c.status] || ""}`}>
                      {c.status}
                    </span>
                  </div>
                  <div className="text-xs font-semibold text-white mt-2 truncate">{c.correlation_key}</div>
                  <div className="text-[11px] text-slate-400 mt-1">
                    {c.attack_stages.join(" → ")}
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-slate-400 mt-2 font-mono">
                    <span>{c.event_count} events</span>
                    <span>Risk {(c.risk_score * 100).toFixed(0)}%</span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Detailed Case Evidence & Animated Timeline */}
          <div className="lg:col-span-8">
            {activeCase && (
              <motion.div
                key={activeCase.case_id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="soc-panel rounded-xl p-6 space-y-6"
              >
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#1E2D4A] pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-bold text-[#00D4FF]">{activeCase.case_id}</span>
                      <span
                        className={`px-2.5 py-0.5 rounded border text-[10px] font-bold ${
                          STATUS_STYLE[activeCase.status] || ""
                        }`}
                      >
                        {activeCase.status}
                      </span>
                    </div>
                    <div className="text-sm font-semibold text-white mt-1">{activeCase.correlation_key}</div>
                    <div className="text-xs text-slate-400 mt-0.5">
                      Correlation Mode: {activeCase.correlation_type} · Window Span: {activeCase.window_span_seconds}s
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs text-slate-400">Evidence Risk Score</div>
                    <div className="text-2xl font-mono font-bold text-[#F59E0B]">
                      {(activeCase.risk_score * 100).toFixed(1)}%
                    </div>
                  </div>
                </div>

                {/* Supporting Evidence */}
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5 text-[#00D4FF]" /> Supporting Evidence
                  </h3>
                  <ul className="space-y-1.5 text-xs text-slate-300">
                    {activeCase.evidence.map((ev, idx) => (
                      <li key={idx} className="p-2.5 rounded-lg bg-[#070B14]/70 border border-[#1E2D4A]">
                        {ev}
                      </li>
                    ))}
                  </ul>
                  {activeCase.matched_transitions.length > 0 && (
                    <div className="pt-2 space-y-1.5">
                      {activeCase.matched_transitions.map((tr, idx) => (
                        <div
                          key={idx}
                          className="p-2.5 rounded-lg bg-[#7C5CFF]/10 border border-[#7C5CFF]/30 text-xs text-slate-200 flex items-center gap-2"
                        >
                          <ArrowRight className="w-3.5 h-3.5 text-[#7C5CFF] shrink-0" />
                          <span>
                            <strong>{tr.rule_name}:</strong> {tr.description}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Chronological Event Timeline */}
                <div className="space-y-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5 text-[#7C5CFF]" /> Correlated Event Timeline
                  </h3>
                  <div className="space-y-3 relative pl-5 border-l border-[#1E2D4A]">
                    {activeCase.timeline.map((step) => (
                      <div key={step.event_id} className="relative p-3 rounded-xl bg-[#070B14]/80 border border-[#1E2D4A]">
                        <span className="absolute -left-[25px] top-4 w-3 h-3 rounded-full bg-[#00D4FF] border-2 border-[#070B14]" />
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-[#00D4FF]">#{step.step}</span>
                            <span className="font-semibold text-white">{step.prediction}</span>
                            <span className="px-2 py-0.5 rounded bg-[#111B2E] text-[10px] text-[#C4B5FD]">
                              {step.stage}
                            </span>
                          </div>
                          <span className="font-mono text-slate-400">
                            {step.timestamp || "No timestamp"}
                            {step.gap_from_previous_sec !== null && step.gap_from_previous_sec !== undefined
                              ? ` (+${step.gap_from_previous_sec}s)`
                              : ""}
                          </span>
                        </div>
                        <div className="text-[11px] font-mono text-slate-400 mt-1">
                          {step.source_ip || "N/A"} → {step.destination_ip || "N/A"} · Port {step.destination_port ?? "N/A"} · Conf{" "}
                          {(step.confidence * 100).toFixed(1)}%
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="p-3 rounded-lg bg-[#111B2E] border border-[#1E2D4A] text-[11px] text-slate-400 flex items-start gap-2">
                  <Info className="w-4 h-4 text-[#00D4FF] shrink-0 mt-0.5" />
                  <span>{activeCase.disclaimer}</span>
                </div>
              </motion.div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
