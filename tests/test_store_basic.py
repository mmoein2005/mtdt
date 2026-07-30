import dataclasses
import re

import pytest

from mtdt.core import Key, MetadataStore
from mtdt.exceptions import InvalidType, InvalidUsage, InvalidValue


def test_construction_defaults():
    store = MetadataStore()
    assert store.strict is True
    assert store._data == {}
    assert len(store._weak_data) == 0


def test_construction_non_strict():
    store = MetadataStore(strict=False)
    assert store.strict is False


def test_frozen_dataclass():
    store = MetadataStore()
    with pytest.raises(dataclasses.FrozenInstanceError):
        store.strict = False


def test_hash_is_none():
    store = MetadataStore()
    with pytest.raises(TypeError):
        hash(store)


def test_repr_empty():
    store = MetadataStore()
    # WeakValueDictionary has a hardcoded repr in CPython
    expected = r"<MetadataStore object; strong=\{\}, weak=<WeakValueDictionary at 0x[0-9a-f]+>>"
    assert re.match(expected, repr(store))


def test_repr_populated():
    store = MetadataStore()
    k = Key(value=1)
    store[k] = 100
    expected = (
        r"<MetadataStore object; strong=\{Key\(value=1, expected_type=typing\.Any, use_identity=True, "
        r"weakref=False, immutable=False, validator=None\): 100\}, "
        r"weak=<WeakValueDictionary at 0x[0-9a-f]+>>"
    )
    assert re.match(expected, repr(store))


# --- __setitem__ / __getitem__ ---


def test_setitem_getitem_strict_key():
    store = MetadataStore()
    k = Key(value=1)
    store[k] = 100
    assert store[k] == 100
    assert store._data[k] == 100


def test_setitem_strict_non_key():
    store = MetadataStore()
    with pytest.raises(InvalidType) as excinfo:
        store["string_key"] = 100
    assert isinstance(excinfo.value, TypeError)


def test_setitem_non_strict_hashable_non_key():
    store = MetadataStore(strict=False)
    store["string_key"] = 100
    assert store["string_key"] == 100
    assert store._data["string_key"] == 100


def test_setitem_non_strict_unhashable_non_key():
    store = MetadataStore(strict=False)
    with pytest.raises(InvalidType) as excinfo:
        store[["list_key"]] = 100
    assert isinstance(excinfo.value, TypeError)


def test_setitem_weakref_routing():
    store = MetadataStore()

    class Weakrefable: ...

    val = Weakrefable()

    k = Key(value=1, weakref=True)
    store[k] = val
    assert store[k] is val
    assert k in store._weak_data
    assert k not in store._data


def test_setitem_validator_called():
    store = MetadataStore()
    calls = []

    def validator(v):
        calls.append(v)

    k = Key(value=1, validator=validator)
    store[k] = 100
    assert calls == [100]
    assert store[k] == 100


def test_setitem_validator_failure():
    store = MetadataStore()

    def validator(v):
        raise InvalidValue(what="bad value")

    k = Key(value=1, validator=validator)
    with pytest.raises(InvalidValue):
        store[k] = 100
    assert k not in store


def test_setitem_overwrite_strong():
    store = MetadataStore()
    k = Key(value=1)
    store[k] = 100
    store[k] = 200
    assert store[k] == 200


def test_setitem_overwrite_weak():
    store = MetadataStore()

    class Weakrefable: ...

    v1, v2 = Weakrefable(), Weakrefable()

    k = Key(value=1, weakref=True)
    store[k] = v1
    store[k] = v2
    assert store[k] is v2


def test_getitem_absent_key():
    store = MetadataStore()
    k = Key(value=1)
    with pytest.raises(KeyError):
        store[k]


# --- __delitem__ ---


def test_delitem_strong():
    store = MetadataStore()
    k = Key(value=1)
    store[k] = 100
    del store[k]
    assert k not in store


def test_delitem_weak():
    store = MetadataStore()

    class Weakrefable: ...

    val = Weakrefable()

    k = Key(value=1, weakref=True)
    store[k] = val
    del store[k]
    assert k not in store


def test_delitem_absent_key():
    store = MetadataStore()
    k = Key(value=1)
    with pytest.raises(KeyError):
        del store[k]


def test_delitem_absent_immutable_key():
    # Absent immutable key skips _ensure_is_mutable check,
    # falls through to dict.__delitem__ which raises KeyError
    store = MetadataStore()
    k = Key(value=1, immutable=True)
    with pytest.raises(KeyError):
        del store[k]


def test_delitem_present_immutable_key():
    store = MetadataStore()
    k = Key(value=1, immutable=True)
    store[k] = 100
    with pytest.raises(InvalidUsage):
        del store[k]


def test_delitem_strict_non_key():
    store = MetadataStore()
    with pytest.raises(InvalidType):
        del store["string_key"]


# --- __contains__ ---


def test_contains_strong_present():
    store = MetadataStore()
    k = Key(value=1)
    store[k] = 100
    assert k in store


def test_contains_strong_absent():
    store = MetadataStore()
    k = Key(value=1)
    assert k not in store


def test_contains_weak_present():
    store = MetadataStore()

    class Weakrefable: ...

    val = Weakrefable()
    k = Key(value=1, weakref=True)
    store[k] = val
    assert k in store


def test_contains_weak_absent():
    store = MetadataStore()
    k = Key(value=1, weakref=True)
    assert k not in store


def test_contains_non_key_strict_routes_to_strong():
    store = MetadataStore()
    assert "string_key" not in store


def test_contains_unhashable_key_propagates_typeerror():
    store = MetadataStore()
    # _resolve_source returns _data, then `key in self._data` raises TypeError
    with pytest.raises(TypeError):
        [] in store


# --- __iter__ & __len__ ---


def test_iter_empty():
    store = MetadataStore()
    assert list(store) == []
    assert len(store) == 0


def test_iter_strong_only():
    store = MetadataStore()
    k1, k2 = Key(value=1), Key(value=2)
    store[k1] = 100
    store[k2] = 200
    assert list(store) == [k1, k2]
    assert len(store) == 2


def test_iter_weak_only():
    store = MetadataStore()

    class Weakrefable: ...

    v1, v2 = Weakrefable(), Weakrefable()
    k1, k2 = Key(value=1, weakref=True), Key(value=2, weakref=True)
    store[k1] = v1
    store[k2] = v2
    assert list(store) == [k1, k2]
    assert len(store) == 2


def test_iter_both():
    store = MetadataStore()

    class Weakrefable: ...

    v1 = Weakrefable()
    k1, k2 = Key(value=1), Key(value=2, weakref=True)
    store[k1] = 100
    store[k2] = v1
    # Strong first, then weak
    assert list(store) == [k1, k2]
    assert len(store) == 2
