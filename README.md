# Multi-Agent RAG Bot

FastAPI multi-agent system using **Semantic Kernel** for LLM orchestration, **ChromaDB** for FAQ retrieval (Hosting, DNS, Networking), **OpenWeatherMap** for weather, and **FastMCP** for todo tools.

## Architecture

```
User query + chat history
        |
        v
Query Rephraser (SK)
        |
        v
LLM Intent Classifier (SK)
        |
        |-- FAQ -----> RAG Agent (broad Chroma search → LLM picks relevant chunks or says not in FAQ)
        |-- WEATHER -> Tool Agent (Weather API)
        |-- TODO ----> Tool Agent --> FastMCP Todo server (create/list/update/delete)
        |-- GENERAL -> General Agent (greetings, thanks, off-topic — LLM reply)
```

Embeddings are created **only** via `POST /upload-faq` (not during chat).

**Out-of-scope messages** (e.g. "Hi", "Thank you", unrelated questions) are classified as `GENERAL` and answered conversationally by the LLM. FAQ questions **search ChromaDB** with a permissive similarity window (`RAG_TOP_K`, `RAG_DISTANCE_THRESHOLD`); the **LLM reviews all retrieved passages** and either answers from them or explains that the FAQ does not contain a match.

**Query rephrasing** runs only when the session has prior messages. First message in a session uses the original text unchanged.

**Chat sessions** are stored server-side in `data/chat_sessions.json` (in-memory dict + file persist). Pass `session_id` on `/chat` to append messages and load history automatically.

## Before you push (security)

- **Never commit** `.env` — only [`.env.example`](.env.example) belongs in git (empty placeholders).
- **`AI Assignment.docx`** and other local docs are in [`.gitignore`](.gitignore).
- If `.env` or the assignment doc were committed earlier, remove them from git history before pushing (see below).

## Prerequisites

- Python 3.10+
- **Azure APIM** credentials (recommended): `APIM_SUBSCRIPTION_KEY`, `APIM_BASE_URL`, API versions
- **Or** direct OpenAI: `OPENAI_API_KEY` (used when APIM vars are empty)
- Chat deployment: `gpt-4.1-mini` via APIM | Embedding deployment: `embedding`
- Optional: OpenWeatherMap API key (mock weather is returned if unset)

## Setup

```powershell
cd MultiAgentRagBot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env — set APIM_SUBSCRIPTION_KEY + APIM_BASE_URL (or OPENAI_API_KEY for local fallback)
```

## Run

```powershell
uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

**Web UI:** http://127.0.0.1:8000/ (login → create/switch chat sessions → send messages)

Optional — run MCP todo server standalone:
```powershell
python mcp/todo_server.py
```

## APIs

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/login` | No | Get JWT token |
| POST | `/upload-faq` | Yes | Upload FAQ `.xlsx` (Question + Answer columns) |
| POST | `/sessions` | Yes | Create a new chat session |
| GET | `/sessions` | Yes | List all sessions |
| GET | `/sessions/{session_id}` | Yes | Get session + message history |
| DELETE | `/sessions/{session_id}` | Yes | Delete a session |
| POST | `/chat` | Yes | Send message (`session_id` loads/saves server history) |
| GET | `/weather` | Yes | Current weather |
| POST | `/todos` | Yes | Create task (via MCP `create_task`) |
| GET | `/todos` | Yes | List tasks (via MCP `list_tasks`) |
| PUT | `/todos/{task_id}` | Yes | Update task (via MCP `update_task`) |
| DELETE | `/todos/{task_id}` | Yes | Delete task (via MCP `delete_task`) |

### Todo via chat (MCP)

When intent is **TODO**, `/chat` routes to the **Tool Agent**, which:

1. Picks the right MCP tool (`create_task`, `list_tasks`, `update_task`, `delete_task`)
2. Calls the FastMCP server at [`mcp/todo_server.py`](mcp/todo_server.py)
3. Returns a natural-language answer from the tool result

Example chat requests:

- "Add a task to buy groceries"
- "List all my tasks"
- "Mark task 2 as completed"
- "Delete task 1"

REST `/todos` endpoints use the **same MCP tools** (not the repository directly).

Default credentials (configure in `.env` only, not in source code): `AUTH_USERNAME` / `AUTH_PASSWORD` (see `.env.example`)

## Example flow

```powershell
# 1. Login
$token = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/auth/login `
  -ContentType "application/json" `
  -Body '{"username":"demo","password":"demo"}').access_token
$headers = @{ Authorization = "Bearer $token" }

# 2. Upload FAQ
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/upload-faq `
  -Headers $headers -Form @{ file = Get-Item "data/sample_faq.xlsx" }

# 3. Chat with history (rephrasing + FAQ intent)
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/chat `
  -Headers $headers -ContentType "application/json" `
  -Body (@{
    query = "What about cancellation?"
    history = @(
      @{ role = "user"; content = "What is your refund policy?" },
      @{ role = "assistant"; content = "Refunds are processed within 7 days." }
    )
  } | ConvertTo-Json -Depth 5)

# 4. Weather
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/weather -Headers $headers

# 5. Todos
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/todos `
  -Headers $headers -ContentType "application/json" `
  -Body '{"title":"Buy milk","description":"2% organic"}'
```

## FAQ XLSX format

| Question | Answer |
|----------|--------|
| What is your refund policy? | Refunds are processed within 7 days. |

A sample file is at [`data/sample_faq.xlsx`](data/sample_faq.xlsx).

## Tests

```powershell
.\.venv\Scripts\python -m pytest -v
```

Tests mock OpenAI and external services for stable happy-path runs.

## Project layout

- `app/` — FastAPI app, orchestrator, SK agents, services
- `mcp/todo_server.py` — FastMCP todo tools (shared store with REST `/todos`)
- `tests/` — Pytest happy-path tests
- `data/sample_faq.xlsx` — Sample FAQ upload file
