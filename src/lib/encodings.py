"""Core bootstrapping recipes (Phase B, Step 1).

Host-side generators for the documented constructions. Each emits an esolang
string (a value, i.e. a tuple of chars) that is a *constant function*: it
ignores its argument and returns the constructed value, so it must be called
(run) to obtain that value as a result.

Operands are raw values, not source text: a char is any natural, so operands
may contain chars outside the source alphabet (e.g. 'i' in "bhi"). Use
`to_source` to render a source-spellable value back to program text.
"""

from __future__ import annotations

from ..core.preprocess import SourceError, preprocess
from ..core.values import String, from_str

# Chars that can appear literally in source (char 0 is spelled '.').
_SPELLABLE = (
    frozenset(range(ord("0"), ord("9") + 1))
    | frozenset(range(ord("a"), ord("h") + 1))
    | frozenset({ord("|")})
)


def encode_char(n: int) -> String:
    """Char n as a constant function: "e2|bh" repeated n times ++ "b.".

    Running it yields the single-char string (n,). Size is O(n) in the char
    value (exponential in the number of digits of the literal).
    """
    if n < 0:
        raise ValueError(f"char must be a natural, got {n}")
    return preprocess("e2|bh" * n + "b.")


def call(f: String, z: String) -> String:
    """Call wrapper en|b{f}b{z} = S (K f) (K z), with n = len(b{f}) = len(f)+1.

    Running it with any argument computes f z, i.e. the reference call of f
    with z. Both operands are embedded as constants, so neither is evaluated
    until the wrapper itself is called.
    """
    n = len(f) + 1
    return from_str(f"e{n}|b") + f + from_str("b") + z


def concat(c: String, s: String) -> String:
    """Concat wrapper "e1|bb" ++ c ++ s = S (K "") (K (c ++ s)).

    Running it with any argument returns the raw concatenation c ++ s. Neither
    operand is evaluated, so hostile strings ("a", "bhi", "e0|") are safe.
    Built by the three concatenation-calls of the spec: each left operand is
    digit-headed ("1|bb", "1|bb{c}") or bare "e", so each call is rule 9.
    """
    t = from_str("1|bb") + c  # "1|bb" starts with a digit: concatenates with c
    t = t + s  # still digit-headed: concatenates with s
    return from_str("e") + t  # bare "e" is malformed: concatenates with the rest


def empty() -> String:
    """The empty string as a constant function: "b" = K "". Running it yields ()."""
    return from_str("b")


def to_source(value: String) -> str:
    """Render a source-spellable value as program text (char 0 -> '.').

    Raises SourceError if any char cannot appear in source. This is the partial
    inverse of preprocess, used to emit generated programs as runnable files.
    """
    out: list[str] = []
    for ch in value:
        if ch == 0:
            out.append(".")
        elif ch in _SPELLABLE:
            out.append(chr(ch))
        else:
            raise SourceError(f"char {ch} cannot be spelled in source")
    return "".join(out)
