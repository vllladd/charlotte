"""Host-side library generator (Phase B, Step 1).

Assembles the core recipes as runnable esolang source text for the `build-lib`
command. The reusable library is the set of generator functions in
`encodings`; this module materializes concrete, source-spellable instances.
"""

from __future__ import annotations

from ..core.values import from_str
from .encodings import call, concat, empty, encode_char, to_source


def core_recipes() -> dict[str, str]:
    """A runnable bundle demonstrating each core construction.

    Every program is a constant function; running it (with any input) produces
    the constructed value.
    """
    return {
        "empty": to_source(empty()),  # -> ()
        "char0": to_source(encode_char(0)),  # -> (0,)
        "char1": to_source(encode_char(1)),  # -> (1,)
        "char2": to_source(encode_char(2)),  # -> (2,)
        "call_k": to_source(call(from_str("a"), from_str("he"))),  # -> "bhe" (K he)
        "concat_hostile": to_source(concat(from_str("a"), from_str("bhe"))),  # -> "abhe"
    }


def build_library(char: int | None = None) -> dict[str, str]:
    """The core recipes, plus an encoder for `char` when requested."""
    recipes = core_recipes()
    if char is not None:
        recipes[f"char{char}"] = to_source(encode_char(char))
    return recipes
