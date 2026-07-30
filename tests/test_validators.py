from typing import Annotated

import pytest

from mtdt.exceptions import InvalidValue
from mtdt.validations import (
    EmbeddedValidator,
    get_embedded_validator,
    infer_instancecheck_validator,
    set_instancecheck_validator,
)


def test_embedded_validator_delegates():
    calls = []

    def v(val):
        calls.append(val)

    ev = EmbeddedValidator(v)
    ev(42)
    assert calls == [42]


def test_embedded_validator_eq():
    v1 = lambda x: None
    ev1 = EmbeddedValidator(v1)
    ev2 = EmbeddedValidator(v1)
    assert ev1 == ev2


def test_get_embedded_validator_single():
    v1 = lambda x: None
    tp = Annotated[int, EmbeddedValidator(v1)]
    assert get_embedded_validator(tp) is v1


def test_get_embedded_validator_multiple():
    v1 = lambda x: None
    v2 = lambda x: None
    tp = Annotated[int, "tag", EmbeddedValidator(v1), EmbeddedValidator(v2)]
    # reversed iteration, last one wins
    assert get_embedded_validator(tp) is v2


def test_get_embedded_validator_no_embedded():
    tp = Annotated[int, "just a string"]
    assert get_embedded_validator(tp) is None


def test_get_embedded_validator_nested():
    v1 = lambda x: None
    # Python 3.11 automatically flattens nested Annotated
    tp = Annotated[Annotated[int, EmbeddedValidator(v1)], "outer"]
    assert get_embedded_validator(tp) is v1


def test_get_embedded_validator_metadata_key_attr():
    class MyClass: ...

    def v(x): ...

    MyClass.__metadata_key_validator__ = v
    assert get_embedded_validator(MyClass) is v


def test_set_instancecheck_validator_user_class():
    class MyClass: ...

    # The function modifies tp in place and returns the type itself
    returned_tp = set_instancecheck_validator(MyClass)
    assert returned_tp is MyClass

    # The validator is accessed via the attribute
    validator = MyClass.__metadata_key_validator__
    assert validator is not None
    assert (
        validator.__qualname__ == f"{MyClass.__qualname__}.__metadata_key_validator__"
    )

    # Idempotent: calling again returns the type and does not overwrite the validator
    returned_tp2 = set_instancecheck_validator(MyClass)
    assert returned_tp2 is MyClass
    assert MyClass.__metadata_key_validator__ is validator

    # Correct instance -> no-op
    validator(MyClass())

    # Wrong instance -> InvalidValue
    with pytest.raises(InvalidValue):
        validator(42)


def test_set_instancecheck_validator_builtin():
    # Cannot set attributes on built-in immutable types
    with pytest.raises(TypeError):
        set_instancecheck_validator(int)


def test_instancecheck_validator_plain_type():
    # isinstance(None, int) doesn't raise, so it returns a validator
    validator = infer_instancecheck_validator(int)
    assert validator is not None
    validator(42)  # Should not raise

    validator_str = infer_instancecheck_validator(str)
    assert validator_str is not None
    validator_str("hello")  # Should not raise

    with pytest.raises(InvalidValue):
        validator("string")


def test_instancecheck_validator_union_type():
    # isinstance(None, int | str) doesn't raise, so it returns a validator
    validator = infer_instancecheck_validator(int | str)
    assert validator is not None
    validator(42)
    validator("str")

    with pytest.raises(InvalidValue):
        validator(3.14)


def test_instancecheck_validator_parameterized_generic():
    tp = list[int]
    # isinstance(None, list[int]) raises TypeError, so it returns None
    assert infer_instancecheck_validator(tp) is None


def test_instancecheck_validator_parameterized_union():
    tp = int | list[int]
    # isinstance(None, int | list[int]) raises TypeError, so it returns None
    assert infer_instancecheck_validator(tp) is None
