# DevMatch AI Backend

FastAPI server running **Gemma** (via HuggingFace Transformers) behind a simple REST API.  
Designed to plug directly into the DevMatch frontend chat UI.

## API Contract

```
POST /api/chat
Content-Type: application/json

{
  "prompt": "I need a date formatting library for React",
  "history": [
    { "role": "user", "text": "previous message" },
    { "role": "assistant", "text": "previous reply" }
  ]
}

→ 200 OK
{ "reply": "..." }
```

```
GET /health  →  { "status": "ok", "model_loaded": true }
```

---

## Quick Start

### 1. Prerequisites

- **Docker** with [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html) (for GPU)
- A **HuggingFace token** with access to the Gemma model — get one at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)
- Accept the Gemma license on the [model page](https://huggingface.co/google/gemma-3-4b-it)

### 2. Configure

```bash
cp .env.example .env
# Edit .env → set HF_TOKEN and optionally MODEL_ID
```

### 3. Run with Docker Compose

**GPU (recommended):**
```bash
docker compose up --build
```

**CPU only (slower, good for testing):**
```bash
docker compose --profile cpu up --build
```

The server starts on **http://localhost:3000**.

### 4. Run without Docker

```bash
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env         # edit with your HF_TOKEN

uvicorn app.main:app --host 0.0.0.0 --port 3000
```

### 5. Test

```bash
curl -X POST http://localhost:3000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"prompt": "I need a state management library for React"}'
```

---

## Configuration (.env)

| Variable             | Default                   | Description                          |
| -------------------- | ------------------------- | ------------------------------------ |
| `HF_TOKEN`           | *(required)*              | HuggingFace access token             |
| `MODEL_ID`           | `google/gemma-3-4b-it`   | HuggingFace model ID                 |
| `MAX_NEW_TOKENS`     | `2048`                    | Max tokens to generate               |
| `TEMPERATURE`        | `0.7`                     | Sampling temperature                 |
| `TOP_P`              | `0.9`                     | Nucleus sampling threshold           |
| `TOP_K`              | `50`                      | Top-k sampling                       |
| `REPETITION_PENALTY` | `1.1`                     | Repetition penalty                   |
| `PORT`               | `3000`                    | Server port                          |
| `CORS_ORIGINS`       | `*`                       | Allowed CORS origins (comma-sep)     |

## Model Options & VRAM Requirements

| Model                      | VRAM (bf16) | Quality   |
| -------------------------- | ----------- | --------- |
| `google/gemma-3-4b-it`     | ~8 GB       | Good      |
| `google/gemma-3-12b-it`    | ~24 GB      | Better    |
| `google/gemma-3-27b-it`    | ~54 GB      | Best      |

Set `MODEL_ID` in `.env` to switch models.

---

## Architecture

```
ai-backend/
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI app, routes, CORS
│   └── model.py         # Model loading, chat template, generation
├── system_prompt.md     # DevMatch system prompt (loaded at startup)
├── Dockerfile           # GPU container (nvidia/cuda base)
├── Dockerfile.cpu       # CPU container (python:3.12-slim base)
├── docker-compose.yml   # Orchestration with GPU/CPU profiles
├── requirements.txt     # Python dependencies
├── .env.example         # Configuration template
└── README.md
```

## Deploying to a Server

1. SSH into your server
2. Install Docker + NVIDIA Container Toolkit (if GPU)
3. Clone the repo, `cd ai-backend`
4. `cp .env.example .env` and set `HF_TOKEN`
5. `docker compose up -d --build`
6. Update your frontend's `AI_ENDPOINT` to point to `http://your-server-ip:3000/api/chat`

### With a Reverse Proxy (nginx)

```nginx
location /api/chat {
    proxy_pass http://localhost:3000;
    proxy_http_version 1.1;
    proxy_read_timeout 120s;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
}
```
