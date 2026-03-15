# 🧠 Second Brain — Personal Knowledge Aggregator

> Capture everything you save across every platform. Agents process it. The knowledge graph maps it. All local. $0 forever.

## Architecture

```
📱 Mobile: Any App → Share → Telegram Bot
🖥  Browser: Extension → Deep Context (HTML/Selection)
📺 YouTube: Auto-pull liked/saved (every 4h)
📰 RSS/Blogs: Auto-pull feeds (every 4h)
        ↓
[Agent 1] Modular Extractors (Twitter, LinkedIn, YouTube, Playwright + Vision Fallback)
[Agent 2] Understanding: Summary, Tags, Thematic Density (Ollama)
[Agent 3] Knowledge Graph: Semantic Clusters (K-Means) + D3 Visualization
[Agent 4] Synthesis: High-level insights + Cross-cluster linking
[Agent 5] Resurface: Morning digest on Telegram
        ↓
SQLite + FTS5 — Vector Embeddings (Nomic) — All Local
        ↓
localhost:3000 — Inbox, Semantic Search, RAG Chat, Graph
```

## Quick Start

### 1. Install
```bash
git clone <repo> second-brain
cd second-brain
chmod +x setup.sh && ./setup.sh
```

### 2. Get your Telegram bot token
1. Open Telegram → search `@BotFather`
2. Send `/newbot` → follow prompts
3. Copy the token

### 3. Get your Telegram chat ID
1. Message `@userinfobot` on Telegram
2. Copy the ID it replies with

### 4. Configure
```bash
cd backend
cp .env.example .env
# Edit .env:
#   TELEGRAM_BOT_TOKEN=your_token
#   TELEGRAM_ALLOWED_CHAT_IDS=your_chat_id
```

### 5. Start
```bash
# Start Backend
cd backend
uv run python main.py

# Start Frontend (separate terminal)
cd frontend
npm run dev
```

### 6. Test
```bash
curl http://localhost:8000/api/health
# → {"status":"ok","version":"1.1.0"}
```

### 7. Start saving!
Share any URL to your Telegram bot from any app on your phone.

---

## API Reference

### 📰 Articles
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/articles` | List & Search (limit, offset, platform, search, is_read) |
| GET | `/api/articles/{id}` | Detail + Related Neural Connections |
| POST | `/api/articles` | Save URL (Extension / Clip) |
| PATCH | `/api/articles/{id}` | Update (read, star, notes, tags) |
| DELETE | `/api/articles/{id}` | Permanently remove |
| POST | `/api/articles/bulk` | Bulk Action (read, star, archive, delete) |
| GET | `/api/articles/{id}/export`| Export to Obsidian/Markdown |

### 🤖 Intelligence & Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat` | RAG Chat with your Brain |
| GET | `/api/chat/semantic-search`| Vector search query |
| GET | `/api/insights` | Recent AI Graph Analysis findings |

### 🌐 Knowledge Graph
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/graph` | Full D3.js Graph JSON |
| GET | `/api/graph/entity/{id}/articles` | Filtered articles by graph node |

### 📡 Data & Feeds
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/feeds` | List all active RSS/YouTube feeds |
| POST | `/api/feeds` | Add new RSS/YouTube feed |
| DELETE | `/api/feeds/{id}` | Deactivate crawler for a feed |
| POST | `/api/digest/send` | Force trigger Telegram digest |

### ⚙️ System & Admin
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Status check (v1.1.0) |
| GET | `/api/system/notifications`| Header counters (unread/pending) |
| GET | `/api/system/config` | Persisted configuration settings |
| PATCH | `/api/system/config` | Update theme or crawl intervals |
| GET | `/api/system/queue` | Detailed crawler/agent queue status |
| GET | `/api/system/export` | Full Brain Database JSON Export |
| GET | `/api/stats` | Reading velocity & system metrics |
| GET | `/api/logs` | Real-time system logs |
| POST | `/api/share` | Generate public sharing token |
| GET | `/api/share/view/{token}`| View publicly shared content |

---

## Adding RSS Feeds

```bash
# Medium author
curl -X POST http://localhost:8000/api/feeds \
  -H "Content-Type: application/json" \
  -d '{"url":"https://medium.com/@karpathy/feed","name":"Andrej Karpathy","category":"ai"}'

# Substack
curl -X POST http://localhost:8000/api/feeds \
  -H "Content-Type: application/json" \
  -d '{"url":"https://lethain.com/feeds/","name":"Will Larson","category":"engineering"}'

# Dev.to author
curl -X POST http://localhost:8000/api/feeds \
  -H "Content-Type: application/json" \
  -d '{"url":"https://dev.to/feed/swyx","name":"swyx","category":"ai"}'
```

---

## macOS Service (auto-start on login)

```bash
# Install as launchd service
launchctl load ~/Library/LaunchAgents/com.secondbrain.backend.plist

# Start/stop
launchctl start com.secondbrain.backend
launchctl stop com.secondbrain.backend

# View logs
tail -f /tmp/secondbrain.log

# Uninstall service
launchctl unload ~/Library/LaunchAgents/com.secondbrain.backend.plist
```

---

## Ollama / LLM

Second Brain uses Ollama running locally. The default model is `phi3:mini` (2.3GB).

```bash
# Change model in .env:
# OLLAMA_MODEL=mistral   (better quality, 4.5GB)
# OLLAMA_MODEL=llama3.1  (best quality, 5GB)

# Manually pull a model
ollama pull mistral
```

If Ollama is unavailable, Agent 2 falls back to rule-based keyword tagging automatically.

---

## Project Structure

```
second-brain/
├── backend/                     # Python 3.12+ (uv workspace)
│   ├── main.py                  # FastAPI entry point
│   ├── config.py                # Settings from .env
│   ├── database.py              # SQLite schema + Vector helpers
│   ├── worker.py                # Background task processor
│   ├── scheduler.py             # Global job orchestration
│   ├── agents/                  # AI logic (Orchestrator, Clustering, Synthesis)
│   ├── collectors/              # RSS, YouTube, Telegram collectors
│   ├── routers/                 # Modular API routes
│   └── tests/                   # Pytest suite (Agent lifecycles, etc.)
├── frontend/                    # Next.js 14 Dashboard
│   ├── src/app/layout.tsx       # Root layout (SSR optimized)
│   ├── src/components/          # UI Components (D3, Chat, etc.)
│   └── src/hooks/               # Data fetching & state logic
├── launchd/                     # macOS System services
├── setup.sh                     # Monorepo initialization script
└── pyproject.toml               # UV Workspace configuration
```

---

## Phases

| Phase | Status | Description |
|-------|--------|-------------|
| 1-8 | ✅ | Core Collectors, Extractors, Graph, Search, UI |
| 9 | ✅ | Monorepo Refactor & UV Workspace |
| 10 | ✅ | Live Notifications & UX Polish |
| 11 | ✅ | SSR Optimization & Agent Reliability Tests |

---

## Privacy

Everything runs on your Mac. No data leaves your machine. The only external connections are:
- Telegram API (to receive/send messages)
- YouTube Data API (if configured)
- RSS feeds (to fetch content)
- URLs you share (to extract article text)
