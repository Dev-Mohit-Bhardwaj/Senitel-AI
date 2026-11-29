export interface HealthStatus {
  status: string;
  app: string;
  version: string;
  environment: string;
  database_connected: boolean;
  model_loaded: boolean;
  model_version?: string | null;
  simulation_state: string;
}

export interface DashboardOverview {
  kpis: {
    total_flows: number;
    benign_traffic: number;
    malicious_flows: number;
    active_alerts: number;
    critical_threats: number;
    progression_cases: number;
  };
  attack_distribution: { category: string; count: number }[];
  severity_distribution: { severity: string; count: number }[];
  protocol_distribution: { protocol: string; count: number }[];
  top_suspicious_sources: { source_ip: string; malicious_flows: number; avg_confidence: number }[];
  traffic_trends: { time: string; benign: number; malicious: number; total: number }[];
  recent_alerts: SecurityAlert[];
  recent_progression_cases: ProgressionCase[];
}

export interface SecurityAlert {
  alert_id: string;
  flow_id: string;
  attack_category: string;
  confidence: number;
  severity: "INFO" | "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | string;
  status: "NEW" | "INVESTIGATING" | "RESOLVED" | "FALSE_POSITIVE" | string;
  source_ip?: string | null;
  destination_ip?: string | null;
  source_port?: number | null;
  destination_port?: number | null;
  protocol?: string | null;
  progression_case_id?: string | null;
  threat_intelligence?: {
    mitre_techniques?: { technique_id: string; name: string; tactic: string; url: string; mapping_confidence: number; evidence: string }[];
    capec_patterns?: { capec_id: string; name: string; severity: string; url: string }[];
    cve_note?: string;
  };
  notes?: string | null;
  traffic_source: string;
  event_timestamp?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProgressionCase {
  case_id: string;
  correlation_key: string;
  correlation_type: string;
  status: "NORMAL" | "SUSPICIOUS" | "POTENTIAL_PROGRESSION" | "HIGH_RISK_PROGRESSION" | string;
  risk_score: number;
  event_count: number;
  mean_confidence: number;
  window_span_seconds: number;
  first_seen?: string | null;
  last_seen?: string | null;
  source_ips: string[];
  destination_ips: string[];
  attack_stages: string[];
  attack_categories: string[];
  matched_transitions: { from_stage: string; to_stage: string; rule_name: string; description: string; weight: number }[];
  evidence: string[];
  disclaimer: string;
  timeline: {
    step: number;
    event_id: string;
    flow_id: string;
    timestamp?: string | null;
    prediction: string;
    stage: string;
    confidence: number;
    source_ip?: string | null;
    destination_ip?: string | null;
    destination_port?: number | null;
    protocol?: string | null;
    gap_from_previous_sec?: number | null;
  }[];
}

export interface SimulationStatus {
  session_id?: string | null;
  state: "STOPPED" | "RUNNING" | "PAUSED" | "COMPLETED" | string;
  data_mode: string;
  dataset_name?: string | null;
  playback_speed: number;
  processed_events: number;
  total_events: number;
  malicious_events: number;
  progress_percent: number;
  available_datasets?: { name: string; path: string; size_mb: number; source_type: string }[];
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail ?? errBody);
    } catch {
      detail = await res.text();
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => requestJson<HealthStatus>("/api/health"),
  dashboardOverview: () => requestJson<DashboardOverview>("/api/dashboard/overview"),

  // Datasets
  listDatasets: () => requestJson<any>("/api/datasets"),
  extractDataset: (datasetId: string) =>
    requestJson<any>(`/api/datasets/extract?dataset_id=${encodeURIComponent(datasetId)}`, { method: "POST" }),
  inspectDataset: (datasetId: string, sampleRows = 25000) =>
    requestJson<any>(`/api/datasets/inspect?dataset_id=${encodeURIComponent(datasetId)}&sample_rows=${sampleRows}`),
  compatibilityReport: (sourceId = "cicids2017", targetId = "cicids2018") =>
    requestJson<any>(`/api/datasets/compatibility?source_id=${sourceId}&target_id=${targetId}`),
  uploadDataset: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestJson<any>("/api/datasets/upload", { method: "POST", body: fd });
  },
  validateDataset: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestJson<any>("/api/datasets/validate", { method: "POST", body: fd });
  },
  startTraining: (sampleTotal = 160000, imbalanceStrategy = "smote") =>
    requestJson<any>(
      `/api/datasets/train?sample_total=${sampleTotal}&imbalance_strategy=${encodeURIComponent(imbalanceStrategy)}`,
      { method: "POST" }
    ),
  trainingStatus: () => requestJson<any>("/api/datasets/training-status"),

  // Prediction
  predictSingle: (payload: Record<string, any>) =>
    requestJson<any>("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  predictBatch: (file: File, maxRows = 300) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestJson<any>(`/api/predict/batch?max_rows=${maxRows}`, { method: "POST", body: fd });
  },
  predictionHistory: (limit = 50, status?: string) =>
    requestJson<any>(`/api/predictions/history?limit=${limit}${status ? `&status=${encodeURIComponent(status)}` : ""}`),

  // Simulation
  simulationStatus: () => requestJson<SimulationStatus>("/api/simulation/status"),
  startSimulation: (payload: { dataset_path?: string; playback_speed: number; max_events: number }) =>
    requestJson<SimulationStatus>("/api/simulation/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  pauseSimulation: () => requestJson<SimulationStatus>("/api/simulation/pause", { method: "POST" }),
  resumeSimulation: () => requestJson<SimulationStatus>("/api/simulation/resume", { method: "POST" }),
  stopSimulation: () => requestJson<SimulationStatus>("/api/simulation/stop", { method: "POST" }),
  resetSimulation: () => requestJson<SimulationStatus>("/api/simulation/reset", { method: "POST" }),
  setSimulationSpeed: (speed: number) =>
    requestJson<SimulationStatus>("/api/simulation/speed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ playback_speed: speed }),
    }),

  // Alerts
  listAlerts: (params: Record<string, string | number | undefined>) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") q.set(k, String(v));
    });
    return requestJson<{ total: number; page: number; page_size: number; items: SecurityAlert[] }>(
      `/api/alerts?${q.toString()}`
    );
  },
  updateAlert: (alertId: string, payload: { status: string; notes?: string }) =>
    requestJson<SecurityAlert>(`/api/alerts/${encodeURIComponent(alertId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  // Progression
  listProgression: (status?: string) =>
    requestJson<{ count: number; items: ProgressionCase[] }>(
      `/api/progression${status && status !== "ALL" ? `?status=${encodeURIComponent(status)}` : ""}`
    ),
  getProgressionCase: (caseId: string) => requestJson<ProgressionCase>(`/api/progression/${encodeURIComponent(caseId)}`),

  // Intelligence
  mitre: (query?: string, tactic?: string, syncLive = false) => {
    const q = new URLSearchParams();
    if (query) q.set("query", query);
    if (tactic) q.set("tactic", tactic);
    if (syncLive) q.set("sync_live", "true");
    return requestJson<any>(`/api/intelligence/mitre?${q.toString()}`);
  },
  capec: (query?: string, severity?: string) => {
    const q = new URLSearchParams();
    if (query) q.set("query", query);
    if (severity) q.set("severity", severity);
    return requestJson<any>(`/api/intelligence/capec?${q.toString()}`);
  },
  cve: (cveId?: string, keyword?: string) => {
    const q = new URLSearchParams();
    if (cveId) q.set("cve_id", cveId);
    if (keyword) q.set("keyword", keyword);
    return requestJson<any>(`/api/intelligence/cve?${q.toString()}`);
  },

  // Models
  modelPerformance: () => requestJson<any>("/api/model/performance"),
  modelComparison: () => requestJson<any>("/api/model/comparison"),
};

export function getMonitorWebSocketUrl(): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/monitor`;
}
