"""Phase B, Step 3: raw-to-SKI matching and recursive SKI-list operations.

The implementation deliberately keeps the expensive inverse conversion
honest: ``str_match`` enumerates every finite list of naturals in a fixed,
fair order, converts each candidate through the B.2 SKI->raw program, and
checks equality with the language's own ``g`` primitive.  It is therefore
correct but astronomically slow, as anticipated by the roadmap.

The recursive list operations are emitted as ordinary SKI values.  Every
branch is a thunk taking the shared F environment, and recursive calls use
the explicit F-table (global-function) convention.  The function table is an
encoded list of functions selected by Church numeral index; this avoids a
host-language recursive shortcut and avoids relying on an unverified fixed
point combinator under the evaluator's strict rule-5 semantics.
"""

from __future__ import annotations

from functools import lru_cache
from itertools import count, product
from typing import Iterator, Sequence

from ..core.eval import run
from ..core.values import String, from_str
from .ski import (
    K,
    _H,
    _ZERO_CHAR,
    _app,
    _cell,
    _const,
    _emit,
    _lam,
    _pair,
    _var,
    apply,
    church,
    cons,
    false,
    head,
    k,
    nat_match,
    pred,
    nil,
    ski_list,
    succ,
    tail,
    i,
)


# Fixed indices in the canonical B.3 global-function table.
APPEND_INDEX = 0
LENGTH_INDEX = 1
REVERSE_INDEX = 2
RANGE_INDEX = 3
TUPLES_INDEX = 4
PREPEND_ALL_INDEX = 5
FLAT_PREPEND_INDEX = 6
BOUNDED_LISTS_INDEX = 7
LIST_TO_RAW_INDEX = 8
SEARCH_INDEX = 9
STR_MATCH_INDEX = 10


def _appn(function, *arguments):
    """Build a left-associated application in the B.2 lambda-term AST."""
    term = function
    for argument in arguments:
        term = _app(term, argument)
    return term


def thunk(value: String) -> String:
    """Return a thunk ``λF.value``.

    ``K value`` is exactly that constant function.  A thunk is a *value*;
    its body is not evaluated until it is explicitly applied to an F table.
    """
    return k(value)


def force(thunk_value: String, environment: String) -> String:
    """Build a program that forces ``thunk_value`` with environment F."""
    return apply(thunk_value, [environment])


def lazy_if(condition: String, when_true: String, when_false: String,
            environment: String) -> String:
    """Build a strictness-safe conditional program.

    Both arms are first wrapped as ``λF.body``.  The Boolean selector can
    choose a thunk without evaluating either arm's body; the selected thunk
    is then forced with ``environment``.
    """
    return apply(
        condition,
        [thunk(when_true), thunk(when_false), environment],
    )


def _is_nil_expr(list_expression):
    """AST expression returning K iff its argument is exactly the nil value.

    ``g a`` is the language's extensional string-equality primitive with
    ``a`` fixed as its comparison operand.  It returns raw ``a`` on equality
    and raw empty string otherwise.  The final lambda maps those results to
    the conventional SKI booleans K and K I.
    """
    raw_test = _app(_const(from_str("ga")), list_expression)
    normalize = _lam(
        ["b"],
        _app(
            _app(_var("b"), _const(K)),
            _const(i()),
        ),
    )
    return _app(normalize, raw_test)


def _head_expr(list_expression):
    return _app(list_expression, _const(K))


def _tail_expr(list_expression):
    return _app(list_expression, _const(false()))


def _cons_expr(item_expression, rest_expression):
    return _appn(_const(cons()), item_expression, rest_expression)


def _thunked_case(condition, yes_body, no_body, environment):
    """AST form of ``(condition (λF.yes) (λF.no)) F``."""
    yes_thunk = _lam(["F"], yes_body)
    no_thunk = _lam(["F"], no_body)
    return _appn(condition, yes_thunk, no_thunk, environment)


@lru_cache(maxsize=1)
def append_function() -> String:
    """Pure SKI function ``λF xs ys. append(xs, ys)``.

    The non-empty branch obtains itself from ``F[APPEND_INDEX]``.  Both
    branches are thunks taking F, so the recursive tail is not evaluated for
    the empty case under the strict evaluator.
    """
    environment = _var("F")
    xs = _var("xs")
    ys = _var("ys")

    empty_case = ys
    recursive_function = _app(environment, _const(church(APPEND_INDEX)))
    recursive_tail = _appn(
        recursive_function, environment, _tail_expr(xs), ys
    )
    nonempty_case = _cons_expr(_head_expr(xs), recursive_tail)
    body = _thunked_case(
        _is_nil_expr(xs), empty_case, nonempty_case, environment
    )
    return _emit(_lam(["F", "xs", "ys"], body))


@lru_cache(maxsize=1)
def length_function() -> String:
    """Pure SKI function ``λF xs. length(xs)`` returning a Church numeral."""
    environment = _var("F")
    xs = _var("xs")

    empty_case = _const(church(0))
    recursive_function = _app(environment, _const(church(LENGTH_INDEX)))
    recursive_length = _appn(
        recursive_function, environment, _tail_expr(xs)
    )
    nonempty_case = _app(_const(succ()), recursive_length)
    body = _thunked_case(
        _is_nil_expr(xs), empty_case, nonempty_case, environment
    )
    return _emit(_lam(["F", "xs"], body))


@lru_cache(maxsize=1)
def reverse_function() -> String:
    """Pure SKI function ``λF xs. reverse(xs)`` using the F-table.

    The recursive reverse call and append call are both looked up through F.
    This keeps all cross-function references in one versioned table.
    """
    environment = _var("F")
    xs = _var("xs")

    empty_case = _const(nil())
    reverse_from_table = _app(
        environment, _const(church(REVERSE_INDEX))
    )
    reversed_tail = _appn(
        reverse_from_table, environment, _tail_expr(xs)
    )
    singleton = _cons_expr(_head_expr(xs), _const(nil()))
    append_from_table = _app(
        environment, _const(church(APPEND_INDEX))
    )
    nonempty_case = _appn(
        append_from_table, environment, reversed_tail, singleton
    )
    body = _thunked_case(
        _is_nil_expr(xs), empty_case, nonempty_case, environment
    )
    return _emit(_lam(["F", "xs"], body))

def function_table(functions: Sequence[String]) -> String:
    """Build ``F = λn. head (n tail TABLE)`` for zero-based Church indices.

    The final fallback entry is K I (the false selector) so an out-of-range
    lookup is still a total, harmless function value.  Valid indices are
    pinned in ``spec/blessed-encodings.json``.
    """
    table = nil()
    for function in reversed(tuple(functions) + (k(i()),)):
        table = _cell(function, table)
    n = _var("n")
    selected = _app(_const(head()), _appn(n, _const(tail()), _const(table)))
    return _emit(_lam(["n"], selected))


@lru_cache(maxsize=1)
def standard_f_table() -> String:
    """Canonical B.3 F-table; indices are normative in the appendix."""
    return function_table((
        append_function(),
        length_function(),
        reverse_function(),
        range_function(),
        tuples_function(),
        prepend_all_function(),
        flat_prepend_function(),
        bounded_lists_function(),
        list_to_raw_function(),
        search_function(),
        str_match_function(),
    ))


def call_global(environment: String, index: int,
                arguments: Sequence[String] = ()) -> String:
    """Build a program invoking global ``index`` with ``F`` and arguments."""
    if index < 0:
        raise ValueError("global-function index must be non-negative")
    selected = run(apply(environment, [church(index)]), ())
    return apply(selected, [environment, *arguments])


def run_ski(program: String, input_value: String = ()) -> String:
    """Run a pure-esolang program with the permanent reference oracle."""
    return run(program, input_value)


def ski_is_nil(value: String) -> bool:
    """Whether an SKI list value is precisely the canonical nil encoding."""
    return run(apply(from_str("ga"), [value]), ()) == K


def ski_head(value: String) -> String:
    """Return the Church-encoded head of a non-empty SKI list."""
    if ski_is_nil(value):
        raise IndexError("head of empty SKI list")
    return run(apply(value, [K]), ())


def ski_tail(value: String) -> String:
    """Return the tail SKI list of a non-empty SKI list."""
    if ski_is_nil(value):
        raise IndexError("tail of empty SKI list")
    return run(apply(value, [false()]), ())


def ski_to_raw(value: String, *, max_items: int | None = None) -> String:
    """Decode an arbitrary finite SKI list to its raw tuple of char codes.

    Unlike B.2's unrolled ``list_to_raw``, this walks the list value itself.
    ``max_items`` is an optional safety guard for malformed/cyclic terms.
    """
    result: list[int] = []
    current = value
    while not ski_is_nil(current):
        if max_items is not None and len(result) >= max_items:
            raise ValueError(f"SKI list exceeds max_items={max_items}")
        numeral = ski_head(current)
        raw_char = run(apply(numeral, [_H, _ZERO_CHAR]), ())
        if len(raw_char) != 1:
            raise ValueError("SKI list head did not decode to one character")
        result.append(raw_char[0])
        current = ski_tail(current)
    return tuple(result)


def ski_append(left: String, right: String) -> String:
    """Apply the pure SKI append function to two SKI-list values."""
    program = call_global(standard_f_table(), APPEND_INDEX, [left, right])
    return run(program, ())


def ski_length(value: String) -> String:
    """Apply the pure SKI length function; return a Church numeral value."""
    program = call_global(standard_f_table(), LENGTH_INDEX, [value])
    return run(program, ())


def ski_reverse(value: String) -> String:
    """Apply the pure SKI reverse function to an SKI-list value."""
    program = call_global(standard_f_table(), REVERSE_INDEX, [value])
    return run(program, ())


def _global_expr(environment, index: int, *arguments):
    """AST expression calling global ``index`` with ``environment`` first."""
    selected = _app(environment, _const(church(index)))
    return _appn(selected, environment, *arguments)


def _is_zero_expr(numeral_expression):
    """Church boolean that is true exactly when ``numeral_expression`` is 0."""
    return _appn(
        _const(nat_match()),
        numeral_expression,
        _const(K),
        _const(k(false())),
    )


def _pair_expr(first, second):
    return _pair(first, second)


def _runtime_concat_expr(left_program, right_program):
    """Concatenate two raw strings computed at runtime, entirely in SKI."""
    s_term = _const(from_str("c"))
    k_term = _const(K)
    # h = S (S (K "1|bb") left_program) right_program
    h = _app(
        _app(
            s_term,
            _app(
                _app(s_term, _app(k_term, _const(from_str("1|bb")))),
                left_program,
            ),
        ),
        right_program,
    )
    # built = S (K "e") h; calling built with two empty arguments realizes
    # the B.2 concat-results construction without leaving the SKI calculus.
    built = _app(
        _app(s_term, _app(k_term, _const(from_str("e")))),
        h,
    )
    empty = _const(())
    return _app(_app(built, empty), empty)


@lru_cache(maxsize=1)
def range_function() -> String:
    """Pure SKI ``λF n.[0, ..., n]`` over Church numerals."""
    F, n = _var("F"), _var("n")
    zero_case = _pair_expr(_const(church(0)), _const(nil()))
    previous = _global_expr(F, RANGE_INDEX, _app(_const(pred()), n))
    singleton = _pair_expr(n, _const(nil()))
    nonzero_case = _global_expr(
        F, APPEND_INDEX, previous, singleton
    )
    body = _thunked_case(_is_zero_expr(n), zero_case, nonzero_case, F)
    return _emit(_lam(["F", "n"], body))


@lru_cache(maxsize=1)
def tuples_function() -> String:
    """Pure SKI ``λF bound k`` enumerating k-tuples over ``0..bound``.

    Result is a list of SKI lists, in lexicographic order.  This is the finite
    Cartesian-product kernel used by ``str_match``.
    """
    F, bound, k_value = _var("F"), _var("bound"), _var("k")
    zero_case = _pair_expr(_const(nil()), _const(nil()))
    suffixes = _global_expr(
        F, TUPLES_INDEX, bound, _app(_const(pred()), k_value)
    )
    values = _global_expr(F, RANGE_INDEX, bound)
    nonzero_case = _global_expr(F, FLAT_PREPEND_INDEX, values, suffixes)
    body = _thunked_case(
        _is_zero_expr(k_value), zero_case, nonzero_case, F
    )
    return _emit(_lam(["F", "bound", "k"], body))


@lru_cache(maxsize=1)
def prepend_all_function() -> String:
    """Pure SKI map ``λF x xs.[cons(x, y) for y in xs]``."""
    F, x, xs = _var("F"), _var("x"), _var("xs")
    zero_case = _const(nil())
    first = _pair(x, _head_expr(xs))
    rest = _global_expr(F, PREPEND_ALL_INDEX, x, _tail_expr(xs))
    nonzero_case = _pair(first, rest)
    body = _thunked_case(_is_nil_expr(xs), zero_case, nonzero_case, F)
    return _emit(_lam(["F", "x", "xs"], body))


@lru_cache(maxsize=1)
def flat_prepend_function() -> String:
    """Pure SKI flat-map prepending each value to every suffix list."""
    F, values, suffixes = _var("F"), _var("values"), _var("suffixes")
    zero_case = _const(nil())
    group = _global_expr(
        F, PREPEND_ALL_INDEX, _head_expr(values), suffixes
    )
    rest = _global_expr(
        F, FLAT_PREPEND_INDEX, _tail_expr(values), suffixes
    )
    nonzero_case = _global_expr(F, APPEND_INDEX, group, rest)
    body = _thunked_case(
        _is_nil_expr(values), zero_case, nonzero_case, F
    )
    return _emit(_lam(["F", "values", "suffixes"], body))


@lru_cache(maxsize=1)
def bounded_lists_function() -> String:
    """Pure SKI ``λF bound k`` listing all tuples of lengths ``0..k``."""
    F, bound, k_value = _var("F"), _var("bound"), _var("k")
    zero_case = _global_expr(
        F, TUPLES_INDEX, bound, _const(church(0))
    )
    shorter = _global_expr(
        F, BOUNDED_LISTS_INDEX, bound, _app(_const(pred()), k_value)
    )
    this_length = _global_expr(F, TUPLES_INDEX, bound, k_value)
    nonzero_case = _global_expr(F, APPEND_INDEX, shorter, this_length)
    body = _thunked_case(
        _is_zero_expr(k_value), zero_case, nonzero_case, F
    )
    return _emit(_lam(["F", "bound", "k"], body))


@lru_cache(maxsize=1)
def list_to_raw_function() -> String:
    """Pure SKI conversion of an arbitrary finite Church-encoded list to raw."""
    F, xs = _var("F"), _var("xs")
    zero_case = _const(())
    numeral = _head_expr(xs)
    raw_head = _appn(numeral, _const(_H), _const(_ZERO_CHAR))
    raw_tail = _global_expr(F, LIST_TO_RAW_INDEX, _tail_expr(xs))
    nonzero_case = _runtime_concat_expr(raw_head, raw_tail)
    body = _thunked_case(_is_nil_expr(xs), zero_case, nonzero_case, F)
    return _emit(_lam(["F", "xs"], body))


@lru_cache(maxsize=1)
def search_function() -> String:
    """Pure SKI search of a finite candidate list for the requested raw value.

    Returns the pair ``(K, candidate)`` when found, or ``(K I, nil)`` when
    the finite candidate list is exhausted.
    """
    F, raw, candidates = _var("F"), _var("raw"), _var("candidates")
    not_found = _pair_expr(_const(false()), _const(nil()))

    candidate = _head_expr(candidates)
    candidate_raw = _global_expr(F, LIST_TO_RAW_INDEX, candidate)
    raw_equality = _appn(_const(from_str("f")), candidate_raw, raw)
    normalize = _lam(
        ["b"],
        _appn(_var("b"), _const(K), _const(i())),
    )
    matches = _app(normalize, raw_equality)
    found = _pair_expr(_const(K), candidate)
    continue_search = _global_expr(
        F, SEARCH_INDEX, raw, _tail_expr(candidates)
    )
    nonempty_case = _thunked_case(
        matches, found, continue_search, F
    )
    body = _thunked_case(
        _is_nil_expr(candidates), not_found, nonempty_case, F
    )
    return _emit(_lam(["F", "raw", "candidates"], body))


@lru_cache(maxsize=1)
def str_match_function() -> String:
    """Pure SKI loop ``λF raw bound`` for fair raw-to-SKI enumeration.

    At stage ``bound`` it searches every list of length at most ``bound``
    whose character codes are at most ``bound``.  If no candidate matches,
    it advances the bound and repeats.  Every finite raw string is therefore
    reached after finitely many stages.
    """
    F, raw, bound = _var("F"), _var("raw"), _var("bound")
    candidates = _global_expr(F, BOUNDED_LISTS_INDEX, bound, bound)
    result = _global_expr(F, SEARCH_INDEX, raw, candidates)
    found = _head_expr(result)
    candidate = _tail_expr(result)
    next_stage = _global_expr(
        F, STR_MATCH_INDEX, raw, _app(_const(succ()), bound)
    )
    body = _thunked_case(found, candidate, next_stage, F)
    return _emit(_lam(["F", "raw", "bound"], body))


@lru_cache(maxsize=1)
def str_match() -> String:
    """Return the pure-SKI raw-to-SKI converter term.

    Signature: ``str_match F raw``.  The shared F table is an explicit SKI
    argument rather than a host-side closure, so the whole enumeration,
    conversion, equality check, and recursive search remain inside the
    object language.  Passing F explicitly also matches every B.3 global's
    calling convention.
    """
    F, raw = _var("F"), _var("raw")
    loop = _app(F, _const(church(STR_MATCH_INDEX)))
    body = _appn(loop, F, raw, _const(church(0)))
    return _emit(_lam(["F", "raw"], body))


def run_str_match(raw: String) -> String:
    """Convenience wrapper evaluating the pure ``str_match`` SKI term."""
    return run(apply(str_match(), [standard_f_table(), tuple(raw)]), ())


def enumerate_strings(*, max_stage: int | None = None) -> Iterator[String]:
    """Fairly enumerate all finite strings by ``max(length, max(char))``.

    Within each stage, order is increasing length and then lexicographic
    tuple order.  Empty string belongs to stage 0.  Each finite tuple appears
    exactly once and its first occurrence matches the pure SKI generator.
    ``max_stage`` is inclusive and is intended for tiny tests.
    """
    if max_stage is not None and max_stage < 0:
        raise ValueError("max_stage must be non-negative or None")
    for stage in count():
        if max_stage is not None and stage > max_stage:
            return
        for length in range(stage + 1):
            for candidate in product(range(stage + 1), repeat=length):
                threshold = max(length, max(candidate, default=0))
                if threshold == stage:
                    yield candidate


def enumerate_ski_lists(*, max_stage: int | None = None
                        ) -> Iterator[tuple[String, String]]:
    """Inspect exact candidates emitted by the pure-SKI staged generator.

    This diagnostic iterator runs each finite stage of the SKI enumerator and
    removes repeated candidates at the host boundary.  Unlike rebuilding via
    B.2's ``ski_list`` helper, each returned encoding is the exact string the
    in-language ``str_match`` search sees.  The ``str_match`` term itself does
    not call this host iterator.
    """
    if max_stage is not None and max_stage < 0:
        raise ValueError("max_stage must be non-negative or None")
    environment = standard_f_table()
    seen: set[String] = set()
    # Advance with the same SKI successor expression used by str_match's
    # recursive branch.  The resulting Church terms are extensionally
    # equivalent to canonical church(stage), but their exact spelling is
    # observable through g and therefore part of the frozen enumeration.
    bound = church(0)
    for stage in count():
        if max_stage is not None and stage > max_stage:
            return
        stage_program = apply(
            bounded_lists_function(), [environment, bound, bound]
        )
        candidates = run(stage_program, ())
        while not ski_is_nil(candidates):
            encoded = ski_head(candidates)
            raw_candidate = ski_to_raw(encoded)
            if raw_candidate not in seen:
                seen.add(raw_candidate)
                yield raw_candidate, encoded
            candidates = ski_tail(candidates)
        if max_stage is None or stage < max_stage:
            bound = run(apply(succ(), [bound]), ())




__all__ = [
    "APPEND_INDEX",
    "LENGTH_INDEX",
    "REVERSE_INDEX",
    "RANGE_INDEX",
    "TUPLES_INDEX",
    "PREPEND_ALL_INDEX",
    "FLAT_PREPEND_INDEX",
    "BOUNDED_LISTS_INDEX",
    "LIST_TO_RAW_INDEX",
    "SEARCH_INDEX",
    "STR_MATCH_INDEX",
    "append_function",
    "bounded_lists_function",
    "call_global",
    "enumerate_ski_lists",
    "enumerate_strings",
    "flat_prepend_function",
    "force",
    "function_table",
    "lazy_if",
    "length_function",
    "list_to_raw_function",
    "prepend_all_function",
    "range_function",
    "reverse_function",
    "run_ski",
    "run_str_match",
    "search_function",
    "ski_append",
    "ski_head",
    "ski_is_nil",
    "ski_length",
    "ski_reverse",
    "ski_tail",
    "ski_to_raw",
    "standard_f_table",
    "str_match",
    "str_match_function",
    "thunk",
    "tuples_function",
]
