# VOIDCHAT — FastAPI Real-Time Chat Application

A production-ready real-time chat application built with FastAPI, WebSocket, and a fully integrated VOIDCHAT frontend served via Jinja2.  
Based on the guide by Jatin Verma.

# Features

Backend
- Real-time messaging via WebSocket
- JWT authentication (access + refresh tokens)
- File uploads: images, video, audio, documents (up to 100 MB)
- Multiple chat rooms with room management
- Message history with pagination
- Auto-generated Swagger UI docs at `/docs`

Frontend (VOIDCHAT UI)
- Served directly from FastAPI — no separate web server needed
- Dark terminal-noir design with electric cyan + amber accents
- Auth screen with Sign In / Register tabs
- Live channel sidebar with room list and stats
- Real-time messages with typing indicators
- File upload preview before sending
- Inline image rendering, video/audio players, document download cards
- Session persistence via `localStorage`
- Auto-reconnect WebSocket on disconnect

# Project Structure

```
fastapi-chat-app/
├── main.py                    ← FastAPI app, all routes, WebSocket + Jinja2 root
├── models.py                  ← SQLAlchemy ORM models (User, ChatRoom, Message)
├── schemas.py                 ← Pydantic request/response schemas
├── auth.py                    ← JWT creation, password hashing, auth dependencies
├── database.py                ← DB engine + session factory
├── websocket_manager.py       ← ConnectionManager (rooms, broadcast, disconnect)
├── file_upload.py             ← File validation + disk persistence
├── test_chat.py               ← pytest test suite
├── templates/
│   └── index.html             ← VOIDCHAT frontend (Jinja2 template)
├── uploads/                   ← User-uploaded files (auto-created)
├── requirements.txt
├── .env                       ← Local environment variables
├── Dockerfile
└── docker-compose.yml         ← App + PostgreSQL stack
```

# Step 1 — Prerequisites

- Python 3.11+
- pip

# Step 2 — Set Up Virtual Environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

# Step 3 — Configure Environment

Edit `.env` (already created with safe defaults):

```env
SECRET_KEY=change-this-to-a-long-random-secret-key-in-production
DATABASE_URL=sqlite:///./chat.db
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

For production PostgreSQL:
```env
DATABASE_URL=postgresql://user:password@localhost:5432/chatdb
```



# Step 4 — Run the Server

```bash
uvicorn main:app --reload
```

The server starts at `http://localhost:8000`.

| URL                          | What it does                        |
||-|
| `http://localhost:8000/`     | VOIDCHAT frontend (the chat UI) |
| `http://localhost:8000/docs` | Swagger interactive API docs        |



# Step 5 — Frontend Walkthrough

The frontend is served automatically at `http://localhost:8000/` — no separate server or build step required. FastAPI renders `templates/index.html` via Jinja2 and automatically injects the correct `BASE_URL` and `WS_URL` based on the server's own request, so it works on any host or port without any configuration.

# Sign Up / Sign In

Open `http://localhost:8000/` in your browser. You will see the VOIDCHAT auth screen.

- Register — click the Register tab, fill in username, email, and password, then click CREATE ACCOUNT You will be redirected to sign in automatically.
- Sign In — enter your username and password, then click ENTER THE VOID.

Your session is saved in `localStorage`, so refreshing the page keeps you logged in.

# Creating a Channel

Once logged in, click the "+" button next to "Channels" in the sidebar. Fill in:

- Channel Name (required) — e.g. `general`, `random`, `dev-talk`
- Description (optional)
- Max Participants (default 100)

Click Create Channel. The new channel appears in the sidebar and you join it immediately.

# Sending Messages

Click any channel in the sidebar to join it. Type in the message box at the bottom and press Enter to send. Use Shift+Enter for a new line.

# Sending Files

Click the 📎 button (either in the topbar or next to the message input). Select a file supported types are:

| Type      | Extensions              | Rendered as               |
|--|-||
| Image     | jpg, png, gif, webp     | Inline image (click to open full size) |
| Video     | mp4, mpeg, ogg, mov     | Native video player       |
| Audio     | mp3, wav, ogg           | Native audio player       |
| Document  | pdf, doc, docx, txt     | Download card with filename + size |

A preview bar appears above the input showing the file name and size. Optionally type a caption, then press Enter or click ➤ to upload and send.

# Typing Indicators

While you type, other users in the same channel see an animated "... is typing" indicator at the bottom of the chat. It disappears automatically 2.5 seconds after you stop typing.

# Sidebar Stats

The bottom of the sidebar shows three live counters:

- Rooms — total number of active channels
- Msgs — messages sent in the current session
- Online — approximate count of users in the current channel

# Signing Out

Click the ✕ button next to your username in the sidebar. Your session is cleared and you return to the auth screen.

# Step 6 — Using the API Directly

The REST API is fully usable independently of the frontend (e.g. for mobile clients or testing).

# Register
```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "email": "alice@example.com", "password": "secret123"}'
```

# Login — get your JWT
```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret123"}'
```
Returns `access_token` and `refresh_token`.

# Create a chat room
```bash
curl -X POST http://localhost:8000/rooms/ \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"name": "General", "description": "Main chat room"}'
```

# Fetch message history
```bash
curl http://localhost:8000/rooms/1/messages?limit=50
```

# Upload a file
```bash
curl -X POST http://localhost:8000/upload-file/ \
  -H "Authorization: Bearer <access_token>" \
  -F "file=@/path/to/image.jpg"
```
Returns a `file_url` you can include in a WebSocket `chat_message`.

# Step 7 — Connect via WebSocket

```
ws://localhost:8000/ws/chat/{room_id}?token=<access_token>
```

# Client → Server message types

Text message:
```json
{
  "type": "chat_message",
  "content": "Hello everyone!",
  "message_type": "text"
}
```

File/image message (after uploading via `/upload-file/`):
```json
{
  "type": "chat_message",
  "content": "Check this out",
  "message_type": "image",
  "file_url": "/uploads/1/abc123.jpg",
  "file_name": "photo.jpg",
  "file_size": 204800,
  "mime_type": "image/jpeg"
}
```

Typing indicator:
```json
{ "type": "typing_start" }
{ "type": "typing_stop" }
```

# Server → Client broadcast events

| `type`        | Description                       |
||--|
| `user_joined` | Someone connected to the room     |
| `user_left`   | Someone disconnected              |
| `new_message` | A new chat message broadcast      |
| `user_typing` | Typing indicator update           |
| `error`       | Invalid request from the client   |

# Step 8 — Run Tests

```bash
pip install pytest httpx
pytest test_chat.py -v
```

# Step 9 — Docker Deployment

# Development (SQLite)
```bash
docker build -t fastapi-chat .
docker run -p 8000:8000 fastapi-chat
```

Then open `http://localhost:8000/` for the frontend.

# Production (PostgreSQL)
```bash
# Edit docker-compose.yml — set a real SECRET_KEY — then:
docker compose up -d
```

# REST API Reference

| Method | Path                           | Auth? | Description              |
|--|--|-|--|
| GET    | `/`                            | No    | Serve VOIDCHAT frontend  |
| POST   | `/auth/register`               | No    | Create user account      |
| POST   | `/auth/login`                  | No    | Get JWT tokens           |
| GET    | `/auth/me`                     | Yes   | Get current user         |
| POST   | `/rooms/`                      | Yes   | Create chat room         |
| GET    | `/rooms/`                      | No    | List all active rooms    |
| GET    | `/rooms/{id}`                  | No    | Get room details         |
| DELETE | `/rooms/{id}`                  | Yes   | Soft-delete a room       |
| GET    | `/rooms/{id}/messages`         | No    | Get message history      |
| POST   | `/upload-file/`                | Yes   | Upload a file            |
| WS     | `/ws/chat/{id}?token=...`      | JWT   | Real-time WebSocket chat |
| GET    | `/health`                      | No    | Health check             |

# Frontend Template Details

The frontend lives in `templates/index.html` and is rendered by FastAPI's Jinja2 engine. Two variables are injected at render time so the JavaScript always connects back to the correct server:

```html
<!-- injected into templates/index.html at render time -->
const BASE_URL = '{{ request.url.scheme }}://{{ request.url.netloc }}';
const WS_URL   = '{{ "wss" if request.url.scheme == "https" else "ws" }}://{{ request.url.netloc }}';
```

This means the same template works unchanged in development (`http://localhost:8000`), staging, and production (`https://yourchatapp.com`) — including automatic `wss://` upgrade on HTTPS.

The route in `main.py` that serves it:

```python
templates = Jinja2Templates(directory="templates")

@app.get("/", response_class=HTMLResponse, tags=["Frontend"])
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})
```

To customise the look, edit `templates/index.html`. The CSS design tokens at the top control all colors, fonts, and spacing:

```css
:root {
  --cyan:   #00e5ff;   /* primary accent   */
  --amber:  #ffb300;   /* secondary accent */
  --rose:   #ff4d6d;   /* error / danger   */
  --green:  #00e676;   /* online / success */
  --f-head: 'Syne', sans-serif;
  --f-mono: 'JetBrains Mono', monospace;
}
```

# Production Checklist

- [ ] Change `SECRET_KEY` in `.env` to a long random string — `openssl rand -hex 32`
- [ ] Switch `DATABASE_URL` to PostgreSQL
- [ ] Serve behind HTTPS/WSS (nginx + Let's Encrypt) — `wss://` upgrades automatically via Jinja2 injection
- [ ] Add rate limiting (e.g. `slowapi`)
- [ ] Use Redis Pub/Sub for multi-instance WebSocket scaling
- [ ] Virus-scan uploaded files before serving them
- [ ] Set up structured logging with `python-json-logger`
- [ ] Update `allow_origins` in CORS middleware to your actual production domain