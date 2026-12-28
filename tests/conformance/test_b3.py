"""Conformance tests for the pure-SKI Phase B.3 library."""

from __future__ import annotations

import hashlib

import pytest

from src.core import run, run_machine
from src.core.values import from_str
from src.lib import (
    APPEND_INDEX,
    BOUNDED_LISTS_INDEX,
    FLAT_PREPEND_INDEX,
    LENGTH_INDEX,
    LIST_TO_RAW_INDEX,
    PREPEND_ALL_INDEX,
    RANGE_INDEX,
    REVERSE_INDEX,
    SEARCH_INDEX,
    STR_MATCH_INDEX,
    TUPLES_INDEX,
    append_function,
    bounded_lists_function,
    enumerate_ski_lists,
    enumerate_strings,
    flat_prepend_function,
    force,
    lazy_if,
    length_function,
    list_to_raw_function,
    prepend_all_function,
    range_function,
    reverse_function,
    run_str_match,
    search_function,
    ski_append,
    ski_head,
    ski_is_nil,
    ski_length,
    ski_reverse,
    ski_tail,
    ski_to_raw,
    standard_f_table,
    str_match,
    str_match_function,
    thunk,
    tuples_function,
)
from src.lib.ski import K, apply, church, false, ski_list

ENGINES = {"oracle": run, "machine": run_machine}


def _decode_numeral(value: tuple[int, ...], engine=run) -> int:
    result = engine(apply(value, [from_str("h"), (0,)]), ())
    assert len(result) == 1
    return result[0]


def _unpack_ski_list(value: tuple[int, ...]) -> list[tuple[int, ...]]:
    output = []
    current = value
    while not ski_is_nil(current):
        output.append(ski_head(current))
        current = ski_tail(current)
    return output


def test_fair_enumeration_order_is_stable() -> None:
    assert list(enumerate_strings(max_stage=2)) == [
        (),
        (0,),
        (1,),
        (2,),
        (0, 0),
        (0, 1),
        (0, 2),
        (1, 0),
        (1, 1),
        (1, 2),
        (2, 0),
        (2, 1),
        (2, 2),
    ]


def test_enumerator_rejects_negative_bound() -> None:
    with pytest.raises(ValueError):
        list(enumerate_strings(max_stage=-1))


def test_enumerate_ski_lists_preserves_candidate_order() -> None:
    values = list(enumerate_ski_lists(max_stage=1))
    assert [raw for raw, _ in values] == [(), (0,), (1,)]
    assert [ski_to_raw(encoded) for _, encoded in values] == [(), (0,), (1,)]
    assert values[-1][1] == run_str_match((1,))
    assert values[-1][1] != ski_list((1,))  # pins the generator's exact spelling


@pytest.mark.parametrize("engine_name", ["oracle", "machine"])
@pytest.mark.parametrize(
    "raw",
    [(), (0,), (1,), (0, 1), (2, 1, 0), (3,)],
)
def test_str_match_is_a_pure_ski_term(engine_name: str, raw: tuple[int, ...]) -> None:
    engine = ENGINES[engine_name]
    term = str_match()
    environment = standard_f_table()

    # `str_match` is an ordinary SKI term with signature F -> raw -> list.
    result = engine(apply(term, [environment, raw]), ())
    assert ski_to_raw(result) == raw
    # Re-evaluation with the other engine pins the exact returned string.
    other_engine = ENGINES["machine" if engine_name == "oracle" else "oracle"]
    assert other_engine(apply(term, [environment, raw]), ()) == result


def test_str_match_matches_the_dynamic_ski_stage_enumerator() -> None:
    # The recursive loop carries succ(stage) as an SKI term.  This is not
    # byte-for-byte the same Church numeral spelling as church(n), and g
    # compares strings exactly, so the diagnostic enumerator must advance
    # with the same SKI successor term.
    encodings = dict(enumerate_ski_lists(max_stage=3))
    environment = standard_f_table()
    for raw in [(), (1,), (2,), (3,), (0, 1), (2, 1, 0)]:
        result = run(apply(str_match(), [environment, raw]), ())
        assert result == encodings[raw]


def test_str_match_does_not_use_host_side_search() -> None:
    # Public str_match is a fixed SKI term, not str_match(raw) in Python.
    assert isinstance(str_match(), tuple)
    assert len(str_match()) < 200
    assert len(str_match_function()) > 0
    assert run_str_match((0, 1)) == run(apply(str_match(), [standard_f_table(), (0, 1)]), ())


def test_pure_list_to_raw_function_handles_dynamic_lists() -> None:
    environment = standard_f_table()
    for raw in [(), (0,), (1,), (0, 1), (2, 1, 0)]:
        program = apply(
            list_to_raw_function(), [environment, ski_list(raw)]
        )
        assert run(program, ()) == raw
        assert run_machine(program, ()) == raw


def test_pure_bounded_enumerator_generates_cartesian_products() -> None:
    environment = standard_f_table()
    for bound, length, expected in [
        (0, 0, [()]),
        (1, 1, [(), (0,), (1,)]),
        (1, 2, [(), (0,), (1,), (0, 0), (0, 1), (1, 0), (1, 1)]),
    ]:
        program = apply(
            bounded_lists_function(), [environment, church(bound), church(length)]
        )
        actual = [
            ski_to_raw(candidate)
            for candidate in _unpack_ski_list(run(program, ()))
        ]
        assert actual == expected


def test_pure_range_and_tuple_generators() -> None:
    environment = standard_f_table()
    range_program = apply(range_function(), [environment, church(2)])
    assert [_decode_numeral(x) for x in _unpack_ski_list(run(range_program, ()))] == [0, 1, 2]

    tuples_program = apply(
        tuples_function(), [environment, church(1), church(2)]
    )
    actual = [
        tuple(_decode_numeral(x) for x in _unpack_ski_list(candidate))
        for candidate in _unpack_ski_list(run(tuples_program, ()))
    ]
    assert actual == [(0, 0), (0, 1), (1, 0), (1, 1)]


def test_append_length_and_reverse_are_pure_ski_functions() -> None:
    environment = standard_f_table()
    assert append_function()
    assert length_function()
    assert reverse_function()
    assert standard_f_table()

    assert ski_to_raw(ski_append(ski_list((0,)), ski_list((1,)))) == (0, 1)
    assert ski_to_raw(ski_append(ski_list(()), ski_list((2,)))) == (2,)
    assert ski_to_raw(ski_append(ski_list((0, 1)), ski_list((2,)))) == (0, 1, 2)

    for raw, expected_length, expected_reverse in [
        ((), 0, ()),
        ((0,), 1, (0,)),
        ((0, 1), 2, (1, 0)),
        ((2, 1, 0), 3, (0, 1, 2)),
    ]:
        value = ski_list(raw)
        assert _decode_numeral(ski_length(value)) == expected_length
        assert ski_to_raw(ski_reverse(value)) == expected_reverse


def test_global_function_indices_are_stable() -> None:
    assert {
        "append": APPEND_INDEX,
        "length": LENGTH_INDEX,
        "reverse": REVERSE_INDEX,
        "range": RANGE_INDEX,
        "tuples": TUPLES_INDEX,
        "prepend_all": PREPEND_ALL_INDEX,
        "flat_prepend": FLAT_PREPEND_INDEX,
        "bounded_lists": BOUNDED_LISTS_INDEX,
        "list_to_raw": LIST_TO_RAW_INDEX,
        "search": SEARCH_INDEX,
        "str_match": STR_MATCH_INDEX,
    } == {
        "append": 0,
        "length": 1,
        "reverse": 2,
        "range": 3,
        "tuples": 4,
        "prepend_all": 5,
        "flat_prepend": 6,
        "bounded_lists": 7,
        "list_to_raw": 8,
        "search": 9,
        "str_match": 10,
    }


def test_thunks_and_lazy_conditional_force_only_selected_branch() -> None:
    environment = standard_f_table()
    payload = from_str("payload")
    assert run(force(thunk(payload), environment), ()) == payload
    assert run(lazy_if(K, from_str("YES"), from_str("NO"), environment), ()) == from_str("YES")
    assert run(lazy_if(false(), from_str("YES"), from_str("NO"), environment), ()) == from_str("NO")


def test_small_blessed_raw_to_ski_encodings_are_stable() -> None:
    # Exact encodings are observable through g; these are regression goldens.
    expected = {
        (): (1, "ca978112ca1bbdcafac231b39a23dc4da786eff8147c4e72b9807785afee48bb"),
        (0,): (21, "211fe7cad3ab5cd0e15f6b81337b6a10a9eb4c45a2556866bc591ddf6f4c4cc8"),
        (1,): (30, "256e0d4172be5e155f99c6ce6de13e896650cda5996f64c50eecaf1da7f7a69b"),
        (0, 1): (50, "1325d1e10fdcd1bf732e39b64ac091bc390f0a18e1c43888da80f32ddd7d9361"),
        (2, 1, 0): (88, "2c433b548601387fcc09bbbb74086ac4870d7af0e1b189d1bb937710ecb85efc"),
    }
    environment = standard_f_table()
    for raw, (expected_length, expected_hash) in expected.items():
        value = run(apply(str_match(), [environment, raw]), ())
        assert len(value) == expected_length
        assert hashlib.sha256(bytes(value)).hexdigest() == expected_hash
