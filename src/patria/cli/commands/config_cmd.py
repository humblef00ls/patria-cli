"""Configuration commands: patria config init/show/set."""

from __future__ import annotations

from typing import Optional

import tomli_w
import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_error, json_success
from patria.config.paths import config_file
from patria.config.settings import CONFIG_TEMPLATE, get_settings

app = typer.Typer(no_args_is_help=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


@app.command("init")
def init_config() -> None:
    """Create config file from template at ~/.config/patria/config.toml."""
    state = _get_state()
    path = config_file()

    if path.exists():
        if state.json_output:
            typer.echo(json_success({"path": str(path), "status": "already_exists"}))
        else:
            console.print(f"Config already exists at [bold]{path}[/bold]")
            console.print("Use [bold]patria config show[/bold] to view it.")
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(CONFIG_TEMPLATE)

    if state.json_output:
        typer.echo(json_success({"path": str(path), "status": "created"}))
    else:
        console.print(f"[green]Created config[/green] at [bold]{path}[/bold]")
        console.print("Edit this file to configure Patria.")


@app.command("show")
def show_config() -> None:
    """Display current configuration (sensitive values redacted)."""
    state = _get_state()
    settings = get_settings()

    data = {
        "broker": {
            "backend": settings.broker_backend,
            "tws": {
                "host": settings.tws.host,
                "port": settings.tws.port,
                "client_id": settings.tws.client_id,
                "timeout": settings.tws.timeout,
            },
        },
        "trading": {
            "enabled": settings.trading.enabled,
            "paper_only": settings.trading.paper_only,
            "max_order_pct": settings.trading.max_order_pct,
            "require_confirmation": settings.trading.require_confirmation,
            "daily_order_limit": settings.trading.daily_order_limit,
        },
        "defaults": {
            "exchange": settings.defaults.exchange,
            "currency": settings.defaults.currency,
        },
        "config_file": str(config_file()),
    }

    if state.json_output:
        typer.echo(json_success(data))
    else:
        console.print("\n[bold cyan]Patria Configuration[/bold cyan]")
        console.print(f"  Config file: {config_file()}")
        console.print(f"\n  [bold]Broker:[/bold] {settings.broker_backend}")
        console.print(f"    TWS host: {settings.tws.host}:{settings.tws.port}")
        console.print(f"    Client ID: {settings.tws.client_id}")
        console.print(f"\n  [bold]Trading:[/bold]")
        console.print(f"    Enabled: {settings.trading.enabled}")
        console.print(f"    Paper only: {settings.trading.paper_only}")
        console.print(f"    Max order %: {settings.trading.max_order_pct:.0%}")
        console.print(f"    Daily limit: {settings.trading.daily_order_limit}")
        console.print(f"\n  [bold]Defaults:[/bold]")
        console.print(f"    Exchange: {settings.defaults.exchange}")
        console.print(f"    Currency: {settings.defaults.currency}")
        console.print()


@app.command("set")
def set_config(
    key: str = typer.Argument(help="Config key (e.g., trading.enabled)"),
    value: str = typer.Argument(help="Value to set"),
) -> None:
    """Set a configuration value in config.toml."""
    state = _get_state()
    import tomllib

    path = config_file()
    if not path.exists():
        if state.json_output:
            typer.echo(json_error("CONFIG_ERROR", "Config file not found. Run: patria config init"))
        else:
            console.print("[red]Config not found.[/red] Run: [bold]patria config init[/bold]")
        raise typer.Exit(1)

    with open(path, "rb") as f:
        data = tomllib.load(f)

    # Parse key path (e.g., "trading.enabled" → data["trading"]["enabled"])
    parts = key.split(".")
    target = data
    for part in parts[:-1]:
        if part not in target:
            target[part] = {}
        target = target[part]

    # Parse value type
    parsed_value: str | int | float | bool = value
    if value.lower() == "true":
        parsed_value = True
    elif value.lower() == "false":
        parsed_value = False
    else:
        try:
            parsed_value = int(value)
        except ValueError:
            try:
                parsed_value = float(value)
            except ValueError:
                parsed_value = value

    target[parts[-1]] = parsed_value

    with open(path, "wb") as f:
        tomli_w.dump(data, f)

    if state.json_output:
        typer.echo(json_success({"key": key, "value": parsed_value}))
    else:
        console.print(f"[green]Set[/green] {key} = {parsed_value}")
