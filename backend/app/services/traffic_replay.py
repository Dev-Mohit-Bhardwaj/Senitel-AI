"""Chronological dataset-driven traffic replay engine with WebSocket streaming."""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import pandas as pd
from fastapi import WebSocket

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.database.models import SimulationSession
from backend.app.database.repository import (
    create_flow_and_prediction,
    create_simulation_session,
    record_attack_event,
    upsert_progression_case,
)
from backend.app.database.session import session_scope
from backend.app.services.alert_engine import AlertEngine
from backend.app.services.classifier import ClassifierService
from backend.app.services.progression_engine import (
    AttackProgressionEngine,
    SecurityEventRecord,
    map_attack_stage,
)
from ml_engine.preprocessing.loader import normalize_column_name, read_csv_robust
from ml_engine.preprocessing.validator import extract_event_metadata

logger = get_logger("traffic_replay")


class ConnectionManager:
    """Manages connected SOC WebSocket clients for live replay telemetry."""

    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._connections)
        if not targets:
            return
        payload = json.dumps(message)
        stale: List[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_text(payload)
            except Exception:
                stale.append(ws)
        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.discard(ws)


class TrafficReplayManager:
    """Controls simulated chronological replay of authentic dataset flows."""

    _instance: Optional["TrafficReplayManager"] = None

    def __init__(self) -> None:
        self.ws_manager = ConnectionManager()
        self.state: str = "STOPPED"  # STOPPED | RUNNING | PAUSED | COMPLETED
        self.session_id: Optional[str] = None
        self.dataset_name: Optional[str] = None
        self.playback_speed: float = 1.0
        self.processed_events: int = 0
        self.total_events: int = 0
        self.malicious_events: int = 0
        self._task: Optional[asyncio.Task] = None
        self._pause_event = asyncio.Event()
        self._pause_event.set()
        self._stop_requested = False
        self._alert_engine = AlertEngine()
        self._progression_engine = AttackProgressionEngine()
        self._window_buffer: List[SecurityEventRecord] = []

    @classmethod
    def get_instance(cls) -> "TrafficReplayManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get_status(self) -> Dict[str, Any]:
        pct = round((self.processed_events / self.total_events) * 100.0, 1) if self.total_events else 0.0
        return {
            "session_id": self.session_id,
            "state": self.state,
            "data_mode": "SIMULATED_DATA_REPLAY",
            "dataset_name": self.dataset_name,
            "playback_speed": self.playback_speed,
            "processed_events": self.processed_events,
            "total_events": self.total_events,
            "malicious_events": self.malicious_events,
            "progress_percent": pct,
        }

    def list_available_replay_datasets(self) -> List[Dict[str, Any]]:
        settings = get_settings()
        candidates: List[Dict[str, Any]] = []
        for folder in (settings.DATA_DIR / "sample", settings.DATA_DIR / "raw"):
            if not folder.exists():
                continue
            for p in sorted(folder.rglob("*.csv")):
                candidates.append(
                    {
                        "name": p.name,
                        "path": str(p),
                        "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                        "source_type": "AUTHENTIC_SAMPLE" if "sample" in str(p).lower() else "AUTHENTIC_RAW",
                    }
                )
        return candidates

    def _resolve_dataset_path(self, requested_path: Optional[str]) -> Path:
        settings = get_settings()
        if requested_path:
            p = Path(requested_path)
            if not p.is_absolute():
                for base in (settings.DATA_DIR / "sample", settings.DATA_DIR / "raw", settings.DATA_DIR):
                    cand = (base / requested_path).resolve()
                    if cand.exists() and cand.is_file():
                        return cand
            elif p.exists() and p.is_file():
                # Ensure path stays inside project DATA_DIR
                resolved = p.resolve()
                if settings.DATA_DIR.resolve() in resolved.parents:
                    return resolved
            raise FileNotFoundError(f"Replay dataset not found inside data directory: {requested_path}")

        default_sample = settings.DATA_DIR / "sample" / "cicids2017_authentic_replay.csv"
        if default_sample.exists():
            return default_sample
        available = self.list_available_replay_datasets()
        if available:
            return Path(available[0]["path"])
        raise FileNotFoundError(
            "No authentic CSV dataset available for simulation replay. Extract or train on CICIDS2017 first."
        )

    async def start(
        self,
        dataset_path: Optional[str] = None,
        playback_speed: float = 1.0,
        max_events: int = 400,
    ) -> Dict[str, Any]:
        classifier = ClassifierService.get_instance()
        if not classifier.is_ready:
            raise RuntimeError("Trained ML model not loaded yet. Train a model before starting traffic replay.")

        await self.stop()

        csv_path = self._resolve_dataset_path(dataset_path)
        df = await asyncio.to_thread(read_csv_robust, csv_path, max_events * 2)
        df = df.dropna(how="all").head(max_events).reset_index(drop=True)
        if df.empty:
            raise ValueError(f"Selected replay file {csv_path.name} contains no rows.")

        # Order chronologically if Timestamp exists
        if "Timestamp" in df.columns:
            df["_ts"] = pd.to_datetime(df["Timestamp"], dayfirst=True, errors="coerce")
            df = df.sort_values("_ts", kind="mergesort").drop(columns=["_ts"]).reset_index(drop=True)

        self.session_id = f"SIM-{uuid.uuid4().hex[:8].upper()}"
        self.dataset_name = csv_path.name
        self.playback_speed = float(playback_speed)
        self.processed_events = 0
        self.total_events = len(df)
        self.malicious_events = 0
        self.state = "RUNNING"
        self._stop_requested = False
        self._pause_event.set()
        self._window_buffer.clear()
        self._alert_engine.reset_cooldowns()

        with session_scope() as db:
            create_simulation_session(db, self.session_id, self.dataset_name, self.playback_speed)

        self._task = asyncio.create_task(self._replay_loop(df))
        await self.ws_manager.broadcast({"type": "simulation_status", "payload": self.get_status()})
        return self.get_status()

    async def pause(self) -> Dict[str, Any]:
        if self.state == "RUNNING":
            self._pause_event.clear()
            self.state = "PAUSED"
            await self.ws_manager.broadcast({"type": "simulation_status", "payload": self.get_status()})
        return self.get_status()

    async def resume(self) -> Dict[str, Any]:
        if self.state == "PAUSED":
            self.state = "RUNNING"
            self._pause_event.set()
            await self.ws_manager.broadcast({"type": "simulation_status", "payload": self.get_status()})
        return self.get_status()

    async def set_speed(self, speed: float) -> Dict[str, Any]:
        self.playback_speed = float(speed)
        await self.ws_manager.broadcast({"type": "simulation_status", "payload": self.get_status()})
        return self.get_status()

    async def stop(self) -> Dict[str, Any]:
        self._stop_requested = True
        self._pause_event.set()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        if self.state in ("RUNNING", "PAUSED"):
            self.state = "STOPPED"
            if self.session_id:
                with session_scope() as db:
                    sess = db.query(SimulationSession).filter_by(session_id=self.session_id).first()
                    if sess:
                        sess.status = "STOPPED"
                        sess.processed_events = self.processed_events
                        sess.malicious_events = self.malicious_events
        await self.ws_manager.broadcast({"type": "simulation_status", "payload": self.get_status()})
        return self.get_status()

    async def reset(self) -> Dict[str, Any]:
        await self.stop()
        self.processed_events = 0
        self.total_events = 0
        self.malicious_events = 0
        self.session_id = None
        self.state = "STOPPED"
        self._window_buffer.clear()
        await self.ws_manager.broadcast({"type": "simulation_status", "payload": self.get_status()})
        return self.get_status()

    async def _replay_loop(self, df: pd.DataFrame) -> None:
        classifier = ClassifierService.get_instance()
        meta_df = extract_event_metadata(df)
        label_col = next((c for c in df.columns if normalize_column_name(c).lower() == "label"), None)

        try:
            # Batch-classify upfront in a worker thread for ultra-low CPU overhead, then emit chronologically
            predictions = await asyncio.to_thread(classifier.predict_batch_dataframe, df)

            for idx, pred in enumerate(predictions):
                if self._stop_requested:
                    break
                await self._pause_event.wait()
                if self._stop_requested:
                    break

                meta = meta_df.iloc[idx]
                row_dict = df.iloc[idx].to_dict()
                actual_label = str(row_dict.get(label_col)) if label_col else None
                src_ip = None if pd.isna(meta["source_ip"]) else str(meta["source_ip"])
                dst_ip = None if pd.isna(meta["destination_ip"]) else str(meta["destination_ip"])
                src_port = None if pd.isna(meta["source_port"]) else int(meta["source_port"])
                dst_port = None if pd.isna(meta["destination_port"]) else int(meta["destination_port"])
                proto = None if pd.isna(meta["protocol"]) else str(meta["protocol"])
                ts_val = None if pd.isna(meta["timestamp"]) else str(meta["timestamp"])
                flow_id = str(meta["flow_id"]) or pred["flow_id"]

                pred["actual_label"] = actual_label
                pred["flow_id"] = flow_id
                if ts_val:
                    pred["timestamp"] = ts_val

                prog_case_id: Optional[str] = None
                prog_case_payload: Optional[Dict[str, Any]] = None
                alert_payload: Optional[Dict[str, Any]] = None

                with session_scope() as db:
                    create_flow_and_prediction(
                        db,
                        flow_data={
                            "flow_id": flow_id,
                            "source_ip": src_ip,
                            "destination_ip": dst_ip,
                            "source_port": src_port,
                            "destination_port": dst_port,
                            "protocol": proto,
                            "flow_duration": float(row_dict.get("Flow Duration", 0) or 0),
                            "total_fwd_packets": float(row_dict.get("Total Fwd Packets", 0) or 0),
                            "total_bwd_packets": float(row_dict.get("Total Backward Packets", 0) or 0),
                            "traffic_source": "SIMULATED_DATA_REPLAY",
                            "timestamp": pred["timestamp"],
                            "features_summary": pred["feature_highlights"],
                        },
                        prediction_data=pred,
                    )

                    if pred["status"] == "MALICIOUS":
                        self.malicious_events += 1
                        ev_rec = SecurityEventRecord(
                            event_id=f"EVT-{uuid.uuid4().hex[:8].upper()}",
                            flow_id=flow_id,
                            prediction=pred["prediction"],
                            confidence=pred["confidence"],
                            timestamp_raw=pred["timestamp"],
                            source_ip=src_ip,
                            destination_ip=dst_ip,
                            source_port=src_port,
                            destination_port=dst_port,
                            protocol=proto,
                        )
                        self._window_buffer.append(ev_rec)
                        if len(self._window_buffer) > 250:
                            self._window_buffer = self._window_buffer[-250:]

                        cases = self._progression_engine.analyze_events(self._window_buffer)
                        for c in cases:
                            upsert_progression_case(db, c)
                            if any(t["event_id"] == ev_rec.event_id for t in c["timeline"]):
                                prog_case_id = c["case_id"]
                                prog_case_payload = c

                        record_attack_event(
                            db,
                            {
                                "event_id": ev_rec.event_id,
                                "flow_id": flow_id,
                                "attack_category": pred["prediction"],
                                "attack_stage": map_attack_stage(pred["prediction"]),
                                "confidence": pred["confidence"],
                                "source_ip": src_ip,
                                "destination_ip": dst_ip,
                                "destination_port": dst_port,
                                "protocol": proto,
                                "timestamp": pred["timestamp"],
                                "case_id": prog_case_id,
                            },
                        )

                        alert_obj = self._alert_engine.maybe_create_alert(
                            db,
                            flow_id=flow_id,
                            prediction=pred["prediction"],
                            confidence=pred["confidence"],
                            severity=pred["severity"],
                            source_ip=src_ip,
                            destination_ip=dst_ip,
                            source_port=src_port,
                            destination_port=dst_port,
                            protocol=proto,
                            timestamp=pred["timestamp"],
                            traffic_source="SIMULATED_DATA_REPLAY",
                            progression_case_id=prog_case_id,
                        )
                        if alert_obj is not None:
                            alert_payload = AlertEngine.serialize_alert(alert_obj)

                self.processed_events += 1
                await self.ws_manager.broadcast(
                    {
                        "type": "flow_event",
                        "data_mode": "SIMULATED_DATA_REPLAY",
                        "flow": {
                            "flow_id": flow_id,
                            "source_ip": src_ip,
                            "destination_ip": dst_ip,
                            "source_port": src_port,
                            "destination_port": dst_port,
                            "protocol": proto,
                            "prediction": pred["prediction"],
                            "actual_label": actual_label,
                            "confidence": pred["confidence"],
                            "severity": pred["severity"],
                            "status": pred["status"],
                            "timestamp": pred["timestamp"],
                            "progression_case_id": prog_case_id,
                        },
                        "alert": alert_payload,
                        "progression_case": prog_case_payload,
                        "simulation": self.get_status(),
                    }
                )

                delay = max(0.05, 0.45 / max(0.5, self.playback_speed))
                await asyncio.sleep(delay)

            if not self._stop_requested:
                self.state = "COMPLETED"
                if self.session_id:
                    with session_scope() as db:
                        sess = db.query(SimulationSession).filter_by(session_id=self.session_id).first()
                        if sess:
                            sess.status = "COMPLETED"
                            sess.processed_events = self.processed_events
                            sess.malicious_events = self.malicious_events
                await self.ws_manager.broadcast({"type": "simulation_status", "payload": self.get_status()})
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Traffic replay loop failed: %s", exc)
            self.state = "STOPPED"
            await self.ws_manager.broadcast({"type": "simulation_error", "error": str(exc)})
