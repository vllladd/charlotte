"""Property tests: determinism, e-parse uniqueness, g/h laws, ""=I, "b"=K ""."""

from hypothesis import given, settings
from hypothesis import strategies as st

from src.core import FuelExhausted, from_str, parse_e, run_machine
from src.core.values import A, B, G, H, PIPE, decimal

FUEL = 10_000

chars = st.integers(min_value=0, max_value=0x10FFFF)
strings = st.lists(chars, max_size=8).map(tuple)

SOURCE_ALPHABET = "abcdefgh0123456789|."
source_strings = st.text(alphabet=SOURCE_ALPHABET, max_size=20).map(from_str)


def outcome(program, inp):
    try:
        return "ok", run_machine(program, inp, FUEL)
    except FuelExhausted:
        return "diverge", None


@given(strings, strings)
@settings(max_examples=100)
def test_determinism(program, inp):
    assert outcome(program, inp) == outcome(program, inp)


@given(strings)
def test_empty_string_is_identity(z):
    assert run_machine((), z, FUEL) == z


@given(strings)
def test_b_is_constant_empty(z):
    assert run_machine((B,), z, FUEL) == ()


@given(strings)
def test_g_self_equality(x):
    assert run_machine((G,) + x, x, FUEL) == (A,)


@given(strings, strings)
def test_g_inequality(x, y):
    if x != y:
        assert run_machine((G,) + x, y, FUEL) == ()


@given(strings)
def test_g_emptiness(z):
    assert run_machine((G,), z, FUEL) == ((A,) if z == () else ())


@given(strings)
def test_h_increments_every_char(z):
    result = run_machine((H,), z, FUEL)
    assert result == tuple(ch + 1 for ch in z)
    assert len(result) == len(z)


@given(strings, strings)
def test_e_parse_uniqueness(x, y):
    # A canonically built e-term parses back to exactly (x, y).
    f = (ord("e"),) + decimal(len(x)) + (PIPE,) + x + y
    assert parse_e(f) == (x, y)


@given(source_strings)
def test_e_parse_is_canonical(f):
    parsed = parse_e(f)
    if parsed is not None:
        x, y = parsed
        # Re-encoding the parse reproduces the original string exactly:
        # the split is unique and the length prefix canonical.
        assert f == (ord("e"),) + decimal(len(x)) + (PIPE,) + x + y


@given(source_strings, strings)
def test_malformed_e_is_concatenation(f, z):
    if f and f[0] == ord("e") and parse_e(f) is None:
        assert run_machine(f, z, FUEL) == f + z
