"""Differential tests: explicit machine vs recursive oracle (the permanent
oracle). Covers the selfcheck corpus, random SKI-ish terms, and deep terms
that only the recursion-free machine can handle.
"""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.cli.selfcheck import CORPUS, outcome
from src.core import FuelExhausted, from_str, preprocess, run, run_machine
from src.core.values import PIPE, decimal

FUEL = 500


def both_outcomes(engine, program, inp, fuel):
    try:
        return "ok", engine(program, inp, fuel)
    except FuelExhausted:
        return "diverge", None


@pytest.mark.parametrize(("source", "input_text"), CORPUS, ids=range(len(CORPUS)))
def test_machine_matches_oracle_on_corpus(source, input_text):
    program = preprocess(source)
    inp = from_str(input_text)
    assert outcome(run_machine, program, inp, 100_000) == outcome(run, program, inp, 100_000)


atoms = st.sampled_from(
    ["a", "b", "c", "d", "e", "f", "g", "h", "", "0", "1|", "e0|", "e1|aa", "b.", "e2|bhb.", "e2|bab"]
)


def k_wrap(t):
    return "b" + t


def s_wrap(xy):
    x, y = xy
    return "e" + str(len(x)) + "|" + x + y


def concat(xy):
    return xy[0] + xy[1]


terms = st.recursive(
    atoms,
    lambda children: st.one_of(
        children.map(k_wrap),
        st.tuples(children, children).map(s_wrap),
        st.tuples(children, children).map(concat),
    ),
    max_leaves=6,
)
inputs = st.lists(st.integers(min_value=0, max_value=127), max_size=4).map(tuple)


@given(terms, inputs)
@settings(max_examples=300)
def test_machine_matches_oracle_on_random_terms(source, inp):
    program = from_str(source)
    assert both_outcomes(run_machine, program, inp, FUEL) == both_outcomes(run, program, inp, FUEL)


def test_deep_term_no_recursion_crash():
    # char 3000: ~9000 nested reductions. The machine is iterative, so this
    # runs where the recursive oracle would hit the host recursion limit.
    n = 3000
    program = preprocess("e2|bh" * n + "b.")
    assert run_machine(program, (), 10 * n + 100) == (n,)


def test_canonical_e_length_prefix_matters():
    # A non-canonical prefix silently turns S into concatenation (risk #3).
    x, y = from_str("a"), from_str("a")
    canonical = (ord("e"),) + decimal(len(x)) + (PIPE,) + x + y
    padded = (ord("e"), ord("0"), ord("1"), PIPE) + x + y
    z = from_str("hi")
    assert run_machine(canonical, z, FUEL) == z  # S K K = I
    assert run_machine(padded, z, FUEL) == padded + z  # concat fallback
