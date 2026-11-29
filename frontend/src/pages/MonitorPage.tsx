import React, { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Pause, Play, Radio, RotateCcw, Square } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import { useAppContext } from "../contexts/AppContext";
import { NetworkTopology3D, TopologyNodeMeta } from "../visualizations/NetworkTopology3D";
import { soundManager } from "../sounds/soundManager";

const SPEEDS = [0.5, 1, 2, 5, 10];

export const MonitorPage: React.FC = () => {
  const { simulation, liveEvents, wsConnected, defaultSpeed } = useAppContext();
  const [selectedDataset, setSelectedDataset] = useState<string>("");
  const [speed, setSpeed] = useState<number>(defaultSpeed || 1);
  const [maxEvents, setMaxEvents] = useState<number>(400);
  const [selectedNode, setSelectedNode] = useState<TopologyNodeMeta | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const { data: simStatusQuery, refetch } = useQuery({
    queryKey: ["sim-status"],
    queryFn: api.simulationStatus,
    refetchInterval: 5000,
  });

  const activeSim = simulation || simStatusQuery;
  const datasets = simStatusQuery?.available_datasets || [];

  const startMut = useMutation({
    mutationFn: () =>
      api.startSimulation({
        dataset_path: selectedDataset || undefined,
        playback_speed: speed,
        max_events: maxEvents,
      }),
    onSuccess: () => {
      setActionError(null);
      soundManager.play("success", 800);
      refetch();
    },
    onError: (err: Error) => setActionError(err.message),
  });

  const pauseMut = useMutation({
    mutationFn: api.pauseSimulation,
    onSuccess: () => refetch(),
  });
  const resumeMut = useMutation({
    mutationFn: api.resumeSimulation,
    onSuccess: () => refetch(),
  });
  const stopMut = useMutation({
    mutationFn: api.stopSimulation,
    onSuccess: () => refetch(),
  });
  const resetMut = useMutation({
    mutationFn: api.resetSimulation,
    onSuccess: () => {
      setSelectedNode(null);
      refetch();
    },
  });
  const speedMut = useMutation({
    mutationFn: (s: number) => api.setSimulationSpeed(s),
    onSuccess: () => refetch(),
  });

  const protocolStats = useMemo(() => {
    const counts: Record<string, number> = {};
    liveEvents.forEach((ev) => {
      const p = ev.protocol === "6" ? "TCP" : ev.protocol === "17" ? "UDP" : ev.protocol === "1" ? "ICMP" : ev.protocol || "Other";
      counts[p] = (counts[p] || 0) + 1;
    });
    return Object.entries(counts).map(([protocol, count]) => ({ protocol, count }));
  }, [liveEvents]);

  const throughputStats = useMemo(() => {
    const recent = liveEvents.slice(0, 24).reverse();
    return recent.map((ev, idx) => ({
      seq: idx + 1,
      benign: ev.status === "BENIGN" ? 1 : 0,
      malicious: ev.status === "MALICIOUS" ? 1 : 0,
      confidence: Math.round(ev.confidence * 100),
    }));
  }, [liveEvents]);

  const state = activeSim?.state || "STOPPED";

  return (
    <div className="space-y-6">
      {/* Persistent Simulation Indicator Banner */}
      <div className="soc-panel rounded-xl p-4 border-[#7C5CFF]/40 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-[#7C5CFF]/15 border border-[#7C5CFF]/40 flex items-center justify-center">
            <Radio className={`w-5 h-5 text-[#7C5CFF] ${state === "RUNNING" ? "animate-pulse" : ""}`} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 rounded bg-[#7C5CFF]/20 border border-[#7C5CFF]/40 text-[#C4B5FD] text-[10px] font-bold tracking-wider uppercase">
                SIMULATED DATA REPLAY
              </span>
              <span className="text-xs text-slate-300 font-medium">
                {activeSim?.dataset_name || "Authentic Dataset Chronological Replay"}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              Replays authentic recorded network flows chronologically through the trained ML classifier. Not live NIC packet capture.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-4 text-xs font-mono">
          <span className={wsConnected ? "text-[#22C55E]" : "text-[#F59E0B]"}>
            WS: {wsConnected ? "CONNECTED" : "RECONNECTING"}
          </span>
          <span className="text-slate-300">
            Progress: {activeSim?.processed_events || 0} / {activeSim?.total_events || 0} ({activeSim?.progress_percent || 0}%)
          </span>
        </div>
      </div>

      {/* Controls */}
      <div className="soc-panel rounded-xl p-4 space-y-4">
        <div className="grid md:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-4">
            <label className="block text-xs text-slate-400 mb-1.5">Dataset Selection</label>
            <select
              value={selectedDataset}
              onChange={(e) => setSelectedDataset(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-sm text-white focus:border-[#00D4FF] outline-none"
            >
              <option value="">Default Authentic CICIDS2017 Replay Sample</option>
              {datasets.map((d) => (
                <option key={d.path} value={d.path}>
                  {d.name} ({d.size_mb} MB)
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs text-slate-400 mb-1.5">Max Replay Events</label>
            <input
              type="number"
              min={20}
              max={5000}
              value={maxEvents}
              onChange={(e) => setMaxEvents(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-sm text-white"
            />
          </div>

          <div className="md:col-span-3">
            <label className="block text-xs text-slate-400 mb-1.5">Playback Speed</label>
            <div className="flex gap-1.5">
              {SPEEDS.map((s) => (
                <button
                  key={s}
                  onClick={() => {
                    setSpeed(s);
                    if (state === "RUNNING" || state === "PAUSED") speedMut.mutate(s);
                  }}
                  className={`flex-1 py-2 rounded-lg text-xs font-mono font-semibold border transition-all ${
                    speed === s
                      ? "bg-[#00D4FF]/20 border-[#00D4FF] text-[#00D4FF]"
                      : "bg-[#070B14] border-[#1E2D4A] text-slate-400 hover:text-white"
                  }`}
                >
                  {s}x
                </button>
              ))}
            </div>
          </div>

          <div className="md:col-span-3 flex flex-wrap gap-2">
            <button
              onClick={() => startMut.mutate()}
              disabled={startMut.isPending}
              className="flex-1 px-3 py-2 rounded-lg bg-[#00D4FF] hover:bg-[#38BDF8] text-[#070B14] text-xs font-bold flex items-center justify-center gap-1.5"
            >
              <Play className="w-3.5 h-3.5" />
              START SIMULATION
            </button>
            {state === "RUNNING" ? (
              <button
                onClick={() => pauseMut.mutate()}
                className="px-3 py-2 rounded-lg bg-[#F59E0B]/15 border border-[#F59E0B]/40 text-[#F59E0B] text-xs font-semibold flex items-center gap-1"
              >
                <Pause className="w-3.5 h-3.5" /> PAUSE
              </button>
            ) : state === "PAUSED" ? (
              <button
                onClick={() => resumeMut.mutate()}
                className="px-3 py-2 rounded-lg bg-[#22C55E]/15 border border-[#22C55E]/40 text-[#22C55E] text-xs font-semibold flex items-center gap-1"
              >
                <Play className="w-3.5 h-3.5" /> RESUME
              </button>
            ) : null}
            <button
              onClick={() => stopMut.mutate()}
              className="px-3 py-2 rounded-lg bg-[#EF4444]/15 border border-[#EF4444]/40 text-[#EF4444] text-xs font-semibold flex items-center gap-1"
            >
              <Square className="w-3.5 h-3.5" /> STOP
            </button>
            <button
              onClick={() => resetMut.mutate()}
              className="px-3 py-2 rounded-lg bg-[#111B2E] border border-[#1E2D4A] text-slate-300 hover:text-white text-xs font-semibold flex items-center gap-1"
            >
              <RotateCcw className="w-3.5 h-3.5" /> RESET
            </button>
          </div>
        </div>

        {actionError && (
          <div className="p-3 rounded-lg bg-[#EF4444]/15 border border-[#EF4444]/40 text-xs text-[#EF4444]">
            {actionError}
          </div>
        )}
      </div>

      {/* 3D Interactive Topology + Selected Node Details */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 soc-panel rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-white">Interactive 3D Network Flow Topology</h2>
            <span className="text-[11px] text-slate-400">Click any node sphere to inspect endpoint metadata</span>
          </div>
          <NetworkTopology3D
            events={liveEvents}
            selectedIp={selectedNode?.ip || null}
            onSelectNode={setSelectedNode}
          />
        </div>

        <div className="lg:col-span-4 space-y-4">
          <div className="soc-panel rounded-xl p-4">
            <h2 className="text-sm font-semibold text-white mb-3">Selected Endpoint Inspector</h2>
            {selectedNode ? (
              <div className="space-y-2 text-xs">
                <div className="flex justify-between py-1 border-b border-[#1E2D4A]">
                  <span className="text-slate-400">IP Address</span>
                  <span className="font-mono text-[#00D4FF]">{selectedNode.ip}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#1E2D4A]">
                  <span className="text-slate-400">Observed Role</span>
                  <span className="text-white">{selectedNode.role}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#1E2D4A]">
                  <span className="text-slate-400">Recent Flows</span>
                  <span className="font-mono text-white">{selectedNode.flowCount}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#1E2D4A]">
                  <span className="text-slate-400">Malicious Flags</span>
                  <span className="font-mono text-[#EF4444]">{selectedNode.maliciousCount}</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-400">Latest Classification</span>
                  <span className="text-white font-medium">{selectedNode.lastCategory}</span>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-6 text-center">
                Start replay and click any node in the 3D topology to inspect endpoint telemetry.
              </p>
            )}
          </div>

          <div className="soc-panel rounded-xl p-4">
            <h2 className="text-sm font-semibold text-white mb-2">Live Protocol Mix</h2>
            <div className="h-44">
              {protocolStats.length === 0 ? (
                <div className="h-full flex items-center justify-center text-xs text-slate-500">No live stream yet</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={protocolStats}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E2D4A" />
                    <XAxis dataKey="protocol" stroke="#94A3B8" fontSize={11} />
                    <YAxis stroke="#94A3B8" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A" }} />
                    <Bar dataKey="count" fill="#00D4FF" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Throughput & Event Stream */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 soc-panel rounded-xl p-4">
          <h2 className="text-sm font-semibold text-white mb-3">Replay Confidence & Detection Pulse</h2>
          <div className="h-56">
            {throughputStats.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-500">Awaiting replay stream...</div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={throughputStats}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E2D4A" />
                  <XAxis dataKey="seq" stroke="#64748B" fontSize={10} />
                  <YAxis stroke="#64748B" fontSize={10} />
                  <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E2D4A" }} />
                  <Bar dataKey="benign" stackId="a" fill="#22C55E" name="Benign" />
                  <Bar dataKey="malicious" stackId="a" fill="#EF4444" name="Malicious" />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="lg:col-span-7 soc-panel rounded-xl p-4">
          <h2 className="text-sm font-semibold text-white mb-3">Real-Time Event Stream</h2>
          <div className="max-h-56 overflow-y-auto divide-y divide-[#1E2D4A]/60 text-xs">
            {liveEvents.length === 0 ? (
              <div className="py-10 text-center text-slate-500">
                Click START SIMULATION to stream authentic chronological network flows.
              </div>
            ) : (
              liveEvents.slice(0, 40).map((ev, i) => (
                <div key={`${ev.flow_id}-${i}`} className="py-2 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span
                        className={`w-2 h-2 rounded-full ${
                          ev.status === "MALICIOUS" ? "bg-[#EF4444]" : "bg-[#22C55E]"
                        }`}
                      />
                      <span className="font-semibold text-white">{ev.prediction}</span>
                      <span className="font-mono text-[11px] text-slate-400">
                        ({(ev.confidence * 100).toFixed(1)}%)
                      </span>
                    </div>
                    <div className="font-mono text-[11px] text-slate-400 truncate mt-0.5">
                      {ev.source_ip || "?"}:{ev.source_port ?? "*"} → {ev.destination_ip || "?"}:
                      {ev.destination_port ?? "*"} · {ev.timestamp}
                    </div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold shrink-0 ${
                      ev.status === "MALICIOUS"
                        ? "bg-[#EF4444]/15 text-[#EF4444]"
                        : "bg-[#22C55E]/15 text-[#22C55E]"
                    }`}
                  >
                    {ev.severity}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
