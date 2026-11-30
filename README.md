# Municipal Voice Complaint Platform

A multilingual municipal complaint platform that combines a React interface, a FastAPI backend, PostgreSQL persistence, and a LiveKit voice agent.

The system supports complaint registration, status lookup, filtering, and voice-assisted interaction in English, Telugu, Hindi, and mixed Telugu-English conversations.

## System overview

```text
Citizen
  ├── React frontend ──────── FastAPI ─────── PostgreSQL
  │       └── LiveKit room
  └── LiveKit voice agent ─── STT / LLM / TTS
                             └── HTTPX ─────── FastAPI
```

The services are intentionally separated:

- The React application provides the citizen and municipal complaint user interface.
- FastAPI owns HTTP APIs, validation, database access, LiveKit tokens, and domain operations.
- PostgreSQL stores complaint records and is accessed only by the backend.
- The LiveKit voice agent converts speech to text, reasons about the conversation, executes tools, and sends spoken responses.
- LiveKit transports audio and dispatches rooms to the voice-agent worker.

## Architecture

### Voice conversation flow

```text
Citizen audio
  -> LiveKit transport
  -> Speech-to-text
  -> LiveKit agent / LLM
  -> Complaint function tools
  -> FastAPI HTTP API
  -> PostgreSQL

Citizen audio <-
  Text response <- LiveKit text-to-speech
```

The voice pipeline is configured through `municipal-voice-agent/src/agent.py`. The STT, LLM, and TTS providers can be changed without moving complaint behavior into the audio pipeline.

Complaint-domain rules are implemented in:

- `municipal-voice-agent/src/prompts/municipal_prompt.py` — assistant behavior and conversation rules
- `municipal-voice-agent/src/tools/complaints.py` — HTTP tools used to call the backend
- `Backend/app/services/complaint_service.py` — complaint business logic

The voice agent does not connect directly to PostgreSQL. Every complaint operation is performed through the FastAPI HTTP interface.

### Complaint data flow

1. A request is validated by Pydantic schemas.
2. A route delegates the operation to the complaint service.
3. The service applies duplicate protection and domain rules.
4. SQLAlchemy persists or retrieves the complaint in PostgreSQL.
5. A validated response is returned to the frontend or voice agent.

## Technology stack

### Frontend

- React 19
- TypeScript
- Vite
- LiveKit Client SDK
- Fetch API
- ESLint

Responsibilities:

- Complaint registration
- Complaint status lookup
- Paginated and filtered complaint listing
- LiveKit room connection and voice-session controls
- API error presentation

### Backend

- Python 3.12
- FastAPI
- Uvicorn
- Pydantic and Pydantic Settings
- SQLAlchemy 2.0 async API
- asyncpg
- Alembic
- LiveKit API
- HTTPX
- pytest and pytest-asyncio

Responsibilities:

- REST API implementation
- Request and response validation
- PostgreSQL session management
- Complaint duplicate detection
- Database migrations
- LiveKit access-token generation
- CORS and API error handling
- Structured application logging

### Voice agent

- Python
- uv dependency and environment management
- LiveKit Agents SDK
- LiveKit STT, LLM, TTS, and turn-detection services
- HTTPX
- pytest and pytest-asyncio

Responsibilities:

- Multilingual conversation handling
- Guided complaint collection
- Complaint detail confirmation
- Status lookup
- Backend tool invocation
- Factual tool-result reporting

### Database

- PostgreSQL
- SQLAlchemy models
- Alembic migrations
- Async database connections through asyncpg

The primary database is `municipal_complaints`.

## Workspace structure

```text
README.md
Backend/
  app/
    core/          Application configuration, database, and logging
    models/        SQLAlchemy models
    routes/        FastAPI endpoints
    schemas/       Pydantic request and response models
    services/      Complaint business logic
  alembic/         Database migration environment and revisions
  tests/           Backend test suite
frontend/
  src/             React components, styles, and API client
  public/          Static public assets
municipal-voice-agent/
  src/
    agent.py       Agent entry point and LiveKit pipeline
    prompts/       Municipal conversation instructions
    tools/         HTTP complaint tools
  tests/           Voice-agent tests
  scenarios.yaml   LiveKit conversation scenarios
```

## Backend API

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Application and database status |
| `POST` | `/api/v1/complaints` | Register a complaint |
| `GET` | `/api/v1/complaints/{complaint_id}` | Retrieve complaint status |
| `GET` | `/api/v1/complaints` | List or filter complaints |
| `POST` | `/api/v1/livekit/token` | Create a browser LiveKit room token |

Complaint listing supports page, page size, category, status, and search parameters. Mutating complaint requests support idempotency through the `Idempotency-Key` header.

## Domain model

The complaint model includes:

- Complaint category
- Description
- Location
- Landmark
- Citizen name and phone number
- Preferred language
- Complaint status
- Complaint identifier
- Creation and update timestamps

Supported categories include garbage collection, road damage, drainage, water supply, streetlights, public sanitation, and other issues.

Supported statuses include registered, assigned, in progress, resolved, and rejected.

## Configuration boundaries

Backend configuration is stored outside source control in `Backend/.env`, based on `Backend/.env.example`.

Important settings are:

- PostgreSQL connection URL
- Database pool and timeout values
- FastAPI host and port
- CORS origins
- Duplicate-protection window
- LiveKit URL, API key, and API secret

Frontend environment configuration is stored in `frontend/.env`, based on `frontend/.env.example`. The primary setting is the backend API base URL.

The LiveKit agent uses `municipal-voice-agent/.env.local`, based on `.env.example`. Its HTTP backend URL and LiveKit credentials remain separate from application source code.

Environment files and virtual environments are excluded through `.gitignore` files at the workspace, backend, frontend, and voice-agent levels.

## Development conventions

- Keep route handlers thin and place domain behavior in services.
- Keep Pydantic schemas separate from SQLAlchemy models.
- Keep voice-agent tools factual and convert HTTP failures into structured outcomes.
- Keep LiveKit provider configuration replaceable.
- Return consistent API error bodies.
- Use async database operations in the backend.
- Apply schema changes through Alembic migrations.
- Avoid direct database access from the voice agent or frontend.
- Keep secrets and environment-specific values out of source control.

## Testing

The backend test suite validates complaint API behavior, database operations, and application integration using pytest.

The voice-agent test suite validates agent behavior and HTTP tool integration using pytest and pytest-asyncio. LiveKit scenario simulations can exercise complete multilingual conversation flows.

Recommended test coverage areas include:

- Complaint creation and duplicate protection
- Status lookup
- Listing filters and pagination
- API validation and error responses
- Database migrations
- Voice-agent tool parameters
- Confirmation before registration
- Backend and provider failure handling
- Multilingual conversation behavior

## Voice-agent safety behavior

The agent:

- Asks for one complaint detail at a time.
- Summarizes the collected details before registration.
- Requires explicit citizen confirmation before calling the registration tool.
- Uses bounded HTTPX request timeouts.
- Reports factual backend success or failure outcomes.
- Does not invent a complaint ID or registration result.

## Deployment units

The platform consists of four runtime components:

1. React frontend served as static assets or by a frontend development server.
2. FastAPI backend exposing the complaint and LiveKit token APIs.
3. PostgreSQL database.
4. LiveKit voice-agent worker connected to the configured LiveKit project.

The frontend, backend, database, and agent can scale independently, with LiveKit providing the real-time voice transport layer.

## Docker startup

The complete frontend, FastAPI backend, and PostgreSQL database can be started with Docker Compose:

```powershell
cd C:\Scaler
docker compose up --build
```

Open `http://localhost:5173`. The API is available at `http://localhost:8000`, and PostgreSQL uses port `5432`.

To include the optional LiveKit voice agent, add valid LiveKit credentials to the root `.env`, then run:

```powershell
docker compose --profile voice up --build
```

Stop and remove containers with `docker compose down`. To remove PostgreSQL data too, use `docker compose down -v`.
