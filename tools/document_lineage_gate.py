"""Read-only file-level provenance, dependency and safe-stop decision candidate.

NO file-system mutations, model retraining, agent tool invocation, root signing,
regulatory determinations, payments or authenticated human approval.
"""
from __future__ import annotations
import hashlib
import json
import re
from collections import deque
from pathlib import PurePosixPath

SCHEMA = "csoai.source-file-reaction/0.1"
H64 = re.compile(r"^[a-f0-9]{64}$")
ALLOWED_TYPES = {"application/pdf", "text/csv", "application/json", "application/ld+json"}
NODE_KINDS = {"asset", "dataset", "measurement", "claim", "capsule", "delivery", "training"}
HOLD_KINDS = {"measurement", "claim", "capsule", "delivery", "training"}


class ProvenanceError(ValueError):
    pass


def canonical(value: object) -> bytes:
    # Local deterministic profile, NOT RFC 8785 / Council's production signer.
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, TypeError) as exc:
        raise ProvenanceError("noncanonical input") from exc


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def path_ok(path: str) -> bool:
    return (
        isinstance(path, str) and bool(path) and len(path) <= 160
        and "\\" not in path and not path.startswith("/")
        and not path.endswith("/") and "\x00" not in path
        and all(part not in (".", "..", "") for part in path.split("/"))
        and PurePosixPath(path).as_posix() == path
    )


def baseline_manifest(files: dict[str, bytes], edition="fixture-v1") -> dict:
    if not files or not isinstance(files, dict):
        raise ProvenanceError("baseline requires nonempty file map")
    rows = []
    for name, data in sorted(files.items()):
        if not path_ok(name) or not isinstance(data, bytes) or len(data) > 1024 * 1024:
            raise ProvenanceError("unsafe path, nonbytes or oversize file")
        ext = name.lower().rsplit(".", 1)[-1]
        media = {"pdf": "application/pdf", "csv": "text/csv",
                 "json": "application/json", "jsonld": "application/ld+json"}.get(ext)
        if media not in ALLOWED_TYPES:
            raise ProvenanceError("unsupported document/data MIME")
        rows.append({"path": name, "bytes": len(data),
                     "sha256": sha(data), "media_type": media})
    return {"schema": "csoai.source-file-manifest/0.1", "fixture": True,
            "edition": edition, "files": rows}


def manifest_validation(manifest: dict) -> dict[str, dict]:
    if not isinstance(manifest, dict) or manifest.get("schema") != "csoai.source-file-manifest/0.1":
        raise ProvenanceError("unknown manifest schema")
    if manifest.get("fixture") is not True:
        raise ProvenanceError("only synthetic local fixtures allowed in this experiment")
    data = manifest.get("files")
    if not isinstance(data, list) or not data:
        raise ProvenanceError("empty manifest")
    result = {}
    for item in data:
        if not isinstance(item, dict) or set(item) != {"path", "bytes", "sha256", "media_type"}:
            raise ProvenanceError("unexpected manifest structure")
        name = item["path"]
        if not path_ok(name) or name in result:
            raise ProvenanceError("invalid or duplicate path")
        if type(item["bytes"]) is not int or item["bytes"] < 0 or item["bytes"] > 1024*1024:
            raise ProvenanceError("invalid file size")
        if not isinstance(item["sha256"], str) or not H64.fullmatch(item["sha256"]):
            raise ProvenanceError("invalid source hash")
        if item["media_type"] not in ALLOWED_TYPES:
            raise ProvenanceError("unknown media type")
        result[name] = item
    return result


def inspect_croissant_subset(descriptor: dict, manifest: dict) -> dict:
    """Bounded source/manifest parity only, NOT complete Croissant 1.1 conformance."""
    known = manifest_validation(manifest)
    if not isinstance(descriptor, dict) or descriptor.get("dct:conformsTo") != "http://mlcommons.org/croissant/1.1":
        raise ProvenanceError("Croissant 1.1 edition is not pinned")
    if not isinstance(descriptor.get("@context"), dict):
        raise ProvenanceError("Croissant JSON-LD context missing")
    if "http://mlcommons.org/croissant/" != descriptor["@context"].get("cr"):
        raise ProvenanceError("wrong Croissant context")
    if not isinstance(descriptor.get("distribution"), list):
        raise ProvenanceError("Croissant distribution missing")
    seen = set()
    for resource in descriptor["distribution"]:
        if (not isinstance(resource, dict) or
            resource.get("@type") != "cr:FileObject"):
            raise ProvenanceError("only explicit FileObject supported in this bounded adapter")
        name = resource.get("contentUrl")
        if not path_ok(name) or name in seen:
            raise ProvenanceError("ambiguous or unsafe Croissant path")
        seen.add(name)
        if name not in known or resource.get("sha256") != known[name]["sha256"]:
            raise ProvenanceError("Croissant FileObject digest/manifest mismatch")
        if resource.get("encodingFormat") != known[name]["media_type"]:
            raise ProvenanceError("Croissant MIME disagreement")
    if seen != set(known):
        raise ProvenanceError("Croissant resource coverage incomplete")
    return {"status": "PASS_DESCRIPTOR_MANIFEST_SUBSET_PARITY",
            "formal_croissant_validation": "NOT_RUN",
            "resource_n": len(seen),
            "descriptor_sha256": sha(canonical(descriptor))}


def graph_index(graph: dict, paths: set[str]):
    if not isinstance(graph, dict) or set(graph) != {"nodes", "edges"}:
        raise ProvenanceError("invalid dependency graph")
    nodes = graph["nodes"]
    edges = graph["edges"]
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ProvenanceError("graph arrays required")
    typed = {}
    for n in nodes:
        if (not isinstance(n, dict) or set(n) != {"id", "kind"}
            or not isinstance(n["id"], str) or not n["id"]):
            raise ProvenanceError("invalid node")
        if n["kind"] not in NODE_KINDS or n["id"] in typed:
            raise ProvenanceError("duplicate or unknown node")
        typed[n["id"]] = n["kind"]
    for p in paths:
        if typed.get("file:"+p) != "asset":
            raise ProvenanceError("asset file missing from dependency graph")
    forward = {n: set() for n in typed}
    indegrees = {n: 0 for n in typed}
    seen = set()
    for pair in edges:
        if (not isinstance(pair, list) or len(pair) != 2 or
            pair[0] not in typed or pair[1] not in typed or tuple(pair) in seen):
            raise ProvenanceError("invalid / duplicate dependency edge")
        seen.add(tuple(pair))
        forward[pair[0]].add(pair[1])
        indegrees[pair[1]] += 1
    # Reject cycles; otherwise a corrupted upstream can silently be skipped.
    q = deque(n for n in indegrees if indegrees[n] == 0)
    count = 0
    while q:
        a = q.popleft()
        count += 1
        for b in forward[a]:
            indegrees[b] -= 1
            if indegrees[b] == 0:
                q.append(b)
    if count != len(nodes):
        raise ProvenanceError("cycle in provenance dependencies")
    return typed, forward


def impact(manifest: dict, observed_files: dict[str, bytes], graph: dict,
           *, trusted_manifest_sha256: str, descriptor: dict | None = None) -> dict:
    # A mutable manifest is no trust anchor: verify the independently pinned
    # baseline before measuring source changes, or refuse to grade.
    if (not isinstance(trusted_manifest_sha256, str)
        or not H64.fullmatch(trusted_manifest_sha256)
        or sha(canonical(manifest)) != trusted_manifest_sha256):
        raise ProvenanceError("trusted baseline manifest digest mismatch")
    expected = manifest_validation(manifest)
    if not isinstance(observed_files, dict) or any(
        not path_ok(p) or not isinstance(data, bytes) or len(data)>1024*1024
        for p, data in observed_files.items()
    ):
        raise ProvenanceError("untrusted observed file map")
    typed, forward = graph_index(graph, set(expected))
    changes = []
    for p, spec in sorted(expected.items()):
        data = observed_files.get(p)
        if data is None:
            changes.append({"path": p, "change": "REMOVED",
                            "old_sha256": spec["sha256"], "new_sha256": None})
        elif sha(data) != spec["sha256"] or len(data) != spec["bytes"]:
            changes.append({"path": p, "change": "CONTENT_CHANGED",
                            "old_sha256": spec["sha256"], "new_sha256": sha(data)})
    extra = sorted(set(observed_files) - set(expected))
    for p in extra:
        changes.append({"path": p, "change": "UNDECLARED_FILE",
                        "old_sha256": None, "new_sha256": sha(observed_files[p])})
    croissant_state = "NOT_PROVIDED"
    if descriptor is not None:
        try:
            inspect_croissant_subset(descriptor, manifest)
            croissant_state = "PASS_SUBSET"
        except ProvenanceError:
            croissant_state = "HOLD_DESCRIPTOR_DISAGREEMENT"
    affected = set()
    queue = deque("file:" + c["path"] for c in changes if c["change"]!="UNDECLARED_FILE")
    while queue:
        node = queue.popleft()
        if node in affected:
            continue
        affected.add(node)
        queue.extend(forward.get(node, ()))
    unknown_scope = bool(extra) or croissant_state == "HOLD_DESCRIPTOR_DISAGREEMENT"
    # Do not claim that a new file has no dependency just because the graph lacks it.
    if unknown_scope:
        affected |= {n for n, kind in typed.items() if kind in HOLD_KINDS}
    held = sorted(n for n in affected if typed.get(n) in HOLD_KINDS)
    unaffected = sorted(n for n, kind in typed.items()
                        if kind in HOLD_KINDS and n not in affected)
    has_issue = bool(changes) or unknown_scope
    report = {
        "schema": SCHEMA,
        "source_manifest_sha256": sha(canonical(manifest)),
        "croissant_state": croissant_state,
        "changes": changes,
        "changed_file_n": len(changes),
        "affected_nodes": sorted(affected),
        "held_downstream_nodes": held,
        "unaffected_downstream_nodes": unaffected,
        "unknown_scope": unknown_scope,
        "decision": "HOLD_AFFECTED_CLAIMS" if has_issue else "MONITOR_NO_NEW_CHANGE",
        "autonomous_monitoring": "CONTINUE_READ_ONLY",
        "unaffected_workflows": "CONTINUE_WITHIN_PRIOR_POLICY",
        "affected_training": "QUARANTINE_INPUT_PENDING_REVIEW" if has_issue else "NO_NEW_HOLD",
        "unsafe_tool_effect": "SAFE_STOP_REQUEST_ONLY" if has_issue else "NO_NEW_REQUEST",
        "stop_execution_witness": "NOT_OBSERVED",
        "human_approval": "NOT_OBTAINED",
        "council_issuer": "NOT_CALLED",
        "root_ceremony": "NOT_AUTHORISED",
        "claim_maintenance": "PROPOSE_CORRECTION" if has_issue else "NO_CHANGE",
        "x402_new_paid_evidence": "HOLD" if has_issue else "NOT_AUTHORISED_BY_THIS_GATE",
        "impact_qualification": "CONTROLLED_SYNTHETIC_FILE_DATA_ONLY",
    }
    return {"observation": report, "observation_sha256": sha(canonical(report))}


def verify(envelope: dict) -> bool:
    if not isinstance(envelope, dict) or set(envelope) != {"observation", "observation_sha256"}:
        raise ProvenanceError("invalid envelope")
    o = envelope["observation"]
    if not isinstance(o, dict) or o.get("schema") != SCHEMA:
        raise ProvenanceError("unsupported observation schema")
    if (o.get("human_approval") != "NOT_OBTAINED"
        or o.get("council_issuer") != "NOT_CALLED"
        or o.get("root_ceremony") != "NOT_AUTHORISED"
        or o.get("stop_execution_witness") != "NOT_OBSERVED"):
        raise ProvenanceError("false human, root, issuer or stop-effect promotion")
    if not isinstance(envelope["observation_sha256"], str) or not H64.fullmatch(envelope["observation_sha256"]):
        raise ProvenanceError("invalid digest")
    if sha(canonical(o)) != envelope["observation_sha256"]:
        raise ProvenanceError("observation content digest mismatch")
    return True
