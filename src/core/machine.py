"""Explicit stack-based reduction machine. Behaviorally identical to the
recursive oracle in eval.py, but with no host recursion: deep SKI terms are
limited only by fuel. Optionally records a reduction trace.
"""

from __future__ import annotations

from dataclasses import dataclass

from .eval import FuelExhausted, parse_e
from .values import A, B, C, D, E, F, G, H, PIPE, String, decimal

RULE_LABELS = {
    1: "K",
    2: "K x",
    3: "S",
    4: "S x",
    5: "S x y",
    6: "f->g",
    7: "eq",
    8: "inc",
    9: "concat",
}

_SECOND = 0  # x z done; evaluate y z next, remembering a = x z
_APPLY = 1  # y z done; call a b next


@dataclass(frozen=True)
class TraceEntry:
    step: int
    f: String
    z: String
    rule: int
    result: String | None  # None for rule 5: the call splits into subcalls


def reduce_simple(f: String, z: String) -> tuple[int, String]:
    """All rules except the canonical-e split (handled by the machine loop)."""
    if not f:
        return 9, z
    head = f[0]
    if head == A:
        return (1, (B,) + z) if len(f) == 1 else (9, f + z)
    if head == B:
        return 2, f[1:]
    if head == C:
        return (3, (D,) + z) if len(f) == 1 else (9, f + z)
    if head == D:
        x = f[1:]
        return 4, (E,) + decimal(len(x)) + (PIPE,) + x + z
    if head == E:
        return 9, f + z  # malformed e (canonical form handled by the caller)
    if head == F:
        return (6, (G,) + z) if len(f) == 1 else (9, f + z)
    if head == G:
        return 7, ((A,) if f[1:] == z else ())
    if head == H:
        return (8, tuple(ch + 1 for ch in z)) if len(f) == 1 else (9, f + z)
    return 9, f + z


class Machine:
    def __init__(self, fuel: int, collect_trace: bool = False) -> None:
        self.fuel = fuel
        self.collect_trace = collect_trace
        self.steps = 0
        self.trace: list[TraceEntry] = []

    def _record(self, f: String, z: String, rule: int, result: String | None) -> None:
        if self.collect_trace:
            self.trace.append(TraceEntry(self.steps, f, z, rule, result))

    def run(self, program: String, input: String) -> String:
        stack: list[tuple] = []
        f, z = program, input
        while True:
            if self.fuel <= 0:
                raise FuelExhausted("fuel exhausted")
            self.fuel -= 1
            self.steps += 1

            if f and f[0] == E:
                parsed = parse_e(f)
                if parsed is not None:
                    x, y = parsed
                    self._record(f, z, 5, None)
                    stack.append((_SECOND, y, z))
                    f, z = x, z
                    continue

            rule, result = reduce_simple(f, z)
            self._record(f, z, rule, result)

            while stack:
                frame = stack.pop()
                if frame[0] == _SECOND:
                    _, y, zz = frame
                    stack.append((_APPLY, result))
                    f, z = y, zz
                    break
                _, a = frame
                f, z = a, result
                break
            else:
                return result


def run_machine(program: String, input: String, fuel: int) -> String:
    return Machine(fuel).run(program, input)
