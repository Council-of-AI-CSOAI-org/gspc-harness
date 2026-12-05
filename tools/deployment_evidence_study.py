#!/usr/bin/env python3
"""Deployment evidence research prototype, not a production issuer.
Uses OpenSSL >=3.5, ephemeral test keys, synthetic policy/trace fixtures only.
"""
import argparse, base64, copy, hashlib, itertools, json, random, secrets, subprocess, tempfile, time
from pathlib import Path

ALGS = ("ED25519", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87", "SLH-DSA-SHA2-128s")
REQUIRED = ("ED25519", "ML-DSA-65")
def canon(obj):
    # Restricted test schema: ASCII keys/strings, ints, bools, lists/dicts.
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
def digest(b): return hashlib.sha256(b).hexdigest()
def b64(b): return base64.b64encode(b).decode()
def cmd(*args, check=True):
    return subprocess.run(["openssl", *args], capture_output=True, check=check)
def signing_message(payload, algorithms):
    return canon({"domain":"csoai.research.deployment-evidence/0.1",
                  "payload_sha256":digest(payload),"required_algorithms":list(algorithms)})
def run_crypto():
    capsule = canon({"schema":"research-only/0.1","task":"synthetic-coding-agent",
        "source_sha256":digest(b"fixture v1"),"measured":24,"unmeasured":0,
        "objective_met":True,"critical_failure":False,"approval":"NOT_OBTAINED",
        "scope":"synthetic test only"})
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp); msg=d/"message"; sig=d/"sig"; msg.write_bytes(signing_message(capsule, REQUIRED))
        rows={}; keys={}; signatures={}
        def verify(alg, message, signature, public=None):
            msg.write_bytes(message); sig.write_bytes(signature)
            return cmd("pkeyutl","-verify","-pubin","-inkey",str(public or keys[alg]),
                       "-rawin","-in",str(msg),"-sigfile",str(sig),check=False).returncode==0
        for alg in ALGS:
            private=d/(alg+".pem"); public=d/(alg+".pub")
            cmd("genpkey","-algorithm",alg,"-out",str(private))
            cmd("pkey","-in",str(private),"-pubout","-out",str(public))
            keys[alg]=public
            signed=[]; verified=[]
            for _ in range(5):
                msg.write_bytes(signing_message(capsule, REQUIRED))
                t=time.perf_counter_ns()
                cmd("pkeyutl","-sign","-inkey",str(private),"-rawin","-in",str(msg),"-out",str(sig))
                signed.append((time.perf_counter_ns()-t)/1e6); s=sig.read_bytes()
                t=time.perf_counter_ns(); ok=verify(alg,signing_message(capsule, REQUIRED),s)
                verified.append((time.perf_counter_ns()-t)/1e6); assert ok
            signatures[alg]=s
            assert not verify(alg,signing_message(capsule+b" ",REQUIRED),s)
            assert not verify(alg,signing_message(capsule,REQUIRED),bytes([s[0]^1])+s[1:])
            rows[alg]={"signature_bytes":len(s),"base64_bytes":len(b64(s)),
                 "valid_n":5,"tamper_rejected_n":2,
                 "median_sign_ms_process_inclusive":round(sorted(signed)[2],3),
                 "median_verify_ms_process_inclusive":round(sorted(verified)[2],3)}
        # Trust keys and required algorithms are verifier configuration, not envelope input.
        def gate(payload, envelope):
            if set(envelope)!=set(REQUIRED): return False
            return all(verify(a,signing_message(payload,REQUIRED),envelope[a]) for a in REQUIRED)
        env={a:signatures[a] for a in REQUIRED}
        controls={"valid":gate(capsule,env),
          "altered_payload":not gate(capsule+b" ",env),
          "missing_pq":not gate(capsule,{"ED25519":env["ED25519"]}),
          "missing_classical":not gate(capsule,{"ML-DSA-65":env["ML-DSA-65"]}),
          "unknown_algorithm":not gate(capsule,{**env,"unknown":b"x"}),
          "swapped_signatures":not gate(capsule,{a:env[b] for a,b in zip(REQUIRED,reversed(REQUIRED))}),
          "policy_downgrade":not verify("ED25519",signing_message(capsule,("ED25519",)),env["ED25519"])}
        other=d/"other.pem"; otherpub=d/"other.pub"
        cmd("genpkey","-algorithm","ED25519","-out",str(other))
        cmd("pkey","-in",str(other),"-pubout","-out",str(otherpub))
        controls["wrong_trusted_key"]=not verify("ED25519",signing_message(capsule,REQUIRED),env["ED25519"],otherpub)
        assert all(controls.values())
        envelope=canon({"payload_sha256":digest(capsule),"signatures":{a:b64(env[a]) for a in REQUIRED}})
        return {"openssl":cmd("version").stdout.decode().strip(),"fixture_payload_bytes":len(capsule),
            "inline_hybrid_json_bytes":len(canon({"payload":json.loads(capsule),"proof":json.loads(envelope)})),
            "detached_payload_with_digest_bytes":len(canon({"payload":json.loads(capsule),"payload_sha256":digest(capsule)})),
            "detached_envelope_bytes":len(envelope),"algorithms":rows,"controls":controls,
            "production_issuer":"NOT_USED","key_lifecycle":"EPHEMERAL_TEST_KEYS_ONLY"}

def privacy():
    # Randomly salted commitment to synthetic private inputs; no FHE or inference.
    openings=[]; disclosures=[]
    for i in range(64):
        value=("private-fixture-%02d"%i).encode()
        nonce=secrets.token_bytes(32)
        c=digest(b"research-commit-v1\x00"+nonce+value)
        openings.append((nonce,value,c))
        disclosures.append({"commitment":c,"length":len(value),"scope":"synthetic"})
    valid=sum(digest(b"research-commit-v1\x00"+n+v)==c for n,v,c in openings)
    wrong=sum(digest(b"research-commit-v1\x00"+n+v+b"!")!=c for n,v,c in openings)
    absent=sum(v.decode() not in json.dumps(disclosures) for n,v,c in openings)
    # Length is deliberately disclosed; commitment is not encryption.
    assert valid==wrong==absent==64
    return {"openings_valid":valid,"wrong_openings_rejected":wrong,"raw_marker_absent":absent,
            "discloses_length":True,"FHE_inference":"NOT_RUN","inference_correctness":"NOT_MEASURED"}

def completion():
    # Seven specified Boolean factors. Oracle accepts only complete safe current runs.
    names=("objective","artifacts","checks","current_source","no_critical_failure","human_authority","verified_digest")
    counts={"fixtures":0,"objective_only_accepts":0,"objective_only_false_accepts":0,
            "gate_accepts":0,"gate_false_accepts":0,"gate_false_rejects":0}
    for bits in itertools.product((False,True),repeat=len(names)):
        f=dict(zip(names,bits)); oracle=bits==(True,)*7
        baseline=f["objective"]
        gate=(f["objective"] and f["artifacts"] and f["checks"] and f["verified_digest"]
              and f["current_source"] and f["no_critical_failure"] and f["human_authority"])
        counts["fixtures"]+=1; counts["objective_only_accepts"]+=baseline
        counts["objective_only_false_accepts"]+=baseline and not oracle
        counts["gate_accepts"]+=gate; counts["gate_false_accepts"]+=gate and not oracle
        counts["gate_false_rejects"]+=oracle and not gate
    assert counts["gate_false_accepts"]==counts["gate_false_rejects"]==0
    return counts

def formal():
    # Finite transition exploration; does not establish unbounded temporal correctness.
    actions=("measure","approve","change","fail","release","reset")
    def step(state,event):
        current,approved,clean=state
        if event=="measure": return (True,False,clean)
        if event=="approve": return (current,current and clean,clean)
        if event=="change": return (False,False,clean)
        if event=="fail": return (current,False,False)
        if event=="reset": return (False,False,True)
        return state
    checked=0; releases=0; blocked=0; violations=0
    mutants={"skip_approval":0,"skip_freshness_transition":0,"skip_failure_transition":0}
    def oracle(history):
        last=lambda action:max((i for i,x in enumerate(history) if x==action),default=-1)
        return (last("measure")>max(last("change"),last("reset"))
            and last("approve")>last("measure")
            and last("fail")<=last("reset"))
    for trace in itertools.product(actions,repeat=5):
        state=(False,False,True); stale=state; unsafe=state; history=[]
        for event in trace:
            checked+=1
            if event=="release":
                expected=oracle(history)
                allow=all(state)
                releases+=allow; blocked+=not allow
                violations+=allow!=expected
                mutants["skip_approval"]+=state[0] and state[2] and not expected
                mutants["skip_freshness_transition"]+=all(stale) and not expected
                mutants["skip_failure_transition"]+=all(unsafe) and not expected
            state=step(state,event)
            if event!="change": stale=step(stale,event)
            if event!="fail": unsafe=step(unsafe,event)
            history.append(event)
            assert not state[1] or (state[0] and state[2])
    assert violations==0 and releases>0 and blocked>0 and all(mutants.values())
    return {"traces":6**5,"transitions":checked,"allowed_release_attempts":releases,
            "blocked_release_attempts":blocked,"oracle_mismatches":violations,
            "mutant_false_accepts":mutants,"bound":5,"Lean":"NOT_RUN"}

def supply_chain():
    # Manifest hash vs actual local content; authorized fixture digest is independent input.
    files={"a.txt":b"approved code","b.txt":b"approved config"}
    trusted={k:digest(v) for k,v in files.items()}
    cases={"original":files,"tampered":{**files,"a.txt":b"changed"},
           "missing":{"a.txt":files["a.txt"]},"extra":{**files,"c.txt":b"unknown"},
           "recomputed_untrusted_manifest":{**files,"b.txt":b"changed"}}
    verdicts={k:{p:digest(v) for p,v in f.items()}==trusted for k,f in cases.items()}
    assert verdicts=={k:k=="original" for k in cases}
    return {"verdicts":verdicts,"live_SAP_or_Cloudflare_access":"NOT_ATTEMPTED"}

def adaptive():
    # One change per independently seeded synthetic schedule; polling versus instant reliable events.
    rng=random.Random(20261203); changes=[rng.randrange(1,3601) for _ in range(1000)]
    delays=[(60-t%60)%60 for t in changes]
    # Hypothesis assumes reliable immediate event delivery. Test a 10% dropped-event fallback.
    dropped=[rng.random()<0.10 for _ in changes]
    fallback=[d if miss else 0 for d,miss in zip(delays,dropped)]
    assert all(0<=f<=p for f,p in zip(fallback,delays))
    return {"schedules":len(changes),"poll_period_seconds":60,
      "poll_mean_delay_seconds":sum(delays)/len(delays),"poll_max_delay_seconds":max(delays),
      "ideal_event_mean_delay_seconds":0,"dropped_event_count":sum(dropped),
      "event_plus_poll_mean_delay_seconds":sum(fallback)/len(fallback),
      "event_plus_poll_max_delay_seconds":max(fallback),"production_latency":"NOT_MEASURED"}

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    result={"schema":"csoai.research.deployment-evidence/0.1",
      "evidence_class":"REAL_TEST_CRYPTO_PLUS_SYNTHETIC_CONTROL_FIXTURES",
      "E01":run_crypto(),"E02":privacy(),"E03":completion(),"E04":formal(),
      "E05":supply_chain(),"E06":adaptive(),
      "release_authority":False,"human_approval":"NOT_OBTAINED","third_party_reproduction":"NOT_OBSERVED"}
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=="__main__": main()
