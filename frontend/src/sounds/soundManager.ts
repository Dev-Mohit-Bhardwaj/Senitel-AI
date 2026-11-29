import { Howl, Howler } from "howler";

export type SoundCue =
  | "init"
  | "notification"
  | "suspicious"
  | "high"
  | "critical"
  | "success";

export interface SoundPreferences {
  enabled: boolean;
  volume: number;
  cues: Record<SoundCue, boolean>;
}

const DEFAULT_PREFS: SoundPreferences = {
  enabled: true,
  volume: 0.45,
  cues: {
    init: true,
    notification: true,
    suspicious: true,
    high: true,
    critical: true,
    success: true,
  },
};

const STORAGE_KEY = "sentinel_sound_prefs";

class SoundManager {
  private prefs: SoundPreferences;
  private sounds: Partial<Record<SoundCue, Howl>> = {};
  private lastPlayedAt: Partial<Record<SoundCue, number>> = {};

  constructor() {
    this.prefs = this.loadPrefs();
    Howler.volume(this.prefs.enabled ? this.prefs.volume : 0);
  }

  private loadPrefs(): SoundPreferences {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return { ...DEFAULT_PREFS, cues: { ...DEFAULT_PREFS.cues } };
      const parsed = JSON.parse(raw);
      return {
        enabled: typeof parsed.enabled === "boolean" ? parsed.enabled : true,
        volume: typeof parsed.volume === "number" ? parsed.volume : 0.45,
        cues: { ...DEFAULT_PREFS.cues, ...(parsed.cues || {}) },
      };
    } catch {
      return { ...DEFAULT_PREFS, cues: { ...DEFAULT_PREFS.cues } };
    }
  }

  private persist(): void {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.prefs));
    } catch {
      // ignore storage quota errors
    }
  }

  private getHowl(cue: SoundCue): Howl {
    if (!this.sounds[cue]) {
      this.sounds[cue] = new Howl({
        src: [`/sounds/${cue}.wav`],
        volume: this.prefs.volume,
        preload: false,
      });
    }
    return this.sounds[cue]!;
  }

  public getPreferences(): SoundPreferences {
    return { ...this.prefs, cues: { ...this.prefs.cues } };
  }

  public setEnabled(enabled: boolean): SoundPreferences {
    this.prefs.enabled = enabled;
    Howler.mute(!enabled);
    this.persist();
    return this.getPreferences();
  }

  public setVolume(volume: number): SoundPreferences {
    this.prefs.volume = Math.max(0, Math.min(1, volume));
    Howler.volume(this.prefs.volume);
    Object.values(this.sounds).forEach((s) => s?.volume(this.prefs.volume));
    this.persist();
    return this.getPreferences();
  }

  public setCueEnabled(cue: SoundCue, enabled: boolean): SoundPreferences {
    this.prefs.cues[cue] = enabled;
    this.persist();
    return this.getPreferences();
  }

  public play(cue: SoundCue, cooldownMs = 2500): void {
    if (!this.prefs.enabled || !this.prefs.cues[cue]) return;
    const now = Date.now();
    const prev = this.lastPlayedAt[cue] || 0;
    if (now - prev < cooldownMs) return;
    this.lastPlayedAt[cue] = now;
    try {
      const sound = this.getHowl(cue);
      sound.volume(this.prefs.volume);
      sound.play();
    } catch {
      // Browser autoplay restriction before first user gesture is safely ignored
    }
  }
}

export const soundManager = new SoundManager();
