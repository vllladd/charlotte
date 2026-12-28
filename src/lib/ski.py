"""SKI data structures and the easy conversion direction (Phase B, Step 2).

Host-side generators for pure-esolang data (Church numerals, ``nil``/``cons``
lists, booleans), natural-number operations (succ/pred/match), and the
SKI->raw conversion (char->raw and the list->raw fold built from the concat
wrapper). Also the ``"a"`` vs ``""`` discrimination of the spec.

Everything here is a *value* (a tuple of chars). Data and operations are
function values awaiting arguments; conversions and ``discriminate`` are
constant-function programs that must be run to produce a raw result. They are
validated against the permanent oracle (``src/core/eval.run``).

A tiny bracket abstraction (``_abs``/``_lam``/``_emit``) turns lambda terms
into exact SKI strings. This is a B.2 building tool, not the Phase C sugared
compiler: no sugar, no F-passing, no size optimization. The exact spellings
are not yet normative -- the blessed appendix is frozen in Step B.3.

Strictness note: the language is strict, so ``nat_match`` is built as a
pair-stepping fold (no diverging branch is ever skipped) rather than a
thunked if. General recursion / thunk discipline arrives in Step B.3.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..core.values import String, decimal, from_str
from .encodings import call, empty

# --- SKI spelling helpers ----------------------------------------------------

K: String = from_str("a")  # combinator K
S: String = from_str("c")  # combinator S
_H: String = from_str("h")  # char-increment function
_G: String = from_str("g")  # emptiness test
_ZERO_CHAR: String = (0,)  # the raw char 0 value


def i() -> String:
    """I = S K K = "e1|aa"."""
    return s(K, K)


def k(x: String) -> String:
    """K x = "b" ++ x (a constant function returning x)."""
    return from_str("b") + x


def s(x: String, y: String) -> String:
    """S x y as a canonical e-term "e" ++ n ++ "|" ++ x ++ y, n = len(x)."""
    return from_str("e") + decimal(len(x)) + from_str("|") + x + y


def apply(f: String, args: tuple[String, ...] | list[String]) -> String:
    """Multi-argument call wrapper: S (... (S (K f) (K a1)) ...) (K an).

    Running it with any argument computes f a1 a2 ... an. ``apply(f, [z])``
    is exactly the B.1 ``call(f, z)``. Operands are embedded as constants, so
    none is evaluated until the wrapper is called.
    """
    t = k(f)
    for a in args:
        t = s(t, k(a))
    return t


# --- minimal bracket abstraction ---------------------------------------------


@dataclass(frozen=True)
class _Var:
    name: str


@dataclass(frozen=True)
class _Const:
    value: String


@dataclass(frozen=True)
class _App:
    f: object
    x: object


_Term = _Var | _Const | _App


def _var(name: str) -> _Term:
    return _Var(name)


def _const(value: String) -> _Term:
    return _Const(value)


def _app(f: _Term, x: _Term) -> _Term:
    return _App(f, x)


def _free(t: _Term) -> frozenset[str]:
    if isinstance(t, _Var):
        return frozenset({t.name})
    if isinstance(t, _Const):
        return frozenset()
    return _free(t.f) | _free(t.x)


def _emit(t: _Term) -> String:
    """Spell a combinator term as an esolang string.

    Application uses the concise head forms where possible: K x -> "b"++x,
    S x -> "d"++x, S x y -> canonical e-term; any other application f x uses
    the call wrapper S (K f) (K x).
    """
    if isinstance(t, _Const):
        return t.value
    if isinstance(t, _Var):
        raise ValueError(f"unbound variable {t.name!r} in emitted term")
    f, x = t.f, t.x
    if f == _const(K):
        return k(_emit(x))
    if f == _const(S):
        return from_str("d") + _emit(x)
    if isinstance(f, _App) and f.f == _const(S):
        return s(_emit(f.x), _emit(x))
    return call(_emit(f), _emit(x))


def _abs(v: str, t: _Term) -> _Term:
    """Bracket abstraction [v].t as a combinator term (Curry rules + eta).

    Other free variables stay as variables (abstracted by an outer lambda);
    they are wrapped in K here, exactly like constants.
    """
    if isinstance(t, _Var):
        return _const(i()) if t.name == v else _app(_const(K), t)
    if isinstance(t, _Const):
        return _app(_const(K), t)
    if v not in _free(t):
        return _app(_const(K), t)
    if isinstance(t.x, _Var) and t.x.name == v and v not in _free(t.f):
        return t.f  # eta: [v].(f v) = f when v not free in f
    return _app(_app(_const(S), _abs(v, t.f)), _abs(v, t.x))


def _lam(names: list[str], body: _Term) -> _Term:
    t = body
    for v in reversed(names):
        t = _abs(v, t)
    return t


def _pair(a: _Term, b: _Term) -> _Term:
    """The pairing term lambda f. f a b (cons cell / pair)."""
    return _lam(["f"], _app(_app(_var("f"), a), b))


# --- data constructors -------------------------------------------------------


def church(n: int) -> String:
    """Church numeral n = lambda f x. f^n x, as an SKI value.

    church(0) = K I; church(1) = I. Applying it to f and x iterates f n times.
    """
    if n < 0:
        raise ValueError(f"numeral must be a natural, got {n}")
    body: _Term = _var("x")
    for _ in range(n):
        body = _app(_var("f"), body)
    return _emit(_lam(["f", "x"], body))


def nil() -> String:
    """The empty list: K = "a" (takes two arguments, returns the first)."""
    return K


def cons() -> String:
    """Standalone cons term lambda x xs f. f x xs, as an SKI function value.

    Takes no host-side arguments, so it can itself be passed as an argument
    to another SKI term. Applying it to x and xs yields the concrete pair
    ``_cell(x, xs)``.
    """
    return _emit(_lam(["x", "xs"], _pair(_var("x"), _var("xs"))))


def _cell(x: String, xs: String) -> String:
    """Concrete cons cell value: the pair lambda f. f x xs = S (S I (K x)) (K xs)."""
    return _emit(_pair(_const(x), _const(xs)))


def true() -> String:
    """Boolean true = K = "a" (selects the first argument)."""
    return K


def false() -> String:
    """Boolean false = K I = "be1|aa" (selects the second argument)."""
    return k(i())


def ski_list(chars: tuple[int, ...] | list[int]) -> String:
    """Build the actual SKI list value: nested cons cells over nil."""
    t = nil()
    for c in reversed(chars):
        t = _cell(church(c), t)
    return t


# --- pair selectors ----------------------------------------------------------


def fst() -> String:
    """First projection lambda p. p K (the head of a cons cell)."""
    return _emit(_lam(["p"], _app(_var("p"), _const(K))))


def snd() -> String:
    """Second projection lambda p. p (K I) (the tail of a cons cell)."""
    return _emit(_lam(["p"], _app(_var("p"), _const(k(i())))))


def head() -> String:
    """Standalone head term lambda l. l K: extracts a cons cell's head.

    A function value (the list selector is the first projection, so it is
    spelled exactly like ``fst()``); it can be passed as an argument to
    another SKI term.
    """
    return fst()


def tail() -> String:
    """Standalone tail term lambda l. l (K I): extracts a cons cell's tail.

    A function value (the list selector is the second projection, so it is
    spelled exactly like ``snd()``); it can be passed as an argument to
    another SKI term.
    """
    return snd()


# --- natural-number operations -----------------------------------------------

_SUCC = _emit(
    _lam(
        ["n", "f", "x"],
        _app(_var("f"), _app(_app(_var("n"), _var("f")), _var("x"))),
    )
)


def succ() -> String:
    """Church successor lambda n f x. f (n f x) = S (S (K S) K) = "de2|bca"."""
    return _SUCC


def _step(succ_term: _Term) -> _Term:
    """lambda p. pair (snd p) (succ (snd p)) -- the predecessor stepping cell."""
    p = _var("p")
    snd_p = _app(_const(snd()), p)
    return _lam(["p"], _pair(snd_p, _app(succ_term, snd_p)))


def pred() -> String:
    """Church predecessor: fst (n step (pair zero zero)).

    step p = pair (snd p) (succ (snd p)); pred 0 = 0.
    """
    zero = _const(church(0))
    step = _const(_emit(_step(_const(succ()))))
    body = _app(
        _const(fst()),
        _app(_app(_var("n"), step), _pair(zero, zero)),
    )
    return _emit(_lam(["n"], body))


def nat_match() -> String:
    """Match a numeral: lambda n z s. z if n = 0 else s (pred n).

    Built as snd (n step (pair zero z)) with step p = pair (succ (fst p))
    (s (fst p)): the first component counts up 0..n while the second holds
    s applied to the previous count, so the result is z at 0 and s (n-1)
    otherwise. Strict-safe: no branch is skipped; s is applied along the
    fold, so it must be total on the predecessors (as in the B.2 tests).
    """
    zero = _const(church(0))
    s = _var("s")
    p = _var("p")
    fst_p = _app(_const(fst()), p)
    step = _lam(["p"], _pair(_app(_const(succ()), fst_p), _app(s, fst_p)))
    body = _app(
        _const(snd()),
        _app(_app(_var("n"), step), _pair(zero, _var("z"))),
    )
    return _emit(_lam(["n", "z", "s"], body))


# --- SKI -> raw conversion ---------------------------------------------------


def char_to_raw(n: int) -> String:
    """Program converting Church numeral n to the raw single-char string (n,).

    church(n) h 0 increments char 0 n times. Running it yields (n,).
    """
    return apply(church(n), [_H, _ZERO_CHAR])


def _compose(f: String, g: String) -> String:
    """S (K f) g: running it with z computes f (g z)."""
    return s(k(f), g)


def _concat_results(x: String, y: String) -> String:
    """Concatenate the *results* of programs x and y at runtime.

    Unlike the B.1 ``concat`` (which appends its operand strings literally),
    this evaluates x and y first. It rebuilds the spec's "e1|bb" ++ c ++ s
    construction with the computed raw values threaded through S, then calls
    it with () to yield c ++ s.
    """
    # h () = "1|bb" ++ (x ()) ++ (y ())  (digit-headed, so rule 9 concatenates)
    h = s(s(k(from_str("1|bb")), x), y)
    built = _compose(from_str("e"), h)  # () -> "e1|bb" ++ raw_x ++ raw_y
    return apply(built, [(), ()])  # build it, then call it: -> raw_x ++ raw_y


def list_to_raw(chars: tuple[int, ...] | list[int]) -> String:
    """The SKI-list->raw fold, built from the concat construction.

    Builds the actual cons/nil list, then for each cell applies the pair
    selector K to extract the Church head, converts it to a raw char via
    h-iteration, and right-folds the parts with the runtime concat starting
    at ``empty()``. Running it yields the raw string of the char values.

    This is the B.2 unrolled fold (the list structure is known host-side);
    general recursion over an arbitrary SKI list arrives in Step B.3.
    """
    chars = list(chars)
    # Sub-list values from the full list down to nil, built right-to-left.
    subs: list[String] = [nil()]
    cur = nil()
    for c in reversed(chars):
        cur = _cell(church(c), cur)
        subs.append(cur)
    subs.reverse()  # subs[i] is the i-th tail; subs[0] is the full list
    parts = [apply(subs[i], [K, _H, _ZERO_CHAR]) for i in range(len(chars))]
    result = empty()
    for part in reversed(parts):
        result = _concat_results(part, result)
    return result


# --- discrimination of "a" vs "" ---------------------------------------------


def _discriminate_fn() -> String:
    """lambda s. D (a s) where D = lambda k. g (k ()).

    a s = "b" ++ s moves the value into pure SKI land (K "" vs K "a"); D
    applies it to () to recover s and g-tests emptiness. Result is "a" when
    s is empty, "" otherwise.
    """
    d = _lam(["k"], _app(_const(_G), _app(_var("k"), _const(()))))
    body = _app(d, _app(_const(K), _var("s")))
    return _emit(_lam(["s"], body))


def discriminate(s: String) -> String:
    """Program branching on whether raw s is empty: run -> "a" if s == () else "".

    Uses the spec's a-trick (a s = "b" ++ s) followed by a payload-extracting
    distinguisher (K "" vs K K), so it works on the SKI-encoded result, not
    just raw g.
    """
    return call(_discriminate_fn(), s)
