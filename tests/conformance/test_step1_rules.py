"""Conformance goldens for every rule, malformed-e, cat, g, e0|.

Every test runs twice: against the recursive oracle (Step A.1) and against
the explicit stack machine (Step A.2), which must be behaviorally identical.
"""

import pytest

from src.core import FuelExhausted, SourceError, from_str, parse_e, preprocess, run, run_machine

FUEL = 100_000

ENGINES = {"oracle": run, "machine": run_machine}


@pytest.fixture(params=["oracle", "machine"], autouse=True)
def _engine(request, monkeypatch):
    monkeypatch.setattr(request.module, "run", ENGINES[request.param])


def prog(text: str):
    return preprocess(text)


def raw(text: str):
    return from_str(text)


def call(f: str, z: str):
    return run(prog(f), raw(z), FUEL)


SAMPLE_Z = ["", "a", "b", "hi", "e0|", "1|bb"]


# --- preprocessing -----------------------------------------------------------


def test_preprocess_strips_whitespace():
    assert preprocess(" a\tb\rc\n ") == raw("abc")


def test_preprocess_dot_becomes_char_zero():
    assert preprocess("b.") == (ord("b"), 0)


def test_preprocess_rejects_chars_outside_source_alphabet():
    for bad in ["A", "i", "!", "é", "_", ";"]:
        with pytest.raises(SourceError):
            preprocess(bad)


# --- rule 1: "a" is K --------------------------------------------------------


@pytest.mark.parametrize("z", SAMPLE_Z)
def test_rule_a(z):
    assert call("a", z) == raw("b") + raw(z)


def test_rule_a_only_exact_single_char():
    assert call("ab", "z") == raw("abz")  # longer 'a'-string: concatenation


# --- rule 2: "b" ++ x is K x -------------------------------------------------


@pytest.mark.parametrize("x", ["", "a", "e0|", "hab", "0"])
def test_rule_b(x):
    assert call("b" + x, "anything") == raw(x)


def test_rule_b_is_constant_empty():
    assert call("b", "zzz") == ()


# --- rule 3: "c" is S --------------------------------------------------------


@pytest.mark.parametrize("z", SAMPLE_Z)
def test_rule_c(z):
    assert call("c", z) == raw("d") + raw(z)


def test_rule_c_only_exact_single_char():
    assert call("cb", "z") == raw("cbz")


# --- rule 4: "d" ++ x is S x -------------------------------------------------


@pytest.mark.parametrize(
    ("f", "expected_prefix"),
    [("d", "e0|"), ("dab", "e2|ab"), ("de0|", "e3|e0|")],
)
def test_rule_d(f, expected_prefix):
    assert call(f, "z") == raw(expected_prefix) + raw("z")


def test_rule_d_length_has_no_leading_zeros():
    assert call("d" + "b" * 12, "") == raw("e12|" + "b" * 12)


# --- rule 5: canonical "e" ++ n ++ "|" ++ x ++ y is S x y ----------------------


@pytest.mark.parametrize("z", SAMPLE_Z)
def test_rule_e_skk_is_identity(z):
    assert call("e1|aa", z) == raw(z)


@pytest.mark.parametrize("z", SAMPLE_Z)
def test_rule_e_exact_split_with_empty_y(z):
    # x = "a", y = "": (K z) z = z
    assert call("e1|a", z) == raw(z)


def test_rule_e_s_k_a_k_empty():
    # x = "ba" (K a), y = "b" (K ""): (K a z)(K "" z) = "a" "" = "b"
    assert call("e2|bab", "ignored") == raw("b")


def test_rule_e_empty_x_self_application():
    # "e0|" is S I I: z z
    assert call("e0|", "a") == raw("ba")  # "a" "a" = "ba"
    assert call("e0|", "b") == ()  # "b" "b" = ""
    assert call("e0|", "") == ()


def test_rule_e_zero_x_nonempty_y():
    # x = "", y = "a": I z (K z) with z = "" gives "" "b" = "b"
    assert call("e0|a", "") == raw("b")


def test_rule_e_char_construction():
    assert run(prog("e2|bhb."), (), FUEL) == (1,)
    assert run(prog("e2|bhe2|bhb."), (), FUEL) == (2,)
    assert run(prog("e2|bh" * 3 + "b."), (), FUEL) == (3,)


def test_rule_e_call_wrapper():
    # en|b{f}b{z} calls f with z: "h" applied to "\x01" gives "\x02"
    assert run(prog("e2|bhe2|bhb."), raw("ignored"), FUEL) == (2,)
    assert call("e2|bab", "z") == raw("b")


# --- malformed e: falls through to rule 9 (concatenation) ---------------------


@pytest.mark.parametrize(
    "f",
    [
        "e",  # no digits, no pipe
        "e|",  # no digits
        "ea|a",  # no digits before pipe
        "e1",  # no pipe
        "e12",  # no pipe
        "e1a|a",  # digit run not terminated by pipe
        "e01|a",  # leading zero
        "e00|",  # leading zero
        "e02|ab",  # leading zero
        "e3|ab",  # n too big
        "e1|",  # n too big (nothing after pipe)
        "e2|a",  # n too big
        "e" + "9" * 40 + "|a",  # astronomically big n
    ],
)
def test_malformed_e_concatenates(f):
    assert call(f, "hi") == raw(f) + raw("hi")


def test_parse_e_canonical_forms():
    assert parse_e(raw("e0|")) == ((), ())
    assert parse_e(raw("e2|ab")) == (raw("ab"), ())
    assert parse_e(raw("e2|abcd")) == (raw("ab"), raw("cd"))
    assert parse_e(raw("e01|a")) is None
    assert parse_e(raw("e1|")) is None
    assert parse_e(raw("a")) is None


# --- rule 6: "f" -------------------------------------------------------------


@pytest.mark.parametrize("z", SAMPLE_Z)
def test_rule_f(z):
    assert call("f", z) == raw("g") + raw(z)


def test_rule_f_only_exact_single_char():
    assert call("fb", "z") == raw("fbz")


# --- rule 7: "g" ++ x is equality test ----------------------------------------


def test_rule_g_emptiness():
    assert call("g", "") == raw("a")
    assert call("g", "a") == ()
    assert run(prog("g"), (0,), FUEL) == ()


@pytest.mark.parametrize(
    ("x", "z", "equal"),
    [("a", "a", True), ("a", "b", False), ("a", "aa", False), ("", "", True), ("ab", "ab", True)],
)
def test_rule_g(x, z, equal):
    assert call("g" + x, z) == (raw("a") if equal else ())


# --- rule 8: "h" increments every char ----------------------------------------


def test_rule_h_increments_all_chars_unbounded():
    assert run(prog("h"), (0, 97, 0x10FFFF), FUEL) == (1, 98, 0x110000)


def test_rule_h_on_empty():
    assert call("h", "") == ()


def test_rule_h_only_exact_single_char():
    assert call("hb", "z") == raw("hbz")


# --- rule 9: fallback concatenation, "" is I ----------------------------------


@pytest.mark.parametrize("f", ["", "1|bb", "|a", "0", "ab", "ah", "ch", "fh", "hh"])
def test_rule_9_concatenation(f):
    assert call(f, "z") == raw(f) + raw("z")


@pytest.mark.parametrize("z", SAMPLE_Z)
def test_empty_program_is_cat(z):
    assert run(preprocess(""), raw(z), FUEL) == raw(z)
    assert run(preprocess(" \t\r\n"), raw(z), FUEL) == raw(z)


# --- fuel, divergence, strictness ----------------------------------------------


def test_fuel_counts_calls():
    assert run(prog("a"), (), 1) == raw("b")
    with pytest.raises(FuelExhausted):
        run(prog("a"), (), 0)


def test_divergence_omega():
    # ("e0|")("e0|") = S I I (S I I) = omega
    with pytest.raises(FuelExhausted):
        run(prog("e0|"), prog("e0|"), 500)


def test_strictness_second_argument_must_not_be_skipped():
    # S (K "") omega-style: x z = "" ignores its argument, but y z diverges,
    # so the whole call must diverge even though the result would be "".
    with pytest.raises(FuelExhausted):
        run(prog("e1|be0|"), prog("e0|"), 500)


def test_deep_but_terminating_term():
    # char 200 via 200 nested h-calls: recursion must survive within fuel
    assert run(prog("e2|bh" * 200 + "b."), (), FUEL) == (200,)
