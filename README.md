# Multi-Agent RAG Bot

FastAPI multi-agent system using **Semantic Kernel** for LLM orchestration, **ChromaDB** for FAQ retrieval, **OpenWeatherMap** for weather, and **FastMCP** for todo tools.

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
        |-- FAQ -----> RAG Agent (ChromaDB retrieve + grounded SK answer)
        |-- WEATHER -> Tool Agent (Weather API)
        |-- TODO ----> Tool Agent (FastMCP Todo server)
```

Embeddings are created **only** via `POST /upload-faq` (not during chat).

## Prerequisites

- Python 3.10+
- OpenAI API key (mini model, e.g. `gpt-4o-mini`)
- Optional: OpenWeatherMap API key (mock weather is returned if unset)

## Setup

```powershell
cd MultiAgentRagBot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env and set OPENAI_API_KEY, JWT_SECRET, etc.
```

## Run

```powershell
uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

Optional — run MCP todo server standalone:

```powershell
python mcp/todo_server.py
```

## APIs

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/login` | No | Get JWT token |
| POST | `/upload-faq` | Yes | Upload FAQ `.xlsx` (Question + Answer columns) |
| POST | `/chat` | Yes | Multi-agent chat with history |
| GET | `/weather` | Yes | Current weather |
| POST | `/todos` | Yes | Create task |
| GET | `/todos` | Yes | List tasks |
| PUT | `/todos/{task_id}` | Yes | Update task |
| DELETE | `/todos/{task_id}` | Yes | Delete task |

Default credentials (configure in `.env`): `demo` / `demo`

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
