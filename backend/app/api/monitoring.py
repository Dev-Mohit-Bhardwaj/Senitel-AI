"""Simulation control endpoints and live monitoring WebSocket."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from backend.app.schemas.event import SimulationSpeedRequest, SimulationStartRequest
from backend.app.services.traffic_replay import TrafficReplayManager

router = APIRouter(tags=["Monitoring & Simulation"])


@router.get("/api/simulation/status")
async def get_simulation_status() -> Dict[str, Any]:
    mgr = TrafficReplayManager.get_instance()
    return {
        **mgr.get_status(),
        "available_datasets": mgr.list_available_replay_datasets(),
    }


@router.post("/api/simulation/start")
async def start_simulation(req: SimulationStartRequest) -> Dict[str, Any]:
    mgr = TrafficReplayManager.get_instance()
    try:
        return await mgr.start(
            dataset_path=req.dataset_path,
            playback_speed=req.playback_speed,
            max_events=req.max_events,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/simulation/pause")
async def pause_simulation() -> Dict[str, Any]:
    return await TrafficReplayManager.get_instance().pause()


@router.post("/api/simulation/resume")
async def resume_simulation() -> Dict[str, Any]:
    return await TrafficReplayManager.get_instance().resume()


@router.post("/api/simulation/stop")
async def stop_simulation() -> Dict[str, Any]:
    return await TrafficReplayManager.get_instance().stop()


@router.post("/api/simulation/reset")
async def reset_simulation() -> Dict[str, Any]:
    return await TrafficReplayManager.get_instance().reset()


@router.post("/api/simulation/speed")
async def update_simulation_speed(req: SimulationSpeedRequest) -> Dict[str, Any]:
    return await TrafficReplayManager.get_instance().set_speed(req.playback_speed)


@router.websocket("/ws/monitor")
async def monitor_websocket(websocket: WebSocket) -> None:
    mgr = TrafficReplayManager.get_instance()
    await mgr.ws_manager.connect(websocket)
    try:
        await websocket.send_json({"type": "simulation_status", "payload": mgr.get_status()})
        while True:
            # Keep connection alive and handle optional client pings
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await mgr.ws_manager.disconnect(websocket)
    except Exception:
        await mgr.ws_manager.disconnect(websocket)
