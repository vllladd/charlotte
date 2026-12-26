"""CLI: esolang run FILE --input FILE --fuel N."""

from __future__ import annotations

import sys
from pathlib import Path

import click

from ..core.eval import FuelExhausted, run
from ..core.preprocess import SourceError, preprocess
from ..core.values import String, from_str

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


@click.group()
def cli() -> None:
    """Charlotte: the esolang where everything is a string."""


@cli.command()
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--input", "input_file", type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="File containing the input string (any Unicode text).")
@click.option("--fuel", default=DEFAULT_FUEL, show_default=True, type=int,
    help="Maximum number of reduction steps.")
def run_cmd(file: Path, input_file: str, fuel: int) -> None:
    """Run FILE on --input. A diverging program produces no output (exit 1)."""
    source = file.read_text(encoding="utf-8")
    inp = input_file.read_text(encoding="utf-8")
    try:
        program = preprocess(source)
    except SourceError as exc:
        raise click.ClickException(str(exc)) from exc
    # Pure-Python recursion in the evaluator; Step 2 replaces it with an
    # explicit machine. Until then, allow deep terms and report exhaustion.
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 100_000))
    try:
        result = run(program, from_str(inp), fuel)
    except (FuelExhausted, RecursionError):
        click.echo("no output: fuel exhausted (divergence)", err=True)
        sys.exit(1)
    emit(result)


def main() -> None:
    cli()
