"""No package installation: all mismatch paths use a mocked version collector."""

from pathlib import Path

import pytest

from string_isonoise import runtime_environment as runtime
from string_isonoise.exceptions import ConfigurationError

ENVIRONMENT = {"python": "3.13.9", "numpy": "2.3.5", "scipy": "1.16.3", "scikit-learn": "1.7.2"}


def test_required_version_matches_dependency_pins():
    root = Path(__file__).resolve().parents[2]
    assert runtime.REQUIRED_SKLEARN_VERSION == "1.7.2"
    for name in ("pyproject.toml", "requirements.txt"):
        assert f"scikit-learn=={runtime.REQUIRED_SKLEARN_VERSION}" in (root / name).read_text()


def test_shared_collector(monkeypatch):
    seen = []
    monkeypatch.setattr(runtime.platform, "python_version", lambda: ENVIRONMENT["python"])

    def version(name):
        seen.append(name)
        return ENVIRONMENT[name]

    monkeypatch.setattr(runtime.metadata, "version", version)
    assert runtime.current_environment() == ENVIRONMENT
    assert seen == ["numpy", "scipy", "scikit-learn"]


@pytest.mark.parametrize("error", [runtime.metadata.PackageNotFoundError("missing"), OSError("unreadable")])
def test_unreadable_package_metadata_fails_preflight(monkeypatch, error):
    def unreadable(name):
        raise error

    monkeypatch.setattr(runtime.metadata, "version", unreadable)
    assert runtime.current_environment()["scikit-learn"] is None
    with pytest.raises(ConfigurationError, match="scikit-learn"):
        runtime.validate_runtime_environment()


@pytest.mark.parametrize("value", ["1.8.0", "1.7.1", "1.7.2.post1", "1.7.2+local"])
def test_runtime_requires_exact_sklearn(monkeypatch, value):
    monkeypatch.setattr(runtime, "current_environment", lambda: ENVIRONMENT | {"scikit-learn": value})
    with pytest.raises(ConfigurationError) as caught:
        runtime.validate_runtime_environment()
    assert "1.7.2" in str(caught.value) and value in str(caught.value)


def test_runtime_accepts_exact_version(monkeypatch):
    monkeypatch.setattr(runtime, "current_environment", lambda: dict(ENVIRONMENT))
    assert runtime.validate_runtime_environment() == ENVIRONMENT


@pytest.mark.parametrize("field", ENVIRONMENT)
@pytest.mark.parametrize("value", [None, "", " ", 123, "unknown"])
def test_runtime_rejects_unknown_versions(monkeypatch, field, value):
    monkeypatch.setattr(runtime, "current_environment", lambda: ENVIRONMENT | {field: value})
    with pytest.raises(ConfigurationError, match=field):
        runtime.validate_runtime_environment()
