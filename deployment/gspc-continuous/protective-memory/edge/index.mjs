import {replay} from './verify.mjs';
import report from '../evidence/report.json';
import otel from '../evidence/otel.json';
import ocsf from '../evidence/ocsf.json';
import raw from '../evidence/public-observation.txt';
export default {fetch(request){
 const path=new URL(request.url).pathname;
 if(request.method!=='GET')return new Response('Read only',{status:405});
 if(!['/','/report','/replay','/otel','/ocsf'].includes(path))return new Response('Not found',{status:404});
 try{
 const verified=replay(report,raw,otel,ocsf);
 const value=path==='/report'?report:path==='/otel'?otel:path==='/ocsf'?ocsf:verified;
 return new Response(JSON.stringify(value,null,2)+'\n',{headers:{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
 }catch{return new Response('Research verification failed',{status:503})}
}};
