import React from "react";
import { Bell, Database, Server, Volume2 } from "lucide-react";
import { useAppContext } from "../contexts/AppContext";
import { SoundCue, soundManager } from "../sounds/soundManager";

const CUE_LABELS: { key: SoundCue; label: string }[] = [
  { key: "init", label: "Dashboard Initialization" },
  { key: "notification", label: "New Notification" },
  { key: "suspicious", label: "Suspicious Activity" },
  { key: "high", label: "High-Severity Threat" },
  { key: "critical", label: "Critical Progression Alert" },
  { key: "success", label: "Successful Operation" },
];

export const SettingsPage: React.FC = () => {
  const {
    health,
    wsConnected,
    soundPrefs,
    toggleSound,
    setSoundVolume,
    toggleCue,
    defaultSpeed,
    setDefaultSpeed,
    notifyAlertsEnabled,
    setNotifyAlertsEnabled,
  } = useAppContext();

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight">SOC Platform Settings</h1>
        <p className="text-sm text-slate-400">
          Configure audio cue feedback, simulation defaults, notification preferences, and inspect backend diagnostics.
        </p>
      </div>

      {/* Audio & Sound Design */}
      <div className="soc-panel rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Volume2 className="w-4 h-4 text-[#00D4FF]" /> Howler.js SOC Sound Controls
          </h2>
          <button
            onClick={toggleSound}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
              soundPrefs.enabled
                ? "bg-[#00D4FF]/15 border-[#00D4FF]/40 text-[#00D4FF]"
                : "bg-[#070B14] border-[#1E2D4A] text-slate-400"
            }`}
          >
            {soundPrefs.enabled ? "Sound Enabled" : "Muted"}
          </button>
        </div>

        <div>
          <div className="flex justify-between text-xs text-slate-300 mb-1.5">
            <span>Master Volume</span>
            <span className="font-mono">{Math.round(soundPrefs.volume * 100)}%</span>
          </div>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={soundPrefs.volume}
            onChange={(e) => setSoundVolume(Number(e.target.value))}
            className="w-full accent-[#00D4FF]"
          />
        </div>

        <div className="grid sm:grid-cols-2 gap-2.5">
          {CUE_LABELS.map((c) => (
            <div
              key={c.key}
              className="flex items-center justify-between p-3 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-xs"
            >
              <label className="flex items-center gap-2 text-slate-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={soundPrefs.cues[c.key]}
                  onChange={(e) => toggleCue(c.key, e.target.checked)}
                  className="accent-[#00D4FF]"
                />
                {c.label}
              </label>
              <button
                onClick={() => soundManager.play(c.key, 0)}
                className="text-[11px] text-[#00D4FF] hover:underline"
              >
                Preview
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Notification & Simulation Defaults */}
      <div className="soc-panel rounded-xl p-5 space-y-4">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <Bell className="w-4 h-4 text-[#7C5CFF]" /> Notifications & Simulation Defaults
        </h2>
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-300">Show live alert notification popovers during replay</span>
          <input
            type="checkbox"
            checked={notifyAlertsEnabled}
            onChange={(e) => setNotifyAlertsEnabled(e.target.checked)}
            className="accent-[#00D4FF]"
          />
        </div>
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-300">Default Simulation Playback Speed</span>
          <select
            value={defaultSpeed}
            onChange={(e) => setDefaultSpeed(Number(e.target.value))}
            className="px-3 py-1.5 rounded-lg bg-[#070B14] border border-[#1E2D4A] text-white"
          >
            {[0.5, 1, 2, 5, 10].map((s) => (
              <option key={s} value={s}>
                {s}x
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Diagnostics */}
      <div className="soc-panel rounded-xl p-5 grid sm:grid-cols-2 gap-4 text-xs">
        <div className="p-3.5 rounded-lg bg-[#070B14] border border-[#1E2D4A] space-y-1">
          <div className="flex items-center gap-2 text-slate-300 font-semibold">
            <Server className="w-4 h-4 text-[#00D4FF]" /> Backend Connection
          </div>
          <div className="text-slate-400">API Health: {health?.status || "unreachable"}</div>
          <div className="text-slate-400">WebSocket Telemetry: {wsConnected ? "Connected" : "Disconnected"}</div>
        </div>
        <div className="p-3.5 rounded-lg bg-[#070B14] border border-[#1E2D4A] space-y-1">
          <div className="flex items-center gap-2 text-slate-300 font-semibold">
            <Database className="w-4 h-4 text-[#22C55E]" /> Database & Model Status
          </div>
          <div className="text-slate-400">SQLite Connected: {health?.database_connected ? "Yes" : "No"}</div>
          <div className="text-slate-400">
            Active Model Version: {health?.model_loaded ? health.model_version : "Not trained"}
          </div>
        </div>
      </div>
    </div>
  );
};
