"""Ephemeral Ed25519 checkpoint test. No Council keys, timestamps or approvals."""
import json, subprocess, tempfile, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tools"))
from rooted_capsule import fixture, canonical

def run(*args, check=True):
    return subprocess.run(["openssl",*args],capture_output=True,check=check)
def main():
    repo=Path(__file__).resolve().parents[2]
    f=fixture(repo/"evidence/corrections-attestation-20261201/verified_receipt.json")
    controls={}
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp); key=d/"key"; pub=d/"pub"; other=d/"other"; msg=d/"msg"; sig=d/"sig"
        run("genpkey","-algorithm","ED25519","-out",str(key))
        run("pkey","-in",str(key),"-pubout","-out",str(pub))
        run("genpkey","-algorithm","ED25519","-out",str(other))
        checkpoint=f["next_checkpoint"]
        def message(c): return b"csoai:research-checkpoint:v1\x00"+canonical(c)
        msg.write_bytes(message(checkpoint))
        run("pkeyutl","-sign","-inkey",str(key),"-rawin","-in",str(msg),"-out",str(sig))
        def verify(public,as_public=True):
            args=["pkeyutl","-verify","-inkey",str(public),"-rawin","-in",str(msg),"-sigfile",str(sig)]
            if as_public: args.insert(2,"-pubin")
            return run(*args,check=False).returncode==0
        controls["valid"]=verify(pub)
        controls["wrong_key_rejected"]=not verify(other,False)
        for field,value in [("root","0"*64),("previous_sha256","0"*64),("held",[]),("authority","APPROVED")]:
            msg.write_bytes(message(dict(checkpoint,**{field:value})))
            controls[field+"_mutation_rejected"]=not verify(pub)
        assert all(controls.values()),controls
    print(json.dumps({"controls":controls,"scope":"EPHEMERAL_TEST_KEY_ONLY","production_ceremony":"NOT_RUN"},sort_keys=True))
if __name__=="__main__":main()
