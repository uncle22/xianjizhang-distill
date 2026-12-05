"""Normalise transcript text to Simplified Chinese (whisper output drifts between scripts)."""
import os, re, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"C:\Users\HP\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, os.path.join(WS, ".deps"))
import opencc

cc = opencc.OpenCC("t2s")
SRC = os.path.join(WS, "transcripts")

BODY = re.compile(r"(## 逐字稿[^\n]*\n\n)(.*?)(\n\n## 带时间轴)", re.S)
TL = re.compile(r"(## 带时间轴\n\n```\n)(.*?)(\n```)", re.S)


def norm(text):
    # only touch runs that actually contain Traditional characters
    return cc.convert(text)


def main():
    changed = 0
    for fn in sorted(os.listdir(SRC)):
        if not fn.endswith(".md"):
            continue
        p = os.path.join(SRC, fn)
        t = open(p, encoding="utf-8").read()
        orig = t
        t = BODY.sub(lambda m: m.group(1) + norm(m.group(2)) + m.group(3), t)
        t = TL.sub(lambda m: m.group(1) + norm(m.group(2)) + m.group(3), t)
        if t != orig:
            open(p, "w", encoding="utf-8").write(t)
            changed += 1
    print(f"normalised: {changed}")


if __name__ == "__main__":
    main()
