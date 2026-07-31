# mtdt

Type-safe metadata mappings for Python. Two classes, zero dependencies. Install it with `pip install mtdt`.

[![PyPI version](https://img.shields.io/pypi/v/mtdt?color=blue)](https://pypi.org/project/mtdt/)
[![Python versions](https://img.shields.io/pypi/pyversions/mtdt?color=blue)](https://pypi.org/project/mtdt/)
[![CI Status](https://github.com/mmoein2005/mtdt/actions/workflows/ci.yml/badge.svg)](https://github.com/mmoein2005/mtdt/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/mmoein2005/mtdt/blob/main/LICENSE)
[![Checked with pyrefly](https://img.shields.io/badge/type%20checked-pyrefly-blue)](https://github.com/facebook/pyrefly)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

---

## The idea

Metadata usually ends up in a plain `dict[str, Any]`. That works until two libraries both pick `"source"`, until someone stores a `list` where a `str` was expected, or until a cached object stays alive because a metadata dict is still holding it.

`mtdt` moves the policy into the key:

```python
from mtdt import MetadataStore, key
from mtdt.exceptions import InvalidValue

def must_be_str(value):
    if not isinstance(value, str):
        raise InvalidValue(what="author", expected="a str", got=value)

AUTHOR  = key("author", type=str, validator=must_be_str)
VERSION = key("version", type=int, immutable=True)

store = MetadataStore()
store[AUTHOR] = "ada"
store[VERSION] = 1

store[AUTHOR] = 42    # InvalidValue: expected a str for author; got 42.
store[VERSION] = 2    # InvalidUsage: immutable key already set
del store[VERSION]    # InvalidUsage: immutable keys cannot be removed
store["author"]       # InvalidType: keys must be Key instances (strict mode)
```

Keys are identity-based by default, so two independently created `key("author")` objects are *different keys*. Collisions between unrelated packages stop being possible.

---

## Keys

`Key` is a frozen, slotted, keyword-only dataclass. You can instantiate it directly, but then you get **no autoselection** — `validator` stays `None` unless you pass it. The recommended entry points are the `key` and `key_factory` factories, which build `Key` instances and run validator autoselection.

| Field | Default | Meaning |
| --- | --- | --- |
| `value` | `None` | Arbitrary label or payload. Not used for lookup unless `use_identity=False`. |
| `expected_type` | `Any` | Static-analysis hint. Also the input to validator autoselection. Does **not** enforce anything at runtime by itself. |
| `use_identity` | `True` | Equality/hash by object identity. `False` switches to structural comparison. |
| `weakref` | `False` | Route the value into a `WeakValueDictionary`. |
| `immutable` | `False` | Write-once. Blocks overwrite *and* deletion. |
| `validator` | `None` | `Callable[[T], None]`, raises `Invalid` on failure. |

The `key` factory is the normal entry point:

```python
from mtdt import key

K = key("label", type=int)                    # positional value, keyword config
K = key("label", type=int, weakref=True)
K = key()                                     # anonymous, identity-only key
```

`expected_type` exists for your type checker. `store[K]` is typed as `T` when `K: Key[T]`, which is most of the practical value. Runtime enforcement comes from the `validator` field — which, as the next section explains, is often filled in for you automatically.

### Validator autoselection

`key` is defined as `key_factory(autoselect_validator=infer_instancecheck_validator)`. When you create a key **without** an explicit `validator=`, the factory calls `infer_instancecheck_validator(expected_type)`:

- If the type is `isinstance`-safe (plain classes, PEP 604 unions like `int | str`), an `isinstance`-based validator is attached automatically. So `key("port", type=int)` *does* enforce `int` at runtime — no manual validator needed.
- If the type is not `isinstance`-safe (e.g. `list[int]`, `typing.Union`, `typing.Optional`), autoselection returns `None` and no validator is attached — supply `validator=` or an `EmbeddedValidator` yourself.
- An `EmbeddedValidator` found in an `Annotated[...]` type always wins, regardless of autoselect.

Pass `validator=None` explicitly to opt out for a key that would otherwise autoselect:

```python
K = key("anything", type=int, validator=None)   # explicitly opt out
```

`key_factory` (i.e. `Key.factory`) with no `autoselect_validator` argument only picks up `EmbeddedValidator`s from `Annotated` types — it does **not** infer `isinstance` validators. To get the same behavior as `key` in a custom factory, pass `autoselect_validator=infer_instancecheck_validator`:

```python
from mtdt import key_factory, infer_instancecheck_validator

mykey = key_factory(
    immutable=True,
    extra_value="myapp",
    autoselect_validator=infer_instancecheck_validator,  # match `key` behavior
)

REGION = mykey("region", type=str)   # isinstance-validated, immutable, namespaced
REGION.value      # ('myapp', 'region')
REGION.immutable  # True
```

`extra_value` is prepended to each key's `value` as `(extra_value, value)`. It is mostly for debugging and `repr` clarity — identity already guarantees uniqueness.

### Structural keys

With `use_identity=False`, keys compare by a structural tuple of their fields (`astuple()`: class, `value`, `expected_type`, `use_identity`, `weakref`, `immutable`, `id(validator)`). Note that structural equality requires the *same validator object*, not an equivalent one. Two structurally identical keys built with separately defined validator functions will not match.

### Custom factories

`key_factory` is literally `Key.factory`, a classmethod that bakes in defaults and can namespace keys. Its full signature is given in the API surface below; the example in "Validator autoselection" is the typical use.

---

## Weak values

If a key is marked `weakref=True`, its values are held weakly. When the value is garbage collected, the entry is automatically removed from the store.

```python
CACHE = key("cache", weakref=True)

store[CACHE] = expensive_object
del expensive_object
CACHE in store    # False — entry vanished with its last strong reference
```

Weak keys read and write through a separate `WeakValueDictionary`. Storing a value that cannot be weakly referenced (`int`, `str`, `tuple`, most builtins) raises `InvalidUsage` rather than failing silently. `len()`, iteration, and the `keys()` / `values()` / `items()` views span both backing stores: strong entries first, then weak. The views are live.

---

## Validation

Beyond autoselection (see above), there are three explicit ways to attach a validator, in order of directness:

**1. Pass it in.** Always works, no magic:

```python
K = key("port", type=int, validator=check_port)
K = key("anything", type=int, validator=None)   # explicitly opt out
```

**2. Attach it to your class.** `set_instancecheck_validator` installs a `__metadata_key_validator__` attribute that factories pick up automatically:

```python
from mtdt import set_instancecheck_validator

@set_instancecheck_validator
class Config: ...

K = key("config", type=Config)   # isinstance validator found automatically
store[K] = "not a Config"        # InvalidValue
```

Only works on classes you can set attributes on — not builtins, not most C extension types.

**3. Embed it in the annotation.** For cases where the type itself is shared:

```python
from typing import Annotated
from mtdt import EmbeddedValidator

Port = Annotated[int, EmbeddedValidator(check_port)]
K = key("port", type=Port)
```

Validators run on `__setitem__`, `setdefault` (only when inserting), and `update`. They do not run on `unchecked_update`.

---

## Strict and non-strict stores

`MetadataStore` operates in two modes, determining what can be used as a key:

- **Strict Mode (Default):** Only `Key` instances are accepted. This unlocks the full power of `mtdt`, including runtime validation, immutability enforcement, weak reference routing, and namespacing. Use this when you want type-safety and robust metadata management.
- **Non-Strict Mode (`strict=False`):** Any hashable Python object can be used as a key. In this mode, `mtdt` acts exactly like a standard Python `dict`, completely bypassing all `mtdt`-specific features. Use this as an escape hatch for migrating an existing string-keyed dict where you need a drop-in dictionary replacement.

```python
store = MetadataStore()               # strict: Key instances only
loose = MetadataStore(strict=False)   # any hashable key, kwargs allowed
```

One asymmetry to be aware of: `__getitem__`, `__setitem__`, `__delitem__`, `pop`, and `setdefault` all validate the key and raise `InvalidType` on a non-`Key` in strict mode. `get()` does **not** — a stray string is routed to the strong store, not found, and `default` is returned silently.

---

## Bulk updates

`update()` validates everything *before* writing anything, so a rejected entry leaves the store untouched:

```python
store.update({AUTHOR: "ada", VERSION: 1})
store.update([(AUTHOR, "ada")])
```

It rejects another `MetadataStore` as its argument — merging two stores would silently re-run validators against already-validated data and mix the strong and weak partitions. It also rejects `**kwargs` in strict mode (kwargs are only meaningful in non-strict mode, where keys are plain hashables). Use `unchecked_update()` when merging stores is what you actually want:

```python
store.unchecked_update(other_store)   # no type checks, no validators, no immutability
```

`unchecked_update` is deliberately unsafe. Reach for it for trusted internal copies and fast paths, nothing else.

---

## Errors

All exceptions derive from `Invalid`, a dataclass exception carrying `what` / `expected` / `got` / `note`. The `note` is attached via `add_note()`, so it shows up in tracebacks. `Invalid.__str__` formats as `expected {expected} for {what}; got {got!r}.`

| Exception | Also a | Raised when |
| --- | --- | --- |
| `InvalidType` | `TypeError` | Key is not a `Key` in strict mode, or not hashable in non-strict mode. Also for a non-callable `validator` argument. |
| `InvalidValue` | `RuntimeError` | A validator rejected the value. |
| `InvalidUsage` | — | Immutable key overwritten or deleted; non-weakref-able value under a weak key; `MetadataStore` passed to `update()`; kwargs passed to `update()` in strict mode. |
| `KeyError` | — | Standard mapping misses on `__getitem__`, `pop`, `popitem`. |

Because `InvalidType` is a `TypeError` and `InvalidValue` is a `RuntimeError`, existing `except TypeError` handlers keep working.

---

## When this is the right tool

- Attaching metadata to objects you do not own, where you cannot add attributes.
- Plugin or extension systems where several independent parties annotate the same object and must not collide.
- Metadata with mixed lifetimes, where some entries should not keep their values alive.
- Configuration or registry entries that must be written exactly once.
- Anywhere a `dict[str, Any]` has already caused a collision or a type bug.

## When it is not

- **As a general-purpose dict.** Every operation adds validation overhead and key routing. If you just need a mapping, use a `dict`.
- **When keys must survive serialization.** Identity-based keys do not round-trip through `pickle` or JSON: an unpickled key is a new object and will not match the original. `use_identity=False` helps, but the validator is compared by `id()`, so it is still fragile. Design around this rather than fighting it.
- **When you want real runtime type enforcement.** `expected_type` is a hint, not a check. Generics, protocols, and nested containers are out of scope. Use `pydantic`, `attrs`, or `beartype` for that.
- **When the shape is known and fixed.** A dataclass or `TypedDict` is clearer, faster, and better supported by tooling.
- **When key definitions cannot be shared.** Identity keys must be importable from a single module by every consumer. If your producers and consumers only agree on strings, this model does not fit.

---

## Known limitations

- `typing.Union` and `typing.Optional` are not supported by validator inference. PEP 604 unions (`int | str`) are.
- `infer_instancecheck_validator` correctly returns `None` for types that are not `isinstance`-safe (e.g., `list[int]`), meaning you must provide an explicit `validator=` or `EmbeddedValidator` for parameterized generics.
- The `repr` of a store shows the weak store by address; CPython deliberately suppresses `WeakValueDictionary` contents during formatting to avoid triggering collection.

---

## API surface

Everything `mtdt` exposes, nothing hidden:

```python
from mtdt import (
    Key, MetadataStore,
    key, key_factory,
    EmbeddedValidator,
    get_embedded_validator,
    set_instancecheck_validator,
    infer_instancecheck_validator,
)
from mtdt.exceptions import Invalid, InvalidType, InvalidUsage, InvalidValue
```

### Factories

```python
key: Key.factory  # = key_factory(autoselect_validator=infer_instancecheck_validator)
key_factory: Final = Key.factory
```

```python
# key_factory / Key.factory — build a custom factory with baked-in defaults
Key.factory(
    *,
    use_identity: bool = True,
    immutable: bool = False,
    weakref: bool = False,
    autoselect_validator: Callable[[type], Callable[[Any], None] | None] = MISSING,  # MISSING -> get_embedded_validator
    extra_value: Any = MISSING,        # if set, each key's value becomes (extra_value, value)
) -> Callable[..., Key]
```

- `autoselect_validator` semantics: `MISSING` (not passed) → use `get_embedded_validator` (embedded-only). `None` → disable autoselection. A callable → called as `autoselect_validator(expected_type)`, falling back to `None`.
- The returned callable signature:

```python
factory(value: Any = None, *, type: type = Any,
        use_identity: bool | None = None,      # None -> factory default
        immutable: bool | None = None,         # None -> factory default
        weakref: bool | None = None,           # None -> factory default
        validator: Callable[[T], None] | None = MISSING,  # MISSING -> autoselect; None -> off
) -> Key
```

- Raises `InvalidType` if `validator` is supplied and is neither callable nor `None`.

### `Key`

```python
@dataclass(eq=False, frozen=True, slots=True, kw_only=True)
class Key(Generic[T]):
    value: Any = None
    expected_type: type = Any
    use_identity: bool = True
    weakref: bool = False
    immutable: bool = False
    validator: Callable[[T], None] | None = None
```

| Member | Signature | Behavior |
| --- | --- | --- |
| `astuple` | `() -> tuple` | Structural-comparison tuple: `(type, value, expected_type, use_identity, weakref, immutable, id(validator))`. |
| `factory` | see above | Classmethod; `key_factory` is this method. |
| `__eq__` | `(other) -> bool` | Identity, or structural when `use_identity=False`. |
| `__hash__` | `() -> int` | `id`-based when `use_identity=True`, else `hash(astuple())`. |

Direct `Key(...)` construction bypasses autoselection entirely; `validator` defaults to `None`.

### `MetadataStore`

```python
@dataclass(frozen=True, slots=True, match_args=False, repr=False)
class MetadataStore(MutableMapping[Key[Any] | K, V], Generic[K, V]):
    strict: bool = True
    __hash__ = None     # unhashable
```

| Member | Signature | Behavior |
| --- | --- | --- |
| `__getitem__` | `(key) -> T \| V` | Validate key; return value. `KeyError` if absent. `InvalidType` if non-`Key` in strict mode. |
| `__setitem__` | `(key, value) -> None` | Validate key + value; route to strong/weak store. `InvalidUsage` on immutable-overwrite or non-weakref-able value under a weak key. `InvalidValue` on validator failure. |
| `__delitem__` | `(key) -> None` | Validate key; delete. `InvalidUsage` if immutable. `KeyError` if absent. |
| `__contains__` | `(key) -> bool` | True if present in the resolved store. Does **not** validate key. |
| `__iter__` | `() -> Iterator` | Strong keys, then weak keys. |
| `__len__` | `() -> int` | `len(strong) + len(weak)`. |
| `__repr__` | `() -> str` | `<MetadataStore object; strong={...}, weak=<address>>` (weak contents suppressed by CPython). |
| `keys` | `() -> KeysView` | Live view; strong then weak. |
| `values` | `() -> ValuesView` | Live view; strong then weak. |
| `items` | `() -> ItemsView` | Live view; strong then weak. |
| `get` | `(key, default=None) -> T \| V \| default` | **Does not validate `key`.** A non-`Key` is routed to the strong store and returns `default` if not found. |
| `setdefault` | `(key, default) -> T` | If absent: validate, store (runs validator only on insert). If present: return existing, no validation. |
| `pop` | `(key, default=MISSING) -> T \| V \| default` | Validate key; remove + return. `InvalidUsage` if immutable. `KeyError` if absent and no `default`. |
| `popitem` | `() -> (key, value)` | Remove + return an arbitrary pair (strong first, then weak). `KeyError` if empty. |
| `update` | `(other, /, **kwargs) -> None` | Validate-all-before-write. Rejects `MetadataStore` arg and kwargs in strict mode. |
| `unchecked_update` | `(other, /, **kwargs) -> None` | No validation, no immutability, no type checks. kwargs precedence over strong items. |
| `clear` | `() -> None` | Empty both stores. |

### Validators (`mtdt.validations`)

```python
@dataclass(slots=False)   # designed to be subclassed, not used raw
class EmbeddedValidator:
    validator: Callable[[Any], None]
    def __call__(self, value: Any) -> None: ...   # delegates to self.validator
```

| Function | Signature | Behavior |
| --- | --- | --- |
| `get_embedded_validator` | `(tp) -> Callable \| None` | Return an `EmbeddedValidator`'s callable from `Annotated[...]` metadata, else a `__metadata_key_validator__` attribute on `tp` or its origin. `None` if neither. |
| `set_instancecheck_validator` | `(tp) -> tp` | Idempotent. Installs `__metadata_key_validator__` (an `isinstance`-based validator raising `InvalidValue`) on `tp`. Usable as a decorator. No-op if already present. |
| `infer_instancecheck_validator` | `(tp) -> Callable \| None` | Embedded validator wins if present. Else tries `isinstance(None, tp)`; on success returns an `isinstance` validator, on failure returns `None`. Supports PEP 604 unions; **not** `typing.Union`/`typing.Optional`. |

### Exceptions (`mtdt.exceptions`)

```python
@dataclass(eq=False, kw_only=True)
class Invalid(Exception):
    what: str | None = None
    expected: str | Any | None = None
    got: Any | None = None
    note: str | None = None     # attached via add_note in __post_init__
    # __str__: f"expected {expected} for {what}; got {got!r}."

class InvalidType(Invalid, TypeError): ...      # bad key type, or non-callable validator arg
class InvalidValue(Invalid, RuntimeError): ...  # validator rejected the value
class InvalidUsage(Invalid): ...                # immutable mutation, non-weakref-able under weak key,
                                                 # MetadataStore passed to update(), kwargs in strict update
```

`KeyError` is also raised (as a standard mapping miss) by `__getitem__`, `pop`, and `popitem`; it is not part of the `Invalid` hierarchy.

## License

MIT.