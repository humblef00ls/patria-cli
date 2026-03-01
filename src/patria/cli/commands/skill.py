"""Skill management: patria skill install."""

from __future__ import annotations

import shutil
from pathlib import Path

import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_success

app = typer.Typer(no_args_is_help=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


# Skill directories for known agent platforms
SKILL_TARGETS = {
    "claude-code": [
        Path.home() / ".claude" / "skills" / "patria",
    ],
    "codex": [
        Path.home() / ".agents" / "skills" / "patria",
    ],
    "openclaw": [
        Path.home() / ".openclaw" / "skills" / "patria",
    ],
}


def _find_skill_md() -> Path | None:
    """Find the SKILL.md file bundled with patria."""
    # Try relative to this file (installed package)
    pkg_dir = Path(__file__).parent.parent.parent
    candidates = [
        pkg_dir / "skills" / "SKILL.md",
        pkg_dir.parent / "skills" / "SKILL.md",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


@app.command()
def install() -> None:
    """Install SKILL.md to detected agent skill directories.

    Copies the Patria SKILL.md to skill directories for Claude Code,
    Codex CLI, OpenClaw, and other Agent Skills-compatible platforms.

    Examples:
        patria skill install
    """
    state = _get_state()
    skill_md = _find_skill_md()

    if not skill_md:
        if state.json_output:
            from patria.cli.formatters.json_output import json_error
            typer.echo(json_error("SKILL_NOT_FOUND", "SKILL.md not found in package"))
        else:
            console.print("[red]SKILL.md not found.[/red] Reinstall patria.")
        raise typer.Exit(1)

    installed = []
    for platform, dirs in SKILL_TARGETS.items():
        for target_dir in dirs:
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / "SKILL.md"
            shutil.copy2(skill_md, target)
            installed.append({"platform": platform, "path": str(target)})

    if state.json_output:
        typer.echo(json_success({"installed": installed}))
    else:
        console.print(f"[green]SKILL.md installed[/green] to {len(installed)} locations:")
        for entry in installed:
            console.print(f"  {entry['platform']}: {entry['path']}")
