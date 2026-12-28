# Blessed encodings — Phase B.3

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
