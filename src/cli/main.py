"""CLI: esolang run FILE --input FILE; esolang trace; esolang selfcheck;
esolang build-lib.
"""

from __future__ import annotations

import sys
from pathlib import Path

import click

from ..core.eval import parse_e
from ..core.machine import RULE_LABELS, Machine
from ..core.preprocess import SourceError, preprocess
from ..core.values import String, from_str, pretty
from ..lib.generator import build_library
from .selfcheck import CORPUS, selfcheck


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


@click.group()
def cli() -> None:
    """Charlotte: the esolang where everything is a string."""


@cli.command("run")
@_program_arg
@_input_opt
def run_cmd(file: Path, input_file: Path | None) -> None:
    """Run FILE on --input. Output is produced only if the program halts."""
    program = load_program(file)
    inp = load_input(input_file)
    emit(Machine().run(program, inp))


@cli.command("trace")
@_program_arg
@_input_opt
def trace(file: Path, input_file: Path | None) -> None:
    """Show each reduction step of FILE on --input."""
    program = load_program(file)
    inp = load_input(input_file)
    machine = Machine(collect_trace=True)
    result = machine.run(program, inp)
    for entry in machine.trace:
        label = RULE_LABELS[entry.rule]
        line = f"{entry.step:>5}  rule {entry.rule} ({label:<6})  {pretty(entry.f)} @ {pretty(entry.z)}"
        if entry.result is None:
            x, y = parse_e(entry.f)
            line += f"  -> S-split x={pretty(x)} y={pretty(y)}"
        else:
            line += f"  -> {pretty(entry.result)}"
        click.echo(line)
    click.echo(f"result: {pretty(result)}  ({machine.steps} steps)")


@cli.command("selfcheck")
def selfcheck_cmd() -> None:
    """Differential selfcheck: explicit machine vs recursive oracle on a corpus."""
    failures = selfcheck()
    total = len(CORPUS)
    if failures:
        for failure in failures:
            click.echo(f"FAIL: {failure}", err=True)
        click.echo(f"selfcheck: {total - len(failures)}/{total} cases agree", err=True)
        sys.exit(1)
    click.echo(f"selfcheck: {total}/{total} cases agree (machine == oracle)")


@cli.command("build-lib")
@click.option(
    "--char", "char_n", type=click.IntRange(min=0), default=None,
    help="Also emit a constant-function program that constructs char N.",
)
@click.option(
    "--out", "out_dir", type=click.Path(file_okay=False, path_type=Path), default=None,
    help="Write each recipe as NAME.txt in this directory (runnable via `run`).",
)
def build_lib_cmd(char_n: int | None, out_dir: Path | None) -> None:
    """Emit the core bootstrapping recipes (char/call/concat/empty) as programs."""
    recipes = build_library(char_n)
    if out_dir is None:
        for name, program in recipes.items():
            click.echo(f"{name}: {program}")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, program in recipes.items():
        (out_dir / f"{name}.txt").write_text(program + "\n", encoding="utf-8")
    click.echo(f"wrote {len(recipes)} recipes to {out_dir}")


def main() -> None:
    cli()
