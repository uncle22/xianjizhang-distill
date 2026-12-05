"""Transcribe media with faster-whisper, bypassing the `av` decoder.

ffmpeg -> 16k mono PCM -> numpy float32 -> WhisperModel.transcribe(array)
"""
import os, subprocess, sys, tempfile, wave

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"C:\Users\HP\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, os.path.join(WS, ".deps"))

import numpy as np
from faster_whisper import WhisperModel

src = sys.argv[1]
model_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WS, "models", "faster-whisper-base")

wav_tmp = os.path.join(WS, ".tmp", "asr_in.wav")
os.makedirs(os.path.dirname(wav_tmp), exist_ok=True)

subprocess.run(
    ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src,
     "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", wav_tmp],
    check=True,
)

with wave.open(wav_tmp, "rb") as w:
    frames = w.readframes(w.getnframes())
    sr = w.getframerate()

audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
print(f"audio: {len(audio)/sr:.2f}s  sr={sr}", flush=True)

model = WhisperModel(model_dir, device="cpu", compute_type="int8", cpu_threads=8)
segments, info = model.transcribe(
    audio, language="zh", vad_filter=True, beam_size=5,
    condition_on_previous_text=False,
)

lines, plain = [], []
for s in segments:
    lines.append(f"[{s.start:7.2f} -> {s.end:7.2f}] {s.text.strip()}")
    plain.append(s.text.strip())

print(f"lang={info.language} p={info.language_probability:.2f}")
for l in lines:
    print(l)

text = "".join(plain)
print("--- text ---")
print(text if text else "(no speech detected)")
