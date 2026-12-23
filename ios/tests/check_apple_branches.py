"""Verify that every iPhone branch in the port is off when Apple's desktop macro is zero."""
from pathlib import Path
import argparse, os, re, subprocess

parser=argparse.ArgumentParser()
parser.add_argument("tree",type=Path)
args=parser.parse_args()
inputs=["display.cpp","floating_textbox.cpp","mouse_events.cpp","gui/widgets/text_box.cpp",
        "gui/widgets/text_box_base.cpp","theme.cpp","video.cpp","wesnoth.cpp"]
checks=[]
for file in inputs:
    found=0
    for line_number,line in enumerate((args.tree/"src"/file).read_text(encoding="utf8").splitlines(),1):
        if re.match(r"^\s*#\s*if(?:def)?\b.*\bTARGET_OS_IPHONE\b",line):
            checks.append((file,line_number,line))
            found+=1
    assert found, file
assert len(checks)==23, checks
cache=(args.tree/"src/config_cache.cpp").read_text(encoding="utf8").splitlines()
line_number,guard=next((n,s) for n,s in enumerate(cache,1) if "MOUSE_TOUCH_EMULATION" in s)
checks.append(("config_cache.cpp",line_number,guard))
fixture="\n".join(f"{guard}\nbranch_{n}\n#endif" for n,(_,_,guard) in enumerate(checks))+"\n"
failed=[]
for name,flags,enabled in [
    ("desktop-mac",["-D__APPLE__=1","-DTARGET_OS_IPHONE=0"],False),
    ("non-apple",["-U__APPLE__","-UTARGET_OS_IPHONE"],False),
    ("touch-emulation",["-U__APPLE__","-UTARGET_OS_IPHONE","-DMOUSE_TOUCH_EMULATION=1"],False),
    ("iphone",["-D__APPLE__=1","-DTARGET_OS_IPHONE=1","-DTARGET_OS_SIMULATOR=0"],True),
    ("simulator",["-D__APPLE__=1","-DTARGET_OS_IPHONE=1","-DTARGET_OS_SIMULATOR=1"],True)]:
    result=subprocess.run([os.environ.get("CXX","c++"),"-E","-P","-x","c++",*flags,"-"],
                          input=fixture,capture_output=True,text=True,check=True)
    active={int(n) for n in re.findall(r"^branch_(\d+)$",result.stdout,re.M)}
    wrong=[f"{f}:{line}" for i,(f,line,_) in enumerate(checks)
           if (i in active)!=(enabled or (name=="touch-emulation" and f=="config_cache.cpp"))]
    print(name,len(active),"of",len(checks),"enabled", "FAIL "+", ".join(wrong) if wrong else "PASS")
    if wrong: failed.append(name)
raise SystemExit(int(bool(failed)))
