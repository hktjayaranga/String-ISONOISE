"""Source-only Stage C2 V3 binding audit; never imports or runs fixtures."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "tools/full_rq1_stage_c2_v3"
PREP = ROOT / "assessments/full-rq1-stage-c2-execution-preparation-v3-20261108"
SNAPSHOT = Path(__file__).resolve().parent / "prior_v3_pending"
V3_VERIFIER = "tools.full_rq1_stage_c2_v3.verifier"
V2_MODULE = "tools.full_rq1_stage_c2_v2"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode()).hexdigest()


def verifier_dispatch(source: str) -> str:
    tree = ast.parse(source)
    calls = [node for node in ast.walk(tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and isinstance(node.func.value, ast.Name)
             and node.func.value.id == "subprocess" and node.func.attr == "run"]
    if len(calls) != 1 or not calls[0].args or not isinstance(calls[0].args[0], ast.List):
        raise ValueError("V3 bootstrap must have one explicit verifier subprocess argv")
    argv = calls[0].args[0].elts
    if len(argv) < 3 or not isinstance(argv[2], ast.Constant) or argv[2].value != V3_VERIFIER:
        raise ValueError("V3 bootstrap must dispatch to the V3 independent verifier")
    return argv[2].value


def main() -> None:
    inventory_path = PREP / "STAGE_C2_IMPLEMENTATION_SHA256_INVENTORY_v3.json"
    manifest_path = PREP / "STAGE_C2_DISPOSABLE_MANIFEST_PENDING_v3.json"
    policy_path = PREP / "STAGE_C2_PROPOSED_RESOURCE_POLICY_v3.json"
    approval_path = PREP / "STAGE_C2_RESEARCHER_APPROVAL_PENDING_v3.json"
    inventory = json.loads(inventory_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    approval = json.loads(approval_path.read_text())
    files = inventory["fixture_files"]
    assert set(files) == {"__init__.py", "contract.py", "controller.py", "host_bootstrap.py",
                          "negative_checks.py", "probe_child.py", "verifier.py"}
    for name, expected in files.items():
        path = PACKAGE / name
        source = path.read_text()
        ast.parse(source, filename=str(path))
        assert V2_MODULE not in source, f"Legacy V2 module reference in {name}"
        assert digest(path) == expected == manifest["implementation_sha256"][name], name
    assert verifier_dispatch((PACKAGE / "host_bootstrap.py").read_text()) == V3_VERIFIER
    try:
        verifier_dispatch((PACKAGE / "host_bootstrap.py").read_text().replace(V3_VERIFIER,
                                                                              V2_MODULE + ".verifier"))
    except ValueError:
        pass
    else:
        raise AssertionError("Regression check did not reject the V2 verifier")

    # These are source-structure checks. They do not claim runtime containment success.
    bootstrap = ast.parse((PACKAGE / "host_bootstrap.py").read_text())
    imports = {(node.module, node.level) for node in ast.walk(bootstrap)
               if isinstance(node, ast.ImportFrom)}
    assert (None, 1) in imports and ("contract", 1) in imports
    assert any(isinstance(node, ast.ImportFrom) and node.module is None and node.level == 1
               and any(alias.name == "controller" for alias in node.names)
               for node in ast.walk(bootstrap))
    verifier = (PACKAGE / "verifier.py").read_text()
    for required in ("def _verify_memory_probe(", '"oom", "oom_kill"',
                     '"memory.swap.max"', '"memory.swap.peak"',
                     '"memory.events.local"', '"cgroup.procs"',
                     '"file_inventory.json"', '"Raw evidence path/hash mismatch"'):
        assert required in verifier, f"V3 verifier missing structural check: {required}"
    assert canonical_digest(files) == inventory["implementation_list_sha256"]
    assert digest(policy_path) == inventory["resource_policy_sha256"] == manifest["resource_policy_sha256"]
    assert digest(manifest_path) == inventory["pending_manifest_sha256"] == approval["manifest_sha256"]
    assert digest(approval_path) == inventory["pending_approval_template_sha256"]
    assert manifest["campaign"] == approval["campaign"] == "FULL_RQ1_STAGE_C2_DISPOSABLE_V3"
    assert manifest["attempt_id"] == "attempt-c2-003"
    assert manifest["implementation_version"] == inventory["implementation_version"]
    assert f'VERSION = "{manifest["implementation_version"]}"' in (PACKAGE / "__init__.py").read_text()
    assert f'manifest.get("implementation_version") == "{manifest["implementation_version"]}"' in (PACKAGE / "contract.py").read_text()
    assert approval["status"] == "PENDING_RESEARCHER_APPROVAL"
    assert all(approval[k] is None for k in ("researcher_name", "review_date", "confirmation"))
    assert not Path(manifest["output_path"]).exists(), "Create-only attempt namespace already exists"
    assert not Path(manifest["output_path"]).parent.exists(), "Create-only V3 campaign namespace already exists"
    prior_inventory = SNAPSHOT / "full-rq1-stage-c2-execution-preparation-v3-20261108/STAGE_C2_IMPLEMENTATION_SHA256_INVENTORY_v3.json"
    old = json.loads(prior_inventory.read_text())
    for name, expected in old["fixture_files"].items():
        assert digest(SNAPSHOT / "full_rq1_stage_c2_v3" / name) == expected, name
    assert old["implementation_list_sha256"] == "4555e05ba7d15d8d1ea0b2e6556a4802c9ea5207ea9a147f857a558c83f6c373"
    print(json.dumps({"status": "PASS_STATIC_ONLY", "v3_verifier": V3_VERIFIER,
                      "v2_reference_rejection": "PASS", "v3_source_count": len(files),
                      "implementation_list_sha256": inventory["implementation_list_sha256"],
                      "manifest_sha256": digest(manifest_path),
                      "resource_policy_sha256": digest(policy_path),
                      "attempt_output_absent": True}, sort_keys=True))


if __name__ == "__main__":
    main()
