import pytest
from hypothesis import given
from hypothesis import strategies as st

from mtdt.core import Key, MetadataStore


@pytest.mark.slow
@given(
    pairs=st.lists(
        st.tuples(st.builds(Key, value=st.integers()), st.integers()), unique=True
    )
)
def test_strong_store_dict_equivalence(pairs):
    store = MetadataStore()
    model = {}

    for k, v in pairs:
        store[k] = v
        model[k] = v

    assert len(store) == len(model)
    assert dict(store.items()) == model
    assert set(store.keys()) == set(model.keys())
    assert set(store.values()) == set(model.values())

    for k, v in pairs:
        assert k in store
        assert store[k] == v
        assert store.get(k) == v


@pytest.mark.slow
@given(
    ops=st.lists(
        st.tuples(
            st.sampled_from(["set", "del"]),
            st.integers(min_value=1, max_value=10),
            st.integers(),
        ),
        max_size=20,
    )
)
def test_view_consistency(ops):
    store = MetadataStore()

    for op, key_val, val in ops:
        k = Key(value=key_val)
        if op == "set":
            store[k] = val
        elif op == "del":
            try:
                del store[k]
            except KeyError:
                pass

        # Invariant: all views must have the same length at all times
        assert len(store.keys()) == len(store)
        assert len(store.values()) == len(store)
        assert len(store.items()) == len(store)


@pytest.mark.slow
@given(value=st.integers(), type_=st.sampled_from([int, str, float, list, dict]))
def test_hash_stability_structural_keys(value, type_):
    k1 = Key(value=value, expected_type=type_, use_identity=False)
    k2 = Key(value=value, expected_type=type_, use_identity=False)

    # Structural equality implies hash equality
    assert k1 == k2
    assert hash(k1) == hash(k2)
    assert hash(k1) == hash(k1.astuple())
