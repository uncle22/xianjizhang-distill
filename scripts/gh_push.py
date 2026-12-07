"""Create/update a GitHub repo and push a folder tree via the REST API.

Avoids git entirely (this machine's git is broken: a gh-proxy insteadOf rewrite
plus a schannel credential error). Token comes from GH_TOKEN and is never
written to disk.
"""
import base64, json, os, sys, urllib.error, urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TOK = os.environ["GH_TOKEN"]
API = "https://api.github.com"
H = {
    "Authorization": f"Bearer {TOK}",
    "User-Agent": "dsh-agent",
    "Accept": "application/vnd.github+json",
}

REPO = sys.argv[1] if len(sys.argv) > 1 else "xianjizhang-distill"
SRC = sys.argv[2] if len(sys.argv) > 2 else r"C:\Users\HP\Documents\deepseek-harness\default-workspace\repo-stage"
PRIVATE = (sys.argv[3] if len(sys.argv) > 3 else "true").lower() == "true"


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(API + path, data=data, headers=H, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        raise RuntimeError(f"{method} {path} -> {e.code}: {detail}") from None


me = call("GET", "/user")
owner = me["login"]
print("owner:", owner)

try:
    repo = call("GET", f"/repos/{owner}/{REPO}")
    print("repo exists:", repo["html_url"])
except RuntimeError:
    repo = call("POST", "/user/repos", {
        "name": REPO,
        "private": PRIVATE,
        "description": "闲机长（抖音）口播内容蒸馏：逐字稿语料 + 三观提炼 + 可问答 skill",
        "has_issues": True,
    })
    print("repo created:", repo["html_url"])

# --- collect files ---
entries = []
for dp, _, fns in os.walk(SRC):
    for fn in fns:
        fp = os.path.join(dp, fn)
        rel = os.path.relpath(fp, SRC).replace("\\", "/")
        if rel.startswith(".git/"):
            continue
        raw = open(fp, "rb").read()
        entries.append((rel, raw))
print("files:", len(entries))

# An empty repo has no git database yet: the blobs/trees API returns 409.
# Bootstrap with one contents-API commit, then use the git data API.
try:
    call("GET", f"/repos/{owner}/{REPO}/git/ref/heads/main")
except RuntimeError:
    call("PUT", f"/repos/{owner}/{REPO}/contents/.bootstrap", {
        "message": "init",
        "content": base64.b64encode(b"init").decode(),
    })
    print("bootstrapped empty repo")

# --- blobs + tree ---
tree = []
for rel, raw in entries:
    blob = call("POST", f"/repos/{owner}/{REPO}/git/blobs", {
        "content": base64.b64encode(raw).decode(),
        "encoding": "base64",
    })
    tree.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})

head = None
try:
    head = call("GET", f"/repos/{owner}/{REPO}/git/ref/heads/main")
except RuntimeError:
    pass

payload = {"tree": tree}
if head:
    parent = call("GET", f"/repos/{owner}/{REPO}/git/commits/{head['object']['sha']}")
    payload["base_tree"] = parent["tree"]["sha"]

new_tree = call("POST", f"/repos/{owner}/{REPO}/git/trees", payload)

commit_payload = {"message": f"sync: {len(entries)} files", "tree": new_tree["sha"]}
if head:
    commit_payload["parents"] = [head["object"]["sha"]]
new_commit = call("POST", f"/repos/{owner}/{REPO}/git/commits", commit_payload)

if head:
    call("PATCH", f"/repos/{owner}/{REPO}/git/refs/heads/main", {"sha": new_commit["sha"]})
else:
    call("POST", f"/repos/{owner}/{REPO}/git/refs", {"ref": "refs/heads/main", "sha": new_commit["sha"]})

print("pushed commit:", new_commit["sha"][:10])
print("url:", repo["html_url"])
