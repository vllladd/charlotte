#!/usr/bin/env python3
"""Regenerate the normative Phase B.3 encoding appendix."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.core import run
from src.lib.b3 import (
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
    flat_prepend_function,
    length_function,
    list_to_raw_function,
    prepend_all_function,
    range_function,
    reverse_function,
    search_function,
    standard_f_table,
    str_match,
    str_match_function,
    thunk,
    tuples_function,
)
from src.lib.encodings import to_source
from src.lib.ski import apply, church, cons, nil

OUTPUT_JSON = ROOT / "spec" / "blessed-encodings.json"
OUTPUT_MD = ROOT / "spec" / "blessed-encodings.md"


def freeze_term(value: tuple[int, ...]) -> dict[str, object]:
    source = to_source(value)
    return {
        "source": source,
        "codepoints": list(value),
        "length": len(value),
        "sha256": hashlib.sha256(bytes(value)).hexdigest(),
    }


def main() -> None:
    F = standard_f_table()
    term = str_match()
    examples = {}
    for raw in [(), (0,), (1,), (0, 1), (2, 1, 0)]:
        value = run(apply(term, [F, raw]), ())
        examples["".join(map(str, raw)) if raw else "empty"] = {
            "raw": list(raw),
            "result": freeze_term(value),
        }

    indices = {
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
    }
    terms = {
        "nil": nil(),
        "cons": cons(),
        "thunk_example_body_a": thunk((97,)),
        "append_function": append_function(),
        "length_function": length_function(),
        "reverse_function": reverse_function(),
        "range_function": range_function(),
        "tuples_function": tuples_function(),
        "prepend_all_function": prepend_all_function(),
        "flat_prepend_function": flat_prepend_function(),
        "bounded_lists_function": bounded_lists_function(),
        "list_to_raw_function": list_to_raw_function(),
        "search_function": search_function(),
        "str_match_function": str_match_function(),
        "str_match_term": term,
        "canonical_f_table": F,
    }
    payload = {
        "schema_version": 2,
        "project": "charlotte",
        "phase": "B.3",
        "encoding_model": {
            "string": "finite tuple of natural-number character codes",
            "ski_list": "Church-paired cells; each head is a Church numeral",
            "nil": "K",
            "thunks": "K ++ body; forced by applying to F",
        },
        "encodings": {
            **{name: freeze_term(value) for name, value in terms.items()},
            "church_numerals": {
                str(number): freeze_term(church(number)) for number in range(4)
            },
        },
        "function_table": {
            "selection": "F(n) = head (n tail TABLE)",
            "argument_order": "every global receives F before data arguments",
            "indices": indices,
            "out_of_range": "K I fallback entry",
        },
        "thunks": {
            "constructor": "K ++ body",
            "forcing": "apply(thunk, [F])",
            "branch_parameter": "F",
            "discipline": "both branches are F-accepting thunks before selection",
        },
        "enumeration": {
            "stage": "max(len(chars), max(chars, default=0))",
            "stage_order": "increasing stage",
            "stage_transition": (
                "The next bound is produced by the pure-SKI succ term applied "
                "to the previous bound; do not replace it with host church(n), "
                "because g observes exact string spellings."
            ),
            "within_stage": [
                "increasing tuple length",
                "lexicographic tuple order over character values 0..stage",
            ],
            "stage_candidates_are": "all tuples of length <= stage over 0..stage",
            "repeats": "a stage revisits candidates from earlier stages",
            "unique_first_occurrence_order": [
                [], [0], [1], [2], [0, 0], [0, 1], [0, 2], [1, 0]
            ],
            "initial_stage_0": [[]],
            "initial_stage_1": [[], [0], [1]],
        },
        "str_match": {
            "kind": "pure SKI term",
            "signature": "str_match F raw -> SKIList",
            "entry_term": "encodings.str_match_term",
            "recursive_global_index": STR_MATCH_INDEX,
            "initial_bound": "Church 0",
            "enumeration_global_index": BOUNDED_LISTS_INDEX,
            "candidate_to_raw_global_index": LIST_TO_RAW_INDEX,
            "equality": "f candidate_raw raw; f prefixes g and g returns K on exact equality, empty otherwise",
            "result": "first matching candidate in the frozen staged order",
            "host_search_loop": False,
            "examples": examples,
        },
    }

    OUTPUT_JSON.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    md = """# Blessed encodings — Phase B.3

This appendix is normative. The machine-readable source of truth is
[`blessed-encodings.json`](blessed-encodings.json). Each frozen term records
its exact source spelling, character-code array, length, and SHA-256 digest.
A change to one of these spellings is an observable semantic change because
Charlotte's `g` primitive compares strings exactly.

## Data representation

A SKI list is a Church-paired chain: `nil = K` (`a`), and each cons cell is
the pair `lambda f. f head tail`. Each head is a Church numeral; the tail is
another list. The frozen B.2 Church numerals, `cons`, and `nil` remain the
base representation. Results produced by the recursive B.3 generator are
pinned by exact example encodings in the JSON appendix as well as by the
exact generator terms.

## F-table and global functions

Every global takes the shared `F` table as its first argument. Function
indices are fixed:

| Index | Function | Signature |
|---:|---|---|
| 0 | `append_function` | `F -> SKIList -> SKIList -> SKIList` |
| 1 | `length_function` | `F -> SKIList -> ChurchNumeral` |
| 2 | `reverse_function` | `F -> SKIList -> SKIList` |
| 3 | `range_function` | `F -> ChurchNumeral -> [ChurchNumeral]` |
| 4 | `tuples_function` | `F -> bound -> length -> [SKIList]` |
| 5 | `prepend_all_function` | `F -> head -> [SKIList] -> [SKIList]` |
| 6 | `flat_prepend_function` | `F -> [ChurchNumeral] -> [SKIList] -> [SKIList]` |
| 7 | `bounded_lists_function` | `F -> bound -> maxLength -> [SKIList]` |
| 8 | `list_to_raw_function` | `F -> SKIList -> rawString` |
| 9 | `search_function` | `F -> rawString -> [SKIList] -> (found, candidate)` |
| 10 | `str_match_function` | `F -> rawString -> stage -> SKIList` |

The exact spelling of each global and the complete F table are frozen in
`blessed-encodings.json`. Recursive and cross-function calls go through the
passed F table, not Python recursion.

## Strictness and thunks

A thunk wrapping body `x` is `K x` (`b` followed by `x`). It takes `F` as
its forcing argument. Every conditional branch is delayed in an F-accepting
thunk before a selector chooses one branch. The false selector is `K I`.
The equality primitive's raw outputs (`a` or the empty string) are normalized
with `lambda b. b K I`, yielding `K` or `K I` respectively.

## Pure-SKI `str_match`

The public `str_match()` constructor returns an ordinary SKI term with
signature `str_match F raw -> SKIList`. No Python loop participates in the
search. The term starts at Church stage zero. At stage `n`, it generates all
lists of lengths `0..n` whose character codes are in `0..n`, converts each
candidate to raw form using global 8, compares via the language's equality
primitive, and returns the first match. If no candidate matches, it recurses
through global 10 with stage `n+1`.

Within a stage, candidates are ordered by increasing length and then
lexicographically. The recursive transition passes `succ(stage)` as the result
of the pure-SKI successor term; it does not substitute a host-generated
`church(n)` value. These terms are extensionally equivalent Church numerals
but can have different exact spellings, which matters because `g` compares
strings intensionally. `enumerate_ski_lists()` mirrors this transition for
diagnostics and exact-encoding checks.

Stages revisit candidates from earlier stages; the first stage that can
contain a target is `max(len(raw), max(raw, default=0))`, so every finite raw
string is reached after finitely many stages. The unique first-occurrence
order begins:

`[]`, `[0]`, `[1]`, `[2]`, `[0,0]`, `[0,1]`, `[0,2]`, `[1,0]`, ...

The search is intentionally astronomical for ordinary strings. This is the
reference implementation that later optimized fast paths must reproduce
intensionally, including the exact returned SKI string. The JSON appendix
pins exact results for empty, one-character, and small multi-character
inputs.

## Regenerating

Run from the repository root:

```sh
python tools/freeze_blessed_encodings.py
```

The script regenerates both the JSON source of truth and this Markdown
summary from the live constructors and the reference evaluator.
"""
    OUTPUT_MD.write_text(md, encoding="utf-8")
    print("wrote spec/blessed-encodings.json and spec/blessed-encodings.md")


if __name__ == "__main__":
    main()
