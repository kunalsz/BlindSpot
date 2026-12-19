"""Create the SAM input directory from a small, explicit allowlist."""
import gzip
import hashlib
import json
from pathlib import Path
from shutil import copyfile

from scripts.dashboard import Archive


def package():
    data = Archive()
    dest = Path(".sam-input")
    dest.mkdir(exist_ok=True)
    build = hashlib.sha256()
    for file in ("blindspot/monitor.py","blindspot/handler.py","blindspot/audit.py","blindspot/service.py","blindspot/replay.py",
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
