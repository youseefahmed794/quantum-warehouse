from pathlib import Path
from hashlib import sha256
import json
import math

from qiskit import qasm2
from qiskit.quantum_info import Operator, Statevector

root = Path(__file__).resolve().parent
data = json.loads((root / "counts.json").read_text())
reference = root / "three-job-proof.qasm"
submitted = root / "three-job-explicit-rotations.qasm"
expected_hash = "bf26f766f4242cb33361c09f78b6d2dc037a80ba9d1c4a0098153d870e4c5348"
assert sha256(submitted.read_bytes()).hexdigest() == expected_hash
original, corrected = (qasm2.load(str(p)) for p in (reference, submitted))

def measurement_map(circuit):
    return sorted((circuit.find_bit(row.qubits[0]).index,
                   circuit.find_bit(row.clbits[0]).index)
                  for row in circuit.data if row.operation.name == "measure")

mapping = measurement_map(corrected)
assert measurement_map(original) == mapping == [(0, 0), (1, 2), (2, 1)]
original_unitary = original.remove_final_measurements(inplace=False)
corrected_unitary = corrected.remove_final_measurements(inplace=False)
assert Operator(original_unitary).equiv(Operator(corrected_unitary))

def probabilities(circuit):
    result = [0.] * 8
    for quantum_state, probability in enumerate(Statevector.from_instruction(circuit).probabilities()):
        classical_state = sum(((quantum_state >> q) & 1) << c for q, c in mapping)
        result[classical_state] += float(probability)
    return result

def measured(run):
    counts = run["counts"]
    assert len(counts) == 8 and all(type(n) is int and n >= 0 for n in counts)
    assert sum(counts) == run["shots"] > 0
    return [n / run["shots"] for n in counts]

def tvd(a, b):
    assert len(a) == len(b) == 8 and math.isclose(sum(a), 1) and math.isclose(sum(b), 1)
    return 0.5 * sum(abs(x - y) for x, y in zip(a, b))

ideal = probabilities(original_unitary)
parity = max(abs(a - b) for a, b in zip(ideal, probabilities(corrected_unitary)))
assert parity < 1e-12
sample = measured(data["corrected"])
diagnostic = measured(data["diagnostic"])
opt = data["bitstrings"].index(data["classical_optimum"])
print(f"Equivalent up to global phase; maximum probability delta: {parity:.3g}")
print(f"Optimal assignment: {data['classical_optimum']}")
print(f"Ideal: {ideal[opt]:.8%}; corrected hardware: {sample[opt]:.8%}")
print(f"Corrected run vs intended ideal TVD: {tvd(sample, ideal):.9f}")
print(f"Diagnostic run vs intended ideal TVD: {tvd(diagnostic, ideal):.9f}")
print(f"Diagnostic run vs archived converted ideal TVD: {tvd(diagnostic, data['diagnostic']['ideal_after_observed_portal_conversion']):.9f}")
