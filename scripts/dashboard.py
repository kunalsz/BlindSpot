"""Read-only development server. Run from the repository root."""
import argparse
import csv
import gzip
import json
from collections import defaultdict
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from blindspot.audit import audit

DATA = Path("data/processed")
EVIDENCE = DATA / "reliability"
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


def rows(name):
    with (EVIDENCE / name).open() as f:
        yield from csv.DictReader(f)


class Archive:
    def __init__(self):
        names = {r["site"]: r["label"].split(", Delhi")[0]
                 for r in rows("cohort.csv") if r["city"] == "Delhi"}
        episodes = [r for r in json.loads((EVIDENCE/"episodes.json").read_text())
                    if r["city"] == "Delhi" and r["season"] == "winter"]
        channels = defaultdict(list)
        for r in rows("channels.csv"):
            if r["site"] in names:
                channels[r["site"],r["first_label"]].append({
                    k: float(r[k]) if r[k] else None for k in
                    ("pm","pm10","no2","temperature","humidity")} | {"time":r["t"]})
        edges = {(r["s1"],r["s2"]): int(r["support"]) for r in rows("edges.csv")}
        for ep in episodes:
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

    def compare(self, start, end, mode):
        sim = self.sim
        if mode in ("masked","control"):
            start,end = sim["start"],sim["end"]
        elif mode != "archive":
            raise ValueError("Unknown mode")
        if start not in self.panel or end not in self.panel or start >= end:
            raise ValueError("Choose two hours in chronological order")
        a,b = self.panel[start], self.panel[end]
        hidden = []
        if mode != "archive":
            shared = [s for s in a if a[s] is not None and b[s] is not None]
            if mode == "masked":
                hidden = sim["hidden"]
            a = {s:a[s] for s in shared}
            b = {s:b[s] for s in shared if s not in hidden}
        result = audit(a,b)
        for row in result.get("rows",[]):
            site = row["site"]
            row.update(earlier_state=self.states[start][site],
                       later_state="Simulated outage" if site in hidden else self.states[end][site],
                       name=self.catalog["names"][site])
        return dict(start=start,end=end,mode=mode,hidden=hidden,**result)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ASSETS:
            file,mime = ASSETS[url.path]
            return self.reply((Path("web")/file).read_bytes(),mime)
        if url.path == "/api/catalog":
            return self.reply(self.server.payload,"application/json")
        if url.path != "/api/audit":
            return self.send_error(404)
        try:
            params = parse_qs(url.query)
            result = self.server.archive.compare(*(params[k][0] for k in ("start","end","mode")))
        except (KeyError,ValueError):
            return self.send_error(400)
        self.reply(json.dumps(result,allow_nan=False).encode(),"application/json")

    def reply(self,body,mime):
        self.send_response(200)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8040)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        server.archive = Archive()
        server.payload = json.dumps(server.archive.catalog,allow_nan=False).encode()
        print(f"http://127.0.0.1:{args.port}",flush=True)
        server.serve_forever()
