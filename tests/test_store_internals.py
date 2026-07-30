import pytest

from mtdt.core import Key, MetadataStore
from mtdt.exceptions import InvalidType, InvalidUsage


def test_validate_key_strict_key():
    store = MetadataStore(strict=True)
    k = Key()
    store._validate_key(k)  # Should not raise


def test_validate_key_strict_non_key():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidType):
        store._validate_key("string")


def test_validate_key_non_strict_hashable():
    store = MetadataStore(strict=False)
    store._validate_key("string")  # Should not raise


def test_validate_key_non_strict_unhashable():
    store = MetadataStore(strict=False)
    with pytest.raises(InvalidType):
        store._validate_key([])


def test_resolve_source_weak_key():
    store = MetadataStore()
    k = Key(weakref=True)
    assert store._resolve_source(k) is store._weak_data


def test_resolve_source_strong_key():
    store = MetadataStore()
    k = Key(weakref=False)
    assert store._resolve_source(k) is store._data


def test_resolve_source_non_key():
    store = MetadataStore()
    assert store._resolve_source("string") is store._data


def test_ensure_is_mutable_immutable_absent_no_value():
    store = MetadataStore()
    k = Key(immutable=True)
    store._ensure_is_mutable(k)  # Should not raise


def test_ensure_is_mutable_immutable_absent_with_value():
    store = MetadataStore()
    k = Key(immutable=True)
    store._ensure_is_mutable(k, 100)  # Should not raise


def test_ensure_is_mutable_immutable_present_no_value():
    store = MetadataStore()
    k = Key(immutable=True)
    store[k] = 100
    with pytest.raises(InvalidUsage):
        store._ensure_is_mutable(k)


def test_ensure_is_mutable_immutable_present_with_value():
    store = MetadataStore()
    k = Key(immutable=True)
    store[k] = 100
    with pytest.raises(InvalidUsage):
        store._ensure_is_mutable(k, 200)


def test_ensure_is_mutable_mutable_present_no_value():
    store = MetadataStore()
    k = Key()
    store[k] = 100
    store._ensure_is_mutable(k)  # Should not raise


def test_ensure_is_mutable_validator_called_with_value():
    store = MetadataStore()
    calls = []

    def validator(v):
        calls.append(v)

    k = Key(validator=validator)
    store._ensure_is_mutable(k, 100)
    assert calls == [100]


def test_ensure_is_mutable_validator_skipped_when_missing():
    store = MetadataStore()
    calls = []

    def validator(v):
        calls.append(v)

    k = Key(validator=validator)
    store._ensure_is_mutable(k)
    assert calls == []


def test_ensure_is_mutable_validator_skipped_when_none():
    store = MetadataStore()
    k = Key(validator=None)
    store._ensure_is_mutable(k, 100)  # Should not raise


def test_ensure_is_mutable_weakref_key_non_weakrefable_value():
    store = MetadataStore()
    k = Key(weakref=True)
    with pytest.raises(InvalidUsage):
        store._ensure_is_mutable(k, 100)  # int is not weakrefable


def test_ensure_is_mutable_weakref_key_weakrefable_value():
    store = MetadataStore()

    class Weakrefable: ...

    val = Weakrefable()
    k = Key(weakref=True)
    store._ensure_is_mutable(k, val)  # Should not raise


def test_ensure_is_mutable_non_key_no_op():
    store = MetadataStore(strict=False)
    # Even if value is unhashable, it's a no-op because it's not a Key
    store._ensure_is_mutable("string", 100)
