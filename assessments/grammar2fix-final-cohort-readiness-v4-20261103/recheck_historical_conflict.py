#!/usr/bin/env python3
"""Independent source/input recheck of the frozen mixed-input dispute."""
import hashlib
import json
from pathlib import Path
import re

OUT = Path(__file__).resolve().parent
SID = "118-A-bug-18103516-18103560"
folder = Path("/home/thilina-jayaranga/Documents/codeflaws") / SID
paths = [folder / "118-A-18103516.c", folder / "118-A-18103560.c"]
sources = []
for path in paths:
    text = path.read_text()
    stripped = re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", "", text)
    after_scan = re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", "", text.split('scanf("%d", &a);', 1)[1])
    assert 'scanf("%d", &a)' in text and re.search(r'scanf\("%s",\s*&c\)', text)
    sources.append({"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "active_integer_scan": True, "active_string_scan": True,
                    "integer_variable_a_occurrences_outside_literals": len(re.findall(r"\ba\b", stripped)),
                    "a_used_after_integer_scan": bool(re.search(r"\ba\b", after_scan))})
inputs = sorted(p for p in folder.iterdir() if p.is_file() and "input-" in p.name)
numeric = [str(p) for p in inputs if re.match(rb"[+-]?\d", p.read_bytes().lstrip())]
body = {"subject_identifier": SID, "source_rechecks": sources,
        "original_input_count": len(inputs), "numeric_prefix_input_paths": numeric,
        "paper_section": "Grammar2Fix ISSTA 2022 Section 4.2; excluded programs taking mixed strings and numbers",
        "paper_url": "https://mboehme.github.io/paper/ISSTA22.pdf",
        "old_campaign_status": "BLOCKED_PENDING_RESEARCHER_DECISION",
        "v4_cohort_membership": False,
        "interpretation_conflict": "Active source-level integer scan versus no numeric token consumed on original string-only suite."}
assert len(inputs) == 57 and not numeric and all(not x["a_used_after_integer_scan"] for x in sources)
target = OUT / "historical_mixed_input_independent_recheck.json"
assert not target.exists()
target.write_text(json.dumps(body, indent=2) + "\n")
print(len(inputs), len(numeric), [x["sha256"] for x in sources])
