import pickle

import pytest

from mtdt.exceptions import Invalid, InvalidType, InvalidUsage, InvalidValue


def test_construction_defaults():
    exc = InvalidValue()
    assert exc.what is None
    assert exc.expected is None
    assert exc.got is None
    assert exc.note is None
    assert exc.args == (None, None, None, None)


def test_construction_full():
    exc = InvalidValue(what="x", expected="y", got=1, note="n")
    assert exc.what == "x"
    assert exc.expected == "y"
    assert exc.got == 1
    assert exc.note == "n"
    assert exc.args == ("x", "y", 1, "n")


def test_kw_only():
    with pytest.raises(TypeError):
        InvalidValue("what", "expected", "got")


def test_eq_false():
    # eq=False means equality is identity
    exc1 = InvalidValue(what="x")
    exc2 = InvalidValue(what="x")
    assert exc1 is not exc2
    assert exc1 != exc2


def test_post_init_notes():
    exc_no_note = InvalidValue()
    assert not hasattr(exc_no_note, "__notes__")

    exc_with_note = InvalidValue(note="my note")
    assert hasattr(exc_with_note, "__notes__")
    assert exc_with_note.__notes__ == ["my note"]


def test_str_format():
    exc = InvalidValue(what="metadata key type", expected=int, got="not an int")
    assert str(exc) == "expected <class 'int'> for metadata key type; got 'not an int'."


def test_hierarchy_invalid_value():
    exc = InvalidValue()
    assert isinstance(exc, Invalid)
    assert isinstance(exc, RuntimeError)
    assert isinstance(exc, Exception)
    assert not isinstance(exc, TypeError)


def test_hierarchy_invalid_usage():
    exc = InvalidUsage()
    assert isinstance(exc, Invalid)
    assert isinstance(exc, Exception)
    assert not isinstance(exc, TypeError)
    assert not isinstance(exc, RuntimeError)


def test_hierarchy_invalid_type():
    exc = InvalidType()
    assert isinstance(exc, Invalid)
    assert isinstance(exc, TypeError)
    assert isinstance(exc, Exception)
    assert not isinstance(exc, RuntimeError)


def test_pickling_round_trip():
    exc = InvalidValue(what="x", expected="y", got=1, note="my note")
    unpickled = pickle.loads(pickle.dumps(exc))

    # Dataclass fields are preserved via __reduce__ state dict
    assert unpickled.what == "x"
    assert unpickled.expected == "y"
    assert unpickled.got == 1
    assert unpickled.note == "my note"

    # Quirk: __reduce__ initializes with note=None, then applies state.
    # __post_init__ runs with note=None, so add_note is skipped.
    # The note attribute is restored, but __notes__ is lost.
    assert not hasattr(unpickled, "__notes__")

    # BaseException.args is NOT restored by __dict__.update
    assert unpickled.args == (None, None, None, None)

    # Unpickled exception is still a proper instance of its class and hierarchy
    assert isinstance(unpickled, InvalidValue)
    assert isinstance(unpickled, RuntimeError)
