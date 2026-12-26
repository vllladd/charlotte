"""CLI: esolang run FILE --input FILE --fuel N; esolang trace; esolang selfcheck."""

from __future__ import annotations

import sys
from pathlib import Path

import click

from ..core.eval import FuelExhausted, parse_e
from ..core.machine import RULE_LABELS, Machine
from ..core.preprocess import SourceError, preprocess
from ..core.values import String, from_str, pretty
from .selfcheck import CORPUS, selfcheck

DEFAULT_FUEL = 1_000_000


def emit(result: String) -> None:
    try:
        text = "".join(chr(ch) for ch in result)
    except ValueError:
        # Chars beyond the Unicode range cannot be printed as text;
        # fall back to a decimal code-point listing.
        click.echo("output contains chars beyond Unicode; decimal code points:", err=True)
        click.echo(" ".join(str(ch) for ch in result))
        return
    sys.stdout.buffer.write(text.encode("utf-8", errors="surrogatepass"))
    sys.stdout.buffer.flush()


def load_program(file: Path) -> String:
    source = file.read_text(encoding="utf-8")
    try:
        return preprocess(source)
    except SourceError as exc:
        raise click.ClickException(str(exc)) from exc


def load_input(input_file: Path | None) -> String:
    if input_file is None:
        return ()
    return from_str(input_file.read_text(encoding="utf-8"))


_program_arg = click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
_input_opt = click.option(
    "--input", "input_file", type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="File containing the input string (any Unicode text). Defaults to empty input.",
)
_fuel_opt = click.option(
    "--fuel", default=DEFAULT_FUEL, show_default=True, type=int,
    help="Maximum number of reduction steps.",
)


@click.group()
def cli() -> None:
    """Charlotte: the esolang where everything is a string."""


@cli.command("run")
@_program_arg
@_input_opt
@_fuel_opt
def run_cmd(file: Path, input_file: Path | None, fuel: int) -> None:
    """Run FILE on --input. A diverging program produces no output (exit 1)."""
    program = load_program(file)
    inp = load_input(input_file)
    try:
        result = Machine(fuel).run(program, inp)
    except FuelExhausted:
        click.echo("no output: fuel exhausted (divergence)", err=True)
        sys.exit(1)
    emit(result)


@cli.command("trace")
@_program_arg
@_input_opt
@_fuel_opt
def trace(file: Path, input_file: Path | None, fuel: int) -> None:
    """Show each reduction step of FILE on --input."""
    program = load_program(file)
    inp = load_input(input_file)
    machine = Machine(fuel, collect_trace=True)
    diverged = False
    try:
        result = machine.run(program, inp)
    except FuelExhausted:
        diverged = True
        result = None
    for entry in machine.trace:
        label = RULE_LABELS[entry.rule]
        line = f"{entry.step:>5}  rule {entry.rule} ({label:<6})  {pretty(entry.f)} @ {pretty(entry.z)}"
        if entry.result is None:
            x, y = parse_e(entry.f)
            line += f"  -> S-split x={pretty(x)} y={pretty(y)}"
        else:
            line += f"  -> {pretty(entry.result)}"
        click.echo(line)
    if diverged:
        click.echo(f"diverged after {machine.steps} steps (fuel exhausted)", err=True)
        sys.exit(1)
    click.echo(f"result: {pretty(result)}  ({machine.steps} steps)")


@cli.command("selfcheck")
@click.option("--fuel", default=100_000, show_default=True, type=int,
              help="Fuel bound per corpus case.")
def selfcheck_cmd(fuel: int) -> None:
    """Differential selfcheck: explicit machine vs recursive oracle on a corpus."""
    failures = selfcheck(fuel)
    total = len(CORPUS)
    if failures:
        for failure in failures:
            click.echo(f"FAIL: {failure}", err=True)
        click.echo(f"selfcheck: {total - len(failures)}/{total} cases agree", err=True)
        sys.exit(1)
    click.echo(f"selfcheck: {total}/{total} cases agree (machine == oracle)")


def main() -> None:
    cli()
