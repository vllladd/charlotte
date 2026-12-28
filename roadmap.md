# Implementation Roadmap

**Guiding principle:** the naive reference interpreter is the *permanent oracle*. Every later layer (library, compiler, optimizer) is validated by differential testing against it

**Suggested stack:** Python 3.12+ for the reference, library generator, compiler, and tests (native bignums, fast iteration, easy differential testing). `typer`/`click` CLI, `pytest` + `hypothesis`, `rich` for traces. Optional Rust core (PyO3 or standalone) in the final phase to make the performance claim real. Repo layout:

```
spec/            spec.md, blessed-encodings.md + .json   (normative)
src/core/        values, preprocess, eval, machine
src/lib/         encodings, generator, string-ops
src/compile/     sugar, ir, abstraction, emit
src/opt/         value-layer, recognizer, fastpaths
src/cli/
tests/           conformance, property, differential, adversarial
examples/
```

---

## Phase A — Correct reference core

### Step 1 — Scaffold + naive evaluator + CLI
**Goal:** a complete (slow) implementation of the language semantics.
**Work:** char = Python `int` (unbounded), string = `tuple[int]`; preprocessing (strip space/tab/CR/LF, `.`→`0`); all nine rules including malformed-`e` fallback; canonical `e`-parse (digits to first `|`, no leading zeros, `n ≤ remaining`); recursive evaluator; CLI `run FILE --input FILE`. No fuel or step limits: a non-terminating program simply does not halt (or runs out of memory), and output is produced only when the program halts.
**Working state:** you can run *any* program. Empty program = `cat`; `a`,`b`,`c`,`d`,`e`,`f`,`g`,`h` all behave per spec.
**Done when:** golden tests for every rule + malformed-`e` cases (no digits, no pipe, leading zeros, `n` too big) pass; `cat`, `g` emptiness, `e0|` self-application verified.

### Step 2 — Explicit machine + observability + test harness
**Goal:** robustness and debuggability; remove recursion-limit risk.
**Work:** refactor to an explicit stack-based reduction machine (step count, reduction trace); pretty-printer for char strings; `trace` and `selfcheck` commands; conformance suite + property tests (determinism, `e`-parse uniqueness, `g`/`h` laws, `""`=I, `"b"`=K "").
**Working state:** `esolang trace prog.txt` shows each reduction; deep SKI terms no longer crash.
**Done when:** machine is behaviorally identical to Step 1 on the whole suite; trace is readable.

---

## Phase B — Bootstrapping library (pure esolang, on the reference)

### Step 1 — Encoders & core recipes
**Goal:** the documented constructions, as a library + a host-side generator tool.
**Work:** `encode_char(n)` = `"e2|bh".repeat(n)++"b."`; call wrapper `en|b{f}b{z}`; concat wrapper `"e1|bb"++c++s` built by the three calls; empty = `"b"`. Emit them as esolang strings; `build-lib` command.
**Working state:** `run` executes generated char/concat/call programs; chars beyond the source alphabet are constructible.
**Done when:** char `n`, concat of hostile strings (`"a"++"bhi"`), and call-wrapper equivalence verified against the reference.

### Step 2 — SKI data + SKI→raw + nat ops
**Goal:** pure SKI data structures and the easy conversion direction.
**Work:** Church numerals, `nil`=K, `cons`=pair, booleans; SKI-list→raw fold using the concat wrapper; char→raw; discrimination of `"a"` vs `""`; nat succ/pred/match.
**Working state:** SKI-encoded lists convert to raw strings; nat arithmetic runs.
**Done when:** round-trip SKI→raw→(manual) matches; discrimination branches correctly.

### Step 3 — raw→SKI + string ops + strictness discipline; **freeze the blessed appendix**
**Goal:** the IO-completeness milestone, and a *normative* encoding spec.
**Work:** the enumeration generator + `str_match` (raw→SKI); `head`/`tail`/`length`/`reverse`/`append` on SKI; thunk discipline (every branch/lazy cell takes `F`) and the F-table / `Z` for recursion. **Write `spec/blessed-encodings.md` + `.json`**: exact spellings of `nil`, `cons`, `append`, `str_match`, numerals, thunks, and the generator's enumeration order — machine-readable, versioned.
**Working state:** implemented in `src/lib/b3.py`. `append`, `length`, `reverse`,
recursive `list_to_raw`, bounded candidate generation, and the `str_match` search
are pure SKI terms using the shared F-table and F-accepting branch thunks.
`str_match()` has signature `F -> raw string -> SKI list`; its entire search is
performed by the object-language term, not by a host-side loop. The exact terms,
F-table indices, enumeration order, and representative output strings are frozen
in `spec/blessed-encodings.md` and `.json`.

**Done when:** IO-complete on tiny inputs; the appendix pins every string the
optimizer will later need to reproduce. **Completed for this checkout.**
**Note:** enumeration is astronomically slow — keep these tests tiny; the fast
path (Phase D) removes the cost.

---

## Phase C — Sugared compiler

### Step 1 — Frontend: sugar → IR → F-table → thunks
**Goal:** compile the "Writing short programs" surface language.
**Work:** parse globals/`match`/primitives/literals → lambda IR; insert the `F` structure argument at every definition and call site; thunk `if`/`match` branches and lazy cells for strictness; binary numeral literals.
**Working state:** `compile reverse.sugar` emits an esolang string that runs (slowly) on the reference and matches the hand-written library version.
**Done when:** the `reverse` example compiles and produces identical output to Phase B on tiny inputs.

### Step 2 — Bracket abstraction + emit + size reporting + stdlib
**Goal:** compact, correct SKI output.
**Work:** naive abstraction + η/Turner optimizations; SKI→raw emit; size report verifying `O(c^d · n log n)` (bounded arity `d`); string/char literals via binary numerals; a small sugared stdlib.
**Working state:** sugar programs compile to compact strings; `--report-size` shows the blowup factor.
**Done when:** compiled output matches the reference on a program corpus; measured size stays within the bound for bounded arity.

---

## Phase D — Optimized engine (transparent fast paths)

### Step 1 — Value layer + ropes + exact `g`/`h`
**Goal:** optimized representations that can always reproduce the exact string.
**Work:** `Value` = raw | rope | nat | closure | list | …; canonical materialization on demand; `g` via exact-string/hash; `h` as a lazy char-map; preserve strictness and divergence. No library fast paths yet.
**Working state:** concatenation-heavy programs run fast; every value still materializes to the identical string.
**Done when:** differential tests (optimized vs reference) pass on the whole corpus, including `g`-comparisons and `h` on optimized values.

### Step 2 — Recognizer + fast paths: concat / cons / append / char-literal
**Goal:** replace blessed constructions with host operations, *intensionally exactly*.
**Work:** recognize the exact blessed strings (from the appendix), including dynamically-built and partially-applied forms; fast-path concat/cons/append and the `h`-loop char literal; return the exact canonical string.
**Working state:** `reverse`/`append`/char construction run at host speed on real inputs.
**Done when:** the **adversarial suite** passes: `g`-compare two encodings, length-leak via `"d"++enc`, `h` on a closure, partial application, dynamically concatenated primitives, and divergence preservation.

### Step 3 — Fast path: `str_match` / raw↔SKI elimination + hardening + perf
**Goal:** remove the enumeration entirely, transparently.
**Work:** recognize the blessed generator/converter and replace with host string ops, returning the **exact generator term** (per the appendix); hashing/consing, memoization, closure compilation; benchmarks.
**Working state:** full string processing at host speed; the performance claim is demonstrable.
**Done when:** differential + adversarial suites green; benchmarks show orders-of-magnitude speedup vs reference with identical output.

---

## Phase E — Polish & stretch

### Step 1 — REPL, playground, examples, docs, CI
**Goal:** usable, shareable project.
**Work:** REPL; optional web playground; examples gallery (`cat`, `reverse`, arithmetic, a nontrivial program); full docs linking spec ↔ appendix ↔ implementation; packaging + CI running conformance + differential + adversarial suites.
**Working state:** `pip install`, `esolang repl`, runnable examples; CI green.

### Step 2 — Make the performance claim real (optional Rust core)
**Goal:** convincing runtime, not just source-size parity.
**Work:** whole-program compilation of the blessed subset; optionally port the hot core to Rust (bignum + rope) behind the same CLI; benchmark against a practical baseline.
**Working state:** compiled/blessed programs run competitively; reference still available as `--reference`.

### Step 3 — (Optional) feasible pure library + fuzz + v1.0
**Goal:** strengthen the thesis beyond optimizer magic.
**Work:** a pure-esolang polynomial decomposition library (length via `"d"++s`, prefix tests via `"g"`+`e`-split) so string ops are feasible *without* fast paths; conformance fuzzing; tag v1.0.
**Working state:** two independent working libraries (blessed-fast and pure-feasible), both verified against the reference.

---

## Cross-cutting: the testing backbone & risk register

**Testing backbone (runs at every step):**
- *Conformance* — every rule + malformed-`e`.
- *Property* — determinism, `e`-parse uniqueness, `g`/`h` laws, `""`=I.
- *Differential* — optimized vs reference on a growing corpus (the optimizer's safety net).
- *Adversarial* — the intensional-exactness traps: `g` on encodings, length-leak via `d`, `h` on closures, partial application, dynamic construction, divergence.
- *Size* — compiler output within `O(c^d · n log n)`.

**Top risks to design around early:**
1. **Strictness/divergence** — thunks everywhere; an optimization must never skip a diverging `y z`.
2. **Intensional exactness** — `g` compares strings, not behavior; every optimized value must reproduce the *exact* canonical string (appendix is the source of truth).
3. **Canonical `e` lengths** — a non-canonical prefix silently turns `S` into concatenation; test this explicitly.
4. **Enumeration infeasibility** — keep reference tests tiny; fast paths are what make real inputs work.
5. **Bracket-abstraction blowup** — bounded arity keeps it linear; measure and report the constant.

**Definition of done (v1.0):** spec + normative appendix published; reference interpreter passes full conformance; sugared compiler emits correct compact strings; optimized engine passes differential + adversarial suites; a nontrivial program (e.g. `reverse` or string sort) runs fast on real input with output identical to the reference.