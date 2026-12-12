"""A small regex engine: parse to a tree, compile to an NFA, simulate with state sets.

Supported syntax: literals, `.`, character classes `[abc]` and `[a-z]`, `*`, `+`, `?`,
concatenation, alternation `|` and groups `()`. No backreferences, no anchors, no
counted repetition.

The point of the NFA is that matching time is linear in the text times the number of
states, so a pattern like `(a*)*b` cannot blow up the way a backtracking engine does.
"""
from __future__ import annotations

from dataclasses import dataclass

CHAR, ANY, CLASS, SPLIT, MATCH = "char", "any", "class", "split", "match"


# ---------- parsing ----------
def _parse(pattern: str):
    if not isinstance(pattern, str):
        raise TypeError("pattern must be a string")
    pos = 0

    def peek():
        return pattern[pos] if pos < len(pattern) else None

    def parse_alternation():
        nonlocal pos
        node = parse_concatenation()
        while peek() == "|":
            pos += 1
            right = parse_concatenation()
            node = ("alt", node, right)
        return node

    def parse_concatenation():
        nonlocal pos
        parts = []
        while peek() is not None and peek() not in "|)":
            parts.append(parse_repetition())
        if not parts:
            return ("empty",)
        node = parts[0]
        for part in parts[1:]:
            node = ("cat", node, part)
        return node

    def parse_repetition():
        nonlocal pos
        node = parse_atom()
        quantifiers = 0
        while peek() in ("*", "+", "?"):
            quantifier = peek()
            pos += 1
            quantifiers += 1
            if quantifiers > 1:
                raise ValueError("multiple repeat")
            node = ("star", node) if quantifier == "*" else (
                "plus", node) if quantifier == "+" else ("opt", node)
        return node

    def parse_atom():
        nonlocal pos
        ch = peek()
        if ch is None:
            raise ValueError("unexpected end of pattern")
        if ch == "(":
            pos += 1
            node = parse_alternation()
            if peek() != ")":
                raise ValueError("unbalanced parenthesis")
            pos += 1
            return node
        if ch == "[":
            pos += 1
            negate = False
            if peek() == "^":
                negate = True
                pos += 1
            chars = set()
            while True:
                if peek() is None:
                    raise ValueError("unterminated character class")
                if peek() == "]":
                    pos += 1
                    break
                lo = pattern[pos]
                if lo == "\\":
                    raise ValueError("escapes are not supported")
                pos += 1
                if peek() == "-" and pos + 1 < len(pattern) and pattern[pos + 1] != "]":
                    hi = pattern[pos + 1]
                    pos += 2
                    if hi < lo:
                        raise ValueError("backwards range in character class")
                    chars.update(chr(c) for c in range(ord(lo), ord(hi) + 1))
                else:
                    chars.add(lo)
            if not chars and not negate:
                raise ValueError("empty character class")
            return ("nclass", chars) if negate else ("class", chars)
        if ch == ".":
            pos += 1
            return ("any",)
        if ch in "*+?":
            raise ValueError(f"quantifier {ch!r} with nothing to repeat")
        if ch in "\\":
            raise ValueError("escapes are not supported")
        pos += 1
        return ("char", ch)

    node = parse_alternation()
    if pos != len(pattern):
        raise ValueError(f"unexpected character {pattern[pos]!r}")
    return node


# ---------- compilation ----------
@dataclass
class State:
    op: str
    arg: object = None
    out: int | None = None
    out1: int | None = None


class Program:
    def __init__(self, states):
        self.states = states
        self.start = 0

    def __len__(self):
        return len(self.states)


def _compile(node, states):
    """Append states for node and return (start_index, list_of_patch_slots)."""
    kind = node[0]
    if kind == "char":
        idx = len(states)
        states.append(State(CHAR, node[1]))
        return idx, [(idx, "out")]
    if kind == "any":
        idx = len(states)
        states.append(State(ANY))
        return idx, [(idx, "out")]
    if kind == "class":
        idx = len(states)
        states.append(State(CLASS, frozenset(node[1])))
        return idx, [(idx, "out")]
    if kind == "nclass":
        idx = len(states)
        states.append(State(CLASS, ("not", frozenset(node[1]))))
        return idx, [(idx, "out")]
    if kind == "empty":
        idx = len(states)
        states.append(State(SPLIT, out=idx + 1))
        return idx, [(idx, "out1")]
    if kind == "cat":
        left_start, left_patch = _compile(node[1], states)
        right_start, right_patch = _compile(node[2], states)
        for state_index, slot in left_patch:
            setattr(states[state_index], slot, right_start)
        return left_start, right_patch
    if kind == "alt":
        idx = len(states)
        states.append(State(SPLIT))
        left_start, left_patch = _compile(node[1], states)
        right_start, right_patch = _compile(node[2], states)
        states[idx].out = left_start
        states[idx].out1 = right_start
        return idx, left_patch + right_patch
    if kind == "star":
        idx = len(states)
        states.append(State(SPLIT))
        inner_start, inner_patch = _compile(node[1], states)
        states[idx].out = inner_start
        for state_index, slot in inner_patch:
            setattr(states[state_index], slot, idx)
        return idx, [(idx, "out1")]
    if kind == "plus":
        return _compile(("cat", node[1], ("star", node[1])), states)
    if kind == "opt":
        return _compile(("alt", node[1], ("empty",)), states)
    raise ValueError(f"unknown node {kind!r}")


def compile_pattern(pattern: str) -> Program:
    states: list[State] = []
    start, patch = _compile(_parse(pattern), states)
    match_state = len(states)
    states.append(State(MATCH))
    for state_index, slot in patch:
        setattr(states[state_index], slot, match_state)
    return Program(states)


# ---------- simulation ----------
def _closure(program: Program, states: set) -> set:
    stack = list(states)
    seen = set(states)
    while stack:
        index = stack.pop()
        state = program.states[index]
        if state.op == SPLIT:
            for target in (state.out, state.out1):
                if target is not None and target not in seen:
                    seen.add(target)
                    stack.append(target)
    return seen


def _advance(program: Program, states: set, ch: str) -> set:
    nxt = set()
    for index in states:
        state = program.states[index]
        if state.op == CHAR and state.arg == ch:
            nxt.add(state.out)
        elif state.op == ANY:
            nxt.add(state.out)
        elif state.op == CLASS:
            arg = state.arg
            if isinstance(arg, tuple) and arg[0] == "not":
                if ch not in arg[1]:
                    nxt.add(state.out)
            elif ch in arg:
                nxt.add(state.out)
    return _closure(program, nxt)


def _match_at(program: Program, text: str, start: int, require_end: bool) -> bool:
    current = _closure(program, {program.start})
    for position in range(start, len(text) + 1):
        if not require_end and any(program.states[i].op == MATCH for i in current):
            return True
        if position == len(text):
            break
        current = _advance(program, current, text[position])
        if not current:
            return False
    return any(program.states[i].op == MATCH for i in current)


def search(pattern, text: str) -> bool:
    """True if the pattern matches anywhere in the text."""
    program = pattern if isinstance(pattern, Program) else compile_pattern(pattern)
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return any(_match_at(program, text, start, require_end=False)
               for start in range(len(text) + 1))


def fullmatch(pattern, text: str) -> bool:
    """True if the pattern matches the whole text."""
    program = pattern if isinstance(pattern, Program) else compile_pattern(pattern)
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return _match_at(program, text, 0, require_end=True)
