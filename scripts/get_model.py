"""Resumable urllib downloader for faster-whisper CTranslate2 models."""
import os, sys, time, urllib.request, urllib.error

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"C:\Users\HP\Documents\deepseek-harness\default-workspace"
repo = sys.argv[1] if len(sys.argv) > 1 else "Systran/faster-whisper-base"
name = repo.split("/")[-1]
dest = os.path.join(WS, "models", name)
os.makedirs(dest, exist_ok=True)

FILES = ["config.json", "model.bin", "tokenizer.json", "vocabulary.txt",
         "preprocessor_config.json"]
BASE = f"https://huggingface.co/{repo}/resolve/main/"


def total_size(url):
    req = urllib.request.Request(url, headers={"User-Agent": "dsh-agent"}, method="HEAD")
    with urllib.request.urlopen(req, timeout=30) as r:
        return int(r.headers.get("Content-Length") or 0), r.geturl()


def fetch(url, out, expected):
    have = os.path.getsize(out) if os.path.exists(out) else 0
    if expected and have >= expected:
        return True
    headers = {"User-Agent": "dsh-agent"}
    if have:
        headers["Range"] = f"bytes={have}-"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=90) as r:
        mode = "ab" if have and r.status == 206 else "wb"
        if mode == "wb":
            have = 0
        with open(out, mode) as fh:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
                have += len(chunk)
    return True


for fn in FILES:
    out = os.path.join(dest, fn)
    url = BASE + fn
    try:
        expected, final = total_size(url)
    except urllib.error.HTTPError as e:
        print(f"skip {fn}: HTTP {e.code}", flush=True)
        continue
    except Exception as e:
        print(f"head fail {fn}: {e}", flush=True)
        expected = 0

    for attempt in range(1, 6):
        have = os.path.getsize(out) if os.path.exists(out) else 0
        if expected and have >= expected:
            print(f"OK   {fn} {have/1048576:.1f}MB", flush=True)
            break
        print(f"GET  {fn} attempt{attempt} from {have/1048576:.1f}MB / {expected/1048576:.1f}MB", flush=True)
        try:
            fetch(url, out, expected)
        except Exception as e:
            print(f"  retry after {type(e).__name__}: {str(e)[:70]}", flush=True)
            time.sleep(3)
    else:
        print(f"GIVE UP {fn}", flush=True)

print("\nDEST", dest)
for f in sorted(os.listdir(dest)):
    print(f"  {f:<28} {os.path.getsize(os.path.join(dest,f))/1048576:8.1f}MB")
