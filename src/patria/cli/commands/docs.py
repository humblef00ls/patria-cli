"""Docs command: patria docs — print command reference to stdout."""

from __future__ import annotations

import typer

app = typer.Typer(invoke_without_command=True)


COMMAND_REFERENCE = """\
PATRIA — AI-Agent-Friendly CLI for Interactive Brokers

COMMANDS:

  patria connect paper              Connect to IB Gateway paper trading (port 7497)
  patria connect live               Connect to IB Gateway live trading (port 7496)
  patria connect status             Show connection status

  patria search SYMBOL              Search for contracts matching a symbol
    --type stock|option|future|forex  Filter by security type
    --exchange EXCHANGE               Filter by exchange
    --currency CURRENCY               Filter by currency

  patria quote SYMBOL               Get market quote (bid/ask/last/volume)
    --conid ID                        Exact contract ID
    --exchange EXCHANGE               Exchange
    --currency CURRENCY               Currency

  patria stock buy SYMBOL           Buy stock
    --qty N                           Number of shares (required, whole shares only)
    --limit PRICE                     Limit price (limit order)
    --stop PRICE                      Stop price (stop order)
    --tif DAY|GTC|IOC                 Time in force (default: DAY)
    --extended-hours                  Allow fills outside RTH (requires limit)
    --conid ID                        Exact contract ID
    --exchange EXCHANGE               Exchange
    --currency CURRENCY               Currency

  patria stock sell SYMBOL          Sell stock (same flags as buy)

  patria options chain SYMBOL       Show options expirations and strikes
    --expiry YYYYMMDD                 Filter to expiration
    --type call|put                   Filter by right
    --strikes N                       Show nearest N strikes
    --greeks                          Include Greeks (slower)

  patria options buy SYMBOL         Buy option contracts
    --expiry YYYYMMDD                 Expiration date (required)
    --strike PRICE                    Strike price (required)
    --right call|put                  Call or put (required)
    --qty N                           Number of contracts (required)
    --limit PRICE                     Limit price
    --conid ID                        Exact contract ID

  patria options sell SYMBOL        Sell option contracts (same flags as buy)

  patria options spread SYMBOL      Place multi-leg spread
    --expiry YYYYMMDD                 Expiration date (required)
    --type vertical|calendar|...      Spread type (required)
    --buy STRIKE[c|p]                 Buy leg (e.g., 200c)
    --sell STRIKE[c|p]                Sell leg (e.g., 210c)
    --qty N                           Number of spreads
    --limit PRICE                     Net debit/credit limit

  patria order list                 List all open orders
  patria order status ORDER_ID      Get order status
  patria order cancel ORDER_ID      Cancel an order
    --all                             Cancel ALL orders (requires --yes)
  patria order modify ORDER_ID      Modify an order
    --limit PRICE                     New limit price
    --qty N                           New quantity

  patria account summary            Account summary (net liq, buying power, P&L)
  patria account positions          Current positions
    --type stock|option               Filter by type

  patria config init                Create config file
  patria config show                Show current config
  patria config set KEY VALUE       Update config value

  patria skill install              Install SKILL.md to agent directories
  patria mcp-serve start            Launch MCP server (stdio)

GLOBAL FLAGS:
  --json                            Output as JSON (agent mode)
  --yes / -y                        Skip confirmations (agent mode)

EXIT CODES:
  0  Success
  1  General error
  2  Validation / safety rejected
  3  Connection error
  4  Ambiguous contract (use --conid to resolve)

JSON ENVELOPE:
  Success: {"ok": true, "data": {...}}
  Error:   {"ok": false, "error": {"code": "...", "message": "...", "detail": {...}}}

AGENT WORKFLOW:
  1. patria search AAPL --json           # Find conId
  2. patria quote AAPL --conid ID --json # Get price
  3. patria stock buy AAPL --qty 10 --conid ID --limit 150 --yes --json  # Trade

For more info: https://github.com/your-org/patria-cli
"""


@app.callback(invoke_without_command=True)
def docs() -> None:
    """Print full command reference to stdout.

    Useful for agents to self-discover available commands.
    """
    typer.echo(COMMAND_REFERENCE)
