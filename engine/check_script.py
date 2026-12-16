#!/usr/bin/env python3
"""Fails if a new episode's script or caption repeats earlier ones.
Usage: python3 engine/check_script.py episodes/NNN-slug.json"""
import sys, json, glob, os, re
STOP = set("a an the and or but to of in on at for is are it its it's i my your you they their them we our this that with by be as so just even when what who".split())
def words(s): return {w for w in re.findall(r"[a-z0-9']+", s.lower()) if w not in STOP}
def sim(a, b):
    A, B = words(a), words(b)
    return len(A & B) / max(1, min(len(A), len(B))) if A and B else 0
new_p = os.path.abspath(sys.argv[1]); new = json.load(open(new_p))
olds = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(os.path.dirname(new_p), "*.json"))) if os.path.abspath(p) != new_p]
problems = []
fmt = new.get("format")
recent = [o for o in olds if o.get("id", "") < new["id"]][-4:]
if fmt and fmt in [o.get("format") for o in recent]:
    problems.append(f"format '{fmt}' was used in the last 4 episodes: pick another")
for i, ln in enumerate(new["lines"][:6]):
    for o in olds:
        for j, ol in enumerate(o.get("lines", [])[:6]):
            s = sim(ln["text"], ol["text"])
            if s >= 0.6:
                problems.append(f"line {i+1} '{ln['text']}' is too close to {o['id']} line {j+1} '{ol['text']}' ({s:.0%})")
last7 = [o.get("lines", [{}] * 7)[6].get("text", "") for o in olds[-3:] if len(o.get("lines", [])) > 6]
if new["lines"][6]["text"] in last7:
    problems.append("line 7 (sign-off) was used in one of the last 3 episodes: write a different one")
hook = new.get("caption", "").split("\n")[0]
for o in olds:
    if sim(hook, o.get("caption", "").split("\n")[0]) >= 0.6:
        problems.append(f"caption first line too close to {o['id']}")
if problems:
    print("SCRIPT NOT NEW ENOUGH:"); [print(" -", p) for p in problems]; sys.exit(1)
print("SCRIPT_OK")
