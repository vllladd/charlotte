"""Differential tests: explicit machine vs recursive oracle (the permanent
oracle). Covers the selfcheck corpus, random halting SKI-ish terms, and deep
terms that only the recursion-free machine can handle. No fuel: every
generated program halts by construction (see tests/strategies.py).
"""

import pytest
from hypothesis import given, settings

from src.cli.selfcheck import CORPUS, outcome
from src.core import from_str, preprocess, run, run_machine
from src.core.values import PIPE, decimal
from tests.strategies import halting_terms, inputs


@pytest.mark.parametrize(("source", "input_text"), CORPUS, ids=range(len(CORPUS)))
def test_machine_matches_oracle_on_corpus(source, input_text):
    program = preprocess(source)
    inp = from_str(input_text)
    assert outcome(run_machine, program, inp) == outcome(run, program, inp)


@given(halting_terms, inputs)
@settings(max_examples=300)
def test_machine_matches_oracle_on_random_terms(source, inp):
    program = from_str(source)
    assert run_machine(program, inp) == run(program, inp)


def test_deep_term_no_recursion_crash():
    # char 3000: ~9000 nested reductions. The machine is iterative, so this
    # runs where the recursive oracle would hit the host recursion limit.
    n = 3000
    program = preprocess("e2|bh" * n + "b.")
    assert run_machine(program, ()) == (n,)


def test_canonical_e_length_prefix_matters():
    # A non-canonical prefix silently turns S into concatenation (risk #3).
    x, y = from_str("a"), from_str("a")
    canonical = (ord("e"),) + decimal(len(x)) + (PIPE,) + x + y
    padded = (ord("e"), ord("0"), ord("1"), PIPE) + x + y
    z = from_str("hi")
    assert run_machine(canonical, z) == z  # S K K = I
    assert run_machine(padded, z) == padded + z  # concat fallback
