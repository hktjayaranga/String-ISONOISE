"""Experiment runtime requirements and the environment recorded in pilot manifests."""

from collections.abc import Mapping
from importlib import metadata
import platform

from .exceptions import ConfigurationError

REQUIRED_SKLEARN_VERSION = "1.7.2"
ENVIRONMENT_PACKAGES = ("numpy", "scipy", "scikit-learn")


def package_version(name):
    """Keep metadata generation tolerant; scientific preflight rejects unknowns."""
    try:
        return metadata.version(name)
    except (metadata.PackageNotFoundError, OSError, ValueError):
        return None


def current_environment():
    """One collector for manifests, required-version checks and frozen comparisons."""
    return dict(
        python=platform.python_version(), **{name: package_version(name) for name in ENVIRONMENT_PACKAGES}
    )


def _require_version(environment, field, origin):
    value = environment.get(field) if isinstance(environment, Mapping) else None
    if (
        not isinstance(value, str)
        or not value.strip()
        or value != value.strip()
        or value.lower() in {"unknown", "unavailable", "none"}
    ):
        raise ConfigurationError(f"Missing or unusable {origin} environment version: {field}={value!r}")
    return value


def validate_runtime_environment():
    """Require the selected sklearn release before pilot/final scientific execution."""
    environment = current_environment()
    try:
        actual = _require_version(environment, "scikit-learn", "current")
    except ConfigurationError as exc:
        raise ConfigurationError(f"Require scikit-learn=={REQUIRED_SKLEARN_VERSION}; {exc}") from exc
    if actual != REQUIRED_SKLEARN_VERSION:
        raise ConfigurationError(
            f"Frozen String-ISONOISE experiments require scikit-learn=={REQUIRED_SKLEARN_VERSION}, "
            f"but the active environment contains scikit-learn=={actual}."
        )
    for field in ("python", *ENVIRONMENT_PACKAGES):
        _require_version(environment, field, "current")
    return environment


def validate_frozen_environment(pilot_manifest):
    """Compare exact versions only after the caller verifies the pilot manifest hash."""
    dependencies = pilot_manifest.get("dependencies")
    if not isinstance(dependencies, Mapping):
        raise ConfigurationError("Missing or unusable frozen pilot environment: dependencies")
    pilot = dict(
        python=pilot_manifest.get("python"), **{name: dependencies.get(name) for name in ENVIRONMENT_PACKAGES}
    )
    current = current_environment()
    for field in ("python", *ENVIRONMENT_PACKAGES):
        frozen_value = _require_version(pilot, field, "frozen pilot")
        current_value = _require_version(current, field, "current")
        if frozen_value != current_value:
            raise ConfigurationError(
                f"Frozen pilot environment mismatch: {field}; "
                f"pilot={frozen_value!r}, current={current_value!r}"
            )
