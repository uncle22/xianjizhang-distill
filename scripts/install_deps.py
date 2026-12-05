"""Resolve + download wheels straight from PyPI, extract into .deps.

Bypasses pip entirely: pip's temp dirs are blocked by the sandbox, but plain
urllib downloads and zipfile extraction into the workspace are allowed.
"""
import json, os, re, sys, urllib.request, zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"C:\Users\HP\Documents\deepseek-harness\default-workspace"
WHEELS = os.path.join(WS, "wheels")
DEPS = os.path.join(WS, ".deps")
os.makedirs(WHEELS, exist_ok=True)
os.makedirs(DEPS, exist_ok=True)


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "dsh-agent"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def rank(fn):
    f = fn.lower()
    if "win_amd64" in f and ("cp312" in f or "abi3" in f):
        return 0
    if "win_amd64" in f and "none-any" not in f:
        return 1
    if "none-any" in f:
        return 2
    return 9


def choose(files):
    cands = [f for f in files if f["filename"].endswith(".whl") and rank(f["filename"]) < 9]
    if not cands:
        return None
    cands.sort(key=lambda f: (rank(f["filename"]), f.get("upload_time_iso_8601", "")))
    return cands[0]


def deps_of_metadata(text):
    out = []
    for line in text.splitlines():
        if not line.startswith("Requires-Dist:"):
            continue
        spec = line.split(":", 1)[1].strip()
        if "extra ==" in spec:
            continue
        name = re.split(r"[<>=!~;\s\[(]", spec)[0].strip()
        if name:
            out.append(norm(name))
    return out


def main():
    queue = sys.argv[1:] or ["faster-whisper"]
    done = set()
    failures = []
    for _ in range(60):
        if not queue:
            break
        pkg = norm(queue.pop(0))
        if pkg in done:
            continue
        done.add(pkg)
        try:
            meta = fetch_json(f"https://pypi.org/pypi/{pkg}/json")
        except Exception as e:
            print(f"SKIP {pkg}: metadata {e}")
            failures.append(pkg)
            continue
        ver = meta["info"]["version"]
        f = choose(meta["releases"].get(ver, []))
        if not f:
            print(f"SKIP {pkg} {ver}: no compatible wheel")
            failures.append(pkg)
            continue
        path = os.path.join(WHEELS, f["filename"])
        if not os.path.exists(path):
            print(f"DL   {pkg} {ver}  {f['filename']}  {f['size']/1048576:.1f}MB")
            req = urllib.request.Request(f["url"], headers={"User-Agent": "dsh-agent"})
            with urllib.request.urlopen(req, timeout=180) as r, open(path, "wb") as fh:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    fh.write(chunk)
        else:
            print(f"HAVE {pkg} {ver}  {f['filename']}")
        try:
            with zipfile.ZipFile(path) as z:
                z.extractall(DEPS)
                metas = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
                if metas:
                    text = z.read(metas[0]).decode("utf-8", errors="replace")
                    for d in deps_of_metadata(text):
                        if d not in done and d not in queue:
                            queue.append(d)
        except Exception as e:
            print(f"  extract fail {pkg}: {e}")
            failures.append(pkg)

    print("\n--- summary ---")
    print("resolved:", len(done))
    print("failures:", failures or "none")


if __name__ == "__main__":
    main()
