"""
mtdt: Type-safe metadata mappings.

A robust, type-safe mapping-like structure for arbitrary metadata annotations.
It provides `MetadataStore` and `Key` classes, allowing for strict runtime
validation, weak referencing, and immutability controls on metadata keys.
"""

from .core import Key, MetadataStore, key, key_factory
from .validations import (
    EmbeddedValidator,
    get_embedded_validator,
    infer_instancecheck_validator,
    set_instancecheck_validator,
)

__all__ = (
    "EmbeddedValidator",
    "Key",
    "MetadataStore",
    "get_embedded_validator",
    "infer_instancecheck_validator",
    "key",
    "key_factory",
    "set_instancecheck_validator",
)
