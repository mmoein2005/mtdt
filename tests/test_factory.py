from typing import Annotated

import pytest

from mtdt.core import Key, key_factory
from mtdt.exceptions import InvalidType
from mtdt.validations import EmbeddedValidator


def test_key_factory_alias():
    # Key.factory is a classmethod. Accessing it on the class creates a new
    # bound method object on the fly, so identity ('is') fails.
    # Instead, verify they bind to the same underlying function.
    assert key_factory.__func__ is Key.factory.__func__


def test_defaults_propagation():
    factory = Key.factory(use_identity=False, immutable=True, weakref=True)
    k = factory(value=1, type=int)
    assert k.value == 1
    assert k.expected_type is int
    assert k.use_identity is False
    assert k.immutable is True
    assert k.weakref is True
    # Default validator is get_embedded_validator(int) which is None
    assert k.validator is None


def test_defaults_overrides():
    factory = Key.factory(use_identity=False, immutable=True, weakref=True)

    # None means use default
    k1 = factory(value=1, use_identity=None, immutable=None, weakref=None)
    assert k1.use_identity is False
    assert k1.immutable is True
    assert k1.weakref is True

    # Explicit True/False overrides
    k2 = factory(value=1, use_identity=True, immutable=False, weakref=False)
    assert k2.use_identity is True
    assert k2.immutable is False
    assert k2.weakref is False


def test_validator_matrix_omitted_autoselect_missing():
    # get_embedded_validator(type)
    v1 = lambda x: None
    tp = Annotated[int, EmbeddedValidator(v1)]
    factory = Key.factory()
    k = factory(type=tp)
    assert k.validator is v1


def test_validator_matrix_omitted_autoselect_none():
    factory = Key.factory(autoselect_validator=None)
    k = factory(type=int)
    assert k.validator is None


def test_validator_matrix_omitted_autoselect_callable():
    def auto(tp):
        return lambda x: None

    factory = Key.factory(autoselect_validator=auto)
    k = factory(type=int)
    assert callable(k.validator)


def test_validator_matrix_explicit_none():
    v1 = lambda x: None
    tp = Annotated[int, EmbeddedValidator(v1)]
    factory = Key.factory()
    k = factory(type=tp, validator=None)
    assert k.validator is None


def test_validator_matrix_explicit_callable():
    v1 = lambda x: None
    factory = Key.factory()
    k = factory(type=int, validator=v1)
    assert k.validator is v1


def test_validator_matrix_explicit_non_callable():
    factory = Key.factory()
    with pytest.raises(InvalidType) as excinfo:
        factory(type=int, validator=42)
    assert isinstance(excinfo.value, TypeError)


def test_autoselect_returns_non_callable_edge_case():
    # If autoselect returns a non-callable, factory accepts it.
    # The TypeError defers to store insertion.
    def auto(tp):
        return 42

    factory = Key.factory(autoselect_validator=auto)
    k = factory(type=int)
    assert k.validator == 42


def test_extra_value_default():
    factory = Key.factory()
    k = factory(value=1)
    assert k.value == 1


def test_extra_value_scalar():
    factory = Key.factory(extra_value="namespace")
    k = factory(value=1)
    assert k.value == ("namespace", 1)


def test_extra_value_none():
    factory = Key.factory(extra_value=None)
    k = factory(value=1)
    assert k.value == (None, 1)


def test_extra_value_tuple():
    factory = Key.factory(extra_value=("a", "b"))
    k = factory(value=1)
    # nested tuple, not flattened
    assert k.value == (("a", "b"), 1)


def test_extra_value_idempotency():
    factory = Key.factory(extra_value="ns")
    k1 = factory(value=1)
    k2 = factory(value=2)
    # Each call produces a fresh tuple
    assert k1.value == ("ns", 1)
    assert k2.value == ("ns", 2)
    assert k1.value is not k2.value
