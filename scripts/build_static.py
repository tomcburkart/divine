"""Build the static website (static mode: one phone hosts, the others pair by QR code).

    cd web && npm ci && npm run build && cd ..
    uv run python scripts/build_static.py            # -> site/
    uv run python -m http.server -d site 8080        # try it at http://localhost:8080

The host phone runs the Python package under Pyodide, so the site ships:

- the page and its compiled client (``src/divine/web/``), plus the QR libraries
- Pyodide's core files (only those; no extra Python packages are needed)
- ``divine.zip``: the ``divine`` package without the web client, CLI and FastAPI app. The
  theme pictures inside are zero-byte stubs with the same names: the scenario loader only
  checks that they exist, and the real pictures are served once, from ``assets/``.
- ``scenario.json``: what the page needs before it connects (``hub.scenario_info``)

Standard library only; run it with the project's environment so ``divine`` imports.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

from divine.scenarios import SCENARIOS
from divine.server.hub import scenario_info

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "divine"
WEB = PACKAGE / "web"
NODE_MODULES = ROOT / "web" / "node_modules"

# Left out of divine.zip: the browser doesn't need them, and app.py would import FastAPI.
EXCLUDE = {"web", "cli", "server/app.py"}
PYODIDE_FILES = (
    "pyodide.mjs", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json",
)
VENDOR = {  # served path under static/vendor/ -> file in node_modules
    "jsQR.js": "jsqr/dist/jsQR.js",
    "qrcode.mjs": "qrcode-generator/dist/qrcode.mjs",
}
LICENSES = {
    "divine-LICENSE.txt": ROOT / "LICENSE",
    "divine-LICENSE-CONTENT.txt": ROOT / "LICENSE-CONTENT",
    "THIRD-PARTY-NOTICES.md": ROOT / "web" / "THIRD-PARTY-NOTICES.md",
    "jsQR-LICENSE.txt": NODE_MODULES / "jsqr" / "LICENSE",
}
ZIP_TIME = (2020, 1, 1, 0, 0, 0)  # fixed, so the same sources give the same zip


def asset_dirs() -> set[Path]:
    return {Path(s.asset_dir).resolve() for s in SCENARIOS.values() if s.asset_dir}


def package_zip(out: Path) -> None:
    stubs = asset_dirs()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(PACKAGE.rglob("*")):
            rel = path.relative_to(PACKAGE)
            if not path.is_file() or "__pycache__" in rel.parts or path.suffix == ".pyc":
                continue
            if rel.parts[0] in EXCLUDE or rel.as_posix() in EXCLUDE:
                continue
            stub = any(path.resolve().is_relative_to(d) for d in stubs)
            info = zipfile.ZipInfo(f"divine/{rel.as_posix()}", ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, b"" if stub else path.read_bytes())


def copy(src: Path, dst: Path) -> None:
    if not src.is_file():
        sys.exit(f"missing {src}: run `cd web && npm ci && npm run build` first")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def build(out: Path, scenario_id: str, vendor: bool = True) -> None:
    scenario = SCENARIOS.get(scenario_id)
    if scenario is None:
        sys.exit(f"no scenario {scenario_id!r}; bundled: {sorted(SCENARIOS)}")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    copy(WEB / "index.html", out / "index.html")
    for js in sorted((WEB / "static").glob("*.js")):
        copy(js, out / "static" / js.name)
    if scenario.asset_dir:
        shutil.copytree(scenario.asset_dir, out / "assets")
    package_zip(out / "divine.zip")
    info = scenario_info(scenario, "static")
    (out / "scenario.json").write_text(json.dumps(info, indent=2) + "\n")
    (out / ".nojekyll").write_text("")  # serve the folder as it is on GitHub Pages

    if vendor:
        for name in PYODIDE_FILES:
            copy(NODE_MODULES / "pyodide" / name, out / "pyodide" / name)
        for name, src in VENDOR.items():
            copy(NODE_MODULES / src, out / "static" / "vendor" / name)
    for name, src in LICENSES.items():
        if vendor or not src.is_relative_to(NODE_MODULES):
            copy(src, out / "licenses" / name)


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "site", help="output folder (replaced)")
    ap.add_argument("--scenario", default="exile", help="bundled theme id (default: exile)")
    ap.add_argument(
        "--skip-vendor", action="store_true",
        help="leave out Pyodide and the QR libraries (for tests without node_modules)",
    )
    a = ap.parse_args()
    build(a.out, a.scenario, vendor=not a.skip_vendor)
    size = sum(f.stat().st_size for f in a.out.rglob("*") if f.is_file())
    print(f"Static site in {a.out} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
