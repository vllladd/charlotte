"""Differential tests for the Phase B Step 1 library against the permanent
oracle (src/core/eval.run), plus machine-vs-oracle agreement on the generated
programs.

The three roadmap acceptance checks live here:
  * char n            -> encode_char(n) runs to (n,)
  * hostile concat    -> concat(c, s) runs to the raw c ++ s (never evaluated)
  * call equivalence  -> call(f, z) runs to exactly the reference call f z

Every generated program halts: encode_char and concat are constant functions;
call(f, z) halts because f is drawn from halting_terms (halts on every input).
"""

from hypothesis import given, settings
from hypothesis import strategies as st

from src.core import from_str, preprocess, run, run_machine
from src.lib import call, concat, empty, encode_char
from tests.strategies import halting_terms

# Arbitrary raw values (chars are unbounded naturals; keep them small/fast).
raw_strings = st.lists(st.integers(min_value=0, max_value=255), max_size=6).map(tuple)
char_values = st.integers(min_value=0, max_value=40)


@given(char_values)
@settings(max_examples=60)
def test_encode_char_matches_reference(n):
    program = encode_char(n)
    assert run(program, ()) == (n,)
    assert run_machine(program, ()) == (n,)


@given(halting_terms, raw_strings, raw_strings)
@settings(max_examples=250)
def test_call_wrapper_equivalence(source, z, w):
    f = preprocess(source)
    program = call(f, z)
    expected = run(f, z)  # the reference call of f with z
    assert run(program, w) == expected
    assert run_machine(program, w) == expected


@given(raw_strings, raw_strings, raw_strings)
@settings(max_examples=250)
def test_concat_returns_raw_concatenation(c, s, w):
    program = concat(c, s)
    assert run(program, w) == c + s
    assert run_machine(program, w) == c + s


@given(raw_strings)
@settings(max_examples=60)
def test_empty_is_constant_empty(z):
    assert run(empty(), z) == ()
    assert run_machine(empty(), z) == ()


def test_hostile_concat_a_bhi_matches_reference():
    c, s = from_str("a"), from_str("bhi")
    assert run(concat(c, s), ()) == c + s == from_str("abhi")


def test_concat_of_diverging_operands_halts():
    # "e0|" self-applies and diverges if ever called; concat must not call it.
    diverging = from_str("e0|")
    assert run(concat(diverging, diverging), ()) == diverging + diverging
