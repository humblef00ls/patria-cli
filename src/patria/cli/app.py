"""Main Typer application for Patria CLI."""

from __future__ import annotations

import sys
from typing import Optional

import typer

from patria import __version__
from patria.cli.formatters.json_output import json_error

app = typer.Typer(
    name="patria",
    help="AI-agent-friendly CLI for Interactive Brokers trading.",
    no_args_is_help=True,
    rich_markup_mode="rich",
    pretty_exceptions_enable=False,
)


class State:
    """Global CLI state."""

    json_output: bool = False
    yes: bool = False


state = State()


def _extract_global_flags() -> None:
    """Extract --json and --yes/-y from sys.argv regardless of position.

    This lets users write `patria config show --json` instead of
    requiring `patria --json config show`.
    """
    args = sys.argv[1:]
    cleaned = []
    for arg in args:
        if arg == "--json":
            state.json_output = True
        elif arg in ("--yes", "-y"):
            state.yes = True
        else:
            cleaned.append(arg)
    sys.argv = [sys.argv[0]] + cleaned


@app.callback()
def main_callback() -> None:
    """Patria — AI-agent-friendly CLI for Interactive Brokers trading."""
    pass


@app.command()
def version() -> None:
    """Print version and exit."""
    typer.echo(f"patria {__version__}")


def _register_commands() -> None:
    """Register all command groups."""
    from patria.cli.commands.connect import app as connect_app
    from patria.cli.commands.config_cmd import app as config_app
    from patria.cli.commands.search import app as search_app
    from patria.cli.commands.quote import app as quote_app
    from patria.cli.commands.stock import app as stock_app
    from patria.cli.commands.options import app as options_app
    from patria.cli.commands.order import app as order_app
    from patria.cli.commands.account import app as account_app
    from patria.cli.commands.skill import app as skill_app
    from patria.cli.commands.docs import app as docs_app
    from patria.cli.commands.mcp_cmd import app as mcp_app

    app.add_typer(connect_app, name="connect", help="Manage IB Gateway connection.")
    app.add_typer(config_app, name="config", help="Manage configuration.")
    app.add_typer(search_app, name="search", help="Search for contracts.")
    app.add_typer(quote_app, name="quote", help="Get market quotes.")
    app.add_typer(stock_app, name="stock", help="Trade stocks.")
    app.add_typer(options_app, name="options", help="Trade options.")
    app.add_typer(order_app, name="order", help="Manage orders.")
    app.add_typer(account_app, name="account", help="Account information.")
    app.add_typer(skill_app, name="skill", help="Agent skill management.")
    app.add_typer(docs_app, name="docs", help="Print command reference.")
    app.add_typer(mcp_app, name="mcp-serve", help="Launch MCP server.")


_register_commands()


def main() -> None:
    """Entry point for the CLI."""
    _extract_global_flags()
    try:
        app()
    except SystemExit as e:
        sys.exit(e.code)
    except Exception as e:
        from patria.utils.errors import PatriaError

        if isinstance(e, PatriaError):
            if state.json_output:
                typer.echo(json_error(e.code, str(e), e.detail))
            else:
                typer.echo(f"Error: {e}", err=True)
            sys.exit(e.exit_code)
        else:
            if state.json_output:
                typer.echo(json_error("INTERNAL_ERROR", str(e)))
            else:
                typer.echo(f"Error: {e}", err=True)
            sys.exit(1)
