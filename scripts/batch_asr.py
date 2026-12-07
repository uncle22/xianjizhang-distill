"""Batch transcribe every downloaded Douyin mp4 into a per-video Markdown transcript.

Skips videos that already have a transcript, so it is safe to re-run.
Writes progress to transcript_progress.log.
"""
import json, os, re, subprocess, sys, time, wave

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"C:\Users\HP\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, os.path.join(WS, ".deps"))

import numpy as np
from faster_whisper import WhisperModel

DL = os.path.join(WS, "douyin-downloader-main", "Downloaded")
OUT = os.path.join(WS, "transcripts")
MODEL = os.path.join(WS, "models", "faster-whisper-small")
WAV = os.path.join(WS, ".tmp", f"batch_{os.getpid()}.wav")
LOG = os.path.join(WS, "transcript_progress.log")

os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.dirname(WAV), exist_ok=True)

# High-confidence homophone fixes only (checked against the domain vocabulary).
FIXES = {
    "婚宴市场": "婚恋市场", "婚宴市場": "婚戀市場",
    "责偶": "择偶", "責偶": "擇偶",
    "自私甚高": "自视甚高",
    "依附一期至": "一夫一妻制",
    "婚与机会": "婚育机会", "婚與機會": "婚育機會",
    "集中战友": "集中占有", "集中戰友": "集中占有",
    "辞师": "雌狮", "辭師": "雌獅",
    "熊师": "雄狮", "熊師": "雄獅",
    "辞性": "雌性", "辭性": "雌性",
    "熊性": "雄性",
}


def fix(text: str) -> str:
    for a, b in FIXES.items():
        text = text.replace(a, b)
    return text


def load_manifest():
    meta = {}
    p = os.path.join(DL, "download_manifest.jsonl")
    if not os.path.exists(p):
        return meta
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        for fp in d.get("file_paths") or []:
            meta[os.path.basename(fp)] = d
    return meta


def to_audio(src):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src,
         "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", WAV],
        check=True,
    )
    with wave.open(WAV, "rb") as w:
        frames = w.readframes(w.getnframes())
        sr = w.getframerate()
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0, sr


def main():
    shard, nshards = 0, 1
    if len(sys.argv) >= 3:
        shard, nshards = int(sys.argv[1]), int(sys.argv[2])

    all_files = sorted(
        os.path.join(dp, f)
        for dp, _, fns in os.walk(DL)
        for f in fns
        if f.lower().endswith(".mp4")
    )
    files = [p for i, p in enumerate(all_files) if i % nshards == shard]
    meta = load_manifest()
    print(f"shard {shard}/{nshards}: videos={len(files)} of {len(all_files)}", flush=True)

    threads = 5 if nshards > 1 else 6
    model = WhisperModel(MODEL, device="cpu", compute_type="int8", cpu_threads=threads)
    done = skipped = failed = 0
    t_all = time.time()

    for i, src in enumerate(files, 1):
        base = os.path.splitext(os.path.basename(src))[0]
        out_md = os.path.join(OUT, base + ".md")
        if os.path.exists(out_md):
            skipped += 1
            continue

        t0 = time.time()
        try:
            audio, sr = to_audio(src)
            segments, info = model.transcribe(
                audio, language="zh", vad_filter=True, beam_size=5,
                condition_on_previous_text=False,
            )
            segs = list(segments)  # materialise: the generator is consumed below
            lines = [f"[{s.start:7.2f} \u2192 {s.end:7.2f}] {s.text.strip()}" for s in segs]
            plain = fix("".join(s.text.strip() for s in segs))
        except Exception as e:
            failed += 1
            with open(LOG, "a", encoding="utf-8") as fh:
                fh.write(f"FAIL {base}: {type(e).__name__} {e}\n")
            continue

        m = meta.get(os.path.basename(src), {})
        body = [
            f"# {m.get('desc') or base}",
            "",
            f"- 日期: {m.get('date', '')}",
            f"- 作品ID: {m.get('aweme_id', '')}",
            f"- 链接: https://www.douyin.com/video/{m.get('aweme_id', '')}",
            f"- 时长: {len(audio)/sr:.1f}s",
            f"- 话题: {', '.join(m.get('tags') or [])}",
            "",
            "## 逐字稿（已做术语音校正，仍可能有个别同音错字）",
            "",
            plain or "(未检测到语音)",
            "",
            "## 带时间轴",
            "",
            "```",
            *lines,
            "```",
        ]
        with open(out_md, "w", encoding="utf-8") as fh:
            fh.write("\n".join(body))
        done += 1
        el = time.time() - t0
        msg = f"[{i}/{len(files)}] {base[:50]}  {len(audio)/sr:.0f}s audio in {el:.0f}s"
        print(msg, flush=True)
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(msg + "\n")

    print(f"\ndone={done} skipped={skipped} failed={failed} "
          f"total={(time.time()-t_all)/60:.1f}min", flush=True)


if __name__ == "__main__":
    main()
