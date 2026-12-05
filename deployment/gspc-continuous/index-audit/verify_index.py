"""Offline strict audit of a candidate's archived index chain and leaf commitments.
Signature/OTS-header verification is separate. No issuer, publication or freshness authority.
"""
import argparse,hashlib,json,re,datetime
from pathlib import Path
H=lambda b:hashlib.sha256(b).digest()
def root(ids):
 leaves=[H(b'\0'+bytes.fromhex(x)) for x in ids]
 def walk(a,b):
  if a==b:return H(b'')
  if b-a==1:return leaves[a]
  k=1<<((b-a-1).bit_length()-1)
  return H(b'\1'+walk(a,a+k)+walk(a+k,b))
 return walk(0,len(leaves)).hex()
def audit(p):
 paths=[p/'2026-11-30.json',p/'2026-12-02.json',p/'2026-12-03.json',p/'index.json']
 chain=[json.loads(x.read_bytes()) for x in paths]
 for i,(f,x) in enumerate(zip(paths,chain)):
  if i:
   prior=chain[i-1]
   assert x['prev_index_sha256']==H(paths[i-1].read_bytes()).hex()
   assert x['prev_index_root']==prior['index_root']
   assert x['prev_date']==prior['date'] and x['chain_seq']==prior['chain_seq']+1
   assert x['gap_days']==(datetime.date.fromisoformat(x['date'])-datetime.date.fromisoformat(prior['date'])).days-1
 x=chain[-1];groups=[];ids=[]
 for b in x['batches']:
  slug=b['adapter']+('-'+b['merkle_root'][:12] if sum(y['adapter']==b['adapter'] for y in x['batches'])>1 else '')
  raw=(p/'batches'/(slug+'.json')).read_bytes()
  d=json.loads(raw);a=d['leaves']
  assert d['batch']==slug and d['adapter']==b['adapter']
  assert len(a)==d['n']==b['n_capsules']
  assert all(isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v) for v in a)
  assert a==sorted(set(a)),slug
  assert root(a)==d['merkle_root']==b['merkle_root'],slug
  ids.extend(a)
  groups.append({'batch':slug,'count':len(a),'leaves_file_sha256':H(raw).hex(),'merkle_root':b['merkle_root']})
 assert len(ids)==x['n_capsules_total']==10629
 # The global commitment is over the sorted leaves of all batches; don't assume
 # cross-batch deduplication, explicitly report duplicates if any.
 assert root(sorted(ids))==x['index_root']
 assert root(sorted(b['merkle_root'] for b in x['batches']))==x['root_over_batch_merkle_roots']
 assert all(y['index_root']==x['index_root'] for y in chain)
 return {'schema':'csoai.candidate-index-commitment-audit/0.1','source_revision':'6d83f5dbd573f0518a48087d152b3f98f975414a','chain':[{'date':y['date'],'seq':y['chain_seq'],'sha256':H(f.read_bytes()).hex(),'gap_days':y['gap_days']} for f,y in zip(paths,chain)],'predecessor_links_verified':3,'batches_verified':len(groups),'leaves_verified':len(ids),'unique_across_batches':len(set(ids)),'global_root':x['index_root'],'batch_root_tree':x['root_over_batch_merkle_roots'],'fresh_adapters':sum(v['state']=='FRESH' for v in x['freshness']['adapters'].values()),'batch_results':groups,'scope':'INDEX_CHAIN_AND_LEAF_COMMITMENTS_NOT_CHILD_ARTIFACT_BODY_SIGNATURES_OR_CURRENT_MEASUREMENTS','production_authority':False}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('directory',type=Path);a=p.parse_args();print(json.dumps(audit(a.directory),indent=2))
