#!/usr/bin/env python3
"""Write docs/license-inventory.md from installed package metadata and the npm lockfile.

    python scripts/license_inventory.py API_VENV AI_VENV    (two virtual environments)

API_VENV holds requirements-dev.txt; AI_VENV also holds requirements-ai.txt.
The licences are what each package declares about itself; nothing here is legal advice.
"""

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROBE = """
import importlib.metadata as md, json
out = []
for d in md.distributions():
    m = d.metadata
    text = m.get("License-Expression") or ""
    if not text:
        found = [c.split(" :: ")[-1] for c in m.get_all("Classifier", []) if c.startswith("License ::")]
        text = ", ".join(c for c in found if c != "OSI Approved")
    if not text:
        text = (m.get("License") or "").strip().split("\\n")[0][:60]
    out.append([m["Name"], d.version, text or "not declared"])
print(json.dumps(sorted(out, key=lambda r: r[0].lower())))
"""

# Matched against the declared licence text. Order matters.
REVIEW = re.compile(r"AGPL|GPL|LGPL|MPL|Mozilla|SSPL|Proprietary|LicenseRef|NVIDIA|not declared|CC-BY", re.I)


# Packages whose metadata omits a licence that their own files state.
CHECKED = {("webgl-constants", "1.1.1"): "MIT (from the package's LICENSE file)"}


def python_packages(venv):
    done = subprocess.run(
        [str(Path(venv) / "bin/python"), "-I", "-c", PROBE], capture_output=True, text=True, check=True
    )
    return [r for r in json.loads(done.stdout) if r[0] != "pip"]


def npm_packages():
    lock = json.loads((ROOT / "frontend/package-lock.json").read_text())["packages"]
    rows = {}
    for path, info in lock.items():
        if path:
            name = path.split("node_modules/")[-1]
            key = (name, info.get("version", ""))
            runtime = not info.get("dev") or rows.get(key, ["", "", "", False])[3]
            rows[key] = [*key, info.get("license") or CHECKED.get(key, "not declared"), runtime]
    return sorted(rows.values())


def table(rows):
    lines = ["| Package | Version | Declared licence |", "|---|---|---|"]
    lines += [f"| {n} | {v} | {l.replace('|', '/')} |" for n, v, l, *_ in rows]
    return "\n".join(lines)


def main():
    api = python_packages(sys.argv[1])
    api_names = {r[0].lower() for r in api}
    ai = [r for r in python_packages(sys.argv[2]) if r[0].lower() not in api_names]
    npm = npm_packages()
    groups = [
        ("API and file worker (Python, includes test tools)", api),
        ("Added by the AI worker (Python)", ai),
        ("Frontend shipped to browsers (npm)", [r for r in npm if r[3]]),
        ("Frontend build and test tools only (npm)", [r for r in npm if not r[3]]),
    ]
    out = [
        "# Licence inventory (generated)",
        "",
        f"Generated {date.today()} by `scripts/license_inventory.py`. Licences are as declared in "
        "package metadata and have not been legally reviewed. Models, datasets, system packages "
        "and Docker images are covered in [licenses.md](licenses.md).",
        "",
        "## Needs a look before commercial use",
        "",
        "Every package whose declared licence is not plainly permissive:",
        "",
        table([r for _, rows in groups for r in rows if REVIEW.search(r[2])]),
    ]
    for title, rows in groups:
        out += ["", f"## {title}: {len(rows)}", "", table(rows)]
    (ROOT / "docs/license-inventory.md").write_text("\n".join(out) + "\n")
    print(f"{sum(len(r) for _, r in groups)} packages written")


if __name__ == "__main__":
    main()
