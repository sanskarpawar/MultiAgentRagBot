from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import auth, chat, todos, upload, weather
from app.config import get_settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(
    title="Multi-Agent RAG Bot",
    description="FAQ RAG, weather, and todo multi-agent system",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(chat.router)
app.include_router(weather.router)
app.include_router(todos.router)


@app.get("/health")
def health() -> dict[str, str]:
    _ = get_settings()
    return {"status": "ok"}
