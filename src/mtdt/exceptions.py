"""
Custom exception hierarchy for metadata validation and type checking failures.

Provides `Invalid` as the base dataclass-based exception, along with specific
subclasses like `InvalidType`, `InvalidValue`, and `InvalidUsage` to distinguish
between different kinds of validation or usage errors.
"""

from dataclasses import dataclass
from typing import Any

__all__ = (
    "Invalid",
    "InvalidType",
    "InvalidUsage",
    "InvalidValue",
)


@dataclass(eq=False, kw_only=True)
class Invalid(Exception):
    """Raised when a value fails to pass validation.

    Attributes:
        what: Human-readable name of the entity being validated.
        expected: Description of what was expected.
        got: The offending value.
        note: Optional additional context or hint appended to the exception
            via `add_note` for improved tracebacks.
    """

    what: str | None = None
    expected: str | Any | None = None
    got: Any | None = None
    note: str | None = None

    def __post_init__(self):
        super().__init__(self.what, self.expected, self.got, self.note)
        if self.note is not None:
            self.add_note(self.note)

    def __reduce__(self):
        return (
            self.__class__,
            (),  # no positional args
            {
                "what": self.what,
                "expected": self.expected,
                "got": self.got,
                "note": self.note,
            },
        )

    def __str__(self) -> str:
        return f"expected {self.expected} for {self.what}; got {self.got!r}."


class InvalidValue(Invalid, RuntimeError):
    """Raised when a value fails a validation check.

    Subclasses both `Invalid` and `RuntimeError` so it can be caught by
    standard type error handlers or validation error handlers.
    """


class InvalidUsage(Invalid):
    """Raised when a function or class is used incorrectly."""


class InvalidType(Invalid, TypeError):
    """Raised when a value or key fails a type check.

    Subclasses both `Invalid` and `TypeError` so it can be caught by
    standard type error handlers or validation error handlers.
    """
