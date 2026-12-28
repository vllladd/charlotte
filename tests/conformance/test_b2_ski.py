"""Conformance goldens for the Phase B Step 2 SKI library: Church numerals,
nil/cons lists, booleans, nat succ/pred/match, char->raw, the SKI-list->raw
fold, and the "a" vs "" discrimination.

Every test runs twice: against the recursive oracle and against the explicit
stack machine, which must be behaviorally identical. Library programs are
values (tuples of chars), run directly without preprocessing. All test
programs halt (the data and operations are total on the small inputs used).
"""

import pytest

from src.core import from_str, run, run_machine
from src.lib import (
    apply,
    char_to_raw,
    church,
    cons,
    discriminate,
    false,
    fst,
    head,
    i,
    k,
    list_to_raw,
    nat_match,
    nil,
    pred,
    s,
    ski_list,
    snd,
    succ,
    tail,
    true,
)

ENGINES = {"oracle": run, "machine": run_machine}

H = from_str("h")
ZERO = (0,)


@pytest.fixture(params=["oracle", "machine"], autouse=True)
def _engine(request, monkeypatch):
    monkeypatch.setattr(request.module, "run", ENGINES[request.param])


def raw(text: str):
    return from_str(text)


def numeral_value(n: int):
    """The raw value of a Church numeral, probed via h-iteration on char 0."""
    return run(apply(church(n), [H, ZERO]), ())


# --- SKI spelling helpers ----------------------------------------------------


def test_i_is_s_k_k():
    assert i() == raw("e1|aa")
    assert run(apply(i(), [raw("xyz")]), ()) == raw("xyz")


def test_k_is_constant():
    assert k(raw("he")) == raw("bhe")
    assert run(apply(k(raw("he")), [raw("ignored")]), ()) == raw("he")


def test_s_canonical_spelling():
    assert s(raw("a"), raw("a")) == raw("e1|aa")
    assert s(raw("bc"), raw("a")) == raw("e2|bca")


def test_apply_single_arg_is_call_wrapper():
    # apply(f, [z]) == en|b{f}b{z}
    assert apply(raw("h"), [raw("a")]) == raw("e2|bhba")
    assert run(apply(raw("h"), [raw("a")]), ()) == raw("b")


def test_apply_multi_arg():
    assert run(apply(raw("a"), [raw("x"), raw("y")]), ()) == raw("x")  # K x y = x


# --- Church numerals ---------------------------------------------------------


@pytest.mark.parametrize("n", [0, 1, 2, 3, 4, 5, 6])
def test_church_iterates(n):
    assert numeral_value(n) == (n,)


def test_church_zero_and_one_spellings():
    assert church(0) == k(i())  # K I
    assert church(1) == i()  # I


def test_church_negative_rejected():
    with pytest.raises(ValueError):
        church(-1)


def test_church_is_a_function_value():
    # Applying to a concrete f and x iterates f; here f = K "z" builds "bz..."?
    # Use f = h on a two-char seed to confirm iteration count.
    seed = raw("ab")
    result = run(apply(church(3), [H, seed]), ())
    assert result == tuple(c + 3 for c in seed)


# --- nil / cons / selectors --------------------------------------------------


def test_nil_is_k():
    assert nil() == raw("a")


def test_cons_spelling():
    # cons x xs = S (S I (K x)) (K xs)
    assert cons(raw("x"), raw("y")) == s(s(i(), k(raw("x"))), k(raw("y")))


def test_cons_pair_selectors():
    cell = cons(raw("hi"), raw("yo"))
    assert run(apply(cell, [raw("a")]), ()) == raw("hi")  # fst: p K
    assert run(apply(cell, [k(i())]), ()) == raw("yo")  # snd: p (K I)


def test_head_tail_on_ski_list():
    l = ski_list([3, 1, 2])
    h = run(head(l), ())
    assert run(apply(h, [H, ZERO]), ()) == (3,)
    t = run(tail(l), ())
    assert t == cons(church(1), cons(church(2), nil()))


def test_fst_snd_values():
    cell = cons(raw("hi"), raw("yo"))
    assert run(apply(fst(), [cell]), ()) == raw("hi")
    assert run(apply(snd(), [cell]), ()) == raw("yo")


# --- booleans ----------------------------------------------------------------


def test_true_selects_first():
    assert true() == raw("a")
    assert run(apply(true(), [raw("x"), raw("y")]), ()) == raw("x")


def test_false_selects_second():
    assert false() == k(i())
    assert run(apply(false(), [raw("x"), raw("y")]), ()) == raw("y")


# --- nat succ / pred / match -------------------------------------------------


def test_succ_spelling():
    assert succ() == raw("de2|bca")  # S (S (K S) K)


@pytest.mark.parametrize("n", [0, 1, 2, 3, 4, 5])
def test_succ_behavior(n):
    sn = run(apply(succ(), [church(n)]), ())
    assert run(apply(sn, [H, ZERO]), ()) == (n + 1,)


@pytest.mark.parametrize("n", [0, 1, 2, 3, 4, 5])
def test_pred_behavior(n):
    pn = run(apply(pred(), [church(n)]), ())
    assert run(apply(pn, [H, ZERO]), ()) == (max(0, n - 1),)


@pytest.mark.parametrize("n", [0, 1, 2, 3, 4])
def test_nat_match_zero_branch(n):
    # z = church(7); n = 0 must select z regardless of s.
    m = run(apply(nat_match(), [church(0), church(7), succ()]), ())
    assert run(apply(m, [H, ZERO]), ()) == (7,)


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_nat_match_succ_branch(n):
    # s = succ, so s (pred n) = n; z = church(7) must NOT be used.
    m = run(apply(nat_match(), [church(n), church(7), succ()]), ())
    assert run(apply(m, [H, ZERO]), ()) == (n,)


# --- char -> raw -------------------------------------------------------------


@pytest.mark.parametrize("n", [0, 1, 2, 3, 5, 10])
def test_char_to_raw(n):
    assert run(char_to_raw(n), ()) == (n,)


def test_char_to_raw_is_constant():
    assert run(char_to_raw(4), raw("ignored")) == (4,)


# --- SKI-list -> raw fold (roadmap acceptance: round-trip) -------------------


@pytest.mark.parametrize(
    "chars",
    [(), (0,), (1,), (1, 2), (3, 0, 2), (1, 2, 3, 4), (0, 0, 0)],
)
def test_list_to_raw_round_trip(chars):
    assert run(list_to_raw(chars), ()) == tuple(chars)


def test_list_to_raw_is_constant():
    assert run(list_to_raw([1, 2, 3]), raw("zzz")) == (1, 2, 3)


def test_list_to_raw_matches_manual_from_ski_data():
    # Extract each head from the actual cons/nil value and convert via h,
    # independently of the fold, to confirm the SKI data round-trips.
    chars = [2, 0, 3]
    l = ski_list(chars)
    manual = []
    cur = l
    for _ in chars:
        h = run(head(cur), ())
        manual.append(run(apply(h, [H, ZERO]), ())[0])
        cur = run(tail(cur), ())
    assert tuple(manual) == tuple(chars)
    assert run(list_to_raw(chars), ()) == tuple(manual)


# --- discrimination of "a" vs "" (roadmap acceptance) ------------------------


def test_a_trick_intermediate_values():
    # a s = "b" ++ s moves the value into pure SKI land.
    assert run(apply(raw("a"), [()]), ()) == raw("b")  # K ""
    assert run(apply(raw("a"), [raw("a")]), ()) == raw("ba")  # K K


def test_discriminate_empty_branches_true():
    assert run(discriminate(()), ()) == raw("a")


def test_discriminate_a_branches_false():
    assert run(discriminate(raw("a")), ()) == ()


@pytest.mark.parametrize("s", ["a", "b", "zz", "e0|", "hello"])
def test_discriminate_nonempty_branches_false(s):
    assert run(discriminate(raw(s)), ()) == ()


def test_discriminate_is_constant():
    assert run(discriminate(()), raw("ignored")) == raw("a")
    assert run(discriminate(raw("a")), raw("ignored")) == ()
