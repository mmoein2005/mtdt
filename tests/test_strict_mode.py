import pytest

from mtdt.core import MetadataStore
from mtdt.exceptions import InvalidType


def test_strict_setitem_non_key():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidType):
        store["string"] = 1


def test_non_strict_setitem_hashable_non_key():
    store = MetadataStore(strict=False)
    store["string"] = 1
    assert store["string"] == 1


def test_non_strict_setitem_unhashable_non_key():
    store = MetadataStore(strict=False)
    with pytest.raises(InvalidType):
        store[[]] = 1


def test_strict_getitem_non_key():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidType):
        store["string"]


def test_non_strict_getitem_hashable_non_key_absent():
    store = MetadataStore(strict=False)
    with pytest.raises(KeyError):
        store["string"]


def test_non_strict_getitem_unhashable_non_key():
    store = MetadataStore(strict=False)
    with pytest.raises(InvalidType):
        store[[]]


def test_strict_delitem_non_key():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidType):
        del store["string"]


def test_non_strict_delitem_hashable_non_key_absent():
    store = MetadataStore(strict=False)
    with pytest.raises(KeyError):
        del store["string"]


def test_non_strict_delitem_unhashable_non_key():
    store = MetadataStore(strict=False)
    with pytest.raises(InvalidType):
        del store[[]]


def test_strict_contains_non_key():
    store = MetadataStore(strict=True)
    assert "string" not in store


def test_non_strict_contains_hashable_non_key():
    store = MetadataStore(strict=False)
    assert "string" not in store


def test_non_strict_contains_unhashable_non_key():
    store = MetadataStore(strict=False)
    with pytest.raises(TypeError):
        [] in store


def test_strict_update_non_key():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidType):
        store.update({"string": 1})


def test_non_strict_update_unhashable_non_key():
    store = MetadataStore(strict=False)
    # Must pass as iterable to avoid dict literal TypeError
    with pytest.raises(InvalidType):
        store.update([([], 1)])


def test_strict_setdefault_non_key():
    store = MetadataStore(strict=True)
    with pytest.raises(InvalidType):
        store.setdefault("string", 1)


def test_non_strict_setdefault_unhashable_non_key():
    store = MetadataStore(strict=False)
    with pytest.raises(InvalidType):
        store.setdefault([], 1)


def test_get_non_key_routes_to_strong():
    store = MetadataStore(strict=True)
    assert store.get("string", "default") == "default"
