# Quantum Warehouse: two-robot task allocation

Public research prototype. On a small warehouse grid, allocate six jobs between
two robots so that the last robot finishes as early as possible. This is a
simulated decision-maker, **not** a quantum navigation controller.

```bash
python3 -m unittest -v
python3 quantum_warehouse.py --out results
```

Python 3.10+ standard library only. No ROS installation, GPU, quantum account or
network access is needed. Each map is editable in `scenarios.json`. A and B mark
the two depots, numbers mark jobs, and # marks obstacles. The scenario file is a
JSON object with unique scenario names; each layout is a non-empty array of
non-empty, equally sized row strings. Invalid layouts and duplicate keys fail
before benchmark reports are written.

## How to read it

- `load_costs`: BFS path distance on the grid. Each job is a separate round trip
  from the robot's own depot plus one unit of handling time. That makes job order
  immaterial for this model. There are no collision, charging or time-window
  constraints. The objective is `max(total A time, total B time)`.
- `loads`: Bit i equal to 0 assigns job i to A; 1 assigns it to B. Six jobs give
  64 candidate assignments. Exact enumeration is the reference (no heuristic).
- `greedy`: Do expensive jobs first and put the next on the robot projected to
  finish it sooner. Uniform sampling is a second, weaker comparator.
- `distribution`: Simulates the actual phase and single-qubit X mixing
  operations of QAOA in a CPU statevector; it is not just a renamed randomized
  optimizer. A single QAOA layer is tuned per map with 441 evaluations of
  exact simulator expectation. The diagonal phase reads a full classical cost
  table, so it is not a compiled hardware circuit or a scaling demonstration.
  See [IBM's QAOA guide](https://quantum.cloud.ibm.com/docs/en/tutorials/quantum-approximate-optimization-algorithm).
- `evaluate`: Uses 64 shots × 20 deterministic seeds per sampling method per
  map, and also reports exact per-shot probability. Exact is the baseline for
  quality; neither timing nor advantage on a real QPU was measured. Uniform and
  QAOA have equal draw counts, but not equal setup cost.

## Verified initial results

Recorded main software verification (2026-12-31): [GitHub Actions run 52983294261](https://github.com/youseefahmed794/quantum-warehouse/actions/runs/52983294261) passed 15 unit tests, the CPU Qiskit proof and the benchmark CLI. This is the six-job offline/classical-simulator workflow; the distinct three-job hardware evidence is described separately below. No practical or timing advantage or live robot deployment is established.

Four synthetic maps and one offline map-derived scenario. The following are costs in grid time units and empirical
counts of 64-shot trials sampling an optimum (out of 20).

| Scenario | Exact | Greedy | Uniform hits | CPU QAOA hits |
|---|---:|---:|---:|---:|
| Open aisles | 25 | 25 | 12 | 20 |
| Split with crossing | 19 | 19 | 16 | 20 |
| Clustered left | 23 | 27 | 16 | 20 |
| Detour corridor | 32 | 32 | 8 | 20 |
| ROS warehouse occupancy map (offline) | 185 | 185 | 11 | 20 |

QAOA concentrates probability on the optimum in these simulations; the exact
classical search still gives a guaranteed optimum after inspecting just 64
assignments. QAOA has **no demonstrated practical or timing advantage** here.
See `results/benchmark.json` and CSV for full output.

## Deployment boundary

A normal computer on each robot handles Nav2, sensors, motor commands and
obstacle avoidance. A separate fleet planner can ask an external quantum
service for a candidate assignment; a classic solver should remain the default
and validate any candidate before use. The robot must be able to keep operating
safely without the connection. A Python quantum simulator running on a robot
CPU is still a classical simulation, not onboard quantum processing. Today's
IBM superconducting systems, for example, depend on a support rack and
dilution refrigeration. See [IBM hardware overview](https://quantum.cloud.ibm.com/learning/en/courses/quantum-computing-in-practice/running-quantum-circuits).

## ROS map provenance and hardware handoff

The fifth map uses the PGM from [the Nav2 repository](https://github.com/youseefahmed794/ros2-amr-slam-navigation/blob/a2a4f3eadf8e0be43917740fe8c0a515194f7f42/maps/warehouse_default.pgm),
Git blob `007c98ff8fca1a5b9da74acde80745cf9d24bc50`, under the included upstream MIT notice.
Run `python3 build_map_case.py` to reconstruct the case. The script blocks any
coarse tile containing a non-free pixel (including unknown space), then uses
4-neighbor BFS on 0.5 m tiles. Task handling adds one time unit per job. This
is not live Nav2 planning, collision checking, or a physical run.

> **Hardware update (December 2026):** The three-job circuit later ran on IonQ Forte Enterprise. The known optimum appeared in 30 of 128 shots (23.44%), vs. 25.81% in ideal simulation. [Read the hardware report and reproduce the analysis](results/hardware-ionq-2026-12/). The six-job benchmark remains simulation-only.

The hardware-sized proof uses the **first three** jobs from that map. Qiskit
Statevector, our separate simulator, and the transpiled/OpenQASM round-trip
agree to floating-point precision. The export uses seven CX gates in the
generic three-qubit line; a real backend must transpile it to its own ISA.
`physical_qpu_execution` is false in the CPU proof report. This is a separate artifact from the archived IonQ experiment linked above; CI did not submit a new hardware job.

```bash
python3 -m pip install -r requirements-qiskit.txt
python3 qpu_demo.py
```

To run physical hardware later, use an approved [IBM Open Plan instance](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-platform/plans-overview)
(US East), authenticate using the platform's [credential guide](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/initialize-account),
load `results/three-job-proof.qasm`, transpile to the selected backend and
submit one small job in [Sampler job mode](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/get-started-with-sampler).
Keep credentials off GitHub and out of screenshots. Report backend, measured
counts and shot count separately from the ideal distribution. No account,
paid plan, or physical job is created by this repository.

The next robotics step is a read-only live Nav2 route-cost export, then a
comparison against a stronger classical solver under equal compute budgets.
