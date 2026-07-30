import weakref

from mtdt.core import _MISSING, _sentinel


def test_sentinel_repr():
    s = _sentinel("FOO")
    assert repr(s) == "FOO"


def test_sentinel_distinct():
    s1 = _sentinel("FOO")
    s2 = _sentinel("FOO")
    assert s1 is not s2


def test_missing_attributes():
    assert _MISSING is not None
    assert _MISSING is not False
    assert _MISSING != 0
    assert bool(_MISSING) is True


def test_missing_weakref():
    # _sentinel creates standard classes via type() without __slots__,
    # so they are weak-referenceable.
    ref = weakref.ref(_MISSING)
    assert ref() is _MISSING
