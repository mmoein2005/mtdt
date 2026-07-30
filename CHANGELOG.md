
# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.1] - 2026-07-29

## Fixed
- **Critical Validator Inference Bug**: Fixed inverted logic in `infer_instancecheck_validator` (`src/mtdt/validations.py`). Previously, plain types that safely support `isinstance` (like `int` or `str`) were silently returning None (skipping validation), while unsafe parameterized generics (like `list[int]`) were receiving validators that raised `TypeError` on every call. The branches have been swapped to match the documented intent, and the test suite has been updated to enforce the correct behavior.

### Added
- **Missing Mapping Methods:** Implemented `pop`, `popitem`, and `clear` methods for `MetadataStore` to fully satisfy the `MutableMapping` interface.
- **Documentation:** Added comprehensive module-level docstrings across `core.py`, `exceptions.py`, `validations.py`, and `__init__.py`.
- **Docstrings:** Updated the `Invalid` exception docstring to document the new `note` attribute. Added missing docstrings for `get_embedded_validator` and polished the docstring for `infer_instancecheck_validator`.
- **Tests:** Added test coverage for `pop`, `popitem`, and `clear` in `tests/test_store_methods.py`, ensuring both strong and weak routing behaviors are verified.

### Changed
- **Public API:** Updated `src/mtdt/__init__.py` to explicitly export the exception hierarchy (`Invalid`, `InvalidType`, `InvalidUsage`, `InvalidValue`) alongside the core classes.
- **Tests:** moved `test_store_basic.py` to `test_store_methods.py` to better reflect non-dunder methods.
