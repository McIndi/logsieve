"""Write the CycloneDX 1.6 SBOM for LogSieve.

    python tools/make_sbom.py <output file>

The application is the one component of type "application". It has no
runtime dependencies, so it lists no required components. Test-only tools
appear with scope "excluded" so a reader can see they are not shipped.
The output is reproducible: no timestamp or random serial number.
"""
from __future__ import annotations

import hashlib
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_licenses  # noqa: E402


def licences(dep: dict) -> list[dict]:
    return [{"expression": x} if " " in x else {"license": {"id": x}} for x in dep["licenses"]]


def build(root: Path = ROOT, version: str = "unreleased") -> dict:
    manifest = json.loads((root / "sbom" / "dependencies.json").read_text(encoding="utf-8"))
    files = [
        {"type": "file", "name": p.relative_to(root).as_posix(),
         "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(p.read_bytes()).hexdigest()}]}
        for p in check_licenses.shipped_files(root)
    ]
    components = []
    for dep in manifest["runtime"]:
        components.append({"type": "library", "bom-ref": dep["purl"], "name": dep["name"],
                           "version": dep["version"], "purl": dep["purl"],
                           "scope": "required", "licenses": licences(dep)})
    for dep in manifest["test_only"]:
        components.append({"type": "library", "bom-ref": dep["purl"], "name": dep["name"],
                           "version": dep["version"], "purl": dep["purl"],
                           "scope": "excluded", "licenses": licences(dep),
                           "properties": [{"name": "logsieve:role", "value": "test-only, not shipped"}]})
    app_ref = "logsieve"
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/McIndi/logsieve/" + version)),
        "version": 1,
        "metadata": {
            "component": {"type": "application", "bom-ref": app_ref, "name": "logsieve",
                          "version": version, "licenses": [{"license": {"id": "MIT"}}],
                          "components": files},
        },
        "components": components,
        "dependencies": [{"ref": app_ref, "dependsOn": [d["purl"] for d in manifest["runtime"]]}]
                        + [{"ref": d["purl"], "dependsOn": []} for d in manifest["runtime"] + manifest["test_only"]],
    }


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not 1 <= len(argv) <= 2:
        print(__doc__)
        return 2
    version = argv[1] if len(argv) == 2 else "unreleased"
    Path(argv[0]).write_text(json.dumps(build(ROOT, version), indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
