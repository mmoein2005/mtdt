"""
Core implementation of type-safe metadata keys and the `MetadataStore` mapping.

This module provides the `Key` class, which acts as a type-safe, configurable
key, and `MetadataStore`, a `MutableMapping` implementation that routes values
to strong or weak backing dictionaries based on the key's configuration.
"""

from collections.abc import (
    Callable,
    Hashable,
    ItemsView,
    Iterable,
    Iterator,
    KeysView,
    Mapping,
    MappingView,
    MutableMapping,
    ValuesView,
)
from dataclasses import dataclass, field
from typing import (
    Any,
    Final,
    Generic,
    Literal,
    TypeVar,
    cast,
    overload,
)
from weakref import WeakValueDictionary, ref

from .exceptions import InvalidType, InvalidUsage
from .validations import get_embedded_validator, infer_instancecheck_validator

T = TypeVar("T")
T2 = TypeVar("T2")
K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


def _sentinel(name: str) -> Any:
    """Create a unique, named sentinel object.

    Sentinels are used to distinguish between "no argument provided" and
    "argument provided as `None`". The returned object's `repr` is set to
    the provided name for easier debugging.

    Args:
        name: The string representation of the sentinel.

    Returns:
        A unique object instance acting as a sentinel.
    """
    return object.__new__(type(name, (), {"__repr__": lambda self: name}))


_MISSING = _sentinel("MISSING")


__all__ = ("Key", "MetadataStore", "key", "key_factory")


@dataclass(eq=False, frozen=True, slots=True, kw_only=True)
class Key(Generic[T]):
    """Type-safe key for `MetadataStore`.

    Equality and hashing are identity-based by default. When `use_identity`
    is `False`, instances compare and hash by structural tuple.

    Note:
        The `expected_type` parameter is a phantom type used for static analysis;
        it does not trigger runtime validation unless explicitly used by a
        provided or inferred `validator`.
        While this class is primarily intended for use with `MetadataStore`,
        it can also be used with a normal mapping purely because of its
        identity-based equality and hashing implementations but everything
        else just won't work.

    Attributes:
        value: Arbitrary label or payload identifying the key.
        expected_type: Expected type of values stored under this key.
        use_identity: If True, use identity-based equality and hashing.
        weakref: If True, values for this key are held weakly by the store.
        immutable: If True, prevents overwriting an existing value.
        validator: Optional callable used to validate values before
            assignment. Should raise `Invalid` on failure.
    """

    value: Any = None
    expected_type: type = Any
    use_identity: bool = True
    weakref: bool = False
    immutable: bool = False
    validator: Callable[[T], None] | None = None

    def astuple(self):
        """Return a tuple of the fields used for structural comparison.

        The tuple consists of the class type, value, expected type, behavior
        flags, and the memory address of the validator.
        """
        return (
            type(self),
            self.value,
            self.expected_type,
            self.use_identity,
            self.weakref,
            self.immutable,
            id(self.validator),
        )

    # cSpell: ignore autoselect autoselection

    @classmethod
    def factory(
        cls,
        *,
        use_identity: bool = True,
        immutable: bool = False,
        weakref: bool = False,
        autoselect_validator: Callable[[type[Any]], Callable[[T], None] | None]
        | None = _MISSING,
        extra_value: Any = _MISSING,
    ):
        """Build a `Key` factory with baked-in defaults.

        The returned callable is a thin wrapper around `Key` that applies the
        closure-captured defaults. If per-call `validator` argument is missing,
        it triggers `autoselect_validator(expected_type)`; use explicit `None`
        disables validation. This is the recommended way to create keys.

        Args:
            use_identity: Default for the produced keys' `use_identity`.
            immutable: Default for the produced keys' `immutable`.
            weakref: Default for the produced keys' `weakref`.
            autoselect_validator: Optional callable mapping a type to a
                validator. Invoked when the caller does not supply
                `validator` explicitly. Defaults to the function
                `.validations.get_embedded_validator`. Use `None` to disable
                autoselection.
            extra_value: If not unset, prepended to each key's `value` as
                `(extra_value, value)`. Useful for namespacing.

        Returns:
            A factory callable accepting `value` and keyword arguments to
            construct a `Key`.
        """
        default_use_identity = use_identity
        default_immutable = immutable
        default_weakref = weakref

        def custom_factory(
            value: Any = None,
            *,
            type: type[T] = Any,
            use_identity: bool | None = None,
            immutable: bool | None = None,
            weakref: bool | None = None,
            validator: Callable[[T], None] | None = _MISSING,
        ):
            """Create a `Key` with the factory's defaults applied.

            Args:
                value: Label/payload for the key.
                type: Expected value type.
                use_identity: Overrides factory default if not `None`.
                immutable: Overrides factory default if not `None`.
                weakref: Overrides factory default if not `None`.
                validator: Explicit validator. Not setting it triggers an
                    autoselection process; `None` disables validation.

            Raises:
                InvalidType: If `validator` is supplied and is neither callable
                    nor `None`.
            """
            if validator is _MISSING:
                if autoselect_validator is _MISSING:
                    validator = get_embedded_validator(type)

                elif autoselect_validator is not None:
                    validator = autoselect_validator(type)

                else:
                    validator = None

            elif validator is None or callable(validator):
                validator = cast(Callable[[T], None], validator)  # by assertion

            else:
                raise InvalidType(
                    what="metadata key validator",
                    expected="a callable or None",
                    got=validator,
                )

            if extra_value is not _MISSING:
                value = extra_value, value

            return cls(
                value=value,
                expected_type=type,
                use_identity=use_identity
                if use_identity is not None
                else default_use_identity,
                immutable=immutable if immutable is not None else default_immutable,
                weakref=weakref if weakref is not None else default_weakref,
                validator=validator,
            )

        return custom_factory

    def __eq__(self, other: object) -> bool:
        """Check equality by identity, or structurally when `use_identity` is False."""
        return self is other or (
            not self.use_identity
            and isinstance(other, Key)
            and self.astuple() == other.astuple()
        )

    def __hash__(self):
        """Hash by identity when `use_identity` is True, else by structural tuple."""
        return object.__hash__(self) if self.use_identity else hash(self.astuple())


class _StoreView(MappingView):
    """Base class for live views of the `MetadataStore`.

    Provides a unified `__len__` that aggregates the sizes of the strong
    and weak backing dictionaries.
    """

    _mapping: "MetadataStore"

    def __len__(self):
        """Return the total number of items in the view (strong + weak)."""
        return len(self._mapping._data) + len(self._mapping._weak_data)


class _StoreKeysView(_StoreView, KeysView[Key | K], Generic[K]):
    """A live read-only view of all keys in the `MetadataStore`."""

    def __iter__(self):
        """Yield strong keys, followed by weak keys."""
        yield from self._mapping._data
        yield from self._mapping._weak_data

    def __contains__(self, key):
        """Check if the key is present in its resolved appropriate store."""
        return key in self._mapping._resolve_source(key)


class _StoreItemsView(_StoreView, ItemsView[Key | K, V | Any], Generic[K, V]):
    """A live read-only view of all (key, value) pairs in the `MetadataStore`."""

    def __iter__(self):
        """Yield strong (key, value) pairs, followed by weak ones."""
        m = self._mapping
        yield from m._data.items()
        yield from m._weak_data.items()

    def __contains__(self, item):
        """Check if a specific (key, value) pair exists in the store."""
        if not isinstance(item, tuple) or len(item) != 2:
            return False
        k, v = item
        m = self._mapping._resolve_source(k)
        actual = m.get(k, _MISSING)
        return actual is v or actual == v


class _StoreValuesView(_StoreView, ValuesView[V | Any], Generic[V]):
    """A live read-only view of all values in the `MetadataStore`."""

    def __iter__(self):
        """Yield strong values, followed by weak values."""
        yield from self._mapping._data.values()
        yield from self._mapping._weak_data.values()

    def __contains__(self, value):
        """Check if a value exists in either the strong or weak store."""
        m = self._mapping
        return value in m._data.values() or value in m._weak_data.values()


@dataclass(frozen=True, slots=True, match_args=False, repr=False)
class MetadataStore(MutableMapping[Key[Any] | K, V | Any], Generic[K, V]):
    """Type-safe mapping-like for arbitrary metadata annotations.

    Keys must be `Key` instances. Values are validated by the
    key's validator before assignment. Keys with `weakref=True` route
    their values into a weak store, so entries disappear automatically
    when the value has no other strong references.

    Attributes:
        strict: If True, keys must be `Key` instances. If False,
            keys may be any hashable object.
    """

    strict: bool = True
    _data: dict[Key | K, V | Any] = field(default_factory=dict, init=False, repr=False)
    _weak_data: WeakValueDictionary[Key, Any] = field(
        default_factory=WeakValueDictionary, init=False, repr=False
    )

    __hash__ = None

    @overload
    def __getitem__(self, key: Key[T]) -> T: ...

    @overload
    def __getitem__(self, key: K) -> V: ...

    def __getitem__(self, key: Key[T] | K) -> T | V:
        """Return the value stored under `key`.

        Args:
            key: The metadata key to look up.

        Raises:
            InvalidType: If `key` is not a `Key` in strict mode or
                not a hashable otherwise.
            KeyError: If `key` is not present in the appropriate store.
        """
        self._validate_key(key)

        right_source = self._resolve_source(key)
        return right_source[key]

    @overload
    def __setitem__(self, key: Key[T], value: T) -> None: ...

    @overload
    def __setitem__(self, key: K, value: V) -> None: ...

    def __setitem__(self, key: Key[T] | K, value: T | V) -> None:
        """Store `value` under `key` after validation.

        Args:
            key: The metadata key to assign to.
            value: The value to store.

        Raises:
            InvalidType: If `key` is not a `Key` in strict mode or
                not a hashable otherwise.
            InvalidUsage: If `key` is immutable and already present, or if
                `key` is a weakref key and `value` is not weak-referenceable.
            InvalidValue: If `value` fails the key's validator.
        """
        self._validate_key(key)
        self._ensure_is_mutable(key, value)
        right_source = self._resolve_source(key)
        right_source[key] = value

    def __delitem__(self, key: Key[Any] | K) -> None:
        """Delete the value stored under `key`.

        Args:
            key: The metadata key to delete.

        Raises:
            InvalidType: If `key` is not a `Key` in strict mode or
                not a hashable otherwise.
            InvalidUsage: If `key` is immutable and already present.
            KeyError: If `key` is not present.
        """
        self._validate_key(key)
        self._ensure_is_mutable(key)
        right_source = self._resolve_source(key)
        del right_source[key]

    @overload
    def __contains__(self, key: Key | K) -> bool: ...

    @overload
    def __contains__(self, key: Any) -> Literal[False]: ...

    def __contains__(self, key: Any) -> bool:
        """Return True if `key` is present in the appropriate store."""
        return key in self._resolve_source(key)

    def __iter__(self) -> Iterator[Key | K]:
        """Iterate over all metadata keys (strong keys first, then weak)."""
        yield from self._data
        yield from self._weak_data

    def __len__(self) -> int:
        """Return the total number of metadata entries (strong + weak)."""
        return len(self._data) + len(self._weak_data)

    def __repr__(self) -> str:
        """Return a debug representation of the store.

        Note that the weak store is represented as its object address because
        `WeakValueDictionary.__repr__` is overridden in CPython to avoid
        triggering garbage collections during string formatting.
        """
        return (
            f"<{self.__class__.__name__} object; strong={self._data!r}, "
            f"weak={self._weak_data!r}>"
        )

    def keys(self) -> _StoreKeysView[K]:
        """Return a live view of all keys (strong and weak)."""
        return _StoreKeysView(self)

    def values(self) -> _StoreValuesView[V]:
        """Return a live view of all values (strong then weak)."""
        return _StoreValuesView(self)

    def items(self) -> _StoreItemsView[K, V]:
        """Return a live view of all (key, value) pairs (strong then weak)."""
        return _StoreItemsView(self)  # type: ignore

    def update(
        self,
        other: Mapping[Key[Any] | K, V | Any] | Iterable[tuple[Key[Any] | K, V | Any]],
        /,
        **kwargs: V,
    ) -> None:
        """Add or overwrite entries from `other`.

        All entries are validated before any are written. Entries are
        routed to the strong or weak store according to each key's
        type and `weakref` flag. Strong items take precedence over
        keyword arguments.

        Args:
            other: A mapping or iterable of `(key, value)` pairs. Must
                not be another `MetadataStore`.
            **kwargs: Additional keyword arguments to update the store with.
                Only allowed in non-strict mode.

        Raises:
            InvalidType: If `key` is not a `Key` in strict mode or
                not a hashable otherwise.
            InvalidUsage: If `other` is a `MetadataStore`, if a key is
                immutable and already present, or keyword arguments are given
                in strict mode.
            InvalidValue: If a value fails its key's validator.
        """
        if isinstance(other, MetadataStore):
            raise InvalidUsage(
                what="update argument",
                expected="not a MetadataStore",
                got=other,
                note="if this is intended, use unchecked_update() instead",
            )

        if self.strict and len(kwargs) > 0:
            raise InvalidUsage(
                what="metadata store",
                expected="Key objects in strict mode",
                got=f"{kwargs!r} via keyword arguments",
            )

        if isinstance(other, Mapping):
            items: Iterable[tuple[Key[Any] | Hashable, Any]] = other.items()

        else:
            items = other

        strong_items: dict[Key | K, V | Any] = {}
        weak_items: dict[Key, Any] = {}

        for k, v in items:
            d: MutableMapping = (
                weak_items if isinstance(k, Key) and k.weakref else strong_items
            )

            if self.strict:
                if not isinstance(k, Key):
                    raise InvalidType(
                        what="metadata key", expected="a Key instance", got=k
                    )

                if k.immutable:
                    if k in self._resolve_source(k):
                        raise InvalidUsage(
                            what="metadata store",
                            expected="no mutation",
                            got=f"{v!r} to update immutable key {k!r}",
                        )

                    if k in d:
                        raise InvalidUsage(
                            what="update argument",
                            expected="no mutation",
                            got=f"{v!r} to update immutable key {k!r} "
                            f"by including it more than once",
                            note="normally keys are unique in any standard dictionary",
                        )

                if k.validator is not None:
                    k.validator(v)

            elif not isinstance(k, Hashable):
                raise InvalidType(
                    what="metadata key", expected="a hashable object", got=k
                )

            d[k] = v

        self._data.update(kwargs)  # type: ignore
        self._data.update(strong_items)
        self._weak_data.update(weak_items)

    def unchecked_update(
        self,
        other: Mapping[Key[Any] | K, V | Any] | Iterable[tuple[Key[Any] | K, V | Any]],
        /,
        **kwargs: V,
    ) -> None:
        """Add or overwrite entries from `other` without any validation.

        Bypasses immutability checks, type checks, and validators.
        Keyword arguments take precedence over strong items in `other`.
        Entries are routed to the strong or weak store based on the key.

        Args:
            other: A mapping or iterable of `(key, value)` pairs.
            **kwargs: Additional keyword arguments to update the store with.
        """
        items: Iterable[tuple[Key | K, V | Any]] = (
            other.items() if isinstance(other, Mapping) else other  # type: ignore
        )

        strong_items = {}
        weak_items = {}

        for k, v in items:
            if isinstance(k, Key) and k.weakref:
                weak_items[k] = v
            else:
                strong_items[k] = v

        self._data.update(strong_items)
        self._data.update(kwargs)  # type: ignore
        self._weak_data.update(weak_items)

    def setdefault(self, key: Key[T], default: T) -> T:
        """Return the value for `key`, setting it to `default` if absent.

        If `key` is absent, `default` is validated and then stored in the
        appropriate (strong or weak) source. If present, the existing value
        is returned and validation is bypassed.

        Args:
            key: Metadata key to look up or insert.
            default: Value to store if `key` is absent.

        Returns:
            The existing value for `key`, or `default` if it was inserted.

        Raises:
            InvalidType: If `key` is not a `Key` in strict mode or
                not a hashable otherwise.
            InvalidValue: If `default` fails the key's validator.
            InvalidUsage: If `key` is a weakref key and `default` is not
                weak-referenceable.
        """
        self._validate_key(key)

        source = self._resolve_source(key)

        if key not in source:
            self._ensure_is_mutable(key, default)

        return source.setdefault(key, default)

    @overload
    def get(self, key: Key[T], default: T2 = None) -> T | T2: ...

    @overload
    def get(self, key: K, default: T = None) -> V | T: ...

    @overload
    def get(self, key: Any, default: T = None) -> T: ...

    def get(self, key: K | Key[T], default: T2 = None) -> T | V | T2:
        """Return the value for `key`, or `default` if absent.

        Note: Does not validate `key`; a non-`Key` will be routed
        to the strong store and simply not found.

        Args:
            key: The metadata key to look up.
            default: The value to return if `key` is not found. Defaults to None.

        Returns:
            The value associated with `key`, or `default`.
        """
        return self._resolve_source(key).get(key, default)

    @overload
    def pop(self, key: Key[T]) -> T: ...

    @overload
    def pop(self, key: K) -> V: ...

    @overload
    def pop(self, key: Key[T], default: T2) -> T | T2: ...

    @overload
    def pop(self, key: K, default: T2) -> V | T2: ...

    def pop(self, key: Key[T] | K, default: T2 = _MISSING) -> T | V | T2:
        """Remove and return the value for `key`.

        Args:
            key: The metadata key to remove.
            default: The value to return if `key` is not found. If not provided,
                a `KeyError` is raised instead.

        Returns:
            The value associated with `key`, or `default` if it was absent.

        Raises:
            InvalidType: If `key` is not a `Key` in strict mode or
                not a hashable otherwise.
            InvalidUsage: If `key` is immutable and already present in the
                store, or if `key` is a weakref key and `value` is not
                weak-referenceable.
            KeyError: If `key` is not present in the store and `default` is not
                provided
        """
        self._validate_key(key)
        self._ensure_is_mutable(key)
        source = self._resolve_source(key)

        if key in source:
            return source.pop(key, default)

        elif default is _MISSING:
            raise KeyError(f"pop(): {key!r} not found")

        else:
            return default

    def popitem(self) -> tuple[Key[Any] | K, T | V]:
        """Remove and return an arbitrary (key, value) pair from the store.

        Returns:
            A tuple containing the key and value.
        """
        if len(self._data) > 0:
            return self._data.popitem()

        elif len(self._weak_data) > 0:
            return self._weak_data.popitem()

        else:
            raise KeyError("popitem(): store is empty")

    def clear(self) -> None:
        """Remove all items from the store."""
        self._data.clear()
        self._weak_data.clear()

    def _ensure_is_mutable(self, key: Key[T] | K, value: T | V = _MISSING) -> None:
        """Validate that `value` may be stored under `key`.

        Performs, in order: immutability check, weak-referenceability check,
        and (if `value` was given) the key's validator.

        Args:
            key: The key to check.
            value: The value intended to be stored. If `_MISSING`, validators
                are skipped.

        Raises:
            InvalidUsage: If `key` is immutable and already present in the
                store, or if `key` is a weakref key and `value` is not
                weak-referenceable.
            InvalidValue: If `value` fails the key's validator.
        """
        if isinstance(key, Key):
            if key.immutable and key in self._resolve_source(key):
                raise InvalidUsage(
                    what="metadata store",
                    expected="no mutation",
                    got=f"{value!r} to update immutable key {key!r}",
                )

            if value is not _MISSING:
                if key.weakref and not _is_weak_referenceable(value):
                    raise InvalidUsage(
                        what="metadata store",
                        expected="weakref-able value",
                        got=f"{value!r} to store under weakref key {key!r}",
                    )

                if key.validator is not None:
                    key.validator(value)  # type: ignore

    def _validate_key(self, key: Key[T] | Hashable) -> None:
        """Ensure `key` meets the strictness requirements of the store.

        Args:
            key: The key to validate.

        Raises:
            InvalidType: If `key` is not a `Key` in strict mode or
                not a hashable in non-strict mode.
        """
        if self.strict:
            if not isinstance(key, Key):
                raise InvalidType(what="metadata key", expected="a Key instance", got=key)

        elif not isinstance(key, Hashable):
            raise InvalidType(what="metadata key", expected="a hashable object", got=key)

    def _resolve_source(self, key: Key | Hashable) -> MutableMapping:
        """Return the strong or weak backing mapping for `key`.

        Args:
            key: The key to resolve a source for.

        Returns:
            The `WeakValueDictionary` if the key is a `Key` with `weakref=True`,
            otherwise the standard strong `_data` dictionary.
        """
        return self._weak_data if isinstance(key, Key) and key.weakref else self._data


def _is_weak_referenceable(obj: Any) -> bool:
    """Check if an object can be weakly referenced.

    Args:
        obj: The object to check.

    Returns:
        True if a weak reference can be created to `obj`, False otherwise.
    """
    try:
        ref(obj)

    except TypeError:
        return False

    else:
        return True


key_factory: Final = Key.factory
"""The base factory classmethod for creating custom `Key` factories."""


key = key_factory(autoselect_validator=infer_instancecheck_validator)
"""A pre-configured `Key` factory.

Uses `infer_instancecheck_validator` for automatic validator selection,
meaning it will generate `isinstance`-based validators for types where
possible. Behaves identically to `key_factory()` otherwise.
"""
