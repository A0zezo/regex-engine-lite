"""Agreement with Python's re, and what the NFA buys on a pathological pattern."""
import re
import time

from nfa import compile_pattern, fullmatch, search

CASES = [
    ("ab*c", "ac"), ("ab*c", "abbbc"), ("ab+c", "ac"), ("(a|b)*c", "ababac"),
    ("[0-9]+", "order 42"), ("[0-9]+", "no digits"), ("a.c", "a c"), ("a.c", "ac"),
    ("x[^y]z", "xaz"), ("x[^y]z", "xyz"), (".*end", "the end"), ("(ab)+", "ababab"),
    ("[a-c][x-z]", "by"), ("a?b?c?", ""), ("colou?r", "color"), ("colou?r", "colour"),
]
print("agreement with re.search and re.fullmatch on 16 pattern/text pairs")
agree = 0
for pattern, text in CASES:
    mine_s, mine_f = search(pattern, text), fullmatch(pattern, text)
    ref_s, ref_f = re.search(pattern, text) is not None, re.fullmatch(pattern, text) is not None
    agree += (mine_s == ref_s) + (mine_f == ref_f)
    flag = "" if (mine_s == ref_s and mine_f == ref_f) else "   MISMATCH"
    print(f"  {pattern:<12} {text!r:<16} search={mine_s!s:<5} fullmatch={mine_f!s:<5}{flag}")
print(f"  {agree}/32 checks agree")

print()
print("time to reject a 20,000 character line that does not match")
text = "ab" * 10000 + "x"
for pattern in ("(ab)+c", "[a-z]*c", "a.*c"):
    program = compile_pattern(pattern)
    t0 = time.perf_counter()
    fullmatch(program, text)
    mine = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    re.fullmatch(pattern, text)
    ref = (time.perf_counter() - t0) * 1000
    print(f"  {pattern:<10} this engine {mine:>8.2f} ms   re {ref:>8.2f} ms")

print()
print("nested star, where a backtracking engine goes exponential")
pattern = "(a*)*b"
for n in (16, 18, 20):
    text = "a" * n
    t0 = time.perf_counter()
    re.fullmatch(pattern, text)
    ref = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    fullmatch(pattern, text)
    mine = (time.perf_counter() - t0) * 1000
    print(f"  n={n:<4} re {ref:>9.2f} ms   this engine {mine:>7.2f} ms")
big = "a" * 5000
t0 = time.perf_counter()
fullmatch(pattern, big)
print(f"  n=5000 this engine {(time.perf_counter() - t0) * 1000:.1f} ms "
      f"(re was not attempted: it would not finish)")
