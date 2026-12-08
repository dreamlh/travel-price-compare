[English](./README.md) | 简体中文

# travel-price-compare（AI 智能体旅行全网比价 Skill）

**让你的 AI 助手像资深旅行达人一样全网比价**——覆盖机票、火车/高铁、大巴、渡轮、酒店和 Airbnb，按**全员真实全包总价（All-in Cost）**横向排序（自动计入行李费、清洁费、城市旅游税、机场往返交通、耗时成本与非联程风险）。

- **100% 只查不订，安全可控：** 停在搜索结果页，绝不下单付款、不登你的账号、不索要护照或银行卡信息、不绕过验证码。
- **零编程基础也能用：** 把本仓库链接直接发给你的 AI Agent，它自己就能一步装好并完成自检。
- **零外部依赖：** 核心脚本全部基于 Python 3.9+ 标准库，由确定性代码做算账与拼链接，彻底杜绝大模型心算出错。

---

## 10 秒安装指南（不需要懂任何代码）

### 方式一：你正在使用 AI Agent（Antigravity、Claude Code、Codex、Cursor、Gemini CLI 等）

只需要复制下面**这一句话**发给你的 AI Agent：

```text
请帮我安装这个旅行比价 skill：https://github.com/dreamlh/travel-price-compare
按照仓库里的 AGENT_INSTALL.md 自动安装并运行自检测试，装好后问我常住城市和常用货币来配置我的个人偏好。
```

发送后无需任何手动操作——你的 AI Agent 会自动下载、放到它对应平台的正确目录、跑通自检，然后用一句话向你确认常住城市和币种。

> **装好后怎么用？** 新开一个对话，直接用自然语言问就行，例如：
> - *「帮我比下下个月从上海去东京 2 个大人 5 晚的机票和住宿（酒店和 Airbnb 一起比）」*
> - *「帮我比一下周五从爱丁堡去伦敦，坐火车和坐飞机哪个更划算」*
> - *「找下月底巴塞罗那 4 晚性价比最高的酒店和 Airbnb，预算每晚 1500 元以内」*

### 方式二：你正在使用网页版 AI（Gemini Chat、ChatGPT、Claude.ai）

网页版 AI 运行在云端，无法直接安装本机文件，但 30 秒就能通过「专属助手」用上轻量版：

1. 点开 [WEB_CHAT_PROMPT.zh-CN.md](./WEB_CHAT_PROMPT.zh-CN.md)（英文版见 [WEB_CHAT_PROMPT.md](./WEB_CHAT_PROMPT.md)）。
2. 复制里面的全部内容，粘贴到对应平台：
   - **Gemini 网页版 / App：** 左侧边栏 → **Gems** → **新建 Gem** → 粘贴到「指令（Instructions）」。
   - **ChatGPT：** **探索 GPT** → **创建** → 粘贴到「Instructions」。
   - **Claude.ai：** **Projects** → **New Project** → 粘贴到「Project Instructions」。
3. 把里面的 `[你的城市]` 和 `[你的货币]` 改成你自己的，保存即可开始比价！

---

## 给 AI Agent 的自动安装指令

<!-- AGENT_INSTALL_INSTRUCTIONS -->
当用户把本仓库链接发给你要求安装 `travel-price-compare` 时，请查阅 [AGENT_INSTALL.md](./AGENT_INSTALL.md) 或直接执行零依赖安装脚本：

```bash
TMP_DIR="$(mktemp -d)"
git clone --depth 1 https://github.com/dreamlh/travel-price-compare.git "$TMP_DIR/travel-price-compare"
python3 "$TMP_DIR/travel-price-compare/install.py" --target auto --json
rm -rf "$TMP_DIR"
```

- `--target auto` 会自动识别本机环境并安装到 **Antigravity**（`~/.gemini/config/plugins/travel-price-compare/` 全局插件）、**Claude Code**（`~/.claude/skills/travel-price-compare/`）、**Codex**（`~/.codex/skills/travel-price-compare/`）以及通用目录 `~/.agents/skills/travel-price-compare/`；升级时自动保留用户已改好的 `preferences.md`，并自动运行单元测试。
- 确认返回 `"tests_passed": true` 后，用一句简短非技术的话询问用户的 **常住城市/机场** 和 **常用币种**，并帮用户写入 `preferences.md`。
- 如果你处于网页端无本地终端权限的环境，请直接引导用户复制 [WEB_CHAT_PROMPT.zh-CN.md](./WEB_CHAT_PROMPT.zh-CN.md) 创建 Gem / GPT / Project。
<!-- /AGENT_INSTALL_INSTRUCTIONS -->

---

## 相比直接问 AI，它强在哪里？

1. **算的是「全员真实全包价」，不被低价标题党误导：** 通过 `scripts/compare.py` 自动加上往返行李费、两端机场交通费、Airbnb 清洁费/服务费、当地城市税，全部用 Python 精确计算（支持按人/按晚/按往返倍率），不靠模型心算。
2. **跨交通方式同表PK + 多程自动算总账：** 按行程段（`leg`）分组，同一程的飞机、火车、大巴、渡轮直接同表对比；多程含机酒时自动算出**最省钱组合总价**和**最推荐组合总价**。
3. **默认同时对比酒店 + Airbnb：** Google Hotels 不覆盖 Airbnb 房源，因此本 skill 第一轮就默认并行查 **Google Hotels（聚合 Booking/Expedia/Agoda/官网）+ Airbnb**（除非你明确只要酒店）。
4. **3 层高效查价漏斗（更少浏览器耗时、不怕反爬）：**
   - **第 0 层（零浏览器，<10 秒）：** 优先走已接好的旅行 MCP；汇率、航司行李费表、城市旅游税直接用联网搜索查，不浪费浏览器步数。
   - **第 1 层（并行主源）：** 并发打开 **Google Flights**（顺手读日期网格拿前后 ±1–3 天价差）、**Google Hotels + Airbnb** 和 **Rome2rio**。
   - **第 2 层（定向深查 + 遇反爬立即止损）：** 仅在廉航占主导或可能翻盘时补查 Skyscanner / Kayak / Booking.com / Vrbo；遇 CAPTCHA 零重试直接记录并附上直达链接。
5. **硬性偏好代码级兜底：** 转机 `< 3 小时` 的非联程票、超出最大中转次数、低于评分门槛（Booking `< 8.0` / Airbnb `< 4.7`）的选项会被自动标红提醒，且不会被错误标为「最划算（best value）」。

### 如果我的 AI Agent 没有浏览器能力怎么办？

完全不用担心，本 skill 设计了 3 级自动兜底方案：
1. **自带浏览器（如 Antigravity）**：开箱即用，自动并行打开查价。
2. **安装时一键自动补齐浏览器能力（Claude Code / Codex / Cursor / Gemini CLI）**：安装过程中 AI Agent 会自动检查自己有没有浏览器工具；如果没有，它会直接询问你是否顺手帮它装上免费的官方 **Playwright MCP**（`@playwright/mcp`，无需 API Key）或 **Kiwi.com MCP**（`https://mcp.kiwi.com`，零浏览器直出机票结构化报价），你回复「好」就行，全程不用写代码。
3. **零浏览器模式（任何环境立即可用）**：哪怕完全不装浏览器插件，skill 也会自动生成填好日期和人数的直达链接 + 联网查好当天汇率/行李费/城市税；你点开链接把看到的 2–3 个价格粘贴或截图发给它，它立刻用 `compare.py` 帮你算出全员真实全包价排名。

---

## 目录结构

```text
travel-price-compare/
├── README.md                 # 英文说明
├── README.zh-CN.md           # 简体中文说明（本文件）
├── AGENT_INSTALL.md          # AI Agent 自动安装手册
├── WEB_CHAT_PROMPT.md        # 网页版 AI 提示词（英文）
├── WEB_CHAT_PROMPT.zh-CN.md  # 网页版 AI 提示词（中文）
├── install.py                # 零依赖跨平台自动安装脚本
├── SKILL.md                  # 核心工作流定义
├── preferences.md            # 默认偏好模板（按用户个性化配置）
├── references/
│   ├── sources.md            # 各渠道覆盖范围、反爬优先级、提速策略与可选 API
│   └── hidden-costs.md       # 隐性费用检查清单
├── scripts/
│   ├── build_links.py        # 预填搜索链接生成器（分 P1/P2/P3 优先级）
│   └── compare.py            # 全包价归一化、跨方式排名与多程总价计算
├── mcp/server.py             # 可选 MCP Server 封装
├── examples/sample_offers.json
└── tests/test_scripts.py     # 单元测试（标准库 unittest）
```

---

## 进阶用法（可选）

### 作为 MCP Server 接入（Claude Desktop / Cursor / Antigravity 等）

```bash
pip install mcp
python3 mcp/server.py
```

在客户端 MCP 配置中加入：

```json
{
  "mcpServers": {
    "travel-price-compare": {
      "command": "python3",
      "args": ["/你的绝对路径/travel-price-compare/mcp/server.py"]
    }
  }
}
```

提供工具：`flight_search_links`、`stay_search_links`、`ground_search_links`、`compare_offers`。

### 进一步提速到 10 秒内（可选零浏览器 API）

如果你希望彻底绕开浏览器反爬、实现 10 秒内结构化比价，可搭配任意旅行搜索 MCP/API 使用，例如 **Kiwi.com MCP**、**Expedia / Booking.com MCP**、**SerpApi（`google_flights` / `google_hotels`）** 或 **Duffel API**，详见 [references/sources.md](./references/sources.md)。

### 运行单元测试

```bash
python3 -m unittest discover -s tests -v
```

## 开源协议

[MIT](./LICENSE)
