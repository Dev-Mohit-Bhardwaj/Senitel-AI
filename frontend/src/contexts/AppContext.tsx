import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, getMonitorWebSocketUrl, HealthStatus, SecurityAlert, SimulationStatus } from "../services/api";
import { soundManager, SoundCue, SoundPreferences } from "../sounds/soundManager";

export interface LiveFlowEvent {
  flow_id: string;
  source_ip?: string | null;
  destination_ip?: string | null;
  source_port?: number | null;
  destination_port?: number | null;
  protocol?: string | null;
  prediction: string;
  actual_label?: string | null;
  confidence: number;
  severity: string;
  status: string;
  timestamp: string;
  progression_case_id?: string | null;
}

export interface NotificationItem {
  id: string;
  title: string;
  detail: string;
  severity: string;
  timestamp: string;
}

interface AppContextValue {
  health: HealthStatus | null;
  simulation: SimulationStatus | null;
  liveEvents: LiveFlowEvent[];
  notifications: NotificationItem[];
  clearNotifications: () => void;
  soundPrefs: SoundPreferences;
  toggleSound: () => void;
  setSoundVolume: (vol: number) => void;
  toggleCue: (cue: SoundCue, enabled: boolean) => void;
  wsConnected: boolean;
  defaultSpeed: number;
  setDefaultSpeed: (speed: number) => void;
  notifyAlertsEnabled: boolean;
  setNotifyAlertsEnabled: (val: boolean) => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const queryClient = useQueryClient();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [simulation, setSimulation] = useState<SimulationStatus | null>(null);
  const [liveEvents, setLiveEvents] = useState<LiveFlowEvent[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [soundPrefs, setSoundPrefs] = useState<SoundPreferences>(() => soundManager.getPreferences());
  const [wsConnected, setWsConnected] = useState(false);
  const [defaultSpeed, setDefaultSpeedState] = useState<number>(() => {
    const saved = localStorage.getItem("sentinel_default_speed");
    return saved ? Number(saved) : 1.0;
  });
  const [notifyAlertsEnabled, setNotifyAlertsEnabled] = useState<boolean>(true);
  const lastInvalidateRef = useRef<number>(0);

  const setDefaultSpeed = useCallback((speed: number) => {
    setDefaultSpeedState(speed);
    localStorage.setItem("sentinel_default_speed", String(speed));
  }, []);

  const refreshSystemState = useCallback(async () => {
    try {
      const [h, sim] = await Promise.all([api.health(), api.simulationStatus()]);
      setHealth(h);
      setSimulation(sim);
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    refreshSystemState();
    const timer = window.setInterval(refreshSystemState, 15000);
    return () => window.clearInterval(timer);
  }, [refreshSystemState]);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      try {
        ws = new WebSocket(getMonitorWebSocketUrl());
        ws.onopen = () => setWsConnected(true);
        ws.onclose = () => {
          setWsConnected(false);
          if (!disposed) {
            reconnectTimer = window.setTimeout(connect, 4000);
          }
        };
        ws.onerror = () => {
          ws?.close();
        };
        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === "simulation_status" && msg.payload) {
              setSimulation((prev) => ({ ...(prev || {}), ...msg.payload }));
            } else if (msg.type === "flow_event") {
              if (msg.simulation) {
                setSimulation((prev) => ({ ...(prev || {}), ...msg.simulation }));
              }
              if (msg.flow) {
                const flow: LiveFlowEvent = msg.flow;
                setLiveEvents((prev) => [flow, ...prev].slice(0, 120));
                if (flow.status === "MALICIOUS") {
                  if (flow.severity === "CRITICAL") soundManager.play("high", 4000);
                  else soundManager.play("suspicious", 4500);
                }
              }
              if (msg.alert && notifyAlertsEnabled) {
                const alert: SecurityAlert = msg.alert;
                setNotifications((prev) =>
                  [
                    {
                      id: alert.alert_id,
                      title: `${alert.severity}: ${alert.attack_category}`,
                      detail: `${alert.source_ip || "Unknown"} -> ${alert.destination_ip || "Unknown"} (${Math.round(
                        alert.confidence * 100
                      )}%)`,
                      severity: alert.severity,
                      timestamp: alert.created_at,
                    },
                    ...prev,
                  ].slice(0, 20)
                );
                soundManager.play("notification", 3000);
              }
              if (msg.progression_case && msg.progression_case.status === "HIGH_RISK_PROGRESSION") {
                soundManager.play("critical", 5000);
              }
              const now = Date.now();
              if (now - lastInvalidateRef.current > 2500) {
                lastInvalidateRef.current = now;
                queryClient.invalidateQueries({ queryKey: ["dashboard-overview"] });
                queryClient.invalidateQueries({ queryKey: ["alerts"] });
                queryClient.invalidateQueries({ queryKey: ["progression"] });
              }
            }
          } catch {
            // ignore malformed ws frame
          }
        };
      } catch {
        setWsConnected(false);
      }
    };

    connect();
    return () => {
      disposed = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [notifyAlertsEnabled, queryClient]);

  const toggleSound = useCallback(() => {
    setSoundPrefs((prev) => soundManager.setEnabled(!prev.enabled));
  }, []);

  const setSoundVolume = useCallback((vol: number) => {
    setSoundPrefs(soundManager.setVolume(vol));
  }, []);

  const toggleCue = useCallback((cue: SoundCue, enabled: boolean) => {
    setSoundPrefs(soundManager.setCueEnabled(cue, enabled));
  }, []);

  const clearNotifications = useCallback(() => setNotifications([]), []);

  return (
    <AppContext.Provider
      value={{
        health,
        simulation,
        liveEvents,
        notifications,
        clearNotifications,
        soundPrefs,
        toggleSound,
        setSoundVolume,
        toggleCue,
        wsConnected,
        defaultSpeed,
        setDefaultSpeed,
        notifyAlertsEnabled,
        setNotifyAlertsEnabled,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppContext must be used inside AppProvider");
  return ctx;
}
