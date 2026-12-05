"""Finalise: normalise Simplified -> rebuild Obsidian notes -> sync into the vault."""
import os, shutil, subprocess, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"C:\Users\HP\Documents\deepseek-harness\default-workspace"
PY = r"C:\Users\HP\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
STAGE = os.path.join(WS, "obsidian", "闲机长")
VAULT = r"D:\Obsidian\Obsidian Vault\闲机长"

for step in ("normalize_zh.py", "to_obsidian.py"):
    print(f"--- {step} ---", flush=True)
    subprocess.run([PY, os.path.join(WS, "scripts", step)], check=True)

src_dir = os.path.join(STAGE, "逐字稿")
dst_dir = os.path.join(VAULT, "逐字稿")
os.makedirs(dst_dir, exist_ok=True)

copied = 0
for f in sorted(os.listdir(src_dir)):
    if not f.endswith(".md"):
        continue
    shutil.copy2(os.path.join(src_dir, f), os.path.join(dst_dir, f))
    copied += 1

shutil.copy2(os.path.join(STAGE, "逐字稿索引.md"), os.path.join(VAULT, "逐字稿索引.md"))

print(f"synced {copied} notes -> {dst_dir}")
print(f"vault total: {len([f for f in os.listdir(dst_dir) if f.endswith('.md')])}")
