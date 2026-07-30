import pytest

from mtdt.core import Key, MetadataStore


def test_views_are_live():
    store = MetadataStore()
    keys_view = store.keys()
    items_view = store.items()
    values_view = store.values()

    assert len(keys_view) == 0
    k = Key(value=1)
    store[k] = 100
    assert len(keys_view) == 1
    assert len(items_view) == 1
    assert len(values_view) == 1
    assert k in keys_view
    assert 100 in values_view
    assert (k, 100) in items_view


def test_keys_view_iter_and_contains():
    store = MetadataStore()

    class Weakrefable: ...

    v1 = Weakrefable()
    k1, k2 = Key(value=1), Key(value=2, weakref=True)
    store[k1] = 100
    store[k2] = v1

    view = store.keys()
    assert list(view) == [k1, k2]
    assert k1 in view
    assert k2 in view
    assert Key(value=3) not in view
    assert "non_key" not in view  # routes to strong


def test_keys_view_unhashable_contains():
    store = MetadataStore()
    view = store.keys()
    with pytest.raises(TypeError):
        [] in view


def test_keys_view_set_operations():
    store = MetadataStore()
    k1, k2, k3 = Key(value=1), Key(value=2), Key(value=3)
    store[k1] = 100
    store[k2] = 200
    view = store.keys()

    # Keys are strictly hashable, so set ops work
    assert view | {k3} == {k1, k2, k3}
    assert view & {k1} == {k1}


def test_values_view_iter_and_contains():
    store = MetadataStore()

    class Weakrefable: ...

    v1, v2 = 100, Weakrefable()
    k1, k2 = Key(value=1), Key(value=2, weakref=True)
    store[k1] = v1
    store[k2] = v2

    view = store.values()
    assert list(view) == [v1, v2]  # Fixed typo here
    assert v1 in view
    assert v2 in view
    assert 200 not in view


def test_values_view_contains_raises():
    store = MetadataStore()
    k = Key(value=1)
    store[k] = 100
    view = store.values()

    class BadEq:
        def __eq__(self, other):
            raise ValueError("nope")

    with pytest.raises(ValueError):
        BadEq() in view


def test_items_view_iter_and_contains():
    store = MetadataStore()

    class Weakrefable: ...

    v1, v2 = 100, Weakrefable()
    k1, k2 = Key(value=1), Key(value=2, weakref=True)
    store[k1] = v1
    store[k2] = v2

    view = store.items()
    assert list(view) == [(k1, v1), (k2, v2)]
    assert (k1, v1) in view
    assert (k2, v2) in view
    assert (k1, 200) not in view
    assert (Key(value=3), 100) not in view


def test_items_view_contains_non_tuple():
    store = MetadataStore()
    view = store.items()
    assert "not_a_tuple" not in view
    assert ("length_3", "tuple", "here") not in view


def test_items_view_contains_unhashable_key():
    store = MetadataStore()
    view = store.items()
    with pytest.raises(TypeError):
        ([], 100) in view
