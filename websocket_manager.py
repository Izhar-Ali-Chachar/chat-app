import json
from typing import Dict, List

from fastapi import WebSocket


class ConnectionManager:
    """Manages all active WebSocket connections, organized by chat room."""

    def __init__(self):
        # room_id → list of active WebSocket connections
        self.active_connections: Dict[int, List[WebSocket]] = {}
        # user_id → room_id  (so we know which room a user is in)
        self.user_rooms: Dict[int, int] = {}

    async def connect(self, websocket: WebSocket, room_id: int, user_id: int):
        await websocket.accept()

        if room_id not in self.active_connections:
            self.active_connections[room_id] = []

        self.active_connections[room_id].append(websocket)
        self.user_rooms[user_id] = room_id

        # Notify others that a new user joined
        await self.broadcast_to_room(
            room_id,
            {
                "type": "user_joined",
                "user_id": user_id,
                "message": f"User {user_id} joined the room",
            },
            exclude=websocket,
        )

    def disconnect(self, websocket: WebSocket, room_id: int, user_id: int):
        if room_id in self.active_connections:
            try:
                self.active_connections[room_id].remove(websocket)
            except ValueError:
                pass
            if not self.active_connections[room_id]:
                del self.active_connections[room_id]

        self.user_rooms.pop(user_id, None)

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        await websocket.send_text(json.dumps(message))

    async def broadcast_to_room(
        self,
        room_id: int,
        message: dict,
        exclude: WebSocket | None = None,
    ):
        """Send a JSON message to every connection in a room."""
        if room_id not in self.active_connections:
            return

        disconnected = []
        for connection in self.active_connections[room_id]:
            if connection is exclude:
                continue
            try:
                await connection.send_text(json.dumps(message))
            except Exception:
                disconnected.append(connection)

        # Prune dead connections
        for conn in disconnected:
            try:
                self.active_connections[room_id].remove(conn)
            except ValueError:
                pass

    def get_room_connection_count(self, room_id: int) -> int:
        return len(self.active_connections.get(room_id, []))


# Single global manager instance shared across the app
manager = ConnectionManager()