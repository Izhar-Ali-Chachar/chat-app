import json
from typing import List

from fastapi import (
    FastAPI, Depends, HTTPException, status,
    WebSocket, WebSocketDisconnect, UploadFile, File,
    Request
)
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

import models
import schemas
from database import SessionLocal, engine
from auth import (
    get_current_user, create_access_token, create_refresh_token,
    get_password_hash, verify_password, authenticate_websocket,
)
from websocket_manager import manager
from file_upload import handle_file_upload

# Create DB tables on startup 
models.Base.metadata.create_all(bind=engine)

# App instance 
app = FastAPI(
    title="FastAPI Real-Time Chat",
    description="A production-ready real-time chat application built with FastAPI & WebSocket",
    version="1.0.0",
)

# CORS 
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve uploaded files
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


# DB dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Authentication endpoints

@app.post("/auth/register", response_model=schemas.UserResponse, tags=["Auth"])
async def register(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    """Register a new user account."""
    existing = db.query(models.User).filter(
        (models.User.email == user_data.email) |
        (models.User.username == user_data.username)
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already registered",
        )

    db_user = models.User(
        username=user_data.username,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


@app.post("/auth/login", tags=["Auth"])
async def login(login_data: schemas.UserLogin, db: Session = Depends(get_db)):
    """Login and receive JWT access + refresh tokens."""
    user = db.query(models.User).filter(
        models.User.username == login_data.username
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    
    if not verify_password(login_data.password, str(user.hashed_password)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is inactive",
        )

    access_token = create_access_token(data={"sub": user.username})
    refresh_token = create_refresh_token(data={"sub": user.username})

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
        },
    }


@app.get("/auth/me", response_model=schemas.UserResponse, tags=["Auth"])
async def get_me(current_user: models.User = Depends(get_current_user)):
    """Return the currently authenticated user's profile."""
    return current_user

# Chat room endpoints

@app.post("/rooms/", response_model=schemas.ChatRoomResponse, tags=["Rooms"])
async def create_room(
    room_data: schemas.ChatRoomCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new chat room."""
    db_room = models.ChatRoom(
        name=room_data.name,
        description=room_data.description,
        created_by_id=current_user.id,
        max_participants=room_data.max_participants or 100,
    )
    db.add(db_room)
    db.commit()
    db.refresh(db_room)
    return db_room


@app.get("/rooms/", response_model=List[schemas.ChatRoomResponse], tags=["Rooms"])
async def list_rooms(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """List all active chat rooms."""
    rooms = (
        db.query(models.ChatRoom)
        .filter(models.ChatRoom.is_active == True)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return rooms


@app.get("/rooms/{room_id}", response_model=schemas.ChatRoomResponse, tags=["Rooms"])
async def get_room(room_id: int, db: Session = Depends(get_db)):
    """Get a single chat room by ID."""
    room = db.query(models.ChatRoom).filter(models.ChatRoom.id == room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    return room


@app.delete("/rooms/{room_id}", tags=["Rooms"])
async def delete_room(
    room_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Soft-delete a room (only the creator can do this)."""
    room = db.query(models.ChatRoom).filter(models.ChatRoom.id == room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    if room.created_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    room.is_active = False  # type: ignore
    db.commit()
    db.refresh(room)
    return {"message": "Room deleted"}

# Message endpoints

@app.get(
    "/rooms/{room_id}/messages",
    response_model=List[schemas.MessageResponse],
    tags=["Messages"],
)
async def get_room_messages(
    room_id: int,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """Retrieve paginated message history for a room (most recent first, returned chronologically)."""
    messages = (
        db.query(models.Message)
        .filter(models.Message.room_id == room_id)
        .order_by(models.Message.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return messages[::-1]


# File upload endpoint

@app.post("/upload-file/", tags=["Files"])
async def upload_file(
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload an image, video, audio, or document file."""
    try:
        file_info = await handle_file_upload(file, int(current_user.id))
        return {"success": True, "file_info": file_info}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error uploading file: {exc}",
        )

# WebSocket endpoint

@app.websocket("/ws/chat/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_id: int,
    token: str,
    db: Session = Depends(get_db),
):
    """
    WebSocket connection for real-time chat.

    Connect: ws://localhost:8000/ws/chat/{room_id}?token=<JWT>

    Client → Server message types:
      { "type": "chat_message", "content": "Hello!", "message_type": "text" }
      { "type": "chat_message", "content": "See file", "message_type": "image",
        "file_url": "/uploads/1/abc.jpg", "file_name": "abc.jpg",
        "file_size": 12345, "mime_type": "image/jpeg" }
      { "type": "typing_start" }
      { "type": "typing_stop" }

    Server → Client broadcast types:
      user_joined, user_left, new_message, user_typing
    """
    # Authenticate via the query-param JWT
    try:
        user = await authenticate_websocket(token, db)
    except HTTPException:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # Verify the room exists
    room = db.query(models.ChatRoom).filter(
        models.ChatRoom.id == room_id,
        models.ChatRoom.is_active == True,
    ).first()
    if not room:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    
    # 🚨 Check participant limit
    if manager.get_room_connection_count(room_id) >= room.max_participants:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await manager.connect(websocket, room_id, user.id)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await manager.send_personal_message(
                    {"type": "error", "detail": "Invalid JSON"}, websocket
                )
                continue

            msg_type = data.get("type")

            # Chat message
            if msg_type == "chat_message":
                content = data.get("content", "").strip()
                if not content and not data.get("file_url"):
                    continue

                db_message = models.Message(
                    room_id=room_id,
                    user_id=user.id,
                    content=content,
                    message_type=data.get("message_type", "text"),
                    file_url=data.get("file_url"),
                    file_name=data.get("file_name"),
                    file_size=data.get("file_size"),
                    mime_type=data.get("mime_type"),
                )
                db.add(db_message)
                db.commit()
                db.refresh(db_message)

                await manager.broadcast_to_room(room_id, {
                    "type": "new_message",
                    "message_id": db_message.uuid,
                    "user_id": user.id,
                    "username": user.username,
                    "content": content,
                    "message_type": db_message.message_type,
                    "file_url": db_message.file_url,
                    "file_name": db_message.file_name,
                    "file_size": db_message.file_size,
                    "mime_type": db_message.mime_type,
                    "timestamp": db_message.created_at.isoformat(),
                })

            # Typing indicators
            elif msg_type in ("typing_start", "typing_stop"):
                await manager.broadcast_to_room(
                    room_id,
                    {
                        "type": "user_typing",
                        "user_id": user.id,
                        "username": user.username,
                        "typing": msg_type == "typing_start",
                    },
                    exclude=websocket,
                )

            else:
                await manager.send_personal_message(
                    {"type": "error", "detail": f"Unknown message type: {msg_type}"},
                    websocket,
                )

    except WebSocketDisconnect:
        manager.disconnect(websocket, room_id, user.id)
        await manager.broadcast_to_room(room_id, {
            "type": "user_left",
            "user_id": user.id,
            "username": user.username,
            "message": f"{user.username} left the room",
        })


# Health check

@app.get("/health", tags=["System"])
async def health():
    return {"status": "ok"}

templates = Jinja2Templates(directory="templates")

@app.get("/", response_class=HTMLResponse, tags=["Frontend"])
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# Entry point
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)