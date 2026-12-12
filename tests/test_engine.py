import time

import pytest

from nfa import compile_pattern, fullmatch, search


def test_literals_and_concatenation():
    assert search("abc", "xxabcxx")
    assert not search("abc", "xxabxx")
    assert fullmatch("abc", "abc")
    assert not fullmatch("abc", "abcd")


def test_dot_and_star():
    assert search("a.c", "abc")
    assert not search("a.c", "ac")
    assert fullmatch("a*", "")
    assert fullmatch("a*", "aaaa")
    assert fullmatch(".*", "anything at all")
    assert search("ab*c", "ac")
    assert search("ab*c", "abbbc")


def test_plus_and_optional():
    assert not search("ab+c", "ac")
    assert search("ab+c", "abc")
    assert search("ab?c", "ac")
    assert search("ab?c", "abc")


def test_alternation_and_groups():
    assert fullmatch("a|b", "a") and fullmatch("a|b", "b")
    assert not fullmatch("a|b", "ab")
    assert search("(ab)+", "ababab")
    assert fullmatch("(a|b)*c", "ababac")


def test_character_classes():
    assert fullmatch("[abc]+", "cab")
    assert not fullmatch("[abc]+", "cabd")
    assert fullmatch("[a-c]+", "abcabc")
    assert fullmatch("[^abc]+", "xyz")
    assert not fullmatch("[^abc]+", "xay")


def test_agreement_with_the_standard_library_on_a_pattern_table():
    import re
    cases = [
        ("a", "a"), ("a", "b"), ("ab*c", "ac"), ("ab*c", "abbbc"), ("ab+c", "ac"),
        ("[0-9]+", "abc123"), ("[0-9]+", "abcdef"), ("a.c", "a c"), ("a.c", "ac"),
        ("(a|b)c", "bc"), ("(a|b)c", "cc"), ("x[^y]z", "xaz"), ("x[^y]z", "xyz"),
        ("a?b?c?", ""), ("(ab)+", "ababab"), (".*end", "the end"), (".*end", "the and"),
        ("[a-c][x-z]", "by"), ("[a-c][x-z]", "bz"),
    ]
    for pattern, text in cases:
        assert search(pattern, text) == (re.search(pattern, text) is not None), (pattern, text)
        assert fullmatch(pattern, text) == (re.fullmatch(pattern, text) is not None), (pattern, text)


def test_nested_star_does_not_blow_up():
    # a backtracking engine takes exponential time on this shape; the NFA does not
    pattern = compile_pattern("(a*)*b")
    text = "a" * 40
    started = time.perf_counter()
    assert fullmatch(pattern, text) is False
    elapsed = time.perf_counter() - started
    assert elapsed < 1.0
    assert fullmatch(pattern, "a" * 40 + "b") is True


def test_parse_errors():
    for bad in ["(", "a)", "[abc", "a**", "*a", "[]", "a\\d"]:
        with pytest.raises(ValueError):
            compile_pattern(bad)
    with pytest.raises(TypeError):
        compile_pattern(5)
    with pytest.raises(TypeError):
        search("a", None)


def test_compiled_program_is_reusable():
    program = compile_pattern("ab+")
    assert search(program, "abb")
    assert not search(program, "ac")
