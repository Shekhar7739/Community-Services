"""WebSocket connection registry and broadcast helpers."""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[channel].add(websocket)
        logger.info("WebSocket client joined %s", channel)

    async def disconnect(self, channel: str, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections[channel].discard(websocket)

    async def broadcast(self, channel: str, payload: dict[str, Any]) -> None:
        async with self._lock:
            clients = list(self._connections[channel])
        for client in clients:
            try:
                await client.send_json(payload)
            except Exception:  # pragma: no cover - network failures
                await self.disconnect(channel, client)

    async def broadcast_all(self, payload: dict[str, Any]) -> None:
        for channel in list(self._connections):
            await self.broadcast(channel, payload)

    def connection_count(self) -> dict[str, int]:
        return {channel: len(clients) for channel, clients in self._connections.items()}


manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket, channel: str) -> None:
    """Shared endpoint used by /ws/sensors, /ws/alerts and /ws/monitoring."""
    await manager.connect(channel, websocket)
    try:
        while True:
            # Clients may send filters; messages are acknowledged, not trusted.
            message = await websocket.receive_text()
            await websocket.send_json({"type": "ack", "channel": channel, "received": message[:200]})
    except WebSocketDisconnect:
        await manager.disconnect(channel, websocket)
    except Exception as exc:  # pragma: no cover - transport guard
        logger.debug("WebSocket closed on %s: %s", channel, exc)
        await manager.disconnect(channel, websocket)
