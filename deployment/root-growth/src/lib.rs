//! Research-only ordered evidence log using ct-merkle; not a production issuer.
use ct_merkle::{mem_backed_tree::MemoryBackedTree, ConsistencyProof, InclusionProof};
use sha2::{Digest,Sha256};
use serde_json::{json,Value};
use std::{collections::{BTreeMap,BTreeSet},cell::RefCell};
type Tree=MemoryBackedTree<Sha256,Vec<u8>>;
type Graph=BTreeMap<String,Value>;
fn digest(data:&[u8])->String {hex::encode(Sha256::digest(data))}
fn canon(v:&Value)->Vec<u8>{serde_json::to_vec(v).unwrap()}
fn add(g:&mut Graph,kind:&str,payload:&str,parents:Value)->String{
    let v=json!({"schema":"csoai.rooted-evidence-fixture/0.1","kind":kind,"payload_sha256":digest(payload.as_bytes()),"parents":parents});
    let mut b=b"csoai:root-node:v1\0".to_vec();b.extend(canon(&v));
    let id=digest(&b);g.insert(id.clone(),v);id
}
fn measure(g:&mut Graph,source:String,label:&str,method:&str,policy:&str,runtime:&str)->Vec<String>{
    let m=add(g,"measurement",label,json!({"source":source,"method":method,"policy":policy,"runtime":runtime}));
    let c=add(g,"capsule",label,json!({"measurement":m}));
    let r=add(g,"receiver",label,json!({"capsule":c,"runtime":runtime}));
    vec![source,m,c,r]
}
fn tree(ids:impl IntoIterator<Item=String>)->Tree{
    let mut t=Tree::new();for id in ids{t.push(hex::decode(id).unwrap())}t
}
fn root(t:&Tree)->String{hex::encode(t.root().as_bytes())}
fn held(g:&Graph)->Vec<String>{
    let mut seen=BTreeSet::new();
    for v in g.values(){if v["kind"]=="supersession"{seen.insert(v["parents"]["previous"].as_str().unwrap().to_string());}}
    loop{
        let mut extra=Vec::new();
        for (id,v) in g{
            if v["kind"]!="supersession" && v["parents"].as_object().unwrap().values().any(|p|seen.contains(p.as_str().unwrap())){
                extra.push(id.clone());
            }
        }
        let n=seen.len();seen.extend(extra);if seen.len()==n{break}
    }
    seen.into_iter().collect()
}
fn checkpoint(g:&Graph,seq:u32,prev:Option<String>)->Value{
    json!({"schema":"csoai.research-checkpoint/0.1","sequence":seq,"previous_sha256":prev,
        "node_count":g.len(),"root":root(&tree(g.keys().cloned())),"held":held(g),"authority":"RESEARCH_ONLY_NO_RELEASE"})
}
pub fn graph_variant(mask:u32)->Value{
    assert!(mask<8);
    let mut g=Graph::new();
    let method=add(&mut g,"method","variant evaluator",json!({}));
    let policy=add(&mut g,"policy","variant policy",json!({}));
    let runtime=add(&mut g,"runtime","variant runtime",json!({}));
    let mut original=Vec::new();
    for i in 0..3{
        let s=add(&mut g,"source",&format!("source-{i}-old"),json!({}));
        original.push(measure(&mut g,s,&format!("result-{i}-old"),&method,&policy,&runtime));
    }
    let before=g.clone();let c0=checkpoint(&before,0,None);
    let mut expected=Vec::new();
    for (i,branch) in original.iter().enumerate(){
        if mask&(1<<i)!=0{
            expected.extend(branch.clone());
            let n=add(&mut g,"source",&format!("source-{i}-new"),json!({}));
            measure(&mut g,n.clone(),&format!("result-{i}-new"),&method,&policy,&runtime);
            add(&mut g,"supersession",&format!("replace-{i}"),json!({"previous":branch[0],"replacement":n}));
        }
    }
    expected.sort();assert_eq!(held(&g),expected);
    let c1=checkpoint(&g,1,Some(digest(&canon(&c0))));
    json!({"schema":"csoai.synthetic-root-pattern/0.1","mask":mask,"before":before,"after":g,
        "initial_checkpoint":c0,"next_checkpoint":c1,"changed_sources":mask.count_ones(),
        "held_capsules":mask.count_ones(),"unaffected_capsules":3-mask.count_ones(),
        "oracle_matches":true,"deployment_authority":false})
}
fn ordered_log(v:&Value)->(Tree,Tree){
    let a=v["before"].as_object().unwrap();let b=v["after"].as_object().unwrap();
    let old=tree(a.keys().cloned());
    let mut next=old.clone();
    for k in b.keys().filter(|k|!a.contains_key(*k)){next.push(hex::decode(k).unwrap())}
    (old,next)
}
pub fn growth(mask:u32)->Value{
    let v=graph_variant(mask);let (old,next)=ordered_log(&v);
    let a=old.root();let b=next.root();let proof=next.prove_consistency((next.len()-old.len()) as usize);
    let decoded=ConsistencyProof::<Sha256>::try_from_bytes(proof.as_bytes().to_vec()).unwrap();
    assert!(b.verify_consistency(&a,&decoded).is_ok());
    let first=old.get(0).unwrap();let incl=next.prove_inclusion(0);
    let incl_decoded=InclusionProof::<Sha256>::try_from_bytes(incl.as_bytes().to_vec()).unwrap();
    assert!(b.verify_inclusion(first,0,&incl_decoded).is_ok());
    let mut wrong=first.clone();wrong[0]^=1;
    assert!(b.verify_inclusion(&wrong,0,&incl_decoded).is_err());
    let changed_old=tree(old.items().iter().enumerate().map(|(i,x)|if i==0{hex::encode(&wrong)}else{hex::encode(x)}));
    assert!(b.verify_consistency(&changed_old.root(),&decoded).is_err());
    json!({"schema":"csoai.ordered-growth-research/0.1","mask":mask,"old_count":old.len(),"new_count":next.len(),
        "old_log_root":root(&old),"new_log_root":root(&next),"sorted_graph_root":v["next_checkpoint"]["root"],
        "graph_sha256":digest(pretty(&v).as_bytes()),"consistency_proof_bytes":proof.as_bytes().len(),
        "consistency_proof_hex":hex::encode(proof.as_bytes()),"inclusion_proof_bytes":incl.as_bytes().len(),
        "inclusion_proof_hex":hex::encode(incl.as_bytes()),"leaf_hex":hex::encode(first),"leaf_index":0,
        "valid_consistency":true,"valid_inclusion":true,"altered_history_rejected":true,"altered_leaf_rejected":true,
        "scope":"SYNTHETIC_RESEARCH","deployment_authority":false})
}
pub fn pretty(v:&Value)->String{serde_json::to_string_pretty(v).unwrap()+"\n"}
thread_local!{static RESULT:RefCell<Vec<u8>>=RefCell::new(Vec::new());}
#[no_mangle]
pub extern "C" fn run(mask:u32,kind:u32)->u32{
    if mask>7||kind>1{return 0}
    let v=if kind==0{graph_variant(mask)}else{growth(mask)};
    RESULT.with(|r|{let mut b=r.borrow_mut();*b=pretty(&v).into_bytes();b.len() as u32})
}
#[no_mangle]
pub extern "C" fn result_ptr()->*const u8{RESULT.with(|r|r.borrow().as_ptr())}
#[cfg(test)]
mod tests{
use super::*;
#[test]fn all_eight(){for m in 0..8{let v=growth(m);assert_eq!(v["new_count"],15+5*m.count_ones());println!("mask={m} proof_bytes={}",v["consistency_proof_bytes"]);assert!(v["consistency_proof_bytes"].as_u64().unwrap()<=192);}}
#[test]fn exhaustive_prefix_and_inclusion(){
 let mut t=Tree::new();let mut old=Vec::new();
 let mut consistency=0;let mut inclusion=0;let mut corrupted=0;
 for n in 1..=64{
   t.push(format!("leaf-{n}").into_bytes());old.push(t.root());
   for m in 1..=n{
      let p=t.prove_consistency(n-m);
      assert!(t.root().verify_consistency(&old[m-1],&p).is_ok());consistency+=1;
      if !p.as_bytes().is_empty(){let mut b=p.as_bytes().to_vec();b[0]^=1;let q=ConsistencyProof::<Sha256>::try_from_bytes(b).unwrap();assert!(t.root().verify_consistency(&old[m-1],&q).is_err());corrupted+=1}
   }
   for i in 0..n{
      let p=t.prove_inclusion(i);assert!(t.root().verify_inclusion(t.get(i).unwrap(),i as u64,&p).is_ok());inclusion+=1;
      assert!(t.root().verify_inclusion(&b"wrong".to_vec(),i as u64,&p).is_err());corrupted+=1;
   }
 }
 println!("valid_consistency={consistency} valid_inclusion={inclusion} negative_controls={corrupted}");
 assert_eq!(consistency,2080);assert_eq!(inclusion,2080);assert_eq!(corrupted,4096);
}
}
