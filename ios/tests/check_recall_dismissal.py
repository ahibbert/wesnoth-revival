#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check the results of declining and accepting Dismiss in a quiet campaign.

Make a full save with a nonloyal level-one veteran at or below half experience.
Select that unit, choose Dismiss, answer No, close Recall and save. Reload the
original and repeat with Yes. Compare the three trusted saves in that order.
Use a scenario without events that change other units. Check the prompt and
touch interaction separately. The saves alone cannot prove a prompt appeared.
"""
import argparse
from pathlib import Path

from check_recall_roundtrip import coordinates, one, read_save, require


def read(path):
    root = read_save(path)
    snap = one(root.get_all(tag="snapshot"), "snapshot")
    teams = snap.get_all(tag="side")
    gold, roster = {}, {}
    for team in teams:
        side = team.get_text_val("side")
        require(side and side not in gold, "missing or duplicate side")
        gold[side] = int(team.get_text_val("gold"))
        for unit in team.get_all(tag="unit"):
            uid = unit.get_text_val("underlying_id")
            require(uid and uid not in roster, "missing or duplicate unit identity")
            roster[uid] = (side, unit)
    commands = [c for block in root.get_all(tag="replay") for c in block.get_all(tag="command")]
    require(commands, "missing replay commands")
    phase = tuple(snap.get_text_val(key) for key in ("id", "turn_at", "playing_team"))
    require(all(phase), "missing scenario, turn or active team")
    return phase, gold, roster, commands


def verify(before, declined, accepted, unit_id, side):
    phase, gold, roster, commands = before
    uid, veteran = one([(uid, u) for uid, (s, u) in roster.items()
                        if s == side and u.get_text_val("id") == unit_id], "veteran")
    require(coordinates(veteran) is None, "veteran must start off the map")
    require(veteran.get_text_val("level") == "1" and veteran.get_text_val("upkeep") == "full"
            and 0 <= int(veteran.get_text_val("experience")) <= int(veteran.get_text_val("max_experience")) // 2,
            "need a nonloyal level-one veteran at or below half experience")
    expected = {k: (s, u.wml()) for k, (s, u) in roster.items()}
    for answer, (now, balances, units, replay) in (("No", declined), ("Yes", accepted)):
        require(now == phase and gold == balances, f"{answer} changed turn, scenario or gold")
        if answer == "Yes":
            del expected[uid]
        require({k: (s, u.wml()) for k, (s, u) in units.items()} == expected,
                f"{answer} produced the wrong roster or changed a surviving unit")
        require(len(replay) == len(commands) + (answer == "Yes"), f"{answer} changed command count incorrectly")
        require(all(a.wml() == b.wml() for a, b in zip(commands, replay)), f"{answer} changed replay history")
    last = accepted[3][-1]
    action = one([n for n in last.get_all(tag="") if n.get_name() != "checkup"], "final action")
    require(last.get_text_val("from_side") == side and action.get_name() == "disband"
            and action.get_text_val("value") == unit_id, "expected one disband for the selected unit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "declined", "accepted"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--unit", required=True)
    parser.add_argument("--side", default="1")
    args = parser.parse_args()
    paths = [args.before, args.declined, args.accepted]
    require(len({p.resolve() for p in paths}) == 3, "use three separate saves")
    verify(*(read(p) for p in paths), args.unit, args.side)
    print(f"PASS No preserved the roster and replay, Yes disbanded only {args.unit}, gold unchanged")


if __name__ == "__main__":
    main()
