"""Source preprocessing: strip space/tab/CR/LF, replace '.' with char 0."""

from __future__ import annotations

from .values import A, H, PIPE, String

_WHITESPACE = frozenset({ord(" "), ord("\t"), ord("\r"), ord("\n")})
_DOT = ord(".")
_ALLOWED = _WHITESPACE | frozenset(range(ord("0"), ord("9") + 1)) | frozenset(range(A, H + 1)) | frozenset({PIPE, _DOT})


class SourceError(ValueError):
    """The source contains a char outside the source alphabet."""


def preprocess(source: str) -> String:
    out: list[int] = []
    for pos, ch in enumerate(source):
        code = ord(ch)
        if code in _WHITESPACE:
            continue
        if code not in _ALLOWED:
            raise SourceError(f"invalid source char {ch!r} at position {pos}")
        out.append(0 if code == _DOT else code)
    return tuple(out)
