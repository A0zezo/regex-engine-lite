# regex-engine-lite

A regex engine in three steps: parse to a tree, compile to a Thompson NFA, simulate with sets of
states. Supported syntax is literals, `.`, classes `[abc]` and `[^abc]`, ranges, `*`, `+`, `?`,
concatenation, alternation `|` and groups. No backreferences, no anchors, no counted repetition.

Matching time is linear in text length times states, which is why a nested star cannot blow it up.

## Layout

```
nfa/engine.py       parser, Thompson compilation, state-set simulation, search and fullmatch
tests/test_engine.py 9 tests, including a 19-case agreement table against Python's re
demo.py             the runs whose output is below
```

## Run it

```
pip install -r requirements.txt
python demo.py
python -m pytest -q
```

## Real output

`python demo.py`:

```
agreement with re.search and re.fullmatch on 16 pattern/text pairs
  ab*c         'ac'             search=True  fullmatch=True 
  ab*c         'abbbc'          search=True  fullmatch=True 
  ab+c         'ac'             search=False fullmatch=False
  (a|b)*c      'ababac'         search=True  fullmatch=True 
  [0-9]+       'order 42'       search=True  fullmatch=False
  [0-9]+       'no digits'      search=False fullmatch=False
  a.c          'a c'            search=True  fullmatch=True 
  a.c          'ac'             search=False fullmatch=False
  x[^y]z       'xaz'            search=True  fullmatch=True 
  x[^y]z       'xyz'            search=False fullmatch=False
  .*end        'the end'        search=True  fullmatch=True 
  (ab)+        'ababab'         search=True  fullmatch=True 
  [a-c][x-z]   'by'             search=True  fullmatch=True 
  a?b?c?       ''               search=True  fullmatch=True 
  colou?r      'color'          search=True  fullmatch=True 
  colou?r      'colour'         search=True  fullmatch=True 
  32/32 checks agree

time to reject a 20,000 character line that does not match
  (ab)+c     this engine    13.72 ms   re     0.78 ms
  [a-z]*c    this engine    20.22 ms   re     0.13 ms
  a.*c       this engine    18.65 ms   re     0.05 ms

nested star, where a backtracking engine goes exponential
  n=16   re      2.40 ms   this engine    0.04 ms
  n=18   re      9.31 ms   this engine    0.04 ms
  n=20   re     36.66 ms   this engine    0.04 ms
  n=5000 this engine 6.1 ms (re was not attempted: it would not finish)
```

`python -m pytest -q`:

```
9 passed in 0.01s
```

## What the numbers say

- All 32 checks against `re.search` and `re.fullmatch` agree on a 16-pair table.
- On ordinary patterns Python's engine is much faster: rejecting a 20,000 character line takes
  0.05 to 0.8 ms with `re` against 13 to 20 ms here, because `re` runs compiled C and this runs
  Python sets.
- The trade flips on a nested star. `(a*)*b` against a run of `a`s takes 2.4 ms at n=16, 9.3 ms at
  n=18 and 36.7 ms at n=20 in `re`, doubling with each character, while this engine stays at
  0.04 ms. At n=5000 it finishes in 6.1 ms; `re` was not attempted because it would not return.

## Limits

- No escapes, no anchors, no counted repetition, no capture groups, no lookaround, no flags. The
  parser raises rather than silently misreading syntax it does not support.
- `search` retries the simulation from each start position, so a search is O(n^2) in the worst case
  even though a single match is linear.
- Everything is a Python set of integers per input character. A bit-parallel simulation would be
  tens of times faster.
- Compiled programs are reusable but not cached; compiling is the caller's job.
