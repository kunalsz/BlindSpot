"""Read-only development server. Run from the repository root."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from blindspot.service import Evidence
from scripts.streams import streams
from blindspot.handler import serve

DATA = Path("data/processed")
EVIDENCE = DATA / "reliability"
def rows(name):
    with (EVIDENCE / name).open() as f:
        yield from csv.DictReader(f)


def laboratory(source):
    path = DATA/"reconstruction"/"predictions.jsonl.gz"
    if not path.exists():
        return None
    report = json.loads(Path("reports/reconstruction.json").read_text())
    if report["source"] != source or hashlib.sha256(path.read_bytes()).hexdigest() != report["hashes"]["predictions"]:
        raise ValueError("Rebuild the reconstruction evidence")
    # Spread examples evenly across recorded trials, without selecting by error.
    groups = defaultdict(list)
    with gzip.open(path, "rt") as f:
        for line in f:
            trial = json.loads(line)
            groups[trial["scenario"]].append(trial)
    trials = {}
    for scenario, metrics in report["test"].items():
        events = groups[scenario]
        if len(events) != metrics["points"]["all"]["weighted"]["total"]:
            raise ValueError("Prediction count mismatch")
        trials[scenario] = dict(metrics=metrics["points"],
                                examples=[events[i*len(events)//12] for i in range(12)])
    return dict(trials=trials,gate=report["gate"],targets=report["test_targets"],
                distinct=report["distinct_test_targets"])


class Archive:
    def __init__(self):
        roster = list(rows("cohort.csv"))
        all_names = {r["site"]:r["label"].split(", "+r["city"])[0] for r in roster}
        names = {r["site"]:all_names[r["site"]] for r in roster if r["city"]=="Delhi"}
        all_runs = json.loads((EVIDENCE/"episodes.json").read_text())
        # Keep legacy numeric IDs for Delhi winter bookmarked in the existing API.
        all_runs.sort(key=lambda r: (r["city"],r["season"]) != ("Delhi","winter"))
        episodes = [r for r in all_runs if (r["city"],r["season"])==("Delhi","winter")]
        channels = defaultdict(list)
        for r in rows("channels.csv"):
            if r["site"] in all_names:
                channels[r["site"],r["first_label"]].append({
                    k: float(r[k]) if r[k] else None for k in
                    ("pm","pm10","no2","temperature","humidity")} | {"time":r["t"]})
        edges = {(r["s1"],r["s2"]): int(r["support"]) for r in rows("edges.csv")}
        for ep in all_runs:
            ep["channels"] = channels[ep["site"],ep["first_label"]]
            if len(ep["channels"]) != ep["n_quarters"]:
                raise ValueError("Rebuild the episode archive")
            for h in ep["full_hours"]:
                for edge in h["unusual_edges"]:
                    edge["support"] = edges[tuple(sorted((ep["site"],edge["peer"])))]
        self.panel = defaultdict(dict)
        states = defaultdict(dict)
        with gzip.open(DATA/"panel.csv.gz","rt") as f:
            for r in csv.DictReader(f):
                site = r["station"]
                if site not in names:
                    continue
                dt = datetime.fromisoformat(r["hour_utc"].replace("Z","+00:00"))
                hour = str(dt.astimezone(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None))
                states[hour][site] = (f'{r["valid"]}/4 · {r["state"]}'
                                      if not r["pm25"] else "")
                self.panel[hour][site] = float(r["pm25"]) if r["pm25"] else None
        self.states = states
        hours = sorted(self.panel)
        examples = json.loads(Path("reports/examples.json").read_text())
        if examples["sha256"] != json.loads(Path("data/manifest.json").read_text())["source_sha256"]:
            raise ValueError("Different panel and scan sources")
        self.sim = examples["simulation"]
        lead = examples["1"]["lead"]
        self.catalog = dict(names=names, episodes=episodes, hours=hours,
                            lead=[lead["start"],lead["end"]], sha256=examples["sha256"],
                            availability={s: "".join("1" if self.panel[h][s] is not None else "0"
                                                     for h in hours) for s in names})

        summary = json.loads((EVIDENCE/"summary.json").read_text())
        if summary["source_sha256"] != examples["sha256"]:
            raise ValueError("Different network and panel sources")
        network = dict(names=all_names,comparisons=summary["comparisons"],
                       graph=summary["graph"],strata=summary["missingness"]["strata"],
                       lab=laboratory(examples["sha256"]))
        self.bundle = dict(self.catalog,episodes=all_runs,network=network)
        self.api = Evidence(self.bundle,self.panel,self.states,
                            {k:self.sim[k] for k in ("start","end","hidden")},
                            streams(examples["sha256"]))

    def compare(self, start, end, mode):
        if mode=="archive":
            return self.api.compare(start,end)
        if mode not in ("masked","control"):
            raise ValueError("Unknown mode")
        return self.api.compare(self.sim["start"],self.sim["end"],
                                self.sim["hidden"] if mode=="masked" else None,True)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        event = {"requestContext":{"http":{"method":self.command}},"rawPath":url.path,
                 "queryStringParameters":dict((k,v[0]) for k,v in parse_qs(url.query).items())}
        if self.command=="POST":
            count = int(self.headers.get("Content-Length","0"))
            if not 0 <= count <= 4096:
                return self.send_error(413)
            event["body"] = self.rfile.read(count).decode("utf-8",errors="replace")
        result = serve(event,lambda:self.server.archive.api)
        body = result["body"].encode()
        self.send_response(result["statusCode"])
        for key,value in result["headers"].items():
            self.send_header(key,value)
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_GET


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8040)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        server.archive = Archive()
        print(f"http://127.0.0.1:{args.port}",flush=True)
        server.serve_forever()
