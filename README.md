# Patria

AI-agent-friendly CLI for Interactive Brokers trading. Stocks, options, spreads, and order management across 170+ global markets.

Built for AI agents (Claude Code, Codex, Gemini CLI, Cline, Cursor, and more) with structured JSON output, non-interactive mode, and meaningful exit codes. Works great for humans too.

## Installation

```bash
pip install patria

# Or with MCP server support
pip install patria[mcp]

# Development
pip install patria[all]
```

## Prerequisites

**IB Gateway or TWS must be running** — Patria connects to Interactive Brokers via the TWS API.

### Option A: IB Gateway (Recommended)

1. Download [IB Gateway](https://www.interactivebrokers.com/en/trading/ibgateway-stable.php)
2. Log in with your IB credentials
3. Enable API connections in Configure > Settings > API > Settings:
   - Check "Enable ActiveX and Socket Clients"
   - Note the port: **7497** (paper) or **7496** (live)

### Option B: Docker

```bash
docker run -d --name ib-gateway \
  -p 7497:7497 \
  -e TWS_USERID=your_username \
  -e TWS_PASSWORD=your_password \
  -e TRADING_MODE=paper \
  ghcr.io/gnzsnz/ib-gateway:stable
```

## Quickstart

```bash
# 1. Initialize config
patria config init

# 2. Enable trading (disabled by default for safety)
patria config set trading.enabled true

# 3. Test connection
patria connect paper

# 4. Search for a stock
patria search AAPL

# 5. Get a quote
patria quote AAPL

# 6. Buy shares (paper trading)
patria stock buy AAPL --qty 10 --limit 150

# 7. Check your order
patria order list

# 8. View positions
patria account positions
```

## Command Reference

### Connection

```bash
patria connect paper           # Connect to paper trading (port 7497)
patria connect live            # Connect to live trading (port 7496)
patria connect status          # Show connection status
```

### Search

```bash
patria search SYMBOL                        # Find contracts
patria search SYMBOL --type stock           # Filter: stock, option, future, forex
patria search SYMBOL --exchange NYSE        # Filter by exchange
patria search SYMBOL --currency GBP         # Filter by currency
```

### Quotes

```bash
patria quote SYMBOL                         # Get market quote
patria quote SYMBOL --conid 265598          # By exact contract ID
patria quote SYMBOL --exchange ASX --currency AUD
```

### Stock Trading

```bash
patria stock buy SYMBOL --qty N             # Market order
patria stock buy SYMBOL --qty N --limit P   # Limit order
patria stock buy SYMBOL --qty N --stop P    # Stop order
patria stock buy SYMBOL --qty N --stop P --limit P  # Stop-limit
patria stock sell SYMBOL --qty N            # Sell

# Additional flags:
#   --tif DAY|GTC|IOC        Time in force (default: DAY)
#   --extended-hours         Outside regular trading hours (limit orders only)
#   --conid ID               Exact contract ID
#   --exchange EXCH          Exchange
#   --primary-exchange EXCH  Primary exchange
#   --currency CUR           Currency
```

### Options Trading

```bash
# View chain
patria options chain SYMBOL
patria options chain SYMBOL --expiry 20260320 --type call --strikes 5

# Buy/sell options
patria options buy SYMBOL --expiry 20260320 --strike 200 --right call --qty 1
patria options sell SYMBOL --expiry 20260320 --strike 200 --right put --qty 1 --limit 5.00

# Spreads
patria options spread SYMBOL --expiry 20260320 --type vertical --buy 200c --sell 210c --qty 1
patria options spread SYMBOL --expiry 20260320 --type vertical --buy 190p --sell 200p --qty 1 --limit 3.50
```

### Order Management

```bash
patria order list                           # List open orders
patria order status ORDER_ID                # Order details
patria order cancel ORDER_ID                # Cancel order
patria order cancel --all --yes             # Cancel all orders
patria order modify ORDER_ID --limit 155    # Modify order
```

### Account

```bash
patria account summary                      # Net liq, buying power, P&L
patria account positions                    # All positions
patria account positions --type stock       # Stock positions only
```

### Configuration

```bash
patria config init                          # Create config file
patria config show                          # Show current config
patria config set trading.enabled true      # Update a value
```

## Agent Integration

### Global Flags

Every command supports:
- `--json` — Structured JSON output
- `--yes` / `-y` — Skip confirmations

Agents should always pass both: `patria stock buy AAPL --qty 10 --limit 150 --yes --json`

### JSON Output Format

```json
// Success
{"ok": true, "data": { ... }}

// Error
{"ok": false, "error": {"code": "AMBIGUOUS_CONTRACT", "message": "...", "detail": { ... }}}
```

### Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | General error |
| 2 | Validation / safety rejected |
| 3 | Connection error |
| 4 | Ambiguous contract — retry with `--conid` |

### SKILL.md (Agent Skills Standard)

Patria ships a [SKILL.md](https://agentskills.io/specification) for agents that support the Agent Skills standard:

```bash
patria skill install    # Auto-install to detected agent directories
```

| Platform | Install Path |
|----------|-------------|
| Claude Code | `~/.claude/skills/patria/SKILL.md` |
| Codex CLI | `~/.agents/skills/patria/SKILL.md` |
| OpenClaw | `~/.openclaw/skills/patria/SKILL.md` |
| Gemini CLI | Reads SKILL.md via convention |
| GitHub Copilot | Same Agent Skills standard |
| Cursor | Same Agent Skills standard |

### MCP Server

For agents supporting the Model Context Protocol:

```bash
patria mcp-serve    # Launch stdio MCP server
```

**Agent configuration:**

```bash
# Claude Code
claude mcp add --transport stdio patria -- patria mcp-serve

# Cline — add to cline_mcp_settings.json:
# {"mcpServers": {"patria": {"command": "patria", "args": ["mcp-serve"]}}}

# Goose — add to ~/.config/goose/config.yaml:
# extensions:
#   patria:
#     type: stdio
#     cmd: patria
#     args: [mcp-serve]

# OpenCode — add to opencode.json:
# {"mcpServers": {"patria": {"command": "patria", "args": ["mcp-serve"]}}}

# Gemini CLI — add to ~/.gemini/settings.json:
# {"mcpServers": {"patria": {"command": "patria", "args": ["mcp-serve"]}}}
```

MCP tools: `search_contracts`, `get_quote`, `get_options_chain`, `buy_stock`, `sell_stock`, `buy_option`, `sell_option`, `place_spread`, `list_orders`, `cancel_order`, `get_positions`, `account_summary`.

### Agent Coverage Matrix

| Agent | SKILL.md | MCP | Coverage |
|-------|----------|-----|----------|
| Claude Code | Yes | Yes | Full |
| OpenAI Codex | Yes | Yes | Full |
| Gemini CLI | Yes | Yes | Full |
| Cline | — | Yes | Full |
| Goose | — | Yes | Full |
| OpenCode | — | Yes | Full |
| OpenClaw | Yes | — | Full |
| GitHub Copilot | Yes | Yes | Full |
| Cursor | Yes | Yes | Full |
| Aider | — | — | Via bash* |

*Aider has no plugin system. Use AiderDesk for MCP support, or run `patria` alongside Aider.

## Configuration

Config file: `~/.config/patria/config.toml`

```toml
[broker]
backend = "tws"

[broker.tws]
host = "127.0.0.1"
port = 7497          # 7497 = paper, 7496 = live
client_id = 1

[trading]
enabled = false       # must explicitly enable
paper_only = true     # only paper trading by default
max_order_pct = 0.10  # max 10% of account per order
require_confirmation = true
daily_order_limit = 50

[defaults]
exchange = "SMART"
currency = "USD"
```

Settings are loaded from: environment variables > `.env` > `config.toml` > defaults.

Env var format: `PATRIA_TWS_PORT=7497`, `PATRIA_TRADING_ENABLED=true`.

## Safety

Patria includes a safety layer that runs before every order, even with `--yes`:

- **Trading must be enabled** — disabled by default
- **Paper-only mode** — blocks live orders by default
- **Position size limit** — rejects orders exceeding `max_order_pct` of account
- **Price sanity** — warns if limit price is >10% from last price
- **Daily order limit** — caps orders per day
- **Duplicate detection** — warns on same contract+action+qty within 60s
- **Extended hours** — rejects market orders outside RTH
- **Whole shares only** — IB API does not support fractional shares

All actions are logged to `~/.local/share/patria/audit.log` (JSON lines format).

## Limitations

1. **No fractional shares** — IB API does not support fractional stock orders
2. **Market data subscriptions** — real-time quotes require paid IB subscriptions; data is delayed 15 min without them
3. **Extended hours: limit orders only** — IB rejects market orders outside RTH
4. **GTC expiry** — GTC orders auto-cancel at end of next calendar quarter
5. **Daily gateway restart** — IB Gateway restarts ~11:45 PM ET daily
6. **One client per clientId** — only one connection per clientId; use different IDs for multiple tools
7. **LSE GBX vs GBP** — some LSE stocks priced in pence (GBX), not pounds (GBP)
8. **Options multiplier** — standard US options = 100 shares per contract; non-US may differ

## License

MIT
