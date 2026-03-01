"""MCP server command: patria mcp-serve start."""

from __future__ import annotations

import typer
from rich.console import Console

app = typer.Typer(invoke_without_command=True)
console = Console()


@app.callback(invoke_without_command=True)
def start() -> None:
    """Launch the MCP server (stdio transport).

    Provides structured tool calls for AI agents that support MCP.
    Uses the same broker logic and safety validator as the CLI.

    Examples:
        patria mcp-serve
        claude mcp add --transport stdio patria -- patria mcp-serve
    """
    try:
        from patria.mcp.server import run_server
    except ImportError:
        console.print(
            "[red]MCP dependencies not installed.[/red] "
            "Install with: pip install patria[mcp]"
        )
        raise typer.Exit(1)

    run_server()
