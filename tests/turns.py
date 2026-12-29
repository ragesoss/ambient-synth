"""Which of a long list a test is tried on. There are tunes in genres, keys and seeds by the hundred, and a rule that holds for a few of them seldom fails
for another. So each test takes a few, and another test takes others: its name says which, and they are the same every time.

    EVERY=1 python3 -m pytest -n 6     every test on all of its list: for a new genre, or a change to what they all share
"""

import os
import zlib

import pytest

EVERY = bool(os.environ.get("EVERY"))


def turn(of: str, names, count: int) -> list:
    """So many of them, evenly spread over the list, from a place that `of` says."""
    names = list(names)
    if EVERY or count >= len(names):
        return names
    at = zlib.crc32(of.encode())
    return [names[i] for i in sorted({(at + k * len(names) // count) % len(names) for k in range(count)})]


def a_few(argument: str, names, count: int):
    """pytest.mark.parametrize with some of the names."""
    return lambda test: pytest.mark.parametrize(argument, turn(test.__name__, names, count))(test)


def one_of_each(argument: str, names, kind):
    """With one name of each kind, another tune's for each genre."""
    names, kinds = list(names), {}
    for n in names:
        kinds.setdefault(kind(n), []).append(n)
    return lambda test: pytest.mark.parametrize(argument, names if EVERY else [turn(f"{test.__name__} {k}", its, 1)[0] for k, its in kinds.items()])(test)
