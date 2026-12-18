"""Export a three-qubit proof-of-execution circuit; never contacts a QPU."""
import json
from pathlib import Path
import cmath
from qiskit import QuantumCircuit, qasm2, transpile
from qiskit.circuit.library import DiagonalGate
from qiskit.quantum_info import Statevector
from qiskit.transpiler import CouplingMap
from quantum_warehouse import HERE, distribution, load_costs, loads, tune


def build_demo():
    layout=json.loads((HERE/"scenarios.json").read_text())["warehouse_nav2_map"]
    jobs,costs=load_costs(layout)
    costs=[row[:3] for row in costs]
    objectives=[max(loads(costs,i)) for i in range(8)]
    expected,gamma,beta,probs=tune(objectives)
    mid=sum(objectives)/len(objectives)
    phase=[cmath.exp(-1j*gamma*(c-mid)/max(objectives)) for c in objectives]
    circuit=QuantumCircuit(3)
    circuit.h(range(3))
    circuit.append(DiagonalGate(phase),range(3))
    circuit.rx(2*beta,range(3))
    actual=Statevector(circuit).probabilities()
    difference=max(abs(a-b) for a,b in zip(actual,probs))
    if difference>1e-10:
        raise RuntimeError("Qiskit and independent CPU simulator disagree")
    circuit.measure_all()
    compiled=transpile(circuit,basis_gates=["u3","cx"],coupling_map=CouplingMap.from_line(3),
                       optimization_level=2,seed_transpiler=21)
    exported=qasm2.dumps(compiled)
    # Check exported circuit end-to-end, including transpiler's bit permutation
    # through the classical measurement wiring.
    reimported=qasm2.loads(exported)
    ideal=Statevector(reimported.remove_final_measurements(inplace=False)).probabilities()
    measurements={reimported.find_bit(i.clbits[0]).index:reimported.find_bit(i.qubits[0]).index
                  for i in reimported.data if i.operation.name=="measure"}
    reconstructed=[0.0]*8
    for mask, prob in enumerate(ideal):
        idx=sum(((mask >> qubit) & 1) << bit for bit,qubit in measurements.items())
        reconstructed[idx]+=float(prob)
    compiled_difference=max(abs(a-b) for a,b in zip(reconstructed,probs))
    if compiled_difference>1e-10:
        raise RuntimeError("compiled QASM does not preserve output distribution")
    return exported,{"jobs":jobs[:3],"scope":"three-qubit ideal CPU verification only",
                     "objective_by_bitstring":dict(zip([format(i,"03b") for i in range(8)],objectives)),
                     "max_abs_probability_difference_qiskit":float(difference),
                     "max_abs_probability_difference_qasm_roundtrip":compiled_difference,
                     "generic_basis_gate_counts":dict(compiled.count_ops()),
                     "ideal_probabilities_by_bitstring":dict(zip([format(i,"03b") for i in range(8)],probs)),
                     "gamma":gamma,"beta":beta,"expected_cost":expected,"physical_qpu_execution":False}


if __name__=="__main__":
    qasm,report=build_demo()
    target=HERE/"results"
    target.mkdir(exist_ok=True)
    (target/"three-job-proof.qasm").write_text(qasm+"\n")
    (target/"three-job-qiskit-verification.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
