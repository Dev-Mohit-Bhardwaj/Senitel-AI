import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  Bell,
  Cpu,
  Database,
  GitBranch,
  LayoutDashboard,
  Menu,
  Radio,
  Settings,
  Shield,
  ShieldAlert,
  User,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { useAppContext } from "../contexts/AppContext";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Command Center", icon: LayoutDashboard },
  { to: "/monitor", label: "Live Network Monitor", icon: Radio },
  { to: "/classification", label: "Attack Classification", icon: Cpu },
  { to: "/progression", label: "Attack Progression", icon: GitBranch },
  { to: "/intelligence", label: "Threat Intelligence", icon: ShieldAlert },
  { to: "/alerts", label: "Alert Center", icon: AlertTriangle },
  { to: "/analytics", label: "Model Analytics", icon: Activity },
  { to: "/datasets", label: "Dataset Laboratory", icon: Database },
  { to: "/settings", label: "Settings", icon: Settings },
];

export const SocLayout: React.FC = () => {
  const { health, simulation, notifications, clearNotifications, soundPrefs, toggleSound } =
    useAppContext();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const navigate = useNavigate();

  const simState = simulation?.state || "STOPPED";
  const isSimRunning = simState === "RUNNING";

  return (
    <div className="min-h-screen bg-[#070B14] text-slate-100 flex">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Permanent Desktop / Slide-out Mobile Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-50 w-64 bg-[#0B1220] border-r border-[#1E2D4A] flex flex-col transition-transform duration-200 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-[#1E2D4A]">
          <button
            onClick={() => navigate("/")}
            className="flex items-center gap-2.5 text-left group"
          >
            <div className="w-9 h-9 rounded-lg bg-[#00D4FF]/10 border border-[#00D4FF]/40 flex items-center justify-center shadow-glow">
              <Shield className="w-5 h-5 text-[#00D4FF]" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wider text-white group-hover:text-[#00D4FF] transition-colors">
                SENTINEL AI
              </div>
              <div className="text-[10px] uppercase tracking-widest text-slate-400">
                SOC Platform
              </div>
            </div>
          </button>
          <button
            className="lg:hidden text-slate-400 hover:text-white"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    isActive
                      ? "bg-[#00D4FF]/12 text-[#00D4FF] border border-[#00D4FF]/30 shadow-glow"
                      : "text-slate-300 hover:bg-[#111B2E] hover:text-white border border-transparent"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[#1E2D4A] text-xs space-y-2">
          <div className="flex items-center justify-between text-slate-400">
            <span>ML Model</span>
            <span className={health?.model_loaded ? "text-[#22C55E] font-medium" : "text-[#F59E0B] font-medium"}>
              {health?.model_loaded ? "Loaded" : "Not Trained"}
            </span>
          </div>
          <div className="flex items-center justify-between text-slate-400">
            <span>Database</span>
            <span className={health?.database_connected ? "text-[#22C55E]" : "text-[#EF4444]"}>
              {health?.database_connected ? "SQLite Ready" : "Offline"}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top SOC Header */}
        <header className="h-16 bg-[#0B1220]/90 backdrop-blur-md border-b border-[#1E2D4A] px-4 lg:px-6 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-2 rounded-lg border border-[#1E2D4A] text-slate-300 hover:text-white"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>

            <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-[#111B2E] border border-[#1E2D4A] text-xs">
              <span
                className={`w-2 h-2 rounded-full ${
                  health?.status === "healthy" ? "bg-[#22C55E]" : "bg-[#F59E0B]"
                }`}
              />
              <span className="text-slate-300 font-medium">
                {health?.status === "healthy" ? "System Operational" : "Connecting..."}
              </span>
            </div>

            <div
              className={`hidden sm:flex items-center gap-2 px-3 py-1 rounded-full text-xs border ${
                isSimRunning
                  ? "bg-[#7C5CFF]/15 border-[#7C5CFF]/40 text-[#C4B5FD]"
                  : "bg-[#111B2E] border-[#1E2D4A] text-slate-400"
              }`}
            >
              <span className={`w-2 h-2 rounded-full ${isSimRunning ? "bg-[#7C5CFF] animate-pulse" : "bg-slate-500"}`} />
              <span>
                {isSimRunning
                  ? `SIMULATED DATA REPLAY (${simulation?.playback_speed || 1}x)`
                  : `Replay: ${simState}`}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleSound}
              title={soundPrefs.enabled ? "Mute SOC Audio Cues" : "Enable SOC Audio Cues"}
              className="p-2 rounded-lg bg-[#111B2E] border border-[#1E2D4A] text-slate-300 hover:text-[#00D4FF] hover:border-[#00D4FF]/40 transition-colors"
            >
              {soundPrefs.enabled ? <Volume2 className="w-4 h-4 text-[#00D4FF]" /> : <VolumeX className="w-4 h-4" />}
            </button>

            <div className="relative">
              <button
                onClick={() => setNotifOpen((v) => !v)}
                className="p-2 rounded-lg bg-[#111B2E] border border-[#1E2D4A] text-slate-300 hover:text-white relative"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                {notifications.length > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#EF4444] text-[10px] font-bold text-white flex items-center justify-center">
                    {notifications.length > 9 ? "9+" : notifications.length}
                  </span>
                )}
              </button>

              <AnimatePresence>
                {notifOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 6 }}
                    className="absolute right-0 mt-2 w-80 soc-panel rounded-xl shadow-2xl p-3 z-50"
                  >
                    <div className="flex items-center justify-between pb-2 border-b border-[#1E2D4A]">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                        Live Alert Feed
                      </span>
                      <button
                        onClick={clearNotifications}
                        className="text-xs text-[#00D4FF] hover:underline"
                      >
                        Clear
                      </button>
                    </div>
                    <div className="max-h-64 overflow-y-auto divide-y divide-[#1E2D4A]/60 mt-1">
                      {notifications.length === 0 ? (
                        <p className="text-xs text-slate-400 py-4 text-center">
                          No new replay alerts in this session.
                        </p>
                      ) : (
                        notifications.map((n) => (
                          <div key={n.id} className="py-2 text-xs">
                            <div className="font-medium text-white">{n.title}</div>
                            <div className="text-slate-400 mt-0.5">{n.detail}</div>
                          </div>
                        ))
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            <div className="hidden md:flex items-center gap-2 pl-2 border-l border-[#1E2D4A]">
              <div className="w-8 h-8 rounded-full bg-[#111B2E] border border-[#1E2D4A] flex items-center justify-center text-[#00D4FF]">
                <User className="w-4 h-4" />
              </div>
              <div className="text-xs leading-tight">
                <div className="font-medium text-slate-200">SOC Analyst</div>
                <div className="text-slate-400 text-[10px]">Tier-2 IR</div>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-x-hidden">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
