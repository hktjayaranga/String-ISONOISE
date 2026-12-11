"""Disposable-directory tests of final-only create-only publication."""
import os
from pathlib import Path

import pytest

from string_isonoise.exceptions import ConfigurationError
from tools.stage5.revised_final_output_store import (
    APPROVED_RELATIVE_OUTPUT, FinalOutputStore, fd_path, require_handoff,
)


@pytest.fixture
def paths(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    return root, root / APPROVED_RELATIVE_OUTPUT


def test_anchored_create_only_publication_and_handoff(paths):
    root, output = paths
    with FinalOutputStore(root, output, create=True) as store:
        name, fd = store.create_stage("unit-a")
        try:
            assert require_handoff(store.raw_fd, fd, output, "unit-a") == fd_path(fd)
            with (fd_path(fd) / "receipt.json").open("xb") as stream:
                stream.write(b"synthetic receipt")
            store.publish(name, fd, "unit-a")
            assert (output / "raw" / "unit-a" / "receipt.json").read_bytes() == b"synthetic receipt"
            with pytest.raises(ConfigurationError):
                store.create_stage("unit-a")
            opened = store.open_existing("unit-a")
            assert opened is not None
            os.close(opened)
        finally:
            os.close(fd)


def test_child_rejects_parent_directory_or_stage_identity_mismatch(paths, tmp_path):
    root, output = paths
    other_root = tmp_path / "other-repo"
    other_root.mkdir()
    with FinalOutputStore(root, output, create=True) as store, \
         FinalOutputStore(other_root, other_root / APPROVED_RELATIVE_OUTPUT, create=True) as other:
        name, stage_fd = store.create_stage("unit-a")
        other_name, other_stage_fd = other.create_stage("unit-a")
        try:
            with pytest.raises(ConfigurationError, match="raw directory identity differs"):
                require_handoff(other.raw_fd, stage_fd, output, "unit-a")
            with pytest.raises(ConfigurationError, match="staging identity differs"):
                require_handoff(store.raw_fd, other_stage_fd, output, "unit-a")
            assert name == other_name
        finally:
            os.close(stage_fd)
            os.close(other_stage_fd)


@pytest.mark.parametrize("component", ["namespace", "raw", "ancestor"])
def test_symlinked_output_component_rejected_without_external_write(paths, tmp_path, component):
    root, output = paths
    external = tmp_path / "external"
    external.mkdir()
    if component == "namespace":
        output.parent.mkdir(parents=True)
        output.symlink_to(external, target_is_directory=True)
    elif component == "raw":
        output.mkdir(parents=True)
        (output / "raw").symlink_to(external, target_is_directory=True)
    else:
        (root / "results").mkdir()
        (root / "results" / "stage5").symlink_to(external, target_is_directory=True)
    with pytest.raises((ConfigurationError, OSError)):
        with FinalOutputStore(root, output, create=True):
            pytest.fail("Symlinked namespace opened")
    assert list(external.iterdir()) == []


def test_staging_and_destination_symlinks_rejected(paths, tmp_path):
    root, output = paths
    external = tmp_path / "external"
    external.mkdir()
    with FinalOutputStore(root, output, create=True) as store:
        raw = output / "raw"
        (raw / ".unit-a.stage").symlink_to(external, target_is_directory=True)
        with pytest.raises(ConfigurationError):
            store.create_stage("unit-a")
        (raw / ".unit-a.stage").unlink()
        (raw / "unit-a").symlink_to(external, target_is_directory=True)
        with pytest.raises(ConfigurationError):
            store.create_stage("unit-a")
    assert list(external.iterdir()) == []


def test_parent_path_swap_rejected_before_stage_write(paths, tmp_path):
    root, output = paths
    displaced = tmp_path / "displaced"
    with FinalOutputStore(root, output, create=True) as store:
        (output / "raw").rename(displaced)
        (output / "raw").symlink_to(tmp_path, target_is_directory=True)
        with pytest.raises(ConfigurationError):
            store.create_stage("unit-a")
        assert list(displaced.iterdir()) == []


def test_stage_swap_rejected_before_publication_and_preserved(paths):
    root, output = paths
    with FinalOutputStore(root, output, create=True) as store:
        name, fd = store.create_stage("unit-a")
        try:
            moved = output / "raw" / ".preserved-interrupted-stage"
            (output / "raw" / name).rename(moved)
            (output / "raw" / name).mkdir()
            with pytest.raises(ConfigurationError):
                store.publish(name, fd, "unit-a")
            assert moved.exists() and not (output / "raw" / "unit-a").exists()
        finally:
            os.close(fd)


def test_partial_and_concurrent_attempts_cannot_replace_each_other(paths):
    root, output = paths
    with FinalOutputStore(root, output, create=True) as store:
        _, fd = store.create_stage("unit-a")
        try:
            with pytest.raises(ConfigurationError):
                store.create_stage("unit-a")
        finally:
            os.close(fd)
    with FinalOutputStore(root, output, create=True) as store:
        with pytest.raises(ConfigurationError):
            store.create_stage("unit-a")
    assert (output / "raw" / ".unit-a.stage").exists()


def test_unapproved_output_path_rejected(paths):
    root, _ = paths
    with pytest.raises(ConfigurationError):
        FinalOutputStore(root, root / "results/stage5/other-output")
    with pytest.raises(ConfigurationError):
        FinalOutputStore(root, root.parent / "external")
