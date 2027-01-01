"""The static website build (scripts/build_static.py), without Pyodide and the QR libraries."""

import dataclasses
import json
import subprocess
import sys
import zipfile
from pathlib import Path

from divine.scenarios import SCENARIOS
from divine.server.hub import scenario_info

ROOT = Path(__file__).resolve().parents[1]

DUMP = """
import dataclasses, json, sys
sys.path.insert(0, sys.argv[1])
import divine
from divine.scenarios import SCENARIOS
assert divine.__file__.startswith(sys.argv[1]), divine.__file__
print(json.dumps({k: {**dataclasses.asdict(s), "asset_dir": None} for k, s in SCENARIOS.items()}))
"""


def test_static_build(tmp_path: Path):
    out = tmp_path / "site"
    script = ROOT / "scripts" / "build_static.py"
    subprocess.run([sys.executable, script, "--out", out, "--skip-vendor"], check=True)

    assert (out / "index.html").is_file() and (out / ".nojekyll").is_file()
    assert {p.name for p in (out / "static").glob("*.js")} >= {"main.js", "host.js", "codec.js"}
    assert (out / "assets" / "events" / "storm.webp").stat().st_size > 0
    info = json.loads((out / "scenario.json").read_text())
    assert info == scenario_info(SCENARIOS["exile"], "static")

    with zipfile.ZipFile(out / "divine.zip") as zf:
        names = zf.namelist()
        assert "divine/server/browser_host.py" in names
        assert not [n for n in names if n.startswith(("divine/web/", "divine/cli/"))]
        assert "divine/server/app.py" not in names
        pictures = [i for i in zf.infolist() if i.filename.startswith("divine/scenarios/exile/")]
        assert pictures and all(i.file_size == 0 for i in pictures)  # stubs only
        zf.extractall(tmp_path / "unpacked")

    # With stubs in place of the pictures, every theme loads exactly as from the package.
    shipped = subprocess.run(
        [sys.executable, "-c", DUMP, str(tmp_path / "unpacked")],
        check=True, capture_output=True, text=True,
    ).stdout
    here = {k: {**dataclasses.asdict(s), "asset_dir": None} for k, s in SCENARIOS.items()}
    assert json.loads(shipped) == json.loads(json.dumps(here))
