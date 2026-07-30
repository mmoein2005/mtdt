import gc

import pytest

from mtdt.core import Key, MetadataStore, _is_weak_referenceable
from mtdt.exceptions import InvalidUsage


@pytest.mark.weakref
def test_is_weak_referenceable_builtins():
    # These builtins do NOT support weak references
    assert not _is_weak_referenceable(100)
    assert not _is_weak_referenceable("str")
    assert not _is_weak_referenceable((1, 2))
    assert not _is_weak_referenceable(b"bytes")
    assert not _is_weak_referenceable(None)
    assert not _is_weak_referenceable(True)


@pytest.mark.weakref
def test_is_weak_referenceable_supported_types():
    # CPython actually DOES support weakrefs for sets and frozensets!
    assert _is_weak_referenceable(set())
    assert _is_weak_referenceable(frozenset())

    class Weakrefable: ...

    def f():
        pass

    assert _is_weak_referenceable(Weakrefable())
    assert _is_weak_referenceable(f)
    assert _is_weak_referenceable(lambda x: x)


@pytest.mark.weakref
def test_is_weak_referenceable_no_weakref_slot():
    class NoWeak:
        __slots__ = ()

    assert not _is_weak_referenceable(NoWeak())


@pytest.mark.weakref
def test_setitem_non_weakrefable_value():
    store = MetadataStore()
    k = Key(weakref=True)
    with pytest.raises(InvalidUsage):
        store[k] = 100


@pytest.mark.weakref
def test_setdefault_non_weakrefable_default():
    store = MetadataStore()
    k = Key(weakref=True)
    with pytest.raises(InvalidUsage):
        store.setdefault(k, 100)


@pytest.mark.weakref
def test_weakref_eviction():
    store = MetadataStore()

    class Weakrefable: ...

    val = Weakrefable()
    k = Key(value=1, weakref=True)
    store[k] = val

    assert k in store
    assert len(store) == 1

    # Drop strong reference and force GC
    del val
    gc.collect()

    # Verify eviction from all views and mappings
    assert k not in store
    assert len(store) == 0
    assert list(store.keys()) == []
    assert list(store.values()) == []
    assert list(store.items()) == []


@pytest.mark.weakref
def test_weakref_eviction_does_not_affect_strong():
    store = MetadataStore()

    class Weakrefable: ...

    weak_val = Weakrefable()
    k_weak = Key(value=1, weakref=True)
    k_strong = Key(value=2, weakref=False)

    store[k_weak] = weak_val
    store[k_strong] = 100

    assert len(store) == 2

    del weak_val
    gc.collect()

    assert len(store) == 1
    assert k_weak not in store
    assert k_strong in store
    assert store[k_strong] == 100
