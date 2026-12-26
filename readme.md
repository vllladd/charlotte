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

Tests: `python -m pytest` — conformance goldens for every rule run through
**both** engines, property tests (determinism, `e`-parse uniqueness, `g`/`h`
laws, `""`=I, `"b"`=K `""`), and differential tests (machine vs oracle on the
corpus and on random SKI terms, and the Step B.1 char/call/concat/empty recipes
against the oracle). All test programs halt by construction; non-terminating
programs are never run.

