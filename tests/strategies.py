"""Shared hypothesis strategies.

`halting_terms` generates programs that halt on EVERY input, by construction:
- atoms are single-step (no 'e' atom; 'd' builds an e-string but never calls);
- `k_wrap` yields b-headed constants (one step);
- `s_wrap` is only applied to k-wrapped subterms, so S (K p) (K q) z reduces
  to p q with p, q smaller halting terms;
- concatenation preserves the head rule, except that appending to a canonical
  e-term only lengthens its k-wrapped y, which still reduces to a smaller
  halting term.
No fuel exists, so tests must never generate a non-terminating program.
"""

from hypothesis import strategies as st

SAFE_ATOMS = ["a", "b", "c", "d", "f", "g", "h", "", "0", "1|", "b."]


def k_wrap(t: str) -> str:
    return "b" + t


def s_wrap_k(xy: tuple[str, str]) -> str:
    x, y = "b" + xy[0], "b" + xy[1]
    return "e" + str(len(x)) + "|" + x + y


def concat(xy: tuple[str, str]) -> str:
    return xy[0] + xy[1]


halting_terms = st.recursive(
    st.sampled_from(SAFE_ATOMS),
    lambda children: st.one_of(
        children.map(k_wrap),
        st.tuples(children, children).map(s_wrap_k),
        st.tuples(children, children).map(concat),
    ),
    max_leaves=6,
)

inputs = st.lists(st.integers(min_value=0, max_value=255), max_size=4).map(tuple)
