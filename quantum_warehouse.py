"""Compare warehouse task assignment baselines and simulated QAOA on two AMRs."""
import argparse
from collections import deque
from collections.abc import Mapping
import csv
import json
import math
from numbers import Integral, Real
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent


def load_costs(layout):
    if (not isinstance(layout, (list, tuple)) or not layout
            or any(not isinstance(row, str) or not row for row in layout)):
        raise ValueError("map must be a non-empty sequence of non-empty row strings")
    if any(len(row) != len(layout[0]) for row in layout):
        raise ValueError("use a rectangular map")
    markers = {}
    for y, row in enumerate(layout):
        for x, c in enumerate(row):
            if c in ".#":
                continue
            if c not in "AB12345678" or c in markers:
                raise ValueError("invalid or duplicate map marker")
            markers[c] = (x, y)
    tasks = sorted(set(markers) - {"A", "B"})
    if not {"A", "B"} <= markers.keys() or not tasks:
        raise ValueError("need two robot depots A/B and at least one job")
    costs = []
    for robot in "AB":
        depot = markers[robot]
        dist = {depot: 0}
        queue = deque([depot])
        while queue:
            x, y = queue.popleft()
            for p in ((x+1,y), (x-1,y), (x,y+1), (x,y-1)):
                px, py = p
                if (0 <= py < len(layout) and 0 <= px < len(layout[0])
                        and layout[py][px] != "#" and p not in dist):
                    dist[p] = dist[x,y]+1
                    queue.append(p)
        if any(markers[t] not in dist for t in tasks):
            raise ValueError(f"unreachable job from depot {robot}; benchmark not run")
        costs.append([2*dist[markers[t]] + 1 for t in tasks])
    return tasks, costs


def _validated_costs(costs):
    """Two equally sized, non-empty rows of finite non-negative travel costs."""
    try:
        a, b = costs
        if any(isinstance(row, (str, bytes, Mapping))
               or not hasattr(row, "__getitem__") for row in (a, b)):
            raise ValueError
        count = len(a)
        if not count or len(b) != count:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("costs must contain two non-empty rows of equal length") from None
    for row in (a, b):
        for value in row:
            if (isinstance(value, bool) or not isinstance(value, Real)
                    or value < 0
                    or (not isinstance(value, Integral) and not math.isfinite(value))):
                raise ValueError("job costs must be finite non-negative real numbers")
    return a, b


def loads(costs, mask):
    """Decode exactly one assignment bit per job; reject malformed candidates."""
    a, b = _validated_costs(costs)
    if (isinstance(mask, bool) or not isinstance(mask, Integral)
            or not 0 <= mask < (1 << len(a))):
        raise ValueError("mask must be an integer assignment in [0, 2^jobs)")
    mask = int(mask)
    return (sum(v for i, v in enumerate(a) if not mask >> i & 1),
            sum(v for i, v in enumerate(b) if mask >> i & 1))


def greedy(costs):
    """Longest easy jobs first, assign to robot with cheaper projected finish."""
    a, b = _validated_costs(costs)
    la = lb = mask = 0
    for i in sorted(range(len(a)), key=lambda i: (-min(a[i],b[i]), i)):
        if la+a[i] <= lb+b[i]:
            la += a[i]
        else:
            lb += b[i]
            mask |= 1 << i
    return mask


def distribution(energies, layers):
    """Statevector of H^n|0>, followed by each exp(-iγ C), exp(-iβ sum X)."""
    size = len(energies)
    if size < 2 or size & (size-1):
        raise ValueError("expected 2^n energies")
    state = [1/math.sqrt(size)+0j] * size
    for gamma, beta in layers:
        for i, cost in enumerate(energies):
            angle = -gamma * cost
            state[i] *= complex(math.cos(angle), math.sin(angle))
        c, s = math.cos(beta), -1j * math.sin(beta)
        bit = 1
        while bit < size:
            for i in range(size):
                if i & bit:
                    continue
                j = i | bit
                a, b = state[i], state[j]
                state[i], state[j] = c*a+s*b, s*a+c*b
            bit <<= 1
    probs = [abs(z)**2 for z in state]
    norm = math.fsum(probs)
    return [p/norm for p in probs]


def tune(objectives, grid=21):
    """Classical grid search p=1, using expected cost, not optimum hit labels."""
    high = max(objectives)
    # Multiplicative scaling (largest objective) plus midpoint shift set phase
    # scale without using the location of the exact optimum.
    mid = math.fsum(objectives)/len(objectives)
    energies = [(v-mid)/max(abs(high), 1) for v in objectives]
    winner = None
    for i in range(grid):
        gamma = 10*math.pi * i/(grid-1)
        for j in range(grid):
            beta = math.pi * j/(grid-1)
            probs = distribution(energies, [(gamma, beta)])
            expected = math.fsum(v*p for v, p in zip(objectives, probs))
            if winner is None or expected < winner[0] - 1e-12:
                winner = expected, gamma, beta, probs
    return winner


def evaluate(layout, shots=64, seeds=20, grid=21):
    jobs, costs = load_costs(layout)
    scores = [max(loads(costs, mask)) for mask in range(1 << len(jobs))]
    optimal = min(scores)
    winners = [i for i, cost in enumerate(scores) if cost == optimal]
    greedy_mask = greedy(costs)
    expected, gamma, beta, probs = tune(scores, grid)
    def record(weights):
        best = [min(scores[k] for k in random.Random(seed).choices(
                    range(len(scores)), weights=weights, k=shots)) for seed in range(seeds)]
        return dict(expected_cost=math.fsum(c*p for c,p in zip(scores,weights)),
                    single_shot_optimal_probability=math.fsum(weights[i] for i in winners),
                    trials_hitting_optimum=sum(x == optimal for x in best),
                    mean_best_cost=math.fsum(best)/seeds, best_cost_by_seed=best)
    assignment = {robot:[job for k,job in enumerate(jobs)
                         if (winners[0] >> k & 1) == i]
                  for i,robot in enumerate("AB")}
    return dict(jobs=jobs,costs=costs,assignments=len(scores),optimal_cost=optimal,
                optimum_count=len(winners),exact_example=assignment,
                greedy_cost=scores[greedy_mask],uniform=record([1/len(scores)]*len(scores)),
                qaoa=record(probs),theta=dict(gamma=gamma,beta=beta),
                shots_per_trial=shots,seeds=seeds,circuit_evaluations=grid*grid)


def unique_scenario_keys(pairs):
    """Reject duplicate JSON keys rather than silently discard a scenario."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scenarios",type=Path,default=HERE/"scenarios.json")
    p.add_argument("--shots",type=int,default=64)
    p.add_argument("--seeds",type=int,default=20)
    p.add_argument("--grid",type=int,default=21)
    p.add_argument("--out",type=Path,default=Path("results"))
    args=p.parse_args()
    if not (1 <= args.shots <= 10000 and 1 <= args.seeds <= 1000 and 2 <= args.grid <= 51):
        p.error("out of range: shots 1–10000, seeds 1–1000, grid 2–51")
    try:
        scenarios=json.loads(args.scenarios.read_text(), object_pairs_hook=unique_scenario_keys)
        if not isinstance(scenarios, dict) or not scenarios:
            raise ValueError("scenarios must be a non-empty object")
        results={name:evaluate(layout,args.shots,args.seeds,args.grid)
                 for name,layout in scenarios.items()}
    except (TypeError,ValueError,OSError) as exc:
        p.error(str(exc))
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"benchmark.json").write_text(json.dumps(results,indent=2)+"\n")
    headers=["scenario","jobs","exact_cost","greedy_cost","uniform_p_optimal",
             "qaoa_p_optimal","uniform_hits","qaoa_hits","shots","seeds"]
    with (args.out/"benchmark.csv").open("w",newline="") as out:
        writer=csv.writer(out)
        writer.writerow(headers)
        for name,r in results.items():
            a,b=r["uniform"],r["qaoa"]
            row=[name,len(r["jobs"]),r["optimal_cost"],r["greedy_cost"],
                 round(a["single_shot_optimal_probability"],5),
                 round(b["single_shot_optimal_probability"],5),
                 a["trials_hitting_optimum"],b["trials_hitting_optimum"],
                 r["shots_per_trial"],r["seeds"]]
            writer.writerow(row)
            print(" | ".join(map(str,row)))


if __name__=="__main__":
    main()
