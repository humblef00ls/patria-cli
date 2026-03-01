---
name: patria
description: AI-agent-friendly CLI for Interactive Brokers — stocks, options, spreads, orders, and account management across 170+ global markets.
version: 0.1.0
allowed-tools:
  - Bash(patria *)
requires:
  bins:
    - patria
---

# Patria — Interactive Brokers Trading CLI

Trade stocks and options on Interactive Brokers from the command line. Designed for AI agents.

## Quick Start

Always use `--json --yes` flags for structured output and non-interactive mode.

## Commands

### Search for Contracts
```bash
# Find a US stock
patria search AAPL --json

# Find contracts on a specific exchange
patria search RIO --exchange ASX --currency AUD --json

# Search for options
patria search AAPL --type option --json
```

### Get Quotes
```bash
# Quote by symbol
patria quote AAPL --json

# Quote by exact contract ID (preferred — no ambiguity)
patria quote AAPL --conid 265598 --json
```

### Stock Trading
```bash
# Market order
patria stock buy AAPL --qty 10 --yes --json

# Limit order
patria stock buy AAPL --qty 10 --limit 150.00 --yes --json

# Stop-limit order
patria stock buy AAPL --qty 10 --stop 145 --limit 144 --yes --json

# Sell
patria stock sell AAPL --qty 10 --yes --json

# With exact contract ID
patria stock buy AAPL --qty 10 --conid 265598 --limit 150 --yes --json
```

### Options Trading
```bash
# View chain
patria options chain AAPL --json
patria options chain AAPL --expiry 20260320 --type call --strikes 5 --json

# Buy call
patria options buy AAPL --expiry 20260320 --strike 200 --right call --qty 1 --yes --json

# Sell put
patria options sell AAPL --expiry 20260320 --strike 190 --right put --qty 1 --limit 5.00 --yes --json

# Vertical spread (bull call)
patria options spread AAPL --expiry 20260320 --type vertical --buy 200c --sell 210c --qty 1 --yes --json
```

### Order Management
```bash
# List open orders
patria order list --json

# Check order status
patria order status 12345 --json

# Modify order
patria order modify 12345 --limit 155.00 --yes --json

# Cancel order
patria order cancel 12345 --yes --json

# Cancel all orders
patria order cancel --all --yes --json
```

### Account
```bash
# Account summary
patria account summary --json

# Positions
patria account positions --json
patria account positions --type stock --json
```

## Recommended Workflow

1. **Search** to find the contract ID:
   ```bash
   patria search AAPL --json
   ```
2. **Quote** using the conId:
   ```bash
   patria quote AAPL --conid 265598 --json
   ```
3. **Trade** using the conId:
   ```bash
   patria stock buy AAPL --qty 10 --conid 265598 --limit 150 --yes --json
   ```
4. **Monitor**:
   ```bash
   patria order list --json
   ```

## JSON Output Format

All commands return a consistent envelope:

**Success:**
```json
{"ok": true, "data": { ... }}
```

**Error:**
```json
{"ok": false, "error": {"code": "AMBIGUOUS_CONTRACT", "message": "...", "detail": {"candidates": [...]}}}
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | General error |
| 2 | Validation / safety rejected |
| 3 | Connection error |
| 4 | Ambiguous contract — use `--conid` to resolve |

## Error Handling

- **Exit code 4 (ambiguous):** The `detail.candidates` array contains matching contracts. Retry with `--conid <id>` from one of the candidates.
- **Exit code 3 (connection):** IB Gateway may not be running. Check with `patria connect status --json`.
- **Exit code 2 (validation):** Trading may be disabled or order exceeds limits. Check error message.

## Important Notes

- IB does NOT support fractional shares. Use whole numbers for `--qty`.
- Market orders are rejected outside regular trading hours. Use `--limit` with `--extended-hours`.
- Options multiplier is typically 100 (price × 100 = actual cost per contract).
- Use `--conid` whenever possible for unambiguous contract identification.
- GTC orders auto-expire at end of the next calendar quarter.
