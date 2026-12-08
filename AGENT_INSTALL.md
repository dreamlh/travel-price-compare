# Auto-Install Guide for AI Agents

> **Audience:** AI coding / desktop agents (Antigravity, Claude Code, Codex, Cursor, Gemini CLI, etc.) whose user just pasted this repository URL and asked you to install `travel-price-compare`.
>
> **Goal:** Install the skill completely, verify it works, and personalise `preferences.md` for a non-technical user in as few turns as possible — without making the user run any terminal commands themselves.

---

## Step 1: Clone & Run the Zero-Dependency Installer

If you have shell / command execution tools (`run_command`, `Bash`, etc.), run:

```bash
TMP_DIR="$(mktemp -d)"
git clone --depth 1 https://github.com/dreamlh/travel-price-compare.git "$TMP_DIR/travel-price-compare"
python3 "$TMP_DIR/travel-price-compare/install.py" --target auto --json
rm -rf "$TMP_DIR"
```

### What `install.py --target auto` does automatically
- Copies the skill files to the canonical path `~/.agents/skills/travel-price-compare/`.
- Preserves any existing customised `preferences.md` on upgrade.
- Auto-detects installed agent environments on the user's machine and wires them up (symlink on macOS/Linux, copy fallback on Windows):
  - **Antigravity** (`~/.gemini` present): creates a native global plugin at `~/.gemini/config/plugins/travel-price-compare/` with `plugin.json` + `skills/travel-price-compare/` (hot-reloads live, no restart required).
  - **Claude Code** (`~/.claude` present): links `~/.claude/skills/travel-price-compare/`.
  - **Codex** (`~/.codex` present): links `~/.codex/skills/travel-price-compare/`.
  - **Generic Agent Skills**: keeps `~/.agents/skills/travel-price-compare/`.
- Runs the built-in unit test suite (`tests/test_scripts.py`) and reports `"tests_passed": true`.

> **Specific target override:** If you know which agent you are and auto-detect would miss it (e.g., fresh install where `~/.claude` or `~/.gemini` does not exist yet), pass `--target antigravity`, `--target claude`, `--target codex`, or `--target all`.

### No `git` installed? (Fallback)
Download and extract the GitHub zipball with `curl` + `python3`:

```bash
TMP_DIR="$(mktemp -d)"
curl -sSL https://github.com/dreamlh/travel-price-compare/archive/refs/heads/main.zip -o "$TMP_DIR/repo.zip"
python3 -c "import zipfile, sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$TMP_DIR/repo.zip" "$TMP_DIR"
python3 "$TMP_DIR/travel-price-compare-main/install.py" --target auto --json
rm -rf "$TMP_DIR"
```

---

## Step 2: Verify Installation

1. Confirm `"tests_passed": true` in the JSON output from `install.py`.
2. **If you are Antigravity:**
   - Check that `~/.gemini/config/plugins/travel-price-compare/plugin.json` and `~/.gemini/config/plugins/travel-price-compare/skills/travel-price-compare/SKILL.md` exist.
   - Give the user the clickable link `[travel-price-compare](customization://travel-price-compare)` so they can see the plugin is enabled.
3. **If you are Cursor / another IDE with workspace rules only:**
   - Copy the skill into `<workspace>/.agents/skills/travel-price-compare/` or `<workspace>/.cursor/skills/travel-price-compare/` if your runtime does not scan `~/.agents/skills/`.

---

## Step 3: Personalise `preferences.md` (1 Friendly Question)

If `preferences_needs_setup` is `true`, ask the user **one short, plain-language question** (no technical jargon):

> Installed and tested! To make future searches faster, just tell me two things:
> 1. **Your usual departure city / airports** (e.g. London, New York, Shanghai, Tokyo)
> 2. **Your preferred currency** (e.g. USD, GBP, EUR, CNY)

Once the user replies, update `~/.agents/skills/travel-price-compare/preferences.md` directly (edit the `Home city`, `Home airports (in order)`, and `Currency` rows — or re-run `install.py` with `--home-city`, `--home-airports`, `--currency`), then invite them to try their first trip search!

---

## Step 4: If You Are a Web Chat (No Shell / No Local Filesystem)

If you are running inside **Gemini Chat, ChatGPT web, or Claude.ai** without local filesystem access:
1. Tell the user clearly that web chats cannot install local skills directly.
2. Point them to the 1-click copy-paste prompt file:
   - English: `https://github.com/dreamlh/travel-price-compare/blob/main/WEB_CHAT_PROMPT.md`
   - 中文: `https://github.com/dreamlh/travel-price-compare/blob/main/WEB_CHAT_PROMPT.zh-CN.md`
3. Guide them in 2 sentences to paste it into a **Gemini Gem**, **Custom GPT**, or **Claude Project**.
