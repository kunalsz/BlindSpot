"""Create the SAM input directory from a small, explicit allowlist."""
import csv
import gzip
import hashlib
import json
from pathlib import Path
from shutil import copyfile

from scripts.dashboard import Archive


def peer_data(source):
    root = Path("data/processed/reliability")
    with (root/"cohort.csv").open() as f:
        labels = {r["site"]:r["label"] for r in csv.DictReader(f) if r["city"]=="Delhi"}
    with (root/"edges.csv").open() as f:
        edges = [dict(s1=r["s1"], s2=r["s2"], support=int(r["support"]), rho=float(r["rho"]),
                      center=float(r["center"]), cutoff=float(r["cutoff"]))
                 for r in csv.DictReader(f) if r["city"]=="Delhi"]
    return dict(labels=labels, edges=edges, sha256=source)


def package():
    data = Archive()
    dest = Path(".sam-input")
    dest.mkdir(exist_ok=True)
    build = hashlib.sha256()
    peers = json.dumps(peer_data(data.bundle["sha256"]),allow_nan=False).encode()
    (dest/"delhi-peers.json").write_bytes(peers)
    build.update(peers)
    for file in ("blindspot/briefing.py","blindspot/monitor.py","blindspot/handler.py","blindspot/audit.py","blindspot/service.py","blindspot/replay.py",
                 "web/index.html","web/style.css","web/app.js"):
        target = dest/file
        target.parent.mkdir(exist_ok=True)
        copyfile(file,target)
        build.update(target.read_bytes())
    raw = json.dumps(dict(catalog=data.bundle,panel=data.panel,states=data.states,
                          streams=data.api.streams,sim=data.api.catalog["simulation"]),allow_nan=False).encode()
    payload = gzip.compress(raw,mtime=0)
    (dest/"archive.json.gz").write_bytes(payload)
    version = dict(build=build.hexdigest(),dataset=hashlib.sha256(raw).hexdigest())
    (dest/"version.json").write_text(json.dumps(version))
    print(len(payload),"bytes compressed",version)


if __name__=="__main__":
    package()
