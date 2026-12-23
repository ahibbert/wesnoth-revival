"""Verify package-only touch instructions without altering upstream WML."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import re
import shutil
import subprocess
import sys

FILES = ["tips.cfg", "campaigns/tutorial/utils/utils.cfg",
         "campaigns/tutorial/scenarios/01_Tutorial_part_1.cfg",
         "campaigns/tutorial/scenarios/02_Tutorial_part_2.cfg"]
DESKTOP = re.compile(r"mouse|click|hover|hotkey|keyboard|spacebar|<b>(?:u|n|space|shift|F1)</b>", re.I)
parser = argparse.ArgumentParser()
parser.add_argument("--tree", type=Path, default=Path(__file__).resolve().parents[2])
root = parser.parse_args().tree.resolve()
script = root / "ios/prepare-touch-text.py"
package = (root / "ios/package-app.sh").read_text(encoding="utf8")

def structure(text):
    return re.sub(r'"[^"]*"', '""', text)

with TemporaryDirectory(prefix="wesnoth-touch-") as tmp:
    app = Path(tmp)/"Wesnoth.app"
    out = app/"data"
    before = {}
    for rel in FILES:
        dest = out/rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root/"data"/rel, dest)
        before[rel] = dest.read_bytes()
    cmd = [sys.executable, str(script), str(app)]
    if script.exists():
        subprocess.run(cmd,check=True)
    contents = {k:(out/k).read_text(encoding="utf8") for k in FILES}
    hits = [(k,n) for k,text in contents.items() for n,line in enumerate(text.splitlines(),1)
            if not line.lstrip().startswith("#") and DESKTOP.search(line)]
    assert not hits, f"{len(hits)} desktop-only prompts remain: {hits[:5]}"
    assert 'python3 "$SCRIPT_DIR/prepare-touch-text.py" "$OUT"' in package
    for k,text in contents.items():
        assert before[k] == (root/"data"/k).read_bytes()
        assert structure(text) == structure(before[k].decode("utf8")), k
        for tag in ("b","i","big"):
            assert text.count(f"<{tag}>")==text.count(f"</{tag}>"),(k,tag)
    first, second = contents[FILES[2]], contents[FILES[3]]
    for label in ("Tap Konrad","Tap Li’sar","preview","tap the same hex","Undo","Recruit","Attack","pinch","drag","End Turn","End Scenario"):
        assert label in first, label
    for label in ("Next Unit","Recall","Actions","Show Enemy Moves","Help","Undo"):
        assert label in second, label
    assert "Tap to continue" in contents[FILES[1]]
    assert "With move previews turned off, the first tap moves you." in first
    (out/FILES[0]).write_bytes(before[FILES[0]])
    snapshot = {k:(out/k).read_bytes() for k in FILES}
    bad = subprocess.run(cmd, capture_output=True)
    assert bad.returncode != 0 and snapshot == {k:(out/k).read_bytes() for k in FILES}, "fail closed on mixed inputs"
    print("PASS touch text across both tutorial parts, shared hints and tips. WML structure, upstream files and mixed-input guard verified.")
