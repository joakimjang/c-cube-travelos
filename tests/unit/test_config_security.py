from __future__ import annotations

import pytest

from backend.core.config import Settings

pytestmark = pytest.mark.unit


def test_local_env_allows_debug_and_default_secret() -> None:
    Settings(env="local", debug=True)


def test_unrecognized_env_rejects_debug() -> None:
    with pytest.raises(ValueError, match="CCUBE_DEBUG"):
        Settings(env="staging", debug=True, jwt_secret="x" * 40)


def test_unrecognized_env_rejects_default_jwt_secret() -> None:
    with pytest.raises(ValueError, match="CCUBE_JWT_SECRET"):
        Settings(env="staging", debug=False)


def test_production_env_passes_with_strong_secret_and_debug_off() -> None:
    Settings(env="production", debug=False, jwt_secret="x" * 40)
