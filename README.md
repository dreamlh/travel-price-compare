English | [简体中文](./README.zh-CN.md)

# travel-price-compare

**Search-only travel price comparison skill for AI agents** — compares flights, trains, buses, ferries, hotels, and Airbnb across multiple sites and ranks options by **true all-in cost for the whole party** (bags, cleaning fees, city taxes, airport transfers, travel time, and self-transfer risk).

- **100% Search-Only & Safe:** Stops at results pages. Never books, never pays, never logs into your accounts, never asks for passport or card details, and never bypasses CAPTCHAs.
- **No Coding Required:** Just send this repository link to your AI agent and let it install itself.
- **Zero External Dependencies:** Pure Python 3.9+ standard library scripts for deterministic link building and math (no LLM mental-math mistakes).

---

## Install in 10 Seconds (No Coding Needed)

### Option 1: You use an AI Agent (Antigravity, Claude Code, Codex, Cursor, Gemini CLI, etc.)

Just copy and send **this one message** to your AI agent:

```text
Please install the travel-price-compare skill from https://github.com/dreamlh/travel-price-compare following its AGENT_INSTALL.md instructions, verify the installation, and then ask me for my home city and currency to set up my preferences.
```

That's it! Your AI agent will download the skill, place it in the exact right folder for its platform, run a self-test, and ask you one quick question for your home city and currency.

> **Tip:** Once installed, start a new conversation and try asking:
> - *"Find the cheapest and best-value way to get from London to Barcelona next month for 2 adults, plus 4 nights in a hotel or Airbnb."*
> - *"Compare train vs flight from Edinburgh to London next Friday."*
> - *"Compare hotels and Airbnbs in Tokyo for 5 nights for 2 adults under $200/night."*

### Option 2: You use a Web Chat (Gemini Chat, ChatGPT, Claude.ai)

Web chats run in the cloud and cannot install local files from GitHub automatically. Instead, you can add it in 30 seconds:

1. Open [WEB_CHAT_PROMPT.md](./WEB_CHAT_PROMPT.md) (or [中文版](./WEB_CHAT_PROMPT.zh-CN.md)).
2. Click **Copy** and paste it into:
   - **Gemini:** Left sidebar → **Gems** → **New Gem** → paste into *Instructions*.
   - **ChatGPT:** **Explore GPTs** → **Create** → paste into *Instructions*.
   - **Claude.ai:** **Projects** → **New Project** → paste into *Project Instructions*.
3. Replace `[YOUR CITY]` and `[YOUR CURRENCY]` with yours, save, and start comparing!

---

## For AI Agents (Auto-Install Instructions)

<!-- AGENT_INSTALL_INSTRUCTIONS -->
If a user sent you this URL to install `travel-price-compare`, read [AGENT_INSTALL.md](./AGENT_INSTALL.md) or run the zero-dependency installer directly:

```bash
TMP_DIR="$(mktemp -d)"
git clone --depth 1 https://github.com/dreamlh/travel-price-compare.git "$TMP_DIR/travel-price-compare"
python3 "$TMP_DIR/travel-price-compare/install.py" --target auto --json
rm -rf "$TMP_DIR"
```

- `--target auto` automatically installs for **Antigravity** (`~/.gemini/config/plugins/travel-price-compare/`), **Claude Code** (`~/.claude/skills/travel-price-compare/`), **Codex** (`~/.codex/skills/travel-price-compare/`), and generic Agent Skills (`~/.agents/skills/travel-price-compare/`), preserves any existing customised `preferences.md`, and runs the unit test suite.
- After `"tests_passed": true`, ask the user one short question for their **home city/airports** and **preferred currency**, then save them into `preferences.md`.
- If you have no shell / local filesystem access (e.g., Web Chat), direct the user to [WEB_CHAT_PROMPT.md](./WEB_CHAT_PROMPT.md).
<!-- /AGENT_INSTALL_INSTRUCTIONS -->

---

## Why This Beats Asking an AI Normally

1. **True all-in party cost, not misleading headline fares:** Automatically adds checked/cabin bags (both directions), airport transfers, Airbnb cleaning/service fees, and local city/tourist taxes using `scripts/compare.py` — no LLM arithmetic errors.
2. **Cross-mode comparison in one table:** Groups offers by `leg` so flights, trains, buses, and ferries compete head-to-head (e.g. door-to-door train vs flight + airport bus), and automatically totals multi-leg trips (**Cheapest combined** vs **Recommended combined**).
3. **Hotels AND Airbnb together by default:** Google Hotels doesn't cover Airbnb inventory, so Pass 1 searches **Google Hotels + Airbnb in parallel** (unless you ask for hotels only).
4. **Fast 3-layer browser funnel (anti-bot aware):**
   - **Layer 0 (zero browser, <10s):** Uses connected travel MCPs first; uses web search (not a browser) for FX rates, airline baggage fee tables, and city taxes.
   - **Layer 1 (parallel Pass 1):** Opens **Google Flights**, **Google Hotels + Airbnb**, and **Rome2rio** concurrently.
   - **Layer 2 (fail-fast Pass 2):** Opens Skyscanner / Kayak / Booking.com / Vrbo only when it can flip the recommendation, and aborts immediately on CAPTCHA (0 retries) while handing you the pre-filled link.
5. **Preference constraints enforced in code:** Flags and excludes tight self-transfers (`< 3h`), excess stops, or low-rated stays from `best value` while still showing them transparently in the table.

### What if my AI agent doesn't have a browser?

No problem — the skill handles this automatically in three tiers:
1. **Built-in browser** (e.g. Antigravity): works out of the box with parallel browsing.
2. **One-command auto-upgrade** (Claude Code, Codex, Cursor, Gemini CLI): during install, the agent checks its tools and offers to add the free official **Playwright MCP** (`@playwright/mcp`, zero API key) or **Kiwi.com MCP** (`https://mcp.kiwi.com`, zero-browser flight search) for you automatically.
3. **Zero-Browser Mode (works everywhere immediately):** Even with no browser at all, the skill generates exact pre-filled links, looks up FX rates / bag fees / city taxes via web search, and lets you paste or drop screenshots of 2–3 prices to get an instant all-in comparison table from `compare.py`.

---

## Project Layout

```text
travel-price-compare/
├── README.md                 # English guide (this file)
├── README.zh-CN.md           # 简体中文说明
├── AGENT_INSTALL.md          # Step-by-step auto-install guide for AI agents
├── WEB_CHAT_PROMPT.md        # Copy-paste prompt for Gemini Gem / GPT / Claude Project (EN)
├── WEB_CHAT_PROMPT.zh-CN.md  # Copy-paste prompt for Gemini Gem / GPT / Claude Project (ZH)
├── install.py                # Zero-dependency cross-platform installer
├── SKILL.md                  # Main Agent Skill workflow
├── preferences.md            # Traveller defaults template (customised per user)
├── references/
│   ├── sources.md            # Site coverage, anti-bot priority, speed tactics, APIs
│   └── hidden-costs.md       # Hidden fees checklist
├── scripts/
│   ├── build_links.py        # Pre-filled search URLs with priority tiers (stdlib Python)
│   └── compare.py            # All-in normalisation, leg ranking & combined totals (stdlib Python)
├── mcp/server.py             # Optional MCP server wrapping both scripts
├── examples/sample_offers.json
└── tests/test_scripts.py     # Unit tests (stdlib unittest)
```

---

## Advanced / Optional Setup

### Use as an MCP Server (Claude Desktop, Cursor, Antigravity, etc.)

```bash
pip install mcp
python3 mcp/server.py
```

Add to your MCP client config:

```json
{
  "mcpServers": {
    "travel-price-compare": {
      "command": "python3",
      "args": ["/absolute/path/to/travel-price-compare/mcp/server.py"]
    }
  }
}
```

Tools exposed: `flight_search_links`, `stay_search_links`, `ground_search_links`, `compare_offers`.

### Make Searches Even Faster (Optional Zero-Browser APIs)

To eliminate ~80% of browser usage and get sub-10-second, zero-CAPTCHA lookups, connect any structured travel MCP/API alongside this skill — e.g. **Kiwi.com MCP**, **Expedia / Booking.com MCP**, **SerpApi (`google_flights` / `google_hotels`)**, or **Duffel API**. See [references/sources.md](./references/sources.md).

### Run Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](./LICENSE)
