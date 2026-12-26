"""Selfcheck: differential run of the explicit machine against the recursive
oracle over a fixed corpus covering every rule, malformed-e, divergence and
strictness. Both engines must agree on every case, including divergence.
"""

from __future__ import annotations

import sys

from ..core.eval import FuelExhausted, run as run_oracle
from ..core.machine import run_machine
from ..core.preprocess import preprocess
from ..core.values import String, from_str, pretty

SELFCHECK_FUEL = 100_000

# (program source, input text). Inputs are unrestricted; programs use the
# source alphabet only.
CORPUS: list[tuple[str, str]] = [
    # cat / empty program / whitespace
    ("", ""),
    ("", "hello"),
    (" \t\r\n", "abc"),
    # rule 1
    ("a", ""),
    ("a", "xyz"),
    ("ab", "z"),
    # rule 2
    ("b", "zz"),
    ("be0|", "a"),
    ("b.", "q"),
    # rule 3
    ("c", "ab"),
    ("cb", "z"),
    # rule 4
    ("d", "z"),
    ("dab", "z"),
    ("de0|", ""),
    ("d" + "b" * 12, ""),
    # rule 5: canonical e
    ("e1|aa", "hello"),
    ("e1|a", "e0|"),
    ("e2|bab", "ignored"),
    ("e0|", "a"),
    ("e0|", "b"),
    ("e0|", ""),
    ("e0|a", ""),
    ("e2|bhb.", ""),
    ("e2|bhe2|bhb.", "x"),
    ("e2|bh" * 50 + "b.", ""),
    ("e2|bh" * 200 + "b.", ""),
    # malformed e -> rule 9
    ("e", "hi"),
    ("e|", "hi"),
    ("e1", "hi"),
    ("e12", "hi"),
    ("ea|a", "hi"),
    ("e1a|a", "hi"),
    ("e01|a", "hi"),
    ("e00|", "hi"),
    ("e02|ab", "hi"),
    ("e3|ab", "hi"),
    ("e1|", "hi"),
    ("e2|a", "hi"),
    ("e" + "9" * 40 + "|a", "hi"),
    # rule 6
    ("f", "z"),
    ("fb", "z"),
    # rule 7
    ("g", ""),
    ("g", "a"),
    ("ga", "a"),
    ("ga", "b"),
    ("ga", "aa"),
    ("g.", "\x00"),
    ("g.", "."),
    # rule 8
    ("h", ""),
    ("h", "a\x00"),
    ("hb", "z"),
    # rule 9
    ("1|bb", "c"),
    ("|a", "b"),
    ("0", "a"),
    ("ah", "z"),
    ("ch", "z"),
    ("fh", "z"),
    ("hh", "z"),
    # divergence and strictness
    ("e0|", "e0|"),
    ("e1|be0|", "e0|"),
]


def outcome(engine, program: String, input: String, fuel: int) -> tuple[str, String | None]:
    # The oracle is host-recursive; on Python 3.12+ pure-Python frames do not
    # consume the C stack, so a high limit is safe. The machine needs none of
    # this — that is the point of Step A.2.
    old_limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old_limit, 4 * fuel + 1000))
    try:
        return "ok", engine(program, input, fuel)
    except FuelExhausted:
        return "diverge", None
    finally:
        sys.setrecursionlimit(old_limit)


def selfcheck(fuel: int = SELFCHECK_FUEL) -> list[str]:
    """Return a list of failure descriptions; empty means all cases agree."""
    failures: list[str] = []
    for source, input_text in CORPUS:
        program = preprocess(source)
        inp = from_str(input_text)
        oracle = outcome(run_oracle, program, inp, fuel)
        machine = outcome(run_machine, program, inp, fuel)
        if oracle != machine:
            failures.append(
                f"program {pretty(program)} input {pretty(inp)}: "
                f"oracle={oracle[0]} {pretty(oracle[1]) if oracle[1] is not None else ''} vs "
                f"machine={machine[0]} {pretty(machine[1]) if machine[1] is not None else ''}"
            )
    return failures
