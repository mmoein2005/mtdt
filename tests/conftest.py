import platform

import pytest
from hypothesis import HealthCheck, settings


def pytest_collection_modifyitems(config, items):
    """Auto-skip @weakref tests on PyPy."""
    if platform.python_implementation() == "PyPy":
        skip_weakref = pytest.mark.skip(reason="Weakref GC semantics differ on PyPy")
        for item in items:
            if "weakref" in item.keywords:
                item.add_marker(skip_weakref)


@pytest.fixture(scope="session", autouse=True)
def configure_hypothesis():
    settings.register_profile(
        "ci",
        deadline=None,
        max_examples=200,
        suppress_health_check=[HealthCheck.too_slow],
    )
    settings.register_profile("dev", max_examples=10)
    settings.load_profile("ci")
