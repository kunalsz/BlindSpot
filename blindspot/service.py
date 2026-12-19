"""Read-only evidence API shared by Lambda and the local dashboard."""
import base64
import hashlib
import json
from statistics import fmean

from .audit import audit
from .replay import THRESHOLD, snapshots


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Evidence:
    def __init__(self, catalog, panel, states, sim, streams=None):
        self.streams = streams or {}
        self.panel, self.states = panel, states
        self.episodes = catalog["episodes"]
        self.catalog = {**catalog, "simulation":sim, "episodes":[
            {key: ep[key] for key in ("site","first_label","last_label","n_quarters","pm","city","season",
                                        "hours_with_divergence","review")}
            | {"id":str(i)} for i,ep in enumerate(self.episodes)]}

    def episode(self, key, hour=None):
        if key not in {r["id"] for r in self.catalog["episodes"]}:
            raise KeyError("Episode not found")
        ep = self.episodes[int(key)]
        output = []
        for point in ep["full_hours"]:
            t = point["hour"]
            if hour is not None and t != hour:
                continue
            if (ep["city"],ep["season"]) != ("Delhi","winter"):
                # Only the Delhi winter hour panel is bundled for live recomputation.
                output.append(point)
                continue
            values = self.panel[t]
            peers = [v for s,v in values.items() if s != ep["site"] and v is not None]
            observed = fmean(peers + [values[ep["site"]]])
            excluded = fmean(peers)
            output.append({**point,"observed_mean":observed,"excluded_mean":excluded,
                           "peer_count":len(peers),"exclusion_delta":excluded-observed})
        if hour is not None and not output:
            raise ValueError("Hour outside episode")
        return {**ep,"full_hours":output}

    def compare(self, start, end, hidden=None, shared=False):
        if (not isinstance(start,str) or not isinstance(end,str) or
                start not in self.panel or end not in self.panel or start>=end):
            raise ValueError("Choose two recorded hours in chronological order")
        a,b = self.panel[start], self.panel[end]
        if shared:
            sites = [s for s in a if a[s] is not None and b[s] is not None]
            a,b = {s:a[s] for s in sites},{s:b[s] for s in sites}
        original_id = digest([self.catalog["sha256"],start,end,shared])
        mode = "control" if shared else "archive"
        if hidden is not None:
            if (not isinstance(hidden,list) or not 1<=len(hidden)<=20 or
                    any(not isinstance(s,str) or b.get(s) is None for s in hidden)
                    or len(set(hidden))!=len(hidden)
                    or len(hidden)>=sum(v is not None for v in b.values())):
                raise ValueError("Choose 1–20 distinct reporting sites and keep one visible")
            mode = "masked"
            b = {s:v for s,v in b.items() if s not in hidden}
        hidden = sorted(hidden or [])
        result = audit(a,b)
        for row in result.get("rows",[]):
            s = row["site"]
            row.update(earlier_state=self.states[start][s],
                       later_state="Simulated outage" if s in hidden else self.states[end][s],
                       name=self.catalog["names"][s])
        return dict(start=start,end=end,mode=mode,hidden=hidden,shared=shared,
                    original_id=original_id,result_id=digest([original_id,hidden]) if hidden else original_id,
                    **result)

    def route(self, method, path, event):
        args = event.get("queryStringParameters") or {}
        if method=="GET":
            if path=="/catalog":
                return self.catalog
            if path=="/episodes":
                if "replay" in args:
                    stream = self.streams[args["replay"]]
                    return dict(site=stream["site"], threshold=THRESHOLD,
                                frames=list(snapshots(**stream)))
                runs = self.catalog["episodes"]
                if args.get("scope") == "network":
                    return runs
                return [r for r in runs if r["city"]=="Delhi" and r["season"]=="winter"]
            if path.startswith("/episodes/"):
                return self.episode(path[len("/episodes/"):],args.get("hour"))
            if path=="/audit":
                mode = args.get("mode","archive")
                if mode not in ("archive","control"):
                    raise ValueError("Unknown panel")
                return self.compare(args.get("start"),args.get("end"),shared=mode=="control")
        if method=="POST" and path=="/simulate":
            body = event.get("body") or ""
            if len(body)>4096:
                raise OverflowError
            if event.get("isBase64Encoded"):
                body = base64.b64decode(body,validate=True).decode()
            if len(body.encode())>4096:
                raise OverflowError
            try:
                payload = json.loads(body)
            except RecursionError as e:
                raise ValueError("Invalid JSON") from e
            if (not isinstance(payload,dict) or set(payload)!={"start","end","hidden","shared"}
                    or type(payload["shared"]) is not bool or payload["hidden"] is None):
                raise ValueError("Invalid simulation")
            return self.compare(**payload)
        raise KeyError("Route not found")
