"""
DevMatch AI Backend — FastAPI proxy to Ollama.

POST /api/chat  { prompt, history }  →  { reply }
"""

import os
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
MODEL_NAME  = os.getenv("MODEL_NAME", "gemma3:4b")

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt — loaded from file once
# ---------------------------------------------------------------------------
from pathlib import Path

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "system_prompt.md"
SYSTEM_PROMPT = (
    _PROMPT_PATH.read_text(encoding="utf-8").strip()
    if _PROMPT_PATH.exists()
    else "You are a helpful AI assistant."
)

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class HistoryEntry(BaseModel):
    role: str
    text: str

class ChatRequest(BaseModel):
    prompt: str
    history: list[HistoryEntry] = []

class ChatResponse(BaseModel):
    reply: str

# ---------------------------------------------------------------------------
# Startup — pull model if not already present
# ---------------------------------------------------------------------------
async def _ensure_model():
    """Pull the model into Ollama if it hasn't been downloaded yet."""
    log.info("Checking if model '%s' is available …", MODEL_NAME)
    async with httpx.AsyncClient(base_url=OLLAMA_HOST, timeout=10) as client:
        try:
            resp = await client.post("/api/show", json={"name": MODEL_NAME})
            if resp.status_code == 200:
                log.info("Model '%s' already pulled — ready.", MODEL_NAME)
                return
        except httpx.HTTPError:
            pass

    log.info("Pulling model '%s' — this may take a while on first run …", MODEL_NAME)
    async with httpx.AsyncClient(base_url=OLLAMA_HOST, timeout=None) as client:
        async with client.stream("POST", "/api/pull", json={"name": MODEL_NAME}) as resp:
            async for line in resp.aiter_lines():
                if line.strip():
                    log.info("  pull: %s", line.strip())
    log.info("Model '%s' pulled successfully.", MODEL_NAME)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _ensure_model()
    yield
    log.info("Shutting down.")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title="DevMatch AI Backend", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok", "model": MODEL_NAME}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if not req.prompt.strip():
        raise HTTPException(400, "Prompt must not be empty.")

    log.info("Prompt: %d chars, %d history entries", len(req.prompt), len(req.history))

    # Build Ollama messages
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for entry in req.history:
        messages.append({
            "role": "user" if entry.role == "user" else "assistant",
            "content": entry.text,
        })
    messages.append({"role": "user", "content": req.prompt})

    # Call Ollama (non-streaming — returns full response at once)
    try:
        async with httpx.AsyncClient(base_url=OLLAMA_HOST, timeout=300) as client:
            resp = await client.post("/api/chat", json={
                "model": MODEL_NAME,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "top_k": 50,
                    "repeat_penalty": 1.1,
                    "num_predict": 2048,
                },
            })
            resp.raise_for_status()
            reply = resp.json()["message"]["content"]
    except httpx.ConnectError:
        raise HTTPException(503, "Ollama is not reachable. Is the container running?")
    except Exception as exc:
        log.exception("Ollama call failed")
        raise HTTPException(500, str(exc))

    log.info("Reply: %d chars", len(reply))
    return ChatResponse(reply=reply)
