Esolang where everything is a string

See `spec/spec.md` for the language and `roadmap.md` for the plan.

## Reference interpreter (Steps A.1–A.2)

Two behaviorally identical engines:

- **oracle** (`src/core/eval.py`) — naive recursive evaluator; the permanent
  reference for differential testing of all later layers.
- **machine** (`src/core/machine.py`) — explicit stack-based reduction
  machine with a step count and an optional reduction trace; no host
  recursion, so deep SKI terms are limited only by memory. Used by the CLI.

Chars are unbounded naturals; strings are tuples of chars. There is no fuel
or step limit: a non-terminating program simply does not halt (or runs out
of memory). Output is produced only when the program halts.

```
pip install -e .            # provides the `esolang` command
echo -n hello > input.txt
esolang run examples/cat.txt --input input.txt        # -> hello
esolang run examples/char1.txt                        # -> \x01 (empty input if --input omitted)
esolang trace examples/identity.txt --input input.txt # shows each reduction step
esolang selfcheck                                     # machine vs oracle on a 58-case corpus
```

Without installing: `python -m src.cli run FILE --input FILE`
(also `trace` and `selfcheck`).

Output is written as UTF-8 text; if the result contains chars beyond the
Unicode range, decimal code points are printed instead.

## Bootstrapping library (Step B.1)

Pure-esolang constructions, generated host-side by `src/lib` and validated
against the oracle. Each is a constant function (it ignores its input), so it
must be run to produce its value:

- `encode_char(n)` = `"e2|bh"` repeated n times ++ `"b."` — constructs char `n`
  (any natural, even beyond the source alphabet).
- `call(f, z)` = `en|b{f}b{z}` with `n = len(f)+1` — the call wrapper
  `S (K f) (K z)`; running it computes `f z`.
- `concat(c, s)` = `"e1|bb" ++ c ++ s` — raw concatenation built by the three
  concatenation-calls; operands are never evaluated, so hostile strings are safe.
- `empty()` = `"b"` — the empty string.

```
esolang build-lib                    # print the core recipes as esolang programs
esolang build-lib --char 200         # also emit a char-200 encoder
esolang build-lib --out lib/         # write each recipe as lib/NAME.txt
esolang run lib/concat_hostile.txt   # -> abhe
```

Library functions operate on raw values (tuples of chars); `to_source` renders
a source-spellable value back to program text.

## Bootstrapping library (Step B.2)

Pure SKI data structures and the easy conversion direction (`src/lib/ski.py`),
generated host-side and validated against the oracle. A small bracket
abstraction turns lambda terms into exact SKI strings; the exact spellings are
not yet normative (the blessed appendix is frozen in Step B.3).

Data (function values awaiting arguments):

- `church(n)` — Church numeral `lambda f x. f^n x` (`church(0)` = K I,
  `church(1)` = I).
- `nil()` = `"a"` (K); `cons()` — the standalone term `lambda x xs f. f x xs`
  (applying it to `x` and `xs` yields the pair `S (S I (K x)) (K xs)`);
  `ski_list(chars)` builds the nested cons/nil value.
- `true()` = K, `false()` = K I; `fst()`/`snd()` are the pair projections;
  `head()`/`tail()` are the standalone list selectors `lambda l. l K` /
  `lambda l. l (K I)` (spelled like `fst()`/`snd()`). All of these are function
  values, so they can be passed as arguments to other SKI terms.

Natural-number operations (function values):

- `succ()` = `S (S (K S) K)` = `"de2|bca"`; `pred()` — predecessor via the
  pair-stepping fold (`pred 0 = 0`).
- `nat_match()` — `lambda n z s. z if n = 0 else s (pred n)`, built strict-safe
  as a pair-stepping fold (no diverging branch is skipped).

Conversions and discrimination (constant-function programs; run to get a raw
result):

- `char_to_raw(n)` — Church `n` to the raw single-char string `(n,)` via
  `h`-iteration on char 0.
- `list_to_raw(chars)` — the SKI-list->raw fold: extract each Church head with
  the pair selector, convert via `char_to_raw`, and right-fold with the
  `"e1|bb"` concat construction (runtime concat of computed results), starting
  at `empty()`.
- `discriminate(s)` — branches on emptiness using the spec's `a`-trick
  (`a s = "b" ++ s`) plus a K/K-I distinguisher: run -> `"a"` if `s` is empty,
  `""` otherwise.

`apply(f, args)` is the multi-argument call wrapper (`apply(f, [z])` is the B.1
`call(f, z)`); `i()`, `k(x)`, `s(x, y)` spell the SKI combinators.



## Bootstrapping library (Step B.3)

The B.3 library in `src/lib/b3.py` adds strictness-safe recursive SKI list
operations and the pure-SKI raw-to-SKI converter. Every global receives the
shared F table first; `standard_f_table()` returns the versioned table.

- `ski_append(xs, ys)`, `ski_length(xs)`, and `ski_reverse(xs)` run the
  recursive SKI functions on encoded lists.
- `list_to_raw_function()` is the recursive SKI conversion from an arbitrary
  encoded list to a raw string.
- `str_match()` returns an SKI term with signature `F -> raw string -> SKI
  list`. Its stage enumerator, candidate conversion, equality check, and
  recursive search all execute inside the esolang. It does not call a Python
  search loop. `run_str_match(raw)` is only a convenience wrapper that runs
  this term through the reference evaluator.
- `enumerate_strings()` exposes the deterministic first-occurrence order
  for diagnostics: increasing `max(length, max(character))`, then length
  and lexicographic order within each stage. `enumerate_ski_lists()` exposes
  the exact candidate encodings and advances stages with the same SKI
  successor term used by `str_match`; this matters because `g` compares
  exact strings, not merely extensionally equivalent Church numerals.
- `spec/blessed-encodings.md` and `.json` freeze the exact terms, F-table
  indices, enumeration order, and sample `str_match` result spellings.

Example:

```python
from src.core import run
from src.lib import apply, standard_f_table, str_match, ski_to_raw

encoded = run(apply(str_match(), [standard_f_table(), (0, 1)]), ())
assert ski_to_raw(encoded) == (0, 1)
```

The converter is intentionally exhaustive and suitable only for tiny inputs;
its pure-SKI implementation is the reference that later fast paths must
reproduce exactly.

Install the test extra with `pip install -e '.[test]'`, then run
`python -m pytest`. The suite includes conformance goldens for every rule run
through **both** engines, property tests (determinism, `e`-parse uniqueness, `g`/`h`
laws, `""`=I, `"b"`=K `""`), and differential tests (machine vs oracle on the
corpus and on random SKI terms, the Step B.1 char/call/concat/empty recipes
against the oracle, and the Step B.2 SKI data/nat-ops/conversions against the
oracle: Church round-trip, succ/pred/match laws, list->raw round-trip, and
"a"-vs-empty discrimination). All test programs halt by construction;
non-terminating programs are never run.

