"""Explicit loopback-only NeMo/TrustyAI REST check and private evidence candidate.

No remote endpoints, implicit secrets, redirects, credential forwarding, model download,
or action execution. Run with operator-controlled local guardrail servers only.
"""
from __future__ import annotations
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from guardrail_evidence import (
    EvidenceError, canonical, digest, make_candidate,
    nemo_observation, trustyai_observation,
)

PATHS = {
    "nemo": "/v1/checks",
    "trustyai": "/api/v2/text/detection/content",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise EvidenceError("HTTP redirect refused; no credential or payload forwarding")


def validate_local_url(value: str, provider: str) -> str:
    if provider not in PATHS:
        raise EvidenceError("unsupported provider")
    u = urllib.parse.urlsplit(value)
    if (u.scheme != "http" or u.hostname not in ("localhost", "127.0.0.1", "::1")
            or u.username or u.password or u.query or u.fragment
            or u.path != PATHS[provider] or not u.port):
        raise EvidenceError("URL must be explicit HTTP loopback with exact provider path")
    return value


def post_local(provider: str, url: str, payload: dict, max_bytes: int = 65536):
    """Send exactly one POST. Only HTTP 200 + a bounded JSON object is accepted."""
    validate_local_url(url, provider)
    if not isinstance(payload, dict):
        raise EvidenceError("request must be JSON object")
    body = canonical(payload)
    if len(body) > max_bytes:
        raise EvidenceError("request too large; no network call made")
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), NoRedirect(), urllib.request.HTTPHandler())
    try:
        with opener.open(req, timeout=5) as resp:
            if resp.status != 200:
                raise EvidenceError("HTTP not 200")
            if "application/json" not in resp.headers.get("Content-Type", ""):
                raise EvidenceError("response is not application/json")
            data = resp.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise EvidenceError("response over size limit")
    except urllib.error.HTTPError as exc:
        raise EvidenceError("guardrail HTTP status " + str(exc.code)) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise EvidenceError("guardrail transport failed; no decision available") from exc
    try:
        parsed = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvidenceError("guardrail response is not valid JSON") from exc
    if not isinstance(parsed, dict):
        raise EvidenceError("guardrail response must be an object")
    return parsed


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--provider", required=True, choices=sorted(PATHS))
    p.add_argument("--url", required=True)
    p.add_argument("--request-file", required=True, type=Path)
    p.add_argument("--policy-id", required=True)
    p.add_argument("--policy-sha256", required=True)
    p.add_argument("--provider-version", required=True)
    p.add_argument("--stage", choices=("input", "output", "tool_call", "tool_result"),
                   default="input")
    p.add_argument("--fixture", action="store_true")
    p.add_argument("--detector-id", action="append", default=[])
    p.add_argument("--threshold", type=float)
    a = p.parse_args(argv)
    try:
        request = json.loads(a.request_file.read_text(encoding="utf-8"))
        request_digest = digest(canonical(request))
        response = post_local(a.provider, a.url, request)
        if a.provider == "nemo":
            norm = nemo_observation(response)
        else:
            if a.threshold is None:
                raise EvidenceError("TrustyAI needs an explicit threshold")
            norm = trustyai_observation(
                response, detector_ids=tuple(a.detector_id),
                threshold=a.threshold, http_status=200)
        receipt = make_candidate(
            norm, provider=a.provider, provider_version=a.provider_version,
            policy_id=a.policy_id, policy_sha256=a.policy_sha256,
            request_sha256=request_digest,
            observed_at=datetime.now(timezone.utc).isoformat(
                timespec="microseconds").replace("+00:00", "Z"),
            stage=a.stage, fixture=a.fixture)
    except (OSError, ValueError, EvidenceError, json.JSONDecodeError) as exc:
        print("HOLD: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
