#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare two immediate, action-free saves from a headless campaign observation.

Use a full snapshot as input. A scenario-start save can rebuild the level and
generate new facing values. This checks serialized state, not AI decisions.
"""
import argparse
from pathlib import Path

from check_recall_roundtrip import one, read_save, require


def fields(node):
    return tuple(sorted((a.get_name(), tuple((v.textdomain, v.data) for v in a.value))
                        for a in node.get_all(att="")))


def ai_tree(node):
    # Aspect defaults can move relative to facets. Keep facet and stage order.
    children = node.get_all(tag="")
    if node.get_name() == "aspect":
        children = sorted(children, key=lambda c: c.get_name() == "default")
    return node.get_name(), fields(node), tuple(ai_tree(c) for c in children)


def record(root):
    result = {}
    for section in ("snapshot", "replay_start"):
        block = one(root.get_all(tag=section), section)
        for key in ("id", "random_seed", "random_calls"):
            result[section, key] = block.get_text_val(key)
            require(result[section, key], f"missing {section} {key}")
        sides = block.get_all(tag="side")
        require(sides, "missing sides")
        for side in sides:
            number = side.get_text_val("side")
            key = section, "side", number
            require(number and number.isdigit() and key not in result, "invalid or duplicate side")
            ai = one(side.get_all(tag="ai"), "AI")
            require(ai.get_all(tag="stage"), "missing AI stage")
            result[key] = ai_tree(ai)
            result[key + ("objectives",)] = side.get_text_val("objectives")
            for unit in side.get_all(tag="unit"):
                uid = unit.get_text_val("underlying_id")
                heading = unit.get_text_val("facing")
                unit_key = key + ("unit", uid)
                require(uid and heading and unit_key not in result, "missing or duplicate unit data")
                result[unit_key] = (unit.get_text_val("id"), heading)

    replays = root.get_all(tag="replay")
    result["commands"] = [c.wml() for r in replays for c in r.get_all(tag="command")]
    require(result["commands"], "missing replay commands")
    log = one([a for r in replays for u in r.get_all(tag="upload_log")
               for a in u.get_all(tag="ai_log")], "AI log")
    for side in one(root.get_all(tag="snapshot"), "snapshot").get_all(tag="side"):
        number = side.get_text_val("side")
        field = "ai_id" + number
        result[field] = log.get_text_val(field)
        require(result[field] == one(side.get_all(tag="ai"), "AI").get_text_val("id", ""),
                "replay identifier differs from its side")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("reloaded", type=Path)
    parser.add_argument("--initialized-reference", type=Path,
                        help="same save after forcing AI initialization with the baseline engine")
    args = parser.parse_args()
    before, after = (record(read_save(path)) for path in (args.original, args.reloaded))
    require(any(key.startswith("ai_id") and value for key, value in before.items()
                if isinstance(key, str)), "fixture needs a named AI")
    if args.initialized_reference:
        # Initializing the AI expands shorthand. Compare that expansion against
        # a matched run of the old engine, retaining the original identity.
        reference = record(read_save(args.initialized_reference))
        require(before.keys() == reference.keys(), "initialized reference does not match the fixture")
        for key, value in reference.items():
            if isinstance(key, tuple) and len(key) == 3 and key[:2] == ("snapshot", "side"):
                tag, attrs, children = value
                identity = {"id", "description", "mp_rank"}
                original = [a for a in before[key][1] if a[0] in identity]
                runtime = [a for a in attrs if a[0] not in identity]
                before[key] = tag, tuple(sorted(original + runtime)), children
            elif isinstance(key, str) and key.startswith("ai_id"):
                continue
            else:
                require(value == before[key], f"reference differs at {key}")
    changed = [str(key) for key in before.keys() | after.keys()
               if key not in before or key not in after or before[key] != after[key]]
    require(not changed, "changed after reload — " + ", ".join(sorted(changed)))
    print("PASS — AI trees, replay identifiers and commands, facing, objectives and game RNG")


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        raise SystemExit(str(exc))
