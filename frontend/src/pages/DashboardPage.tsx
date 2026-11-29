import React from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  GitBranch,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import { AnimatedCounter } from "../components/AnimatedCounter";
import { useNavigate } from "react-router-dom";

const COLORS = ["#00D4FF", "#7C5CFF", "#EF4444", "#F59E0B", "#22C55E", "#38BDF8", "#EC4899"];

const SEVERITY_BADGE: Record<string, string> = {
  CRITICAL: "bg-[#EF4444]/15 text-[#EF4444] border-[#EF4444]/40",
  HIGH: "bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40",
  MEDIUM: "bg-[#00D4FF]/15 text-[#00D4FF] border-[#00D4FF]/40",
  LOW: "bg-[#22C55E]/15 text-[#22C55E] border-[#22C55E]/40",
  INFO: "bg-slate-500/15 text-slate-300 border-slate-500/40",
};

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: api.dashboardOverview,
    refetchInterval: 8000,
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="soc-panel rounded-xl p-4 h-24 animate-pulse bg-[#111B2E]/60" />
          ))}
        </div>
        <div className="grid lg:grid-cols-2 gap-6">
          <div className="soc-panel rounded-xl h-72 animate-pulse bg-[#111B2E]/60" />
          <div className="soc-panel rounded-xl h-72 animate-pulse bg-[#111B2E]/60" />
        </div>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="soc-panel rounded-xl p-6 border-[#EF4444]/40 text-sm text-[#EF4444]">
        Failed to load SOC Command Center data: {(error as Error)?.message || "Backend unavailable"}
      </div>
    );
  }

  const kpis = data.kpis;
  const kpiCards = [
    { label: "TOTAL FLOWS", value: kpis.total_flows, icon: Activity, accent: "text-[#00D4FF]" },
    { label: "BENIGN TRAFFIC", value: kpis.benign_traffic, icon: CheckCircle2, accent: "text-[#22C55E]" },
    { label: "MALICIOUS FLOWS", value: kpis.malicious_flows, icon: ShieldAlert, accent: "text-[#F59E0B]" },
    { label: "ACTIVE ALERTS", value: kpis.active_alerts, icon: AlertTriangle, accent: "text-[#F59E0B]" },
    { label: "CRITICAL THREATS", value: kpis.critical_threats, icon: ShieldCheck, accent: "text-[#EF4444]" },
    { label: "PROGRESSION CASES", value: kpis.progression_cases, icon: GitBranch, accent: "text-[#7C5CFF]" },
  ];

  const isEmptyDb = kpis.total_flows === 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">SOC Command Center</h1>
          <p className="text-sm text-slate-400">
            Real-time telemetry summary backed by SQLite persistence and supervised ML classification.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => navigate("/monitor")}
            className="px-4 py-2 rounded-xl bg-[#00D4FF]/15 border border-[#00D4FF]/40 text-[#00D4FF] hover:bg-[#00D4FF]/25 text-xs font-semibold transition-all"
          >
            Open Live Traffic Replay
          </button>
          <button
            onClick={() => navigate("/classification")}
            className="px-4 py-2 rounded-xl bg-[#111B2E] border border-[#1E2D4A] hover:border-[#7C5CFF]/50 text-slate-200 text-xs font-semibold transition-all"
          >
            Classify Flows
          </button>
        </div>
      </div>

      {isEmptyDb && (
        <div className="soc-panel rounded-xl p-5 border-[#00D4FF]/30 flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="text-sm font-semibold text-white">No network flows recorded in database yet</div>
            <div className="text-xs text-slate-400 mt-1">
              Start an authentic CICIDS2017 simulation replay in Live Network Monitor or classify a flow/CSV to populate live SOC metrics.
            </div>
          </div>
          <button
            onClick={() => navigate("/monitor")}
            className="px-4 py-2 rounded-lg bg-[#00D4FF] text-[#070B14] text-xs font-bold"
          >
            Launch Replay
          </button>
        </div>
      )}

      {/* KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpiCards.map((card, i) => {
          const Icon = card.icon;
          return (
            <motion.div
              key={card.label}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.04 }}
              className="soc-panel rounded-xl p-4 hover:border-[#00D4FF]/35 transition-colors"
            >
              <div className="flex items-center justify-between text-[11px] font-semibold tracking-wider text-slate-400">
                <span>{card.label}</span>
                <Icon className={`w-4 h-4 ${card.accent}`} />
              </div>
              <div className="text-2xl font-bold text-white mt-2 font-mono">
                <AnimatedCounter value={card.value} />
              </div>
            </motion.div>
          );
        })}
      </div>

      {/* Charts Row 1 */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-4">Network Traffic Timeline (Benign vs Malicious)</h2>
          {data.traffic_trends.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-xs text-slate-500">
              Awaiting classified flow events...
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.traffic_trends}>
                  <defs>
                    <linearGradient id="benignGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#00D4FF" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#00D4FF" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="malGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#EF4444" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#EF4444" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E2D4A" />
                  <XAxis dataKey="time" stroke="#64748B" fontSize={11} />
                  <YAxis stroke="#64748B" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A", borderRadius: 8 }} />
                  <Area type="monotone" dataKey="benign" stroke="#00D4FF" fill="url(#benignGrad)" name="Benign" />
                  <Area type="monotone" dataKey="malicious" stroke="#EF4444" fill="url(#malGrad)" name="Malicious" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="lg:col-span-5 soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-4">Attack Category Distribution</h2>
          {data.attack_distribution.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-xs text-slate-500">
              No predictions recorded yet.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.attack_distribution.slice(0, 8)} layout="vertical" margin={{ left: 24 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E2D4A" />
                  <XAxis type="number" stroke="#64748B" fontSize={11} />
                  <YAxis dataKey="category" type="category" stroke="#CBD5E1" fontSize={11} width={110} />
                  <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A", borderRadius: 8 }} />
                  <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                    {data.attack_distribution.slice(0, 8).map((_, idx) => (
                      <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-4">Threat Severity Distribution</h2>
          {data.severity_distribution.length === 0 ? (
            <div className="h-52 flex items-center justify-center text-xs text-slate-500">No alerts generated yet.</div>
          ) : (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.severity_distribution}
                    dataKey="count"
                    nameKey="severity"
                    innerRadius={45}
                    outerRadius={78}
                    paddingAngle={3}
                  >
                    {data.severity_distribution.map((entry, idx) => (
                      <Cell
                        key={entry.severity}
                        fill={
                          entry.severity === "CRITICAL"
                            ? "#EF4444"
                            : entry.severity === "HIGH"
                            ? "#F59E0B"
                            : entry.severity === "MEDIUM"
                            ? "#00D4FF"
                            : COLORS[idx % COLORS.length]
                        }
                      />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A", borderRadius: 8 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-4">Protocol Distribution</h2>
          {data.protocol_distribution.length === 0 ? (
            <div className="h-52 flex items-center justify-center text-xs text-slate-500">No flow protocols logged.</div>
          ) : (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.protocol_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E2D4A" />
                  <XAxis dataKey="protocol" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A", borderRadius: 8 }} />
                  <Bar dataKey="count" fill="#7C5CFF" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="soc-panel rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-4">Top Suspicious Sources</h2>
          {data.top_suspicious_sources.length === 0 ? (
            <div className="h-52 flex items-center justify-center text-xs text-slate-500">
              No suspicious source IPs recorded yet.
            </div>
          ) : (
            <div className="space-y-2.5 max-h-52 overflow-y-auto pr-1">
              {data.top_suspicious_sources.map((src) => (
                <div
                  key={src.source_ip}
                  className="flex items-center justify-between p-2.5 rounded-lg bg-[#070B14]/70 border border-[#1E2D4A]"
                >
                  <div>
                    <div className="font-mono text-xs text-white">{src.source_ip}</div>
                    <div className="text-[11px] text-slate-400">
                      Mean confidence: {(src.avg_confidence * 100).toFixed(1)}%
                    </div>
                  </div>
                  <span className="px-2.5 py-1 rounded-md bg-[#EF4444]/15 text-[#EF4444] text-xs font-mono font-semibold">
                    {src.malicious_flows} flows
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Bottom Tables */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="soc-panel rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white">Recent Security Alerts</h2>
            <button onClick={() => navigate("/alerts")} className="text-xs text-[#00D4FF] hover:underline">
              View All
            </button>
          </div>
          {data.recent_alerts.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">No security alerts recorded yet.</p>
          ) : (
            <div className="space-y-2.5">
              {data.recent_alerts.map((a) => (
                <div
                  key={a.alert_id}
                  className="flex items-center justify-between p-3 rounded-lg bg-[#070B14]/65 border border-[#1E2D4A]"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-slate-400">{a.alert_id}</span>
                      <span className="text-xs font-semibold text-white truncate">{a.attack_category}</span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5 font-mono">
                      {a.source_ip || "N/A"} → {a.destination_ip || "N/A"}
                    </div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded border text-[10px] font-bold ${
                      SEVERITY_BADGE[a.severity] || SEVERITY_BADGE.INFO
                    }`}
                  >
                    {a.severity}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="soc-panel rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white">Recent Attack Progression Cases</h2>
            <button onClick={() => navigate("/progression")} className="text-xs text-[#00D4FF] hover:underline">
              Inspect Timelines
            </button>
          </div>
          {data.recent_progression_cases.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">No progression cases correlated yet.</p>
          ) : (
            <div className="space-y-2.5">
              {data.recent_progression_cases.map((c) => (
                <div
                  key={c.case_id}
                  onClick={() => navigate("/progression")}
                  className="cursor-pointer flex items-center justify-between p-3 rounded-lg bg-[#070B14]/65 border border-[#1E2D4A] hover:border-[#7C5CFF]/50 transition-colors"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-[#7C5CFF]">{c.case_id}</span>
                      <span className="text-xs font-medium text-white truncate">{c.correlation_key}</span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      Stages: {c.attack_stages.join(" → ")} ({c.event_count} events)
                    </div>
                  </div>
                  <span className="text-xs font-mono font-bold text-[#F59E0B]">
                    {(c.risk_score * 100).toFixed(0)}% risk
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
