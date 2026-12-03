fn main(){
 let args:Vec<String>=std::env::args().collect();
 let mask:u32=args.get(1).expect("mask 0..7").parse().expect("integer");
 let v=if args.get(2).map(String::as_str)==Some("growth"){sovos_root_growth::growth(mask)}else{sovos_root_growth::graph_variant(mask)};
 print!("{}",sovos_root_growth::pretty(&v));
}
