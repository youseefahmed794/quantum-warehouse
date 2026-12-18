# Quantum Warehouse: Three-job experiment on IonQ Forte Enterprise

A three-qubit circuit for assigning three warehouse jobs to two mobile robots ran on **IonQ Forte Enterprise** via Open Quantum. The classical optimum, `100`, appeared **30 times in 128 shots (23.44%)**, compared with **25.81%** in ideal simulation. This validates that the small assignment circuit can run on real hardware and sample the known optimum; it does not establish quantum speedup or better solutions than the classical baseline.

## Experiment

This is the three-job subset of the offline, Nav2-map-derived warehouse layout, not the six-job benchmark. For each assignment, the objective is to minimize the larger of the two robots' planned workloads. Classical enumeration supplies the reference optimum (`100`, objective value 109). Robot workloads come from the offline model; the experiment did not send commands to physical robots or test multi-robot collision avoidance.

| Output (as measured) | Corrected run, counts | Ideal probability |
|:--|--:|--:|
| `000` | 52 | 33.63% |
| `001` | 19 | 18.18% |
| `010` | 24 | 19.94% |
| `011` | 1 | 1.28% |
| `100` | 30 | 25.81% |
| `101` | 0 | 0.42% |
| `110` | 0 | 0.03% |
| `111` | 2 | 0.70% |

The most frequent output was `000` (52/128), not the optimum. Total variation distance (TVD, half the sum of absolute probability differences) between the corrected run and the intended ideal distribution was **0.0785**. Corrected run submitted December 18, 2026 at 22:16 UTC (December 19 in Cairo).

## Why the first run is diagnostic only

In the first submission, Open Quantum's processed representation showed this file's `u3(theta, phi, lambda)` gates expanded with `Rz(phi)` first and `Rz(lambda)` last. The intended chronological sequence is `Rz(lambda)`, then `Ry(theta)`, then `Rz(phi)`, up to global phase. The 256-shot diagnostic distribution was closer to the ideal distribution simulated for the observed converted circuit (TVD 0.0523) than to that of the original circuit (TVD 0.4518). This observation applies to the conversion inspected for that job, not to all Open Quantum jobs.

The corrected submission uses explicit rotations and retains the original measurement map: q0 → meas[0], q2 → meas[1], q1 → meas[2]. The processed circuit was checked for gate ordering and mapping. The included offline check verifies the corrected circuit against the original up to global phase and independently recomputes the ideal outcome probabilities and TVDs.

## Reproduce the analysis without hardware access

```bash
python -m pip install "qiskit==2.6.3"
python verify.py
```

The verifier uses the included original and submitted OpenQASM files and the transcribed portal counts in `counts.json`. The exact submitted file has SHA-256 `bf26f766f4242cb33361c09f78b6d2dc037a80ba9d1c4a0098153d870e4c5348`. See the [project repository](https://github.com/youseefahmed794/quantum-warehouse) for the assignment model and [Open Quantum's QASM submission guide](https://docs.openquantum.com/portal/submitting-jobs/) for the optional hardware workflow. Re-running on hardware may consume credits and produce different counts.

Only one corrected hardware run was measured. The two submissions used different shot counts and different processed circuits; they are not repeated trials. Neither runtime advantage, scalability, nor a live robot deployment was tested.
