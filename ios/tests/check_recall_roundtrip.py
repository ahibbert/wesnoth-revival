"""Check a controlled recall across three ordinary, trusted Wesnoth saves.

Save just before recalling one veteran, immediately afterward, and after loading
the second save in a fresh process without taking another action. Use a quiet
turn with no event that grants extra movement, changes the unit or awards gold.

  python3 -B ios/tests/check_recall_roundtrip.py before.gz after.gz reload.gz --unit Brent

Checks the stored game and replay. It cannot prove how the player invoked the
action or whether the Recall dialog was usable. No game or preprocessor runs.
"""
import argparse
import bz2
import gzip
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data/tools"))
from wesnoth.wmlparser3 import Parser


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def one(nodes, label):
    require(len(nodes) == 1, f"expected one {label}, found {len(nodes)}")
    return nodes[0]


def read_save(path):
    raw = path.read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    elif raw.startswith(b"BZh"):
        raw = bz2.decompress(raw)
    return Parser().parse_binary(raw)


def coordinates(node):
    x, y = (node.get_text_val(k) for k in ("x", "y"))
    if x is None and y is None:
        return None
    require(x is not None and y is not None and min(int(x), int(y)) > 0, "invalid coordinates")
    return int(x), int(y)


def board_size(snapshot):
    # gamemap_base::w/h exclude the one-hex border on each side (src/map/map.hpp).
    rows = snapshot.get_text_val("map_data", "").strip().splitlines()
    widths = {len(row.split(",")) for row in rows}
    require(len(rows) > 2 and len(widths) == 1 and min(widths) > 2, "missing or malformed map")
    return widths.pop() - 2, len(rows) - 2


def on_board(pos, bounds):
    return pos is not None and all(1 <= n <= limit for n, limit in zip(pos, bounds))


def state(root, unit_id, side):
    snap = one(root.get_all(tag="snapshot"), "snapshot")
    teams = snap.get_all(tag="side")
    team = one([s for s in teams if s.get_text_val("side") == side], "player side")
    units = [u for t in teams for u in t.get_all(tag="unit")]
    unit = one([u for u in team.get_all(tag="unit") if u.get_text_val("id") == unit_id], "veteran")
    uid = unit.get_text_val("underlying_id")
    require(uid and int(uid) > 0 and sum(u.get_text_val("underlying_id") == uid for u in units) == 1,
            "missing or duplicated underlying identity")
    require(unit.get_text_val("side") == side, "unit changed sides")
    identity = tuple(unit.get_text_val(k) for k in ("type", "experience", "hitpoints"))
    require(all(identity), "missing type, XP or HP")
    traits = tuple(t.get_text_val("id") for m in unit.get_all(tag="modifications") for t in m.get_all(tag="trait"))
    cost = int(unit.get_text_val("recall_cost", "-1"))
    if cost == -1:
        cost = int(team.get_text_val("recall_cost"))
    require(cost >= 0, "invalid recall cost")
    commands = [c for block in root.get_all(tag="replay") for c in block.get_all(tag="command")]
    require(commands, "missing replay commands")
    phase = tuple(snap.get_text_val(k) for k in ("id", "turn_at", "playing_team"))
    require(all(phase), "missing scenario, turn or active team")
    leaders = [coordinates(u) for u in team.get_all(tag="unit") if u.get_text_val("canrecruit") == "yes"]
    return dict(bounds=board_size(snap), phase=phase, identity=(uid, identity, traits), pos=coordinates(unit), cost=cost,
                gold=int(team.get_text_val("gold")), moves=unit.get_text_val("moves"),
                attacks=unit.get_text_val("attacks_left"), history=[c.debug() for c in commands],
                last=commands[-1], leaders=leaders, occupied=[coordinates(u) for u in units])


def verify(before, after, restored, unit_id, side):
    require(before["pos"] is None, "veteran already on map")
    require(after["pos"] is not None and after["pos"] not in before["occupied"], "destination not vacant")
    require(on_board(after["pos"], before["bounds"]), "recall destination outside playable map")
    require(before["gold"] >= before["cost"], "insufficient gold before action")
    require(len(after["history"]) == len(before["history"]) + 1 and
            after["history"][:-1] == before["history"], "expected one new replay command")
    require(restored["history"] == after["history"], "replay changed on reload")
    for phase, record in (("after recall", after), ("after reload", restored)):
        require(record["bounds"] == before["bounds"], "map dimensions changed " + phase)
        require(record["phase"] == before["phase"], "scenario or turn changed " + phase)
        require(record["identity"] == before["identity"], "identity, traits, HP or XP changed " + phase)
        require(record["gold"] == before["gold"] - before["cost"], "incorrect charge " + phase)
        require(record["pos"] == after["pos"] and record["occupied"].count(record["pos"]) == 1,
                "incorrect or duplicate placement " + phase)
        require(record["moves"] == record["attacks"] == "0", "actions not exhausted " + phase)
        cmd = record["last"]
        require(cmd.get_text_val("from_side") == side, "wrong side issued command")
        recall = one(cmd.get_all(tag="recall"), "recall command")
        require(recall.get_text_val("value") == unit_id and coordinates(recall) == record["pos"],
                "replay unit or destination differs from snapshot")
        leader = coordinates(one(recall.get_all(tag="from"), "leader location"))
        require(on_board(leader, before["bounds"]) and leader in before["leaders"], "recall source is not a leader")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "reloaded"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--unit", required=True, help="veteran WML id, not display name")
    parser.add_argument("--side", default="1")
    args = parser.parse_args()
    paths = (args.before, args.after, args.reloaded)
    require(len({p.resolve() for p in paths}) == 3, "use three separate saves")
    records = [state(read_save(p), args.unit, args.side) for p in paths]
    verify(*records, args.unit, args.side)
    print(f"PASS {args.unit} at {records[1]['pos']}, gold {[r['gold'] for r in records]}, one recorded recall")


if __name__ == "__main__":
    main()
