# AEGIS Copilot — Render Deployment Guide

## Overview
This guide covers deploying the AEGIS Copilot to Render as a Web Service. The application uses FastAPI with Uvicorn, serves a static frontend, and persists data to SQLite (with known ephemeral limitations).

---

## 1. Build Command
```bash
pip install -r requirements.txt
```

## 2. Start Command
```bash
uvicorn app:app --host 0.0.0.0 --port $PORT
```
- Render injects `$PORT` automatically
- The app binds to `0.0.0.0` for external access
- No `--reload` flag in production

## 3. Required Environment Variables

### LLM Provider Selection
| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `LLM_PROVIDER` | **Yes** | LLM provider: `anthropic` or `gemini` | `gemini` |

### Google Gemini Configuration (when `LLM_PROVIDER=gemini`)
| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `GEMINI_API_KEY` | **Yes** | Google AI Studio API key | `AIza...` |
| `GEMINI_MODEL` | No | Model identifier | `gemini-3.5-flash-lite` |

### Anthropic Configuration (when `LLM_PROVIDER=anthropic`)
| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `LLM_API_KEY` | **Yes** | API key for your LLM endpoint (Anthropic-compatible) | `sk-ant-...` or proxy token |
| `LLM_BASE_URL` | **Yes** | Full base URL of the LLM API | `https://api.anthropic.com` |
| `LLM_MODEL` | No | Model identifier supported by your endpoint | `claude-3-5-sonnet-latest` |

### Optional Settings
| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `GITHUB_TOKEN` | No | GitHub PAT for higher rate limits | `ghp_...` |
| `DATABASE_PATH` | No | SQLite path (defaults to `aegis.db`) | `aegis.db` |
| `ENVIRONMENT` | No | Set to `production` on Render | `production` |

**Critical**: Never commit `.env` or expose API keys in code, logs, or GitHub.

---

## 4. Health Check Path
```
GET /health
```
- Returns `200 OK` with `{"status":"healthy","service":"AEGIS Copilot"}`
- Render uses this for service health monitoring

---

## 5. LLM Endpoint Requirements

### For Google Gemini (`LLM_PROVIDER=gemini`)
The application uses Google's official **Gemini Developer API** via the `google-genai` Python SDK.

**Requirements:**
- Valid Google AI Studio API key (free tier available)
- Model must be available in the free tier (e.g., `gemini-3.5-flash-lite`, `gemini-3.5-flash`, `gemini-3.1-flash-lite`)

### For Anthropic-compatible (`LLM_PROVIDER=anthropic`)
The application uses the **Anthropic Messages API** format (`/v1/messages`). Your endpoint must:

1. Accept `POST /v1/messages` with headers:
   - `x-api-key`: Your API key
   - `anthropic-version`: `2023-06-01`
   - `content-type`: `application/json`

2. Accept request body:
   ```json
   {
     "model": "claude-3-5-sonnet-latest",
     "max_tokens": 4096,
     "temperature": 0.0,
     "system": "You are AEGIS...",
     "messages": [{"role": "user", "content": "..."}]
   }
   ```

3. Return response in Anthropic format:
   ```json
   {
     "id": "msg_...",
     "type": "message",
     "role": "assistant",
     "content": [{"type": "text", "text": "..."}],
     "stop_reason": "end_turn"
   }
   ```

**Compatible endpoints**:
- Official Anthropic: `https://api.anthropic.com`
- Anthropic-compatible proxies (OpenRouter, LiteLLM, etc.)
- Self-hosted proxies with Anthropic API compatibility

**Incompatible**: OpenAI Chat Completions (`/v1/chat/completions`) — the provider uses Anthropic's `/v1/messages` endpoint.

---

## 6. SQLite Persistence Limitation ⚠️

**On Render's Free/Starter tiers, the filesystem is ephemeral.**

- The `aegis.db` file is created in the working directory
- **All investigation data is lost on every deploy, restart, or scaling event**
- This is acceptable for a demo/prototype but NOT for production

### Production Options (if needed later):
1. **Render PostgreSQL** (recommended): Add a managed PostgreSQL database, update `DATABASE_PATH` to a connection string like `postgresql://user:pass@host/db`, and migrate to SQLAlchemy + asyncpg.
2. **External Database**: Use Neon, Supabase, or any PostgreSQL provider.
3. **Persistent Disk** (Render paid): Attach a persistent disk and mount it at `/data`, then set `DATABASE_PATH=/data/aegis.db`.

---

## 7. Deployment Steps

### Option A: Via Render Dashboard (Recommended)

1. **Connect Repository**: Link your GitHub repo to Render
2. **Create Web Service**:
   - **Name**: `aegis-copilot`
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app:app --host 0.0.0.0 --port $PORT`
3. **Add Environment Variables** (Settings → Environment):

   **For Gemini (recommended for free tier):**
   - `LLM_PROVIDER` = `gemini`
   - `GEMINI_API_KEY` = your Google AI Studio API key
   - `GEMINI_MODEL` = `gemini-3.5-flash-lite`
   - `ENVIRONMENT` = `production`
   - `GITHUB_TOKEN` = (optional) your GitHub PAT

   **For Anthropic-compatible:**
   - `LLM_PROVIDER` = `anthropic`
   - `LLM_API_KEY` = your API key
   - `LLM_BASE_URL` = your endpoint (e.g., `https://api.anthropic.com`)
   - `LLM_MODEL` = `claude-3-5-sonnet-latest`
   - `ENVIRONMENT` = `production`
   - `GITHUB_TOKEN` = (optional) your GitHub PAT

4. **Health Check Path**: `/health`
5. **Deploy**

### Option B: Via `render.yaml` (Infrastructure as Code)

Create `render.yaml` in repo root:
```yaml
services:
  - type: web
    name: aegis-copilot
    runtime: python
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app:app --host 0.0.0.0 --port $PORT
    healthCheckPath: /health
    envVars:
      - key: LLM_PROVIDER
        value: gemini
      - key: GEMINI_API_KEY
        sync: false  # Set manually in dashboard
      - key: GEMINI_MODEL
        value: gemini-3.5-flash-lite
      - key: ENVIRONMENT
        value: production
```

Then create service from the YAML in Render dashboard.

---

## 8. Post-Deployment Verification

After deployment, test these endpoints on your live URL (`https://your-app.onrender.com`):

```bash
# Health check
curl https://your-app.onrender.com/health

# Dashboard
curl https://your-app.onrender.com/

# API dashboard stats
curl https://your-app.onrender.com/api/dashboard

# Create test investigation (manual)
curl -X POST https://your-app.onrender.com/api/investigations/manual \
  -H "Content-Type: application/json" \
  -d '{"title":"Deploy test","description":"Verify cloud deployment works","labels":["test"]}'
```

---

## 9. Local Development vs Cloud Configuration

| Setting | Local Development | Cloud (Render) |
|---------|-------------------|----------------|
| `LLM_PROVIDER` | `gemini` or `anthropic` | `gemini` (free tier) or `anthropic` |
| `GEMINI_API_KEY` | Your Google AI Studio key | Same |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Same |
| `LLM_API_KEY` | `ANTHROPIC_AUTH_TOKEN` from env | Your API key for hosted endpoint |
| `LLM_BASE_URL` | `http://127.0.0.1:31415` (Claude Code proxy) | `https://api.anthropic.com` or your hosted proxy |
| `LLM_MODEL` | `claude-3-5-sonnet-latest` | Same or model supported by your endpoint |
| `DATABASE_PATH` | `aegis.db` (local file) | `aegis.db` (ephemeral) or Postgres URL |
| `ENVIRONMENT` | `development` | `production` |

**No code changes required** — all configuration is via environment variables.

---

## 10. Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| `500` on investigation | LLM endpoint unreachable | Verify `LLM_PROVIDER` and corresponding API key/URL |
| `401` / `403` from Gemini | Invalid API key or permission | Check `GEMINI_API_KEY` in Google AI Studio; ensure API enabled |
| `429` from Gemini | Rate limit / quota exceeded | Wait or upgrade tier; free tier has limits |
| `400` from GitHub | Rate limited or invalid repo | Add `GITHUB_TOKEN` or check repo/issue |
| Dashboard blank | Static files not served | Ensure `static/` folder exists in build |
| Health check fails | App not starting | Check Render logs for startup errors |
| Database empty on redeploy | Ephemeral filesystem | Expected behavior; use Postgres for persistence |

---

## 11. Security Checklist ✅

- [ ] No API keys in `.env.example`, code, or docs
- [ ] `.env` in `.gitignore`
- [ ] API keys only in Render Environment Variables (encrypted)
- [ ] `ENVIRONMENT=production` disables auto-reload
- [ ] HTTPS enforced by Render automatically

---

## Summary

| Item | Status |
|------|--------|
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app:app --host 0.0.0.0 --port $PORT` |
| Health Check | `/health` ✅ |
| Static Files | Served at `/static/` ✅ |
| LLM Config | Dual provider: `gemini` + `anthropic` ✅ |
| SQLite Warning | Ephemeral on Render Free tier — data resets on deploy ⚠️ |
| Tests | 14/14 passing ✅ |

**The application is ready for Render deployment.** Configure the required environment variables in the Render dashboard and deploy.