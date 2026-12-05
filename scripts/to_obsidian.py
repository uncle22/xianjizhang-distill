"""Emit transcripts as Obsidian notes matching this vault's existing convention.

Vault convention (from D:\\Obsidian\\Obsidian Vault\\闲机长\\见世面.md):
  frontmatter keys: title / 分类 / 类型 / tags / 收录日期 / 来源 / 原始出处 / 说明
  body: # 标题 -> > 一句话 -> ## 讲稿全文 -> ## 结构梳理 -> ## 对生意的启发
Notes land in 闲机长/逐字稿/ so the hand-written topic notes stay on top.
"""
import os, re, sys, json, datetime

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"C:\Users\HP\Documents\deepseek-harness\default-workspace"
SRC = os.path.join(WS, "transcripts")
OUT = os.path.join(WS, "obsidian", "闲机长", "逐字稿")
os.makedirs(OUT, exist_ok=True)

SAFE = re.compile(r'[\\/:*?"<>|#^\[\]]')


def parse(path):
    text = open(path, encoding="utf-8").read()
    lines = text.splitlines()
    title = lines[0].lstrip("# ").strip() if lines else ""
    meta = {}
    for l in lines:
        m = re.match(r"^-\s*(日期|作品ID|链接|时长|话题):\s*(.*)$", l.strip())
        if m:
            meta[m.group(1)] = m.group(2).strip()
    m = re.search(r"## 逐字稿.*?\n\n(.*?)\n\n## 带时间轴", text, re.S)
    body = m.group(1).strip() if m else ""
    m = re.search(r"## 带时间轴\n\n```\n(.*?)\n```", text, re.S)
    timeline = m.group(1).strip() if m else ""
    return title, meta, body, timeline


def main():
    files = sorted(f for f in os.listdir(SRC) if f.endswith(".md"))
    today = datetime.date.today().isoformat()
    made = 0
    for fn in files:
        title, meta, body, timeline = parse(os.path.join(SRC, fn))
        date = meta.get("日期", "")
        aweme = meta.get("作品ID", "")
        tags_src = meta.get("话题", "")

        raw = re.sub(r"#\S+", " ", title)
        raw = re.sub(r"\s+", " ", raw).strip(" -_·")
        name = SAFE.sub("", re.sub(r"\s+", " ", f"{date} {raw}")).strip()[:80] or aweme
        if not name:
            continue

        tags = ["闲机长", "逐字稿"]
        for t in re.split(r"[,，#\s]+", tags_src):
            t = t.strip()
            if t and t not in tags:
                tags.append(t)

        # one sentence per line reads far better than a 2000-char blob
        prose = []
        for line in timeline.splitlines():
            line = re.sub(r"^\[[^\]]*\]\s*", "", line).strip()
            if line:
                prose.append(line)
        if not prose and body:
            prose = [body]

        lines = [
            "---",
            f'title: "{raw or aweme}"',
            "分类: 闲机长",
            "类型: 视频讲稿",
            f"tags: [{', '.join(tags)}]",
            f"收录日期: {today}",
            f"来源: https://www.douyin.com/video/{aweme}",
            "原始出处: 抖音 @闲机长（抖音号 1963073922）",
            f"发布: {date}",
            "说明: faster-whisper 自动转写，音近字可能有误，引用前请核对原片",
            "---",
            "",
            f"# {raw or aweme}",
            "",
            f"> **一句话**：（待提炼）",
            "",
            f"> 发布 {date} · [抖音原片](https://www.douyin.com/video/{aweme})",
            "",
            "## 讲稿全文（自动转写，按语气分段）",
            "",
            "\n\n".join(prose) if prose else "（未识别到语音）",
            "",
            "<details>",
            "<summary>带时间轴（点开）</summary>",
            "",
            "```",
            timeline,
            "```",
            "",
            "</details>",
            "",
            "## 结构梳理",
            "",
            "（待提炼）",
            "",
        ]
        with open(os.path.join(OUT, name + ".md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        made += 1

    print(f"written: {made} -> {OUT}")

    # index note next to the 逐字稿 folder
    names = sorted(os.path.splitext(f)[0] for f in os.listdir(OUT) if f.endswith(".md"))
    idx = [
        "---",
        'title: "闲机长 · 逐字稿索引"',
        "分类: 闲机长",
        "类型: 索引",
        "tags: [闲机长, 逐字稿, 索引]",
        f"收录日期: {today}",
        "---",
        "",
        "# 逐字稿索引",
        "",
        f"> 2026-01 起共 **{len(names)}** 条（目标 114 条），faster-whisper 自动转写，含秒级时间轴。",
        "> 音近字可能有误，引用前请核对原片。",
        "",
        "## 按月",
        "",
    ]
    cur = None
    for n in names:
        month = n[:7]
        if month != cur:
            cur = month
            idx += [f"### {month}", ""]
        idx += [f"- [[闲机长/逐字稿/{n}]]", ""]
    with open(os.path.join(OUT, "..", "逐字稿索引.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(idx))
    print(f"index: {len(names)} entries")


if __name__ == "__main__":
    main()
