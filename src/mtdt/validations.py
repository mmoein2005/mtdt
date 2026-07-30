"""
Utilities for inferring and embedding validators into `Key` objects.

Provides functions to extract validators from `Annotated` types, attach
`isinstance`-based validators directly to classes, and infer appropriate
validators for use with `Key.factory`.
"""

from collections.abc import Callable
from dataclasses import dataclass
from types import UnionType
from typing import (
    Annotated,
    Any,
    TypeVar,
    get_origin,
)

from .exceptions import InvalidValue

T = TypeVar("T")


__all__ = (
    "EmbeddedValidator",
    "get_embedded_validator",
    "infer_instancecheck_validator",
    "set_instancecheck_validator",
)


@dataclass(slots=False)  # this class is there to be extended, not to be used raw
class EmbeddedValidator:
    """Marker wrapping a validator callable found inside `Annotated[...]`.

    When `infer_validator` unwraps an `Annotated` type, an instance of
    this class in the metadata overrides any other inference and supplies
    the validator directly.

    Attributes:
        validator: The validator callable.
    """

    validator: Callable[[Any], None]

    def __call__(self, value: Any) -> None:
        self.validator(value)


def get_embedded_validator(tp: type[T]) -> Callable[[T], None] | None:
    """Retrieve an embedded validator from an `Annotated` type or type attribute.

    Checks for an `EmbeddedValidator` in the metadata of an `Annotated` type.
    If not found, falls back to checking for a `__metadata_key_validator__`
    attribute on the type itself or its origin type.

    Args:
        tp: The type to inspect for an embedded validator.

    Returns:
        The validator callable if found, otherwise `None`.
    """
    origin = get_origin(tp)

    if origin is Annotated:
        metadata = tp.__metadata__  # type: ignore

        if metadata is not None:
            for i in reversed(metadata):
                if isinstance(i, EmbeddedValidator):
                    return i.validator

    if hasattr(tp, "__metadata_key_validator__"):
        return tp.__metadata_key_validator__

    if hasattr(origin, "__metadata_key_validator__"):
        return origin.__metadata_key_validator__

    return None


def set_instancecheck_validator(tp: type[T]) -> type[T]:
    """Set the `__metadata_key_validator__` attribute on `tp` to a validator
    that uses `isinstance` to check values.
    """
    if hasattr(tp, "__metadata_key_validator__"):
        return tp

    def validator(value: T) -> None:
        if not isinstance(value, tp):
            raise InvalidValue(what="metadata key type", expected=tp, got=value)

    validator.__qualname__ = f"{tp.__qualname__}.__metadata_key_validator__"
    tp.__metadata_key_validator__ = validator

    return tp


def infer_instancecheck_validator(tp: type[T]) -> Callable[[T], None] | None:
    """Return a validator that uses `isinstance` to check values, if possible.

    First checks for an embedded validator. If none is found, it attempts
    `isinstance(None, type)` to verify the type supports runtime instance
    checks without raising exceptions (preventing `typing` generics from
    breaking validation). Supports PEP 604 Unions (`X | Y`), but does not
    support `typing.Union` or `typing.Optional`.

    Args:
        tp: The type to generate a validator for.

    Returns:
        A callable validator that raises `InvalidValue` on type mismatch,
        or `None` if the type cannot be safely used with `isinstance`.
    """
    embedded = get_embedded_validator(tp)

    if embedded is not None:
        return embedded

    class_info = tp.__args__ if isinstance(tp, UnionType) else tp

    try:
        isinstance(None, class_info)

    except Exception:
        return None

    else:

        def validator(value: T) -> None:
            if not isinstance(value, class_info):
                raise InvalidValue(
                    what="metadata key type", expected=f"an instance of {tp}", got=value
                )

        return validator
