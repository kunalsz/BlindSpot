"""Exact station turnover accounting for two observed panels."""
from statistics import fmean


def audit(before, after, deadband=5, overlap_floor=0.5, detail=True):
    a = {s: x for s, x in before.items() if x is not None}
    b = {s: x for s, x in after.items() if x is not None}
    common = sorted(a.keys() & b.keys())
    union = a.keys() | b.keys()
    overlap = len(common) / len(union) if union else None
    first = fmean(a.values()) if a else None
    last = fmean(b.values()) if b else None
    change = last - first if a and b else None
    result = dict(observed=change, matched=None, exit=None, entry=None, turnover=None,
                  overlap=overlap, counts=[len(a), len(b), len(common)], reversal=None,
                  means=[first, last, None, None], status="no common sites")
    if not common:
        return result
    early = fmean(a[s] for s in common)
    late = fmean(b[s] for s in common)
    matched = late - early
    weak = min(abs(change), abs(matched)) <= deadband
    reversal = not weak and change * matched < 0
    if len(common) < 5 or overlap < overlap_floor:
        status = "limited overlap"
    elif weak:
        status = "direction uncertain"
    else:
        status = "direction changes" if reversal else "same direction"
    result.update(matched=matched, exit=early-first, entry=last-late,
                  turnover=change-matched, reversal=reversal, status=status,
                  means=[first, last, early, late])
    if detail:
        rows = []
        for s in union:
            if s not in b:
                kind, delta = "exit", (early-a[s])/len(a)
            elif s not in a:
                kind, delta = "entry", (b[s]-late)/len(b)
            else:
                kind, delta = "matched", (b[s]-a[s])/len(common)
            rows.append(dict(site=s, before=a.get(s), after=b.get(s), kind=kind, delta=delta))
        result["rows"] = sorted(rows, key=lambda r: (-abs(r["delta"]), r["site"]))
    return result
