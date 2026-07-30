import pytest

from mtdt.core import Key, MetadataStore
from mtdt.exceptions import InvalidType, InvalidUsage, InvalidValue

# --- update() ---


def test_update_happy_path_mapping():
    store = MetadataStore()
    k1, k2 = Key(value=1), Key(value=2)
    store.update({k1: 100, k2: 200})
    assert store[k1] == 100
    assert store[k2] == 200


def test_update_happy_path_iterable():
    store = MetadataStore()
    k1, k2 = Key(value=1), Key(value=2)
    store.update([(k1, 100), [k2, 200]])
    assert store[k1] == 100
    assert store[k2] == 200


def test_update_strong_weak_routing():
    store = MetadataStore()

    class Weakrefable: ...

    v1, v2 = 100, Weakrefable()
    k1, k2 = Key(value=1), Key(value=2, weakref=True)
    store.update({k1: v1, k2: v2})
    assert store[k1] == 100
    assert store[k2] is v2
    assert k1 in store._data
    assert k2 in store._weak_data


def test_update_kwargs_non_strict():
    store = MetadataStore(strict=False)
    store.update({}, my_kwarg=100)
    assert store["my_kwarg"] == 100


def test_update_atomicity_validator_failure():
    store = MetadataStore()
    k1, k2, k3 = Key(value=1), Key(value=2), Key(value=3)

    def validator(v):
        if v == 200:
            raise InvalidValue(what="bad value")

    k_bad = Key(value=4, validator=validator)

    with pytest.raises(InvalidValue):
        store.update([(k1, 100), (k2, 200), (k3, 300), (k_bad, 200)])

    assert len(store) == 0
    assert k1 not in store
    assert k2 not in store
    assert k3 not in store
    assert k_bad not in store


def test_update_rejects_metadata_store():
    store1 = MetadataStore()
    store2 = MetadataStore()
    with pytest.raises(InvalidUsage) as excinfo:
        store1.update(store2)
    assert "unchecked_update()" in (excinfo.value.note or "")


def test_update_kwargs_in_strict_mode():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidUsage):
        store.update({}, x=1)


def test_update_non_key_in_strict_mode():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidType):
        store.update({"string_key": 100})


def test_update_non_hashable_non_strict_mode():
    store = MetadataStore(strict=False)
    # Must pass as iterable, dict literal would raise TypeError before update is called
    with pytest.raises(InvalidType):
        store.update([([], 100)])


def test_update_immutable_key_in_store():
    store = MetadataStore()
    k = Key(value=1, immutable=True)
    store[k] = 100
    with pytest.raises(InvalidUsage):
        store.update({k: 200})


def test_update_immutable_key_in_batch():
    store = MetadataStore()
    k = Key(value=1, immutable=True)
    with pytest.raises(InvalidUsage) as excinfo:
        store.update([(k, 100), (k, 200)])
    # The text is in the `got` attribute, not the `note`
    assert "more than once" in str(excinfo.value.got)


def test_update_non_strict_bypass():
    store = MetadataStore(strict=False)
    calls = []

    def validator(v):
        calls.append(v)

    k = Key(value=1, immutable=True, validator=validator)

    store.update({k: 100})
    assert store[k] == 100
    assert calls == []


def test_update_overwrite_priority_strong_over_kwargs():
    store = MetadataStore(strict=False)
    # kwargs must be strings, so we use a string key
    store.update({"my_key": 100}, my_key=200)
    # strong_items overwrites kwargs
    assert store["my_key"] == 100


def test_update_weakref_gap_partial_mutation():
    store = MetadataStore()

    class Weakrefable: ...

    v1 = 100
    v2 = 200  # int is not weakrefable
    k1, k2 = Key(value=1), Key(value=2, weakref=True)

    with pytest.raises(TypeError):
        store.update([(k1, v1), (k2, v2)])

    assert store[k1] == 100


# --- unchecked_update() ---


def test_unchecked_update_no_validation():
    store = MetadataStore()

    def bad_validator(v):
        raise InvalidValue(what="bad")

    k = Key(value=1, immutable=True, validator=bad_validator)
    store.unchecked_update({k: 100})
    assert store[k] == 100


def test_unchecked_update_overwrite_priority_kwargs_over_strong():
    store = MetadataStore(strict=False)
    store.unchecked_update({"my_key": 100}, my_key=200)
    # kwargs overwrites strong_items
    assert store["my_key"] == 200


def test_unchecked_update_weakref_gap():
    store = MetadataStore()
    k1, k2 = Key(value=1), Key(value=2, weakref=True)
    with pytest.raises(TypeError):
        store.unchecked_update([(k1, 100), (k2, 200)])
    assert store[k1] == 100


# --- setdefault() ---


def test_setdefault_absent_key():
    store = MetadataStore()
    k = Key(value=1)
    result = store.setdefault(k, 100)
    assert result == 100
    assert store[k] == 100


def test_setdefault_present_key_skips_validator():
    store = MetadataStore()
    calls = []

    def validator(v):
        calls.append(v)

    k = Key(value=1, validator=validator)
    store[k] = 100  # This calls validator, so calls == [100]

    result = store.setdefault(k, 200)
    assert result == 100
    assert store[k] == 100
    # setdefault should NOT call the validator again
    assert calls == [100]


def test_setdefault_present_immutable_key():
    store = MetadataStore()
    k = Key(value=1, immutable=True)
    store[k] = 100

    result = store.setdefault(k, 200)
    assert result == 100
    assert store[k] == 100


def test_setdefault_absent_immutable_key():
    store = MetadataStore()
    k = Key(value=1, immutable=True)
    result = store.setdefault(k, 100)
    assert result == 100
    assert store[k] == 100


def test_setdefault_absent_weakref_key_non_weakrefable():
    store = MetadataStore()
    k = Key(value=1, weakref=True)
    with pytest.raises(InvalidUsage):
        store.setdefault(k, 100)


def test_setdefault_absent_weakref_key_weakrefable():
    store = MetadataStore()

    class Weakrefable: ...

    val = Weakrefable()
    k = Key(value=1, weakref=True)
    result = store.setdefault(k, val)
    assert result is val
    assert k in store._weak_data


def test_setdefault_strict_non_key():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidType):
        store.setdefault("string_key", 100)


# --- get() ---


def test_get_present_key():
    store = MetadataStore()
    k = Key(value=1)
    store[k] = 100
    assert store.get(k) == 100


def test_get_absent_key_no_default():
    store = MetadataStore()
    k = Key(value=1)
    assert store.get(k) is None


def test_get_absent_key_with_default():
    store = MetadataStore()
    k = Key(value=1)
    assert store.get(k, "default") == "default"


def test_get_non_key_routes_to_strong():
    store = MetadataStore()
    assert store.get("string_key", "default") == "default"


def test_get_unhashable_key_propagates_typeerror():
    store = MetadataStore()
    with pytest.raises(TypeError):
        store.get([], "default")


# --- pop ---


def test_pop_strong_present():
    store = MetadataStore()
    k = Key(value=1)
    store[k] = 100
    assert store.pop(k) == 100
    assert k not in store


def test_pop_weak_present():
    store = MetadataStore()

    class Weakrefable: ...

    val = Weakrefable()
    k = Key(value=1, weakref=True)
    store[k] = val
    assert store.pop(k) is val
    assert k not in store


def test_pop_absent_no_default():
    store = MetadataStore()
    k = Key(value=1)
    with pytest.raises(KeyError):
        store.pop(k)


def test_pop_absent_with_default():
    store = MetadataStore()
    k = Key(value=1)
    assert store.pop(k, "default") == "default"


def test_pop_strict_non_key():
    store = MetadataStore()
    with pytest.raises(InvalidType):
        store.pop("string_key")


def test_pop_immutable_key():
    store = MetadataStore()
    k = Key(value=1, immutable=True)
    store[k] = 100
    # pop() mutates the store, so it should respect immutability
    with pytest.raises(InvalidUsage):
        store.pop(k)


# --- popitem ---


def test_popitem_strong():
    store = MetadataStore()
    k1, k2 = Key(value=1), Key(value=2)
    store[k1] = 100
    store[k2] = 200
    item = store.popitem()
    assert item in [(k1, 100), (k2, 200)]
    assert len(store) == 1


def test_popitem_weak_when_strong_empty():
    store = MetadataStore()

    class Weakrefable: ...

    val = Weakrefable()
    k1 = Key(value=1, weakref=True)
    store[k1] = val
    item = store.popitem()
    assert item == (k1, val)
    assert len(store) == 0


def test_popitem_empty():
    store = MetadataStore()
    with pytest.raises(KeyError):
        store.popitem()


# --- clear ---


def test_clear_strong():
    store = MetadataStore()
    k1, k2 = Key(value=1), Key(value=2)
    store[k1] = 100
    store[k2] = 200
    store.clear()
    assert len(store) == 0
    assert list(store) == []


def test_clear_weak():
    store = MetadataStore()

    class Weakrefable: ...

    v1, v2 = Weakrefable(), Weakrefable()
    k1, k2 = Key(value=1, weakref=True), Key(value=2, weakref=True)
    store[k1] = v1
    store[k2] = v2
    store.clear()
    assert len(store) == 0
    assert list(store) == []


def test_clear_both():
    store = MetadataStore()

    class Weakrefable: ...

    v1 = Weakrefable()
    k1, k2 = Key(value=1), Key(value=2, weakref=True)
    store[k1] = 100
    store[k2] = v1
    store.clear()
    assert len(store) == 0
    assert list(store) == []
