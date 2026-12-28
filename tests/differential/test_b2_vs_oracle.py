"""Differential tests for the Phase B Step 2 SKI library against the permanent
oracle (src/core/eval.run), plus machine-vs-oracle agreement.

The roadmap acceptance checks live here:
  * round-trip   -> list_to_raw(chars) runs to exactly the raw char tuple
  * discrimination -> discriminate(s) branches "a" iff s is empty
  * nat arithmetic -> succ/pred/match behave as the Church laws

Every generated program halts: the data and operations are total on the small
inputs drawn here. Inputs are kept tiny because the unrolled fold and Church
iteration grow the program string quickly.
"""

from hypothesis import given, settings
from hypothesis import strategies as st

from src.core import from_str, run, run_machine
from src.lib import (
    apply,
    char_to_raw,
    church,
    discriminate,
    list_to_raw,
    nat_match,
    pred,
    succ,
)

H = from_str("h")
ZERO = (0,)

naturals = st.integers(min_value=0, max_value=6)
# Tiny lists of small chars: the fold unrolls and Church iterates h.
char_lists = st.lists(st.integers(min_value=0, max_value=3), max_size=4).map(tuple)
raw_strings = st.lists(st.integers(min_value=0, max_value=255), max_size=5).map(tuple)


def probe(term):
    return run(apply(term, [H, ZERO]), ())


@given(naturals)
@settings(max_examples=40, deadline=None)
def test_church_matches_reference(n):
    program = apply(church(n), [H, ZERO])
    assert run(program, ()) == (n,)
    assert run_machine(program, ()) == (n,)


@given(naturals)
@settings(max_examples=40, deadline=None)
def test_succ_pred_laws(n):
    sn = run(apply(succ(), [church(n)]), ())
    pn = run(apply(pred(), [church(n)]), ())
    assert probe(sn) == (n + 1,)
    assert probe(pn) == (max(0, n - 1),)
    assert run_machine(apply(succ(), [church(n)]), ()) == sn
    assert run_machine(apply(pred(), [church(n)]), ()) == pn


@given(naturals, naturals)
@settings(max_examples=50, deadline=None)
def test_nat_match_laws(n, z):
    # s = succ: result is z when n = 0, else succ (pred n) = n. The result is
    # a Church numeral (function value), so probe it via h-iteration.
    program = apply(nat_match(), [church(n), church(z), succ()])
    expected = (z,) if n == 0 else (n,)
    m = run(program, ())
    assert probe(m) == expected
    assert probe(run_machine(program, ())) == expected


@given(naturals)
@settings(max_examples=40, deadline=None)
def test_char_to_raw_matches_reference(n):
    program = char_to_raw(n)
    assert run(program, ()) == (n,)
    assert run_machine(program, ()) == (n,)


@given(char_lists)
@settings(max_examples=60, deadline=None)
def test_list_to_raw_round_trip(chars):
    program = list_to_raw(chars)
    assert run(program, ()) == chars
    assert run_machine(program, ()) == chars


@given(raw_strings)
@settings(max_examples=80, deadline=None)
def test_discriminate_branches_on_emptiness(s):
    program = discriminate(s)
    expected = from_str("a") if s == () else ()
    assert run(program, ()) == expected
    assert run_machine(program, ()) == expected


def test_discriminate_a_vs_empty_golden():
    assert run(discriminate(()), ()) == from_str("a")
    assert run(discriminate(from_str("a")), ()) == ()


def test_list_to_raw_hostile_chars():
    # 'a' (97) would be a function if concatenated raw; the fold converts the
    # Church head to a raw char and concatenates results, never evaluating it.
    chars = (97, 98, 99)
    assert run(list_to_raw(chars), ()) == chars
