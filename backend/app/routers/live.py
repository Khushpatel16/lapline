"""Live mode (Feature 4): OpenF1-backed navigation, snapshots, and a WebSocket
poll-loop that streams timing updates to the client."""
from __future__ import annotations

import asyncio
import json
import logging
import time

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from ..config import get_settings
from ..data.openf1_service import get_openf1_client
from ..models.live import (
    GapHistoryPoint,
    LiveMeeting,
    LiveSession,
    LiveSnapshot,
    LiveWhatIfRequest,
    LiveWhatIfResponse,
)
from ..strategy.live_intelligence import run_live_what_if

logger = logging.getLogger("lapline.live")
router = APIRouter(prefix="/api/live", tags=["live"])

_snapshot_cache: dict[int, tuple[float, LiveSnapshot]] = {}
_snapshot_locks: dict[int, asyncio.Lock] = {}


async def shared_snapshot(session_key: int) -> LiveSnapshot:
    """Coalesce browser requests into one upstream snapshot per poll window."""
    settings = get_settings()
    now = time.monotonic()
    cached = _snapshot_cache.get(session_key)
    if cached and now - cached[0] < _snapshot_ttl(cached[1], settings.openf1_poll_interval):
        return cached[1]
    lock = _snapshot_locks.setdefault(session_key, asyncio.Lock())
    async with lock:
        cached = _snapshot_cache.get(session_key)
        now = time.monotonic()
        if cached and now - cached[0] < _snapshot_ttl(
            cached[1], settings.openf1_poll_interval
        ):
            return cached[1]
        snapshot = await get_openf1_client().build_snapshot(session_key)
        _snapshot_cache[session_key] = (time.monotonic(), snapshot)
        # Bound process memory even if many historical session keys are viewed.
        if len(_snapshot_cache) > 32:
            oldest = min(_snapshot_cache, key=lambda key: _snapshot_cache[key][0])
            if oldest != session_key:
                _snapshot_cache.pop(oldest, None)
                _snapshot_locks.pop(oldest, None)
        return snapshot


def _snapshot_ttl(snapshot: LiveSnapshot, poll_interval: float) -> float:
    """Use race cadence only when a session can actually be changing."""
    if snapshot.phase == "upcoming":
        return 30.0
    if snapshot.phase in {"replay", "finished"}:
        return 300.0
    return max(1.0, poll_interval - 0.35)


@router.get("/meetings", response_model=list[LiveMeeting])
async def meetings(year: int = Query(...)) -> list[LiveMeeting]:
    return await get_openf1_client().meetings(year)


@router.get("/sessions", response_model=list[LiveSession])
async def sessions(
    year: int | None = Query(None), meeting_key: int | None = Query(None)
) -> list[LiveSession]:
    return await get_openf1_client().sessions(year=year, meeting_key=meeting_key)


@router.get("/latest", response_model=LiveSession | None)
async def latest() -> LiveSession | None:
    return await get_openf1_client().latest_session()


@router.get("/snapshot/{session_key}", response_model=LiveSnapshot)
async def snapshot(session_key: int) -> LiveSnapshot:
    return await shared_snapshot(session_key)


@router.get("/gap-history/{session_key}", response_model=list[GapHistoryPoint])
async def gap_history(session_key: int) -> list[GapHistoryPoint]:
    return await get_openf1_client().gap_history(session_key)


@router.post("/what-if", response_model=LiveWhatIfResponse)
async def what_if(payload: LiveWhatIfRequest) -> LiveWhatIfResponse:
    snapshot = await shared_snapshot(payload.session_key)
    try:
        return run_live_what_if(
            snapshot.drivers,
            payload.driver_number,
            pit_in_laps=payload.pit_in_laps,
            compound=payload.compound,
            pit_loss=payload.assumed_pit_loss or 22.0,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Driver not found in this session.") from exc


@router.websocket("/ws/{session_key}")
async def live_ws(websocket: WebSocket, session_key: int) -> None:
    """Poll OpenF1 on an interval and push each snapshot to the client.

    The browser can also fall back to GET /snapshot polling or the SSE stream if
    a proxy blocks WebSockets. Transient OpenF1 failures emit an error frame and
    keep the socket open so clients can ride through rate limits.
    """
    settings = get_settings()
    origin = websocket.headers.get("origin")
    allowed = settings.cors_origin_list
    if origin and "*" not in allowed and origin not in allowed:
        await websocket.close(code=1008, reason="Origin not allowed")
        return
    await websocket.accept()
    settings = get_settings()
    try:
        while True:
            try:
                snap = await shared_snapshot(session_key)
                await websocket.send_text(snap.model_dump_json())
            except WebSocketDisconnect:
                raise
            except Exception as exc:
                logger.warning("live ws poll failed for session %s: %s", session_key, exc)
                await websocket.send_text(
                    json.dumps({"error": "snapshot_failed", "session_key": session_key})
                )
            await asyncio.sleep(settings.openf1_poll_interval)
    except WebSocketDisconnect:
        logger.info("live ws disconnected for session %s", session_key)
    except Exception as exc:  # pragma: no cover - network/teardown
        logger.warning("live ws error for session %s: %s", session_key, exc)
        try:
            await websocket.close()
        except Exception:
            pass


@router.get("/sse/{session_key}")
async def live_sse(session_key: int) -> StreamingResponse:
    """Server-Sent Events fallback for environments without WebSocket support."""
    settings = get_settings()

    async def event_stream():
        while True:
            try:
                snap = await shared_snapshot(session_key)
                yield f"data: {snap.model_dump_json()}\n\n"
            except Exception as exc:
                logger.warning("live sse poll failed for session %s: %s", session_key, exc)
                yield f"data: {json.dumps({'error': 'snapshot_failed', 'session_key': session_key})}\n\n"
            await asyncio.sleep(settings.openf1_poll_interval)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
