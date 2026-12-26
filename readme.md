Esolang where everything is a string

See `spec/spec.md` for the language and `roadmap.md` for the plan.

## Reference interpreter (Step A.1)

Naive, fuel-bounded reference evaluator — the permanent oracle for all later
layers. Chars are unbounded naturals; strings are tuples of chars.

```
pip install -e .            # provides the `esolang` command
esolang run examples/cat.txt --input hello       # -> hello
esolang run examples/char1.txt                   # -> \x01
esolang run examples/omega.txt --input 'e0|' --fuel 1000   # diverges: no output, exit 1
```

Without installing: `python -m src.cli run FILE --input STR --fuel N`.

Output is written as UTF-8 text; if the result contains chars beyond the
Unicode range, decimal code points are printed instead. A diverging program
(fuel exhausted) produces no output on stdout and exits with code 1.

Tests: `python -m pytest` (conformance goldens for every rule, malformed-`e`
fallback, `cat`, `g` emptiness, `e0|` self-application, strictness, fuel).
