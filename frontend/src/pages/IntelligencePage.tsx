import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink, RefreshCw, Search, ShieldAlert } from "lucide-react";
import { api } from "../services/api";

export const IntelligencePage: React.FC = () => {
  const [mitreQuery, setMitreQuery] = useState("");
  const [capecQuery, setCapecQuery] = useState("");
  const [cveInput, setCveInput] = useState("CVE-2014-0160");
  const [cveQueryMode, setCveQueryMode] = useState<"id" | "keyword">("id");
  const [cveTrigger, setCveTrigger] = useState<{ cveId?: string; keyword?: string }>({ cveId: "CVE-2014-0160" });
  const [syncLive, setSyncLive] = useState(false);

  const mitreQ = useQuery({
    queryKey: ["intel-mitre", mitreQuery, syncLive],
    queryFn: () => api.mitre(mitreQuery || undefined, undefined, syncLive),
  });

  const capecQ = useQuery({
    queryKey: ["intel-capec", capecQuery],
    queryFn: () => api.capec(capecQuery || undefined),
  });

  const cveQ = useQuery({
    queryKey: ["intel-cve", cveTrigger],
    queryFn: () => api.cve(cveTrigger.cveId, cveTrigger.keyword),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight">Threat Intelligence Integration</h1>
        <p className="text-sm text-slate-400">
          Public MITRE ATT&CK, CAPEC, and NVD/CVE intelligence with caching, rate limiting, and offline resilience.
        </p>
      </div>

      {/* MITRE ATT&CK Section */}
      <div className="soc-panel rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-[#00D4FF]" /> MITRE ATT&CK Techniques
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">{mitreQ.data?.message || "Loading catalog..."}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
              <input
                value={mitreQuery}
                onChange={(e) => setMitreQuery(e.target.value)}
                placeholder="Filter technique ID, tactic, label..."
                className="pl-8 pr-3 py-1.5 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white focus:border-[#00D4FF] outline-none"
              />
            </div>
            <button
              onClick={() => setSyncLive(true)}
              className="px-3 py-1.5 rounded-lg bg-[#111B2E] border border-[#1E2D4A] hover:border-[#00D4FF]/50 text-xs text-[#00D4FF] flex items-center gap-1.5"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Sync Official STIX
            </button>
          </div>
        </div>

        <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-3 max-h-96 overflow-y-auto pr-1">
          {(mitreQ.data?.items || []).slice(0, 30).map((t: any) => (
            <div key={t.technique_id} className="p-3.5 rounded-xl bg-[#070B14]/75 border border-[#1E2D4A] space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold text-[#00D4FF]">{t.technique_id}</span>
                <span className="px-2 py-0.5 rounded bg-[#7C5CFF]/15 text-[#C4B5FD] text-[10px]">{t.tactic}</span>
              </div>
              <div className="text-sm font-semibold text-white">{t.name}</div>
              <p className="text-xs text-slate-400 line-clamp-3">{t.description}</p>
              <a
                href={t.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-[11px] text-[#00D4FF] hover:underline"
              >
                attack.mitre.org <ExternalLink className="w-3 h-3" />
              </a>
            </div>
          ))}
        </div>
      </div>

      {/* CAPEC & NVD Side-by-Side */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="soc-panel rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-white">CAPEC Attack Patterns</h2>
              <p className="text-xs text-slate-400">{capecQ.data?.message}</p>
            </div>
            <input
              value={capecQuery}
              onChange={(e) => setCapecQuery(e.target.value)}
              placeholder="Search CAPEC..."
              className="px-3 py-1.5 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
            />
          </div>
          <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
            {(capecQ.data?.items || []).map((c: any) => (
              <div key={c.capec_id} className="p-3 rounded-xl bg-[#070B14]/75 border border-[#1E2D4A] space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-[#7C5CFF]">{c.capec_id}</span>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-[#111B2E] text-slate-300">
                    Severity: {c.severity}
                  </span>
                </div>
                <div className="text-sm font-semibold text-white">{c.name}</div>
                <p className="text-xs text-slate-400">{c.description}</p>
                <a
                  href={c.url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-[11px] text-[#00D4FF] hover:underline"
                >
                  capec.mitre.org <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            ))}
          </div>
        </div>

        {/* NVD / CVE Lookup */}
        <div className="soc-panel rounded-xl p-5 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-white">CVE / NVD Vulnerability Lookup</h2>
            <p className="text-xs text-slate-400">
              Queries official NVD 2.0 API only when explicitly invoked; never attributes random CVEs automatically.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <select
              value={cveQueryMode}
              onChange={(e) => setCveQueryMode(e.target.value as "id" | "keyword")}
              className="px-2.5 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
            >
              <option value="id">CVE ID</option>
              <option value="keyword">Keyword</option>
            </select>
            <input
              value={cveInput}
              onChange={(e) => setCveInput(e.target.value)}
              placeholder={cveQueryMode === "id" ? "e.g. CVE-2014-0160" : "e.g. OpenSSH"}
              className="flex-1 px-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs text-white"
            />
            <button
              onClick={() =>
                setCveTrigger(
                  cveQueryMode === "id" ? { cveId: cveInput.trim() } : { keyword: cveInput.trim() }
                )
              }
              className="px-4 py-2 rounded-lg bg-[#00D4FF] text-[#070B14] text-xs font-bold"
            >
              Query NVD
            </button>
          </div>

          {cveQ.isFetching ? (
            <div className="py-8 text-center text-xs text-slate-400">Querying NVD API...</div>
          ) : (
            <div className="space-y-3">
              {cveQ.data && (
                <div
                  className={`p-2.5 rounded-lg text-xs border ${
                    cveQ.data.source_status === "unavailable"
                      ? "bg-[#F59E0B]/10 border-[#F59E0B]/40 text-[#F59E0B]"
                      : "bg-[#070B14] border-[#1E2D4A] text-slate-300"
                  }`}
                >
                  {cveQ.data.message}
                </div>
              )}
              <div className="space-y-2.5 max-h-64 overflow-y-auto">
                {(cveQ.data?.items || []).map((v: any) => (
                  <div key={v.cve_id} className="p-3 rounded-xl bg-[#070B14]/75 border border-[#1E2D4A] space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-[#00D4FF]">{v.cve_id}</span>
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-[#EF4444]/15 text-[#EF4444]">
                        CVSS {v.cvss_score ?? "N/A"} ({v.severity})
                      </span>
                    </div>
                    <p className="text-xs text-slate-300">{v.description}</p>
                    <a
                      href={v.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] text-[#00D4FF] hover:underline"
                    >
                      nvd.nist.gov <ExternalLink className="w-3 h-3" />
                    </a>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
