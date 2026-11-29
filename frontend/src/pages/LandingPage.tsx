import React, { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Activity, ArrowRight, Cpu, GitBranch, Shield, ShieldCheck } from "lucide-react";
import { HeroNetworkScene } from "../visualizations/HeroNetworkScene";
import { soundManager } from "../sounds/soundManager";

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();

  useEffect(() => {
    // Plays quietly if browser permits or after prior interaction
    soundManager.play("init", 5000);
  }, []);

  const launchSoc = (target = "/dashboard") => {
    soundManager.play("success", 1000);
    navigate(target);
  };

  return (
    <div className="min-h-screen bg-[#070B14] text-slate-100 relative overflow-hidden soc-grid-bg">
      {/* Subtle Ambient Glows */}
      <div className="pointer-events-none absolute -top-32 -left-32 w-[520px] h-[520px] rounded-full bg-[#00D4FF]/10 blur-[130px]" />
      <div className="pointer-events-none absolute -bottom-40 -right-20 w-[560px] h-[560px] rounded-full bg-[#7C5CFF]/12 blur-[140px]" />

      {/* Subtle Scanning Beam */}
      <motion.div
        aria-hidden="true"
        initial={{ y: "-10%" }}
        animate={{ y: "110%" }}
        transition={{ duration: 9, repeat: Infinity, ease: "linear" }}
        className="pointer-events-none absolute inset-x-0 h-px bg-gradient-to-r from-transparent via-[#00D4FF]/40 to-transparent"
      />

      {/* Top Navigation */}
      <header className="relative z-10 max-w-7xl mx-auto px-6 py-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#00D4FF]/10 border border-[#00D4FF]/40 flex items-center justify-center shadow-glow">
            <Shield className="w-5 h-5 text-[#00D4FF]" />
          </div>
          <div>
            <span className="font-bold tracking-wider text-white text-lg">SENTINEL AI</span>
            <span className="block text-[11px] uppercase tracking-[0.2em] text-[#00D4FF]">
              Detect · Understand · Anticipate
            </span>
          </div>
        </div>

        <button
          onClick={() => launchSoc("/dashboard")}
          className="px-4 py-2 rounded-xl bg-[#111B2E] border border-[#1E2D4A] hover:border-[#00D4FF]/50 text-sm font-medium text-slate-200 hover:text-white transition-all"
        >
          Open SOC Console
        </button>
      </header>

      {/* Hero Section */}
      <main className="relative z-10 max-w-7xl mx-auto px-6 pt-8 pb-16 grid lg:grid-cols-12 gap-10 items-center">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65 }}
          className="lg:col-span-6 space-y-6"
        >
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#111B2E]/90 border border-[#00D4FF]/30 text-xs font-medium text-[#00D4FF]">
            <span className="w-2 h-2 rounded-full bg-[#22C55E] animate-pulse" />
            Supervised ML Intrusion Detection + Temporal Attack Progression
          </div>

          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-white leading-[1.08]">
            SENTINEL AI
          </h1>

          <h2 className="text-xl sm:text-2xl font-semibold text-transparent bg-clip-text bg-gradient-to-r from-[#00D4FF] via-slate-100 to-[#7C5CFF]">
            Intelligent Network Threat Detection & Attack Progression Intelligence.
          </h2>

          <p className="text-slate-300 text-base sm:text-lg max-w-xl leading-relaxed">
            Transforming network traffic into actionable security intelligence. Trained on authentic
            CICIDS2017 flow telemetry with imbalance-aware multiclass models, sliding-window attack
            correlation, and MITRE ATT&CK / CAPEC / NVD enrichment.
          </p>

          <div className="flex flex-wrap gap-4 pt-2">
            <button
              onClick={() => launchSoc("/dashboard")}
              className="px-6 py-3.5 rounded-xl bg-[#00D4FF] hover:bg-[#38BDF8] text-[#070B14] font-bold text-sm tracking-wide flex items-center gap-2 shadow-glow transition-all"
            >
              LAUNCH COMMAND CENTER
              <ArrowRight className="w-4 h-4" />
            </button>
            <button
              onClick={() => launchSoc("/analytics")}
              className="px-6 py-3.5 rounded-xl bg-[#111B2E] hover:bg-[#16233B] border border-[#1E2D4A] hover:border-[#7C5CFF]/60 text-white font-semibold text-sm tracking-wide transition-all"
            >
              EXPLORE THE PLATFORM
            </button>
          </div>

          {/* Core Academic Capabilities Strip */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-4">
            {[
              { icon: Cpu, title: "Multiclass ML", desc: "RF, XGBoost, Decision Tree with SMOTE & Macro F1" },
              { icon: GitBranch, title: "Attack Progression", desc: "Sliding-window endpoint & stage transition engine" },
              { icon: ShieldCheck, title: "Threat Intelligence", desc: "MITRE ATT&CK, CAPEC & NVD CVE correlation" },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="soc-panel rounded-xl p-3.5">
                  <Icon className="w-4 h-4 text-[#00D4FF] mb-2" />
                  <div className="text-xs font-semibold text-white">{item.title}</div>
                  <div className="text-[11px] text-slate-400 mt-1">{item.desc}</div>
                </div>
              );
            })}
          </div>
        </motion.div>

        {/* Interactive 3D Network Sphere */}
        <motion.div
          initial={{ opacity: 0, scale: 0.96 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.8, delay: 0.1 }}
          className="lg:col-span-6"
        >
          <div className="soc-panel rounded-2xl p-4 relative overflow-hidden shadow-glow">
            <div className="flex items-center justify-between px-2 pb-2 border-b border-[#1E2D4A]/70 text-xs">
              <span className="flex items-center gap-2 text-slate-300 font-medium">
                <Activity className="w-4 h-4 text-[#00D4FF]" />
                Telemetry Correlation Mesh
              </span>
              <span className="font-mono text-[11px] text-[#00D4FF]">CICIDS2017 ENGINE</span>
            </div>
            <div className="h-[400px]">
              <HeroNetworkScene />
            </div>
            <div className="flex items-center justify-between px-2 pt-2 border-t border-[#1E2D4A]/70 text-[11px] text-slate-400">
              <span>Beyond Intrusion Detection. Towards Attack Intelligence.</span>
              <span className="text-[#22C55E]">Ready</span>
            </div>
          </div>
        </motion.div>
      </main>
    </div>
  );
};
