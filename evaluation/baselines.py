"""Causal replay of observed inputs. Fitted station offsets are directional."""
from collections import defaultdict
from itertools import combinations, groupby
from math import ceil, fsum
from statistics import correlation, median

METHODS = ("last", "median", "weighted")


def ranks(values):
    result = [0.0]*len(values)
    offset = 0
    for _, group in groupby(sorted(range(len(values)), key=values.__getitem__),
                            key=values.__getitem__):
        tied = list(group)
        for i in tied:
            result[i] = offset + (len(tied)+1)/2
        offset += len(tied)
    return result


def fit(rows):
    counts = {s:sum(s in row for row in rows) for s in sorted(set().union(*rows))}
    sites = sorted((s for s,n in counts.items() if n>=100), key=lambda s:(-counts[s],s))
    graph = {s:[] for s in sites}
    for a,b in combinations(sites,2):
        pairs = [(r[a],r[b]) for r in rows if a in r and b in r]
        if len(pairs)<100:
            continue
        x,y = zip(*pairs)
        if min(len(set(x)),len(set(y)))<2:
            continue
        rho = correlation(ranks(x),ranks(y))
        if rho>0:
            shift = median(u-v for u,v in pairs)
            graph[a].append((b,rho**2,shift))
            graph[b].append((a,rho**2,-shift))
    return {s:sorted(edges,key=lambda e:(-e[1],e[0]))[:5] for s,edges in graph.items()}


def predict(visible, last, t, site, graph):
    """last contains only past, genuinely observed measurements."""
    stamp, previous = last.get(site, (None,None))
    age = t-stamp if stamp is not None else None
    peers = [(w,visible[p]+offset) for p,w,offset in graph[site] if p in visible]
    weighted = None
    if len(peers)>=2:
        weighted = max(0,fsum(w*v for w,v in peers)/fsum(w for w,_ in peers))
    estimates = dict(last=previous if age is not None and age<=6 else None,
                     median=median(visible.values()) if visible else None,
                     weighted=weighted)
    return estimates, age, len(peers)


def bucket(age,n):
    lag = "unknown" if age is None else "1" if age==1 else "2-3" if age<=3 else "4-6" if age<=6 else "7+"
    support = "0-1" if n<2 else "2-3" if n<4 else "4-5"
    return lag+"/"+support


def calibrate(events):
    # Repeated masks of a single site-hour cannot increase the bin's sample size.
    errors = defaultdict(dict)
    for event in events:
        for method in METHODS:
            value = event[method]
            if value is None:
                continue
            for key in (method+"/"+event["bin"], method+"/pooled"):
                target = event["time"],event["site"]
                err = abs(value-event["truth"])
                errors[key][target] = max(err,errors[key].get(target,0))
    return {key:dict(n=len(items),radius=sorted(items.values())[ceil(0.9*len(items))-1])
            for key,items in sorted(errors.items()) if len(items)>=100}


def interval(calibration, method, event):
    value = event[method]
    if value is None:
        return None
    for source in (event["bin"],"pooled"):
        entry = calibration.get(method+"/"+source)
        if entry:
            r = entry["radius"]
            return max(0,value-r),value+r,source
    return None
