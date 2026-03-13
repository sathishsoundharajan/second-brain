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
cp .env.example .env
# Edit .env:
#   TELEGRAM_BOT_TOKEN=your_token
#   TELEGRAM_ALLOWED_CHAT_IDS=your_chat_id
```

### 5. Start
```bash
cd backend
uv run python main.py
```

### 6. Test
```bash
curl http://localhost:8000/health
# → {"status":"ok","version":"1.0.0"}
```

### 7. Start saving!
Share any URL to your Telegram bot from any app on your phone.

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/api/articles` | List articles (paginated) |
| GET | `/api/articles?search=rag` | Full-text search |
| GET | `/api/articles?platform=youtube` | Filter by platform |
| GET | `/api/articles?is_read=0` | Unread only |
| GET | `/api/articles/{id}` | Article detail + related |
| POST | `/api/articles` | Save article (extension) |
| PATCH | `/api/articles/{id}/read` | Mark as read |
| PATCH | `/api/articles/{id}/archive` | Mark as archived |
| PATCH | `/api/articles/{id}/star` | Toggle star |
| DELETE | `/api/articles/{id}` | Delete |
| GET | `/api/articles/{id}/export` | Export to Markdown |
| GET | `/api/stats` | System stats |
| GET | `/api/insights` | Recent AI graph insights |
| GET | `/api/graph` | Knowledge graph JSON (D3) |
| GET | `/api/graph/entity/{id}/articles` | Entity's articles |
| GET | `/api/feeds` | RSS feeds |
| POST | `/api/feeds` | Add RSS feed |
| POST | `/api/digest/send` | Trigger morning digest |
| GET | `/api/logs` | System logs |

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
├── backend/
│   ├── main.py                  # FastAPI entry point
│   ├── config.py                # Settings from .env
│   ├── database.py              # SQLite schema + Vector helpers
│   ├── scheduler.py             # Global task orchestration
│   ├── agents/
│   │   ├── intake_agent.py      # Master dispatcher for extraction
│   │   ├── clustering_agent.py  # Thematic cluster detection (K-Means)
│   │   ├── synthesis_agent.py   # High-level cognitive synthesis
│   │   ├── search_agent.py      # Semantic & keyword search engine
│   │   └── notification_agent.py # Telegram digest delivery
│   ├── extractors/              # Modular extraction platform
│   │   ├── base.py              # Extractor interface
│   │   ├── vision.py            # Playwright + Multimodal Vision LLM fallback
│   │   └── linkedin.py, twitter.py... platforms
│   ├── collectors/
│   │   ├── telegram_collector.py
│   │   ├── youtube_collector.py
│   │   └── rss_collector.py
│   └── data/                    # SQLite database + Logs
├── frontend/                    # Next.js 14 Dashboard (PWA enabled)
├── extension/                   # Chrome extension for Deep Context Capture
├── setup.sh                     # Zero-config setup script
└── uv.lock                      # Standard dependency lock
```

---

## Phases

| Phase | Status | Description |
|-------|--------|-------------|
| 1 | ✅ | Telegram bot + FastAPI + SQLite |
| 2 | ✅ | YouTube API + RSS collectors |
| 3 | ✅ | Content extraction (trafilatura) |
| 4 | ✅ | Next.js Dashboard + Knowledge Graph |
| 5 | ✅ | Ollama AI Agents (Clustering, Synthesis) |
| 6 | ✅ | Semantic Search & RAG (Ask Your Brain) |
| 7 | ✅ | Chrome Extension (Deep Context) |
| 8 | ✅ | PWA Support & Public Sharing |

---

## Privacy

Everything runs on your Mac. No data leaves your machine. The only external connections are:
- Telegram API (to receive/send messages)
- YouTube Data API (if configured)
- RSS feeds (to fetch content)
- URLs you share (to extract article text)
