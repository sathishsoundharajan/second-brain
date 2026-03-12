#!/bin/zsh
# ─────────────────────────────────────────────────────────────
# setup.sh — Second Brain one-command setup for macOS M3
# Usage: chmod +x setup.sh && ./setup.sh
# ─────────────────────────────────────────────────────────────

set -e

# ANSI colours (printf instead of echo -e for zsh compatibility)
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

# Always resolve script directory reliably
SCRIPT_DIR="${0:A:h}"

printf "${BLUE}"
printf "╔═══════════════════════════════════════════╗\n"
printf "║        🧠  Second Brain Setup             ║\n"
printf "║   Personal Knowledge Aggregator           ║\n"
printf "╚═══════════════════════════════════════════╝\n"
printf "${NC}\n"

# ── 1. Check prerequisites ────────────────────────────────────
printf "${YELLOW}[1/7] Checking prerequisites...${NC}\n"

if ! command -v python3 &>/dev/null; then
    printf "${RED}Python3 not found. Install from https://python.org${NC}\n"; exit 1
fi
PYTHON_VERSION=$(python3 --version | awk '{print $2}')
printf "  ✓ Python %s\n" "$PYTHON_VERSION"

if ! command -v node &>/dev/null; then
    printf "${RED}Node.js not found. Install from https://nodejs.org${NC}\n"; exit 1
fi
printf "  ✓ Node %s\n" "$(node --version)"

if ! command -v uv &>/dev/null; then
    printf "${RED}uv not found. Install with: curl -LsSf https://astral.sh/uv/install.sh | sh${NC}\n"; exit 1
fi
printf "  ✓ uv %s\n" "$(uv --version)"

# ── 2. Initialize environment ────────────────────────────────
printf "${YELLOW}[2/7] Syncing Python environment with uv...${NC}\n"
cd "$SCRIPT_DIR"
uv sync
printf "  ✓ Virtual environment ready and dependencies synced\n"

# ── 3. (Step removed — uv sync handles it) ───────────────────

# ── 4. Install and configure Ollama ──────────────────────────
printf "${YELLOW}[4/7] Setting up Ollama (local LLM)...${NC}\n"

if command -v ollama &>/dev/null; then
    printf "  ✓ Ollama already installed\n"
else
    if command -v brew &>/dev/null; then
        printf "  Installing Ollama via Homebrew...\n"
        brew install ollama -q
        printf "  ✓ Ollama installed\n"
    else
        printf "${YELLOW}  ⚠ Homebrew not found.\n"
        printf "  Install Ollama manually: https://ollama.ai/download${NC}\n"
    fi
fi

# Start Ollama if not running
if ! ollama list &>/dev/null 2>&1; then
    printf "  Starting Ollama service...\n"
    ollama serve &>/dev/null &
    sleep 4
fi

# Pull Phi-3 Mini
if ollama list 2>/dev/null | grep -q "phi3:mini"; then
    printf "  ✓ Phi-3 Mini already downloaded\n"
else
    printf "  Downloading Phi-3 Mini (~2.3GB — one time only)...\n"
    ollama pull phi3:mini
    printf "  ✓ Phi-3 Mini ready\n"
fi

# ── 5. Frontend placeholder ───────────────────────────────────
printf "${YELLOW}[5/7] Frontend (Phase 4 — not yet built)...${NC}\n"
printf "  ⚠ Next.js frontend comes in Phase 4\n"

# ── 6. Configure .env ─────────────────────────────────────────
printf "${YELLOW}[6/7] Setting up configuration...${NC}\n"

# Fix: use absolute path derived from SCRIPT_DIR
ENV_EXAMPLE="$SCRIPT_DIR/.env.example"
ENV_FILE="$SCRIPT_DIR/.env"

if [ ! -f "$ENV_EXAMPLE" ]; then
    printf "${RED}  ERROR: .env.example not found at %s${NC}\n" "$ENV_EXAMPLE"
    printf "  Make sure you extracted the zip fully.\n"
    exit 1
fi

if [ ! -f "$ENV_FILE" ]; then
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    printf "${GREEN}  ✓ Created .env from template${NC}\n"
else
    printf "  ✓ .env already exists — skipping\n"
fi

# Create required directories
mkdir -p "$SCRIPT_DIR/data"
mkdir -p "$SCRIPT_DIR/logs"
printf "  ✓ Data directories ready\n"

# ── 7. macOS launchd service ──────────────────────────────────
printf "${YELLOW}[7/7] Setting up macOS auto-start service...${NC}\n"

USERNAME=$(whoami)
PYTHON_BIN="$SCRIPT_DIR/.venv/bin/python"
PLIST_DEST="$HOME/Library/LaunchAgents/com.secondbrain.backend.plist"

mkdir -p "$HOME/Library/LaunchAgents"

cat > "$PLIST_DEST" << PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.secondbrain.backend</string>
    <key>ProgramArguments</key>
    <array>
        <string>${PYTHON_BIN}</string>
        <string>-m</string>
        <string>uvicorn</string>
        <string>main:app</string>
        <string>--host</string>
        <string>127.0.0.1</string>
        <string>--port</string>
        <string>8000</string>
    </array>
    <key>WorkingDirectory</key>
    <string>${SCRIPT_DIR}/backend</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PYTHONPATH</key>
        <string>${SCRIPT_DIR}/backend</string>
    </dict>
    <key>RunAtLoad</key>
    <false/>
    <key>KeepAlive</key>
    <true/>
    <key>ThrottleInterval</key>
    <integer>30</integer>
    <key>StandardOutPath</key>
    <string>/tmp/secondbrain.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/secondbrain_error.log</string>
</dict>
</plist>
PLIST

printf "  ✓ launchd plist written with your actual paths\n"

# ─────────────────────────────────────────────────────────────
# DONE
# ─────────────────────────────────────────────────────────────
printf "\n${GREEN}"
printf "╔══════════════════════════════════════════════════════╗\n"
printf "║              ✅  Setup Complete!                      ║\n"
printf "╚══════════════════════════════════════════════════════╝\n"
printf "${NC}\n"

printf "${CYAN}━━━ HOW TO GET YOUR TELEGRAM CHAT ID ━━━━━━━━━━━━━━━━━━━${NC}\n"
printf "\n"
printf "  Method 1 (easiest):\n"
printf "    1. Open Telegram → search @userinfobot\n"
printf "    2. Send any message to it\n"
printf "    3. It replies with your numeric ID (e.g. 123456789)\n"
printf "\n"
printf "  Method 2 (via your bot):\n"
printf "    1. After adding your bot token to .env, run:\n"
printf "       ${BLUE}cd backend && python get_chat_id.py${NC}\n"
printf "    2. Send /start to your bot on Telegram\n"
printf "    3. The script prints your chat ID\n"
printf "\n"
printf "  Method 3 (web):\n"
printf "    1. Open https://web.telegram.org\n"
printf "    2. Click your saved messages / any chat\n"
printf "    3. The URL shows: #-123456789 — that number is your ID\n"
printf "\n"
printf "${CYAN}━━━ NEXT STEPS ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}\n"
printf "\n"
printf "  1. Edit ${BLUE}%s/.env${NC}\n" "$SCRIPT_DIR"
printf "     Add: TELEGRAM_BOT_TOKEN=your_token_from_botfather\n"
printf "     Add: TELEGRAM_ALLOWED_CHAT_IDS=your_numeric_chat_id\n"
printf "\n"
printf "  2. Start the backend:\n"
printf "     ${BLUE}cd %s/backend${NC}\n" "$SCRIPT_DIR"
printf "     ${BLUE}uv run python main.py${NC}\n"
printf "\n"
printf "  3. Test it's running:\n"
printf "     ${BLUE}curl http://localhost:8000/health${NC}\n"
printf "\n"
printf "  4. Share any URL to your Telegram bot → watch it save!\n"
printf "\n"
printf "  5. Install as macOS service (auto-starts on login):\n"
printf "     ${BLUE}launchctl load ~/Library/LaunchAgents/com.secondbrain.backend.plist${NC}\n"
printf "\n"
printf "  6. View live logs:\n"
printf "     ${BLUE}tail -f /tmp/secondbrain.log${NC}\n"
printf "\n"
