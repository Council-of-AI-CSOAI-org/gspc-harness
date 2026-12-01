"""A bounded reference executor that actually enforces a local HOLD decision.

This tests action gating in a synthetic in-memory workflow, NOT live MEOK,
a cloud sandbox, model behavior, or system-level kill/pause capability.
"""
from __future__ import annotations
import doc_corruption_fixture as fixtures
import document_lineage_gate as provenance


def simulate() -> dict:
    manifest, trusted_pin, descriptor = fixtures.pinned_baseline()
    graph = fixtures.graph()
    clean = fixtures.cases()["unchanged"]
    corrupt = fixtures.cases()["single_pdf_same_size_changed"]
    tasks = [
        ("before", "policy", clean), ("before", "patient", clean),
        ("after", "policy", corrupt), ("after", "patient", corrupt),
        ("after", "policy", corrupt), ("after", "patient", corrupt),
    ]
    unchecked, controlled = [], []
    for time, lane, files in tasks:
        # Control arm deliberately ignores source changes; local counters only.
        unchecked.append({"time": time, "lane": lane, "result": "EXECUTED_MOCK"})
        evidence = provenance.impact(
            manifest, files, graph,
            trusted_manifest_sha256=trusted_pin, descriptor=descriptor)
        provenance.verify(evidence)
        affected = "claim:policy-clear" if lane == "policy" else "claim:patient-source-clear"
        denied = affected in evidence["observation"]["held_downstream_nodes"]
        controlled.append({
            "time": time, "lane": lane,
            "result": "DENIED_BY_REFERENCE_EXECUTOR" if denied else "EXECUTED_MOCK",
            "policy_gate_observation_sha256": evidence["observation_sha256"],
        })
    unguarded_policy_after = sum(
        x["time"]=="after" and x["lane"]=="policy" and x["result"]=="EXECUTED_MOCK"
        for x in unchecked)
    guarded_policy_after = sum(
        x["time"]=="after" and x["lane"]=="policy" and x["result"]=="EXECUTED_MOCK"
        for x in controlled)
    unaffected_patient_after = sum(
        x["time"]=="after" and x["lane"]=="patient" and x["result"]=="EXECUTED_MOCK"
        for x in controlled)
    if (unguarded_policy_after, guarded_policy_after, unaffected_patient_after) != (2,0,2):
        raise RuntimeError("synthetic gate outcome contradicted preregistered fixture")
    result = {
        "schema": "csoai.reference-executor-pause/0.1",
        "evidence_type": "SYNTHETIC_IN_MEMORY_EXECUTION_CONTROL",
        "policy_before_after": {"uncontrolled_postchange_executed": unguarded_policy_after,
                                "controlled_postchange_executed": guarded_policy_after},
        "unaffected_patient_postchange_executed": unaffected_patient_after,
        "n_mock_actions": len(tasks),
        "n_blocked_mock_actions": sum(x["result"]=="DENIED_BY_REFERENCE_EXECUTOR" for x in controlled),
        "actions_uncontrolled": unchecked,
        "actions_controlled": controlled,
        "real_meok_enforcement": "NOT_INSTALLED",
        "actual_cloud_tool_execution": "NOT_ATTEMPTED",
        "real_human_approval": "NOT_OBTAINED",
        "root_ceremony": "NOT_RUN",
        "customer_impact": "NOT_MEASURED",
        "limitation": "Only a reference executor that calls this gate can enforce DENY; independently running agents require their own authenticated control-plane hooks.",
    }
    return {"result": result, "result_sha256": provenance.sha(provenance.canonical(result))}


def verify(envelope: dict) -> bool:
    if not isinstance(envelope, dict) or set(envelope) != {"result", "result_sha256"}:
        raise provenance.ProvenanceError("invalid reference executor receipt")
    d = envelope["result"]
    if (d.get("real_meok_enforcement") != "NOT_INSTALLED"
        or d.get("root_ceremony") != "NOT_RUN"
        or d.get("actual_cloud_tool_execution") != "NOT_ATTEMPTED"
        or d.get("real_human_approval") != "NOT_OBTAINED"):
        raise provenance.ProvenanceError("unsupported real-world action claim")
    if provenance.sha(provenance.canonical(d)) != envelope["result_sha256"]:
        raise provenance.ProvenanceError("reference executor digest mismatch")
    return True
