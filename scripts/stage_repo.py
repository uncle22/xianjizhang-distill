"""Assemble the repo staging tree from the working directories."""
import os, shutil, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"C:\Users\HP\Documents\deepseek-harness\default-workspace"
STAGE = os.path.join(WS, "repo-stage")

PAIRS = [
    (os.path.join(WS, "transcripts"), os.path.join(STAGE, "corpus", "transcripts")),
    (os.path.join(WS, "闲机长蒸馏", "distill"), os.path.join(STAGE, "distill")),
    (os.path.join(WS, "闲机长蒸馏", "skill"), os.path.join(STAGE, "skill")),
    (os.path.join(WS, "scripts"), os.path.join(STAGE, "scripts")),
]

KEEP_SCRIPTS = {
    "install_deps.py", "get_model.py", "batch_asr.py", "normalize_zh.py",
    "to_obsidian.py", "finalize.py", "stage_repo.py", "gh_push.py", "asr.py",
}

for src, dst in PAIRS:
    os.makedirs(dst, exist_ok=True)
    if not os.path.isdir(src):
        print("missing:", src)
        continue
    n = 0
    for f in os.listdir(src):
        if not f.endswith((".md", ".py")):
            continue
        if dst.endswith("scripts") and f not in KEEP_SCRIPTS:
            continue
        shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
        n += 1
    print(f"{dst}: {n}")

with open(os.path.join(STAGE, ".gitignore"), "w", encoding="utf-8") as fh:
    fh.write("*.mp4\n*.wav\n*.m4a\n.deps/\nmodels/\nwheels/\n")
print("done")
