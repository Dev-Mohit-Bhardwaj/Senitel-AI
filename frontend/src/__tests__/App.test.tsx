import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import App from "../App";

// Mock Three.js WebGL canvases for jsdom
vi.mock("../visualizations/HeroNetworkScene", () => ({
  HeroNetworkScene: () => <div data-testid="hero-3d-mock">3D Hero Scene</div>,
}));
vi.mock("../visualizations/NetworkTopology3D", () => ({
  NetworkTopology3D: () => <div data-testid="topology-3d-mock">3D Topology</div>,
}));
vi.mock("../components/PlotlyChart", () => ({
  PlotlyChart: () => <div data-testid="plotly-mock">Plotly Chart</div>,
}));

function renderApp(route = "/") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[route]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("SENTINEL AI Frontend Interactions", () => {
  beforeEach(() => {
    globalThis.fetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      let body: any = {};
      if (url.includes("/api/health")) {
        body = { status: "healthy", app: "SENTINEL AI", version: "1.0.0", environment: "test", database_connected: true, model_loaded: true, model_version: "vTest", simulation_state: "STOPPED" };
      } else if (url.includes("/api/simulation/status")) {
        body = { state: "STOPPED", data_mode: "SIMULATED_DATA_REPLAY", playback_speed: 1, processed_events: 0, total_events: 0, malicious_events: 0, progress_percent: 0, available_datasets: [] };
      } else if (url.includes("/api/dashboard/overview")) {
        body = { kpis: { total_flows: 120, benign_traffic: 95, malicious_flows: 25, active_alerts: 4, critical_threats: 1, progression_cases: 2 }, attack_distribution: [{ category: "DDoS", count: 25 }], severity_distribution: [{ severity: "CRITICAL", count: 1 }], protocol_distribution: [{ protocol: "TCP (6)", count: 120 }], top_suspicious_sources: [], traffic_trends: [], recent_alerts: [], recent_progression_cases: [] };
      } else if (url.includes("/api/alerts")) {
        body = { total: 1, page: 1, page_size: 15, items: [{ alert_id: "ALT-1001", flow_id: "F-1", attack_category: "DDoS", confidence: 0.96, severity: "CRITICAL", status: "NEW", source_ip: "172.16.0.1", destination_ip: "192.168.10.50", traffic_source: "SIMULATED_DATA_REPLAY", created_at: "2026-11-26T10:00:00Z", updated_at: "2026-11-26T10:00:00Z" }] };
      } else if (url.includes("/api/progression")) {
        body = { count: 1, items: [{ case_id: "PROG-ABC", correlation_key: "pair:172.16.0.1->192.168.10.50", correlation_type: "SOURCE_DESTINATION_PAIR", status: "HIGH_RISK_PROGRESSION", risk_score: 0.85, event_count: 3, mean_confidence: 0.92, window_span_seconds: 40, source_ips: ["172.16.0.1"], destination_ips: ["192.168.10.50"], attack_stages: ["RECONNAISSANCE", "IMPACT_DOS"], attack_categories: ["PortScan", "DDoS"], matched_transitions: [], evidence: ["Correlated events"], timeline: [], disclaimer: "Correlated evidence." }] };
      }
      return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
    }) as any;
  });

  it("renders landing page and navigates to command center", async () => {
    renderApp("/");
    expect(screen.getByRole("heading", { name: "SENTINEL AI" })).toBeInTheDocument();
    expect(screen.getByText("LAUNCH COMMAND CENTER")).toBeInTheDocument();
    fireEvent.click(screen.getByText("LAUNCH COMMAND CENTER"));
    await waitFor(() => {
      expect(screen.getByText("SOC Command Center")).toBeInTheDocument();
    });
  });

  it("loads alerts table with filter controls and CSV export link", async () => {
    renderApp("/alerts");
    await waitFor(() => {
      expect(screen.getByText("ALT-1001")).toBeInTheDocument();
    });
    expect(screen.getByText("Export CSV")).toBeInTheDocument();
  });

  it("renders progression case evidence and timeline view", async () => {
    renderApp("/progression");
    await waitFor(() => {
      expect(screen.getAllByText("PROG-ABC").length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByText("Correlated events")).toBeInTheDocument();
  });

  it("toggles sound controls on settings page", async () => {
    renderApp("/settings");
    const btn = await screen.findByText(/Sound Enabled|Muted/);
    const before = btn.textContent;
    fireEvent.click(btn);
    expect(btn.textContent).not.toBe(before);
  });
});
