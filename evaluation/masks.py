"""Synthetic losses on observed station-hours only. Prediction code never sees ranks."""
from random import Random

SEEDS = (11, 23, 47)
BLOCKS = ("block3", "block6", "block12")
SCENARIOS = ("random10", "random30", *BLOCKS, "shared6", "peak20")


def masks(rows, graph, scenario, seed):
    rng = Random(seed)
    hidden = [set() for _ in rows]
    if scenario.startswith("random"):
        cells = [(t,s) for t,row in enumerate(rows) for s in sorted(row)]
        for t,s in rng.sample(cells, round(len(cells)*int(scenario[6:])/100)):
            hidden[t].add(s)
    elif scenario == "peak20":
        for t in rng.sample(range(len(rows)), round(len(rows)*0.25)):
            ranked = sorted(rows[t], key=lambda s: (-rows[t][s], s))
            hidden[t].update(ranked[:round(len(ranked)*0.2)])
    elif scenario in BLOCKS or scenario == "shared6":
        width = 6 if scenario == "shared6" else int(scenario[5:])
        # One untouched hour between scheduled blocks prevents adjacent events merging.
        for t in range(rng.randrange(width), len(rows)-width+1, width+1):
            full = set.intersection(*(set(row) for row in rows[t:t+width]))
            groups = []
            for s in sorted(full):
                if scenario == "shared6":
                    peers = [p for p,_,_ in graph[s][:2]]
                    if len(peers)==2 and full.issuperset(peers):
                        groups.append([s,*peers])
                else:
                    groups.append([s])
            if groups:
                selected = rng.choice(groups)
                for i in range(t,t+width):
                    hidden[i].update(selected)
    else:
        raise ValueError(scenario)
    return hidden
