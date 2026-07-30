import gc
from typing import Annotated

import pytest

from mtdt.core import Key, MetadataStore
from mtdt.exceptions import InvalidUsage, InvalidValue
from mtdt.validations import EmbeddedValidator


def test_annotated_type_driven_keys():
    def check_positive(v):
        if not isinstance(v, int) or v < 0:
            raise InvalidValue(what="age", expected="positive int", got=v)

    Age = Annotated[int, EmbeddedValidator(check_positive)]
    AgeKey = Key.factory()

    k = AgeKey(value="user_age", type=Age)
    store = MetadataStore()

    store[k] = 25
    assert store[k] == 25

    with pytest.raises(InvalidValue):
        store[k] = -5


def test_namespaced_keys_via_extra_value():
    Factory1 = Key.factory(extra_value="ns1")
    Factory2 = Key.factory(extra_value="ns2")

    k1 = Factory1(value=1)
    k2 = Factory2(value=1)

    # Values are namespaced, so keys don't collide
    assert k1.value == ("ns1", 1)
    assert k2.value == ("ns2", 1)
    assert k1 != k2

    store = MetadataStore()
    store[k1] = 100
    store[k2] = 200

    assert store[k1] == 100
    assert store[k2] == 200


def test_immutable_keys_end_to_end():
    StrictFactory = Key.factory(immutable=True)
    k = StrictFactory(value="config")

    store = MetadataStore()
    store[k] = {"db": "localhost"}

    with pytest.raises(InvalidUsage):
        store[k] = {"db": "remote"}

    with pytest.raises(InvalidUsage):
        del store[k]


def test_mixed_strong_and_weak_store():
    class CacheObj: ...

    ConfigFactory = Key.factory()
    CacheFactory = Key.factory(weakref=True)

    k_config = ConfigFactory(value="config")
    k_cache = CacheFactory(value="cache")

    store = MetadataStore()
    store[k_config] = "localhost"

    cache_val = CacheObj()
    store[k_cache] = cache_val

    assert len(store) == 2

    # GC the weak object
    del cache_val
    gc.collect()

    # Only the strong object remains
    assert len(store) == 1
    assert k_config in store
    assert k_cache not in store


def test_stdlib_interop():
    store = MetadataStore(strict=False)
    store["a"] = 1
    store["b"] = 2

    # dict(store) uses keys() and __getitem__
    assert dict(store) == {"a": 1, "b": 2}

    # list(store) uses __iter__
    assert list(store) == ["a", "b"]

    # **store unpacking
    def unpack(**kwargs):
        return kwargs

    assert unpack(**store) == {"a": 1, "b": 2}
