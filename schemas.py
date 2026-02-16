# schemas.py
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


# ── User schemas ──────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    username: str
    email: str
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── ChatRoom schemas ──────────────────────────────────────────────────────────

class ChatRoomCreate(BaseModel):
    name: str
    description: Optional[str] = None
    max_participants: Optional[int] = 100


class ChatRoomResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    created_by_id: Optional[int]
    created_at: datetime
    is_active: bool
    max_participants: int

    model_config = {"from_attributes": True}


# ── Message schemas ───────────────────────────────────────────────────────────

class MessageCreate(BaseModel):
    content: str
    message_type: Optional[str] = "text"
    file_url: Optional[str] = None
    file_name: Optional[str] = None
    file_size: Optional[int] = None
    mime_type: Optional[str] = None


class MessageResponse(BaseModel):
    id: int
    uuid: str
    room_id: Optional[int]
    user_id: Optional[int]
    content: Optional[str]
    message_type: str
    file_url: Optional[str]
    file_name: Optional[str]
    file_size: Optional[int]
    mime_type: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Token schemas ─────────────────────────────────────────────────────────────

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None