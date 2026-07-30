import dataclasses
from typing import Any

import pytest

from mtdt.core import Key


def test_key_construction_defaults():
    k = Key()
    assert k.value is None
    assert k.expected_type is Any
    assert k.use_identity is True
    assert k.weakref is False
    assert k.immutable is False
    assert k.validator is None


def test_key_construction_all_fields():
    v = lambda x: None
    k = Key(
        value=1,
        expected_type=int,
        use_identity=False,
        weakref=True,
        immutable=True,
        validator=v,
    )
    assert k.value == 1
    assert k.expected_type is int
    assert k.use_identity is False
    assert k.weakref is True
    assert k.immutable is True
    assert k.validator is v


def test_key_frozen_and_slots():
    k = Key()
    # Because Key is frozen=True, __setattr__ raises FrozenInstanceError
    # for known fields.
    with pytest.raises(dataclasses.FrozenInstanceError):
        k.value = 1

    # Unknown attributes also cannot be set. Due to a CPython dataclass bug
    # with frozen+slots, this raises TypeError on Python 3.11 and
    # AttributeError on Python 3.12+.
    with pytest.raises((AttributeError, TypeError)):
        k.new_attr = 1


def test_key_kw_only():
    with pytest.raises(TypeError):
        Key(1, int)


def test_astuple_order_and_same_validator():
    v = lambda x: None
    k1 = Key(
        value=1,
        expected_type=int,
        use_identity=False,
        weakref=True,
        immutable=True,
        validator=v,
    )
    k2 = Key(
        value=1,
        expected_type=int,
        use_identity=False,
        weakref=True,
        immutable=True,
        validator=v,
    )

    expected_tuple = (Key, 1, int, False, True, True, id(v))
    assert k1.astuple() == expected_tuple
    assert k1.astuple() == k2.astuple()


def test_astuple_different_validators():
    v1 = lambda x: None
    v2 = lambda x: None
    k1 = Key(value=1, validator=v1, use_identity=False)
    k2 = Key(value=1, validator=v2, use_identity=False)
    assert k1.astuple() != k2.astuple()


def test_eq_identity():
    k = Key()
    assert k == k


def test_eq_identity_true_distinct():
    k1 = Key(value=1)
    k2 = Key(value=1)
    assert k1 != k2


def test_eq_identity_false_structural_equal():
    k1 = Key(value=1, use_identity=False)
    k2 = Key(value=1, use_identity=False)
    assert k1 == k2


def test_eq_identity_asymmetry():
    k1 = Key(value=1, use_identity=True)
    k2 = Key(value=1, use_identity=False)
    # Because astuple includes use_identity, their tuples differ.
    assert k1 != k2
    assert k2 != k1


def test_eq_non_key():
    k = Key()
    assert k != object()
    assert k != None
    assert k != 1
    assert k != "x"


def test_eq_subclass():
    class SubKey(Key):
        pass

    k1 = Key(value=1, use_identity=False)
    k2 = SubKey(value=1, use_identity=False)
    # type(self) in astuple differs
    assert k1 != k2


def test_hash_stable():
    k = Key()
    assert hash(k) == hash(k)


def test_hash_structural_equal():
    k1 = Key(value=1, use_identity=False)
    k2 = Key(value=1, use_identity=False)
    assert hash(k1) == hash(k2)


def test_hash_usability():
    k1 = Key(value=1)
    k2 = Key(value=1, use_identity=False)

    d = {k1: "a", k2: "b"}
    assert d[k1] == "a"
    assert d[k2] == "b"

    s = {k1, k2}
    assert len(s) == 2
