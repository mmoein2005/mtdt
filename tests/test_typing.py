import os
import shutil
import subprocess
import textwrap

import pytest


@pytest.mark.typing
def test_pyrefly_overloads(tmp_path):
    if not shutil.which("pyrefly"):
        pytest.skip("pyrefly not installed")

    typing_file = tmp_path / "test_overloads.pyi"
    code = textwrap.dedent("""
        from typing import Any, Union
        from mtdt.core import Key, MetadataStore

        def check_key_int() -> int:
            store: MetadataStore[Any, Any] = MetadataStore()
            k: Key[int] = Key(expected_type=int)
            store[k] = 42
            return store[k]

        def check_key_str() -> str:
            store: MetadataStore[Any, Any] = MetadataStore()
            k: Key[str] = Key(expected_type=str)
            store[k] = "hello"
            return store[k]

        def check_get_overload() -> Union[int, str]:
            store: MetadataStore[Any, Any] = MetadataStore()
            k: Key[int] = Key(expected_type=int)
            # default is str, return type should be Union[int, str]
            return store.get(k, "default")

        def check_strict_false_mapping() -> int:
            store: MetadataStore[str, int] = MetadataStore(strict=False)
            store["my_key"] = 100
            return store["my_key"]
    """)

    typing_file.write_text(code)

    # Run pyrefly from the project root so it picks up pyproject.toml config
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = subprocess.run(
        ["pyrefly", "check", str(typing_file)],
        cwd=project_root,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, (
        f"Pyrefly failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
