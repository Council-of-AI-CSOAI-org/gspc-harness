import wasm from './root_growth.wasm';
export default {async fetch(request){
 const path=new URL(request.url).pathname;
 if(request.method!=='GET')return new Response('Read only',{status:405});
 const match=/^\/(variant|growth)\/([0-7])$/.exec(path);
 if(!match)return new Response('SOVOS Rust research: /variant/0..7 or /growth/0..7',{status:path==='/'?200:404});
 try{
   const instance=await WebAssembly.instantiate(wasm,{});
   const {run,result_ptr,memory}=instance.exports;
   const len=run(Number(match[2]),match[1]==='growth'?1:0);
   if(!len||len>100000)throw Error('output bounds');
   const output=new Uint8Array(memory.buffer,result_ptr(),len).slice();
   return new Response(output,{headers:{'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
 }catch{return new Response('Research verification failed',{status:500})}
}};
