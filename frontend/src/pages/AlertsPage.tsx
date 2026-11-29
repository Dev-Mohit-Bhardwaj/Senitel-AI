import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Search, X } from "lucide-react";
import { api, SecurityAlert } from "../services/api";
import { soundManager } from "../sounds/soundManager";

const SEV_COLOR: Record<string, string> = {
  CRITICAL: "bg-[#EF4444]/15 text-[#EF4444] border-[#EF4444]/40",
  HIGH: "bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40",
  MEDIUM: "bg-[#00D4FF]/15 text-[#00D4FF] border-[#00D4FF]/40",
  LOW: "bg-[#22C55E]/15 text-[#22C55E] border-[#22C55E]/40",
  INFO: "bg-slate-600/20 text-slate-300 border-slate-600/40",
};

export const AlertsPage: React.FC = () => {
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [severity, setSeverity] = useState("ALL");
  const [status, setStatus] = useState("ALL");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [selectedAlert, setSelectedAlert] = useState<SecurityAlert | null>(null);
  const [notesDraft, setNotesDraft] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["alerts", page, severity, status, search, sortBy],
    queryFn: () =>
      api.listAlerts({
        page,
        page_size: 15,
        severity: severity !== "ALL" ? severity : undefined,
        status: status !== "ALL" ? status : undefined,
        search: search || undefined,
        sort_by: sortBy,
        sort_dir: "desc",
      }),
    refetchInterval: 8000,
  });

  const updateMut = useMutation({
    mutationFn: ({ alertId, newStatus, notes }: { alertId: string; newStatus: string; notes?: string }) =>
      api.updateAlert(alertId, { status: newStatus, notes }),
    onSuccess: (updated) => {
      setSelectedAlert(updated);
      soundManager.play("success", 500);
      qc.invalidateQueries({ queryKey: ["alerts"] });
      qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    },
  });

  const exportUrl = `/api/alerts/export?severity=${encodeURIComponent(severity)}&status=${encodeURIComponent(
    status
  )}&search=${encodeURIComponent(search)}`;

  const totalPages = Math.max(1, Math.ceil((data?.total || 0) / 15));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Security Alert Center</h1>
          <p className="text-sm text-slate-400">
            Deduplicated security alerts enriched with MITRE ATT&CK, CAPEC, and progression links.
          </p>
        </div>

        <a
          href={exportUrl}
          className="px-4 py-2 rounded-xl bg-[#111B2E] border border-[#1E2D4A] hover:border-[#00D4FF]/50 text-xs font-semibold text-[#00D4FF] flex items-center gap-2"
        >
          <Download className="w-4 h-4" /> Export CSV
        </a>
      </div>

      {/* Filter Bar */}
      <div className="soc-panel rounded-xl p-4 grid md:grid-cols-12 gap-3">
        <div className="md:col-span-5 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search alert ID, category, source/dest IP, flow ID..."
            className="w-full pl-9 pr-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
          />
        </div>
        <div className="md:col-span-2">
          <select
            value={severity}
            onChange={(e) => {
              setSeverity(e.target.value);
              setPage(1);
            }}
            className="w-full px-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
          >
            <option value="ALL">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
        </div>
        <div className="md:col-span-3">
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="w-full px-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
          >
            <option value="ALL">All Statuses</option>
            <option value="NEW">NEW</option>
            <option value="INVESTIGATING">INVESTIGATING</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="FALSE_POSITIVE">FALSE_POSITIVE</option>
          </select>
        </div>
        <div className="md:col-span-2">
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="w-full px-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
          >
            <option value="created_at">Sort: Time</option>
            <option value="severity">Sort: Severity</option>
            <option value="confidence">Sort: Confidence</option>
            <option value="attack_category">Sort: Category</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="soc-panel rounded-xl p-5">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-[#1E2D4A]">
              <tr>
                <th className="py-2.5 pr-4">Alert ID</th>
                <th className="py-2.5 pr-4">Time</th>
                <th className="py-2.5 pr-4">Category</th>
                <th className="py-2.5 pr-4">Severity</th>
                <th className="py-2.5 pr-4">Confidence</th>
                <th className="py-2.5 pr-4">Source</th>
                <th className="py-2.5 pr-4">Destination</th>
                <th className="py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E2D4A]/60">
              {isLoading ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-500">
                    Loading security alerts...
                  </td>
                </tr>
              ) : (data?.items || []).length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-500">
                    No matching alerts found.
                  </td>
                </tr>
              ) : (
                data!.items.map((a) => (
                  <tr
                    key={a.alert_id}
                    onClick={() => {
                      setSelectedAlert(a);
                      setNotesDraft(a.notes || "");
                    }}
                    className="cursor-pointer hover:bg-[#111B2E]/60 transition-colors"
                  >
                    <td className="py-3 pr-4 font-mono text-[#00D4FF]">{a.alert_id}</td>
                    <td className="py-3 pr-4 font-mono text-slate-400">{a.event_timestamp || a.created_at}</td>
                    <td className="py-3 pr-4 font-semibold text-white">{a.attack_category}</td>
                    <td className="py-3 pr-4">
                      <span className={`px-2 py-0.5 rounded border text-[10px] font-bold ${SEV_COLOR[a.severity] || ""}`}>
                        {a.severity}
                      </span>
                    </td>
                    <td className="py-3 pr-4 font-mono">{(a.confidence * 100).toFixed(1)}%</td>
                    <td className="py-3 pr-4 font-mono text-slate-300">{a.source_ip || "N/A"}</td>
                    <td className="py-3 pr-4 font-mono text-slate-300">{a.destination_ip || "N/A"}</td>
                    <td className="py-3 font-medium text-slate-200">{a.status}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="flex items-center justify-between pt-4 mt-4 border-t border-[#1E2D4A] text-xs text-slate-400">
          <span>
            Showing page {page} of {totalPages} ({data?.total || 0} total alerts)
          </span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="px-3 py-1 rounded bg-[#070B14] border border-[#1E2D4A] disabled:opacity-40"
            >
              Prev
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="px-3 py-1 rounded bg-[#070B14] border border-[#1E2D4A] disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Alert Detail Drawer */}
      {selectedAlert && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/50">
          <div className="w-full max-w-lg bg-[#0B1220] border-l border-[#1E2D4A] h-full p-6 overflow-y-auto space-y-5">
            <div className="flex items-center justify-between border-b border-[#1E2D4A] pb-4">
              <div>
                <div className="font-mono text-xs text-[#00D4FF]">{selectedAlert.alert_id}</div>
                <h2 className="text-lg font-bold text-white">{selectedAlert.attack_category}</h2>
              </div>
              <button
                onClick={() => setSelectedAlert(null)}
                className="p-1.5 rounded-lg bg-[#111B2E] text-slate-400 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A]">
                <span className="text-slate-400 block">Source Endpoint</span>
                <span className="font-mono text-white">{selectedAlert.source_ip || "Unknown"}</span>
              </div>
              <div className="p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A]">
                <span className="text-slate-400 block">Destination Endpoint</span>
                <span className="font-mono text-white">
                  {selectedAlert.destination_ip || "Unknown"}:{selectedAlert.destination_port ?? "*"}
                </span>
              </div>
              <div className="p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A]">
                <span className="text-slate-400 block">Flow ID</span>
                <span className="font-mono text-white">{selectedAlert.flow_id}</span>
              </div>
              <div className="p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A]">
                <span className="text-slate-400 block">Progression Case</span>
                <span className="font-mono text-[#7C5CFF]">{selectedAlert.progression_case_id || "None"}</span>
              </div>
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-semibold text-slate-300">Analyst Notes</label>
              <textarea
                value={notesDraft}
                onChange={(e) => setNotesDraft(e.target.value)}
                rows={3}
                className="w-full p-2.5 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
                placeholder="Add triage findings..."
              />
              <div className="flex flex-wrap gap-2 pt-1">
                {["NEW", "INVESTIGATING", "RESOLVED", "FALSE_POSITIVE"].map((st) => (
                  <button
                    key={st}
                    onClick={() =>
                      updateMut.mutate({
                        alertId: selectedAlert.alert_id,
                        newStatus: st,
                        notes: notesDraft,
                      })
                    }
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
                      selectedAlert.status === st
                        ? "bg-[#00D4FF] text-[#070B14] border-[#00D4FF]"
                        : "bg-[#111B2E] text-slate-200 border-[#1E2D4A]"
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>

            {selectedAlert.threat_intelligence?.mitre_techniques &&
              selectedAlert.threat_intelligence.mitre_techniques.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Threat Intelligence References
                  </h3>
                  {selectedAlert.threat_intelligence.mitre_techniques.map((m) => (
                    <div key={m.technique_id} className="p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs">
                      <div className="font-semibold text-[#00D4FF]">
                        {m.technique_id} — {m.name} ({m.tactic})
                      </div>
                      <p className="text-slate-400 mt-1">{m.evidence}</p>
                    </div>
                  ))}
                </div>
              )}
          </div>
        </div>
      )}
    </div>
  );
};
