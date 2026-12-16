"""Verify the official archive against the Git tree and extract research data."""
from pathlib import Path
import json
import hashlib
import subprocess
import zipfile
import sys
import time
import threading
import http.client
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent
REV = "08e98c4db5922613fb97176eb3d6497d48260cb1"


def fetch(name, url):
    path = ROOT / name
    if not path.exists():
        subprocess.run(["curl.exe", "-fLsS", "--retry", "3", "-o", str(path), url], check=True)
    return path


def check(item, data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == item["sha"]


local = threading.local()


def individual(item):
    name = item["path"]
    target = ROOT / "data" / name
    assert ".." not in Path(name).parts and not Path(name).anchor
    if target.exists() and check(item, target.read_bytes()):
        return True
    target.parent.mkdir(exist_ok=True, parents=True)
    for attempt in range(5):
        host, prefix = [("raw.githubusercontent.com","/tangsanli5201/DeepPCB/master/"),
                        ("cdn.jsdelivr.net","/gh/tangsanli5201/DeepPCB@master/"),
                        ("fastly.jsdelivr.net","/gh/tangsanli5201/DeepPCB@master/")][attempt%3]
        try:
            if getattr(local,"host",None) != host:
                local.conn = http.client.HTTPSConnection(host, timeout=12)
                local.host = host
            local.conn.request("GET", prefix + name)
            r = local.conn.getresponse()
            data = r.read()
            if r.status == 200 and check(item, data):
                target.write_bytes(data)
                return True
        except (OSError, http.client.HTTPException):
            local.host = None
        time.sleep(.3)
    print("retry later", name)
    return False


if __name__ == "__main__":
    tree = json.loads(fetch("tree.json", "https://api.github.com/repos/tangsanli5201/DeepPCB/git/trees/"
                            + REV + "?recursive=1").read_bytes())
    assert tree["sha"] == REV and not tree["truncated"]
    if "--files" in sys.argv:
        items = [it for it in tree["tree"] if it["type"] == "blob" and
                 (it["path"].startswith("PCBData/") or it["path"] in ("LICENSE","README.md"))]
        items.sort(key=lambda it:(it["path"].count("/"),it["path"].split("/")[-1]))
        with ThreadPoolExecutor(18) as pool:
            ok = 0
            for i, success in enumerate(pool.map(individual,items),1):
                ok += success
                if i%300==0 or i==len(items):
                    print(ok, i, len(items),flush=True)
        sys.exit(int(ok != len(items)))
    path = fetch("DeepPCB.zip", "https://codeload.github.com/tangsanli5201/DeepPCB/zip/" + REV)
    with zipfile.ZipFile(path) as z:
        prefix = z.namelist()[0].split("/")[0] + "/"
        n = 0
        for item in tree["tree"]:
            name = item["path"]
            if item["type"] != "blob" or not (name.startswith("PCBData/") or name in ("README.md","LICENSE")):
                continue
            data = z.read(prefix + name)
            digest = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
            assert digest == item["sha"], name
            target = ROOT / "data" / name
            assert target.resolve().is_relative_to(ROOT / "data")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            n += 1
    print(n, "verified files", hashlib.sha256(path.read_bytes()).hexdigest())
