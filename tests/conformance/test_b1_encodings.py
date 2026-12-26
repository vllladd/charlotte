"""Conformance goldens for the Phase B Step 1 core recipes: encode_char, the
call wrapper, the concat wrapper, and empty.

Every test runs twice: against the recursive oracle and against the explicit
stack machine, which must be behaviorally identical. Library programs are
values (tuples of chars), so they are run directly, without preprocessing.
All test programs halt.
"""

import pytest

from src.core import from_str, preprocess, run, run_machine
from src.core.preprocess import SourceError
from src.lib import call, concat, empty, encode_char, to_source

ENGINES = {"oracle": run, "machine": run_machine}


@pytest.fixture(params=["oracle", "machine"], autouse=True)
def _engine(request, monkeypatch):
    monkeypatch.setattr(request.module, "run", ENGINES[request.param])


def src(text: str):
    return preprocess(text)


def raw(text: str):
    return from_str(text)


# --- encode_char -------------------------------------------------------------


@pytest.mark.parametrize("n", [0, 1, 2, 3, 5, 10, 97, 200])
def test_encode_char_runs_to_n(n):
    assert run(encode_char(n), ()) == (n,)


@pytest.mark.parametrize("n", [0, 1, 2, 3])
def test_encode_char_exact_source_spelling(n):
    assert to_source(encode_char(n)) == "e2|bh" * n + "b."


def test_encode_char_spec_examples():
    assert to_source(encode_char(0)) == "b."
    assert to_source(encode_char(1)) == "e2|bhb."
    assert to_source(encode_char(2)) == "e2|bhe2|bhb."
    assert to_source(encode_char(3)) == "e2|bhe2|bhe2|bhb."


def test_encode_char_is_constant():
    assert run(encode_char(4), raw("ignored")) == (4,)


def test_encode_char_beyond_source_alphabet():
    # char 200 is not spellable in source, but a spellable program constructs it.
    assert run(encode_char(200), ()) == (200,)
    assert to_source(encode_char(200)) == "e2|bh" * 200 + "b."
    with pytest.raises(SourceError):
        to_source((200,))  # the constructed value itself is not spellable


def test_encode_char_negative_rejected():
    with pytest.raises(ValueError):
        encode_char(-1)


# --- call wrapper en|b{f}b{z} ------------------------------------------------


@pytest.mark.parametrize(
    ("f", "z", "expected"),
    [
        ("a", "he", "bhe"),  # K he
        ("h", "a", "b"),  # increment char 'a'
        ("g", "", "a"),  # emptiness test of ""
        ("b", "abc", ""),  # K "" abc
        ("e1|aa", "hello", "hello"),  # S K K = I
        ("", "abc", "abc"),  # "" is I
    ],
)
def test_call_wrapper_goldens(f, z, expected):
    assert run(call(src(f), raw(z)), ()) == raw(expected)


@pytest.mark.parametrize(
    ("f", "z"),
    [("a", "he"), ("h", "a"), ("g", ""), ("b", "abc"), ("e1|aa", "hello"), ("", "abc"), ("e2|bab", "")],
)
def test_call_wrapper_equivalence(f, z):
    # call(f, z) run with any argument == the reference call of f with z.
    ft, zt = src(f), raw(z)
    assert run(call(ft, zt), ()) == run(ft, zt)
    assert run(call(ft, zt), raw("ignored")) == run(ft, zt)


def test_call_wrapper_spelling():
    assert to_source(call(raw("h"), raw("a"))) == "e2|bhba"
    assert to_source(call(raw("a"), raw("he"))) == "e2|babhe"


# --- concat wrapper "e1|bb" ++ c ++ s ----------------------------------------


def test_concat_hostile_a_bhi():
    # The roadmap's hostile example: 'i' is beyond the source alphabet, so the
    # operands are raw values. Result is the raw concatenation, not evaluation.
    assert run(concat(raw("a"), raw("bhi")), ()) == raw("abhi")


def test_concat_does_not_evaluate_operands():
    # "e0|" is self-application (diverges if called); concat must not call it.
    assert run(concat(raw("e0|"), raw("e0|")), ()) == raw("e0|e0|")
    assert run(concat(raw("h"), raw("a")), ()) == raw("ha")  # not incremented
    assert run(concat(raw("a"), raw("b")), ()) == raw("ab")  # "a" not treated as K
    assert run(concat(raw("b"), raw("he")), ()) == raw("bhe")  # "b" not treated as K ""


@pytest.mark.parametrize(
    ("c", "s", "expected"),
    [("", "", ""), ("", "abc", "abc"), ("abc", "", "abc"), ("ab", "cd", "abcd")],
)
def test_concat_goldens(c, s, expected):
    assert run(concat(raw(c), raw(s)), ()) == raw(expected)


def test_concat_is_constant():
    assert run(concat(raw("a"), raw("bhi")), raw("zzz")) == raw("abhi")


def test_concat_spelling():
    assert to_source(concat(raw("a"), raw("bhe"))) == "e1|bbabhe"
    assert to_source(concat(raw("c"), raw("d"))) == "e1|bbcd"


# --- empty -------------------------------------------------------------------


def test_empty_is_constant_empty():
    assert run(empty(), ()) == ()
    assert run(empty(), raw("anything")) == ()
    assert to_source(empty()) == "b"


# --- to_source / preprocess round-trip ---------------------------------------


@pytest.mark.parametrize("n", [0, 1, 2, 5])
def test_to_source_preprocess_round_trip(n):
    assert preprocess(to_source(encode_char(n))) == encode_char(n)


def test_to_source_rejects_non_spellable():
    with pytest.raises(SourceError):
        to_source(raw("i"))
    with pytest.raises(SourceError):
        to_source((200,))
