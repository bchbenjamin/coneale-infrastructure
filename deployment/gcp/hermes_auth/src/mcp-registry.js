import { randomBytes,createCipheriv,createDecipheriv,timingSafeEqual } from 'node:crypto';
import { readFile,writeFile,rename,unlink } from 'node:fs/promises';
import { createServer } from 'node:http';
import { endpoint,withMcp,discover } from './mcp-upstream.js';

const clientPattern=/^[A-Za-z0-9_.:-]{1,160}$/;
const idPattern=/^[a-z][a-z0-9-]{1,39}$/;
const toolPattern=/^[A-Za-z0-9_.:-]{1,128}$/;
export function selection(form){
  const name=String(form.name||'').trim(),url=endpoint(String(form.url||'')).href;
  const client=String(form.client||'').trim(),token=String(form.token||'');
  const tools=[...new Set(String(form.tools||'').split(',').map(s=>s.trim()).filter(Boolean))];
  if(!idPattern.test(name)||!clientPattern.test(client)||token.length>2048||/[\r\n\x00]/.test(token)||!tools.length||tools.length>30||tools.some(t=>!toolPattern.test(t)))throw Error('Invalid connection fields');
  return {name:'custom-'+name,url,client,token,tools};
}
export class Registry {
  constructor(path,key,transport=withMcp){if(key.length!==32)throw Error('Invalid registry key');this.path=path;this.key=key;this.transport=transport;this.queue=Promise.resolve();}
  async load(){
    let raw;
    try{raw=await readFile(this.path)}catch(e){if(e.code==='ENOENT')return [];throw e;}
    if(raw.length>500000||raw.length<29)throw Error('Invalid registry file');
    const d=createDecipheriv('aes-256-gcm',this.key,raw.subarray(0,12));
    d.setAuthTag(raw.subarray(12,28));
    const data=JSON.parse(Buffer.concat([d.update(raw.subarray(28)),d.final()]).toString());
    if(!Array.isArray(data)||data.length>30)throw Error('Invalid registry data');
    return data;
  }
  async save(rows){
    const nonce=randomBytes(12),c=createCipheriv('aes-256-gcm',this.key,nonce);
    const payload=Buffer.concat([c.update(JSON.stringify(rows)),c.final()]);
    const file=this.path+'.'+randomBytes(8).toString('hex')+'.tmp';
    try{await writeFile(file,Buffer.concat([nonce,c.getAuthTag(),payload]),{mode:0o600,flag:'wx'});await rename(file,this.path);}
    finally{await unlink(file).catch(()=>{});}
  }
  mutate(fn){const next=this.queue.then(async()=>{const rows=await this.load();await fn(rows);await this.save(rows);});this.queue=next.catch(()=>{});return next;}
  async preview(url,token){
    if(typeof token!=='string'||token.length>2048||/[\r\n\x00]/.test(token))throw Error('Invalid token');
    const tools=await this.transport(endpoint(url).href,token,discover);
    const rows=tools.map(({name,description,inputSchema,read_only})=>({name,description,inputSchema,read_only}));
    const encoded=JSON.stringify(rows);
    if(Buffer.byteLength(encoded)>64000||(token&&encoded.includes(token)))throw Error('Tool metadata withheld');
    return rows;
  }
  async add(form){
    const row=selection(form);
    const tools=await this.transport(row.url,row.token,discover);
    const approved=tools.filter(t=>row.tools.includes(t.name)&&t.read_only);
    if(approved.length!==row.tools.length||new Set(approved.map(t=>t.name)).size!==approved.length)throw Error('Every selected tool must be present and marked read-only');
    row.inventory=approved.map(({name,description,inputSchema})=>({name,description,inputSchema}));
    if(Buffer.byteLength(JSON.stringify(row.inventory))>16000)throw Error('Tool schema inventory too large');
    await this.mutate(rows=>{
      if(rows.some(r=>r.name===row.name))throw Error('Connection already exists; remove first to replace');
      if(rows.length>=30)throw Error('Registry is full');
      rows.push(row);
    });
  }
  async remove(name){if(!/^custom-[a-z][a-z0-9-]{1,39}$/.test(name))throw Error('Invalid ID');await this.mutate(rows=>{const i=rows.findIndex(r=>r.name===name);if(i<0)throw Error('Unknown connection');rows.splice(i,1);});}
  async setEnabled(name,enabled){
    if(typeof enabled!=='boolean')throw Error('Invalid connection state');
    await this.mutate(rows=>{
      const row=rows.find(r=>r.name===name);
      if(!row)throw Error('Unknown connection');
      row.enabled=enabled;
    });
  }
  async test(name){
    const row=(await this.load()).find(r=>r.name===name);
    if(!row)throw Error('Unknown connection');
    const current=await this.transport(row.url,row.token,discover);
    return row.inventory.every(approved=>current.some(tool=>tool.name===approved.name&&tool.read_only
      &&tool.description===approved.description&&JSON.stringify(tool.inputSchema)===JSON.stringify(approved.inputSchema)));
  }
  async adminList(){return (await this.load()).map(({name,url,client,tools,enabled})=>({name,url,client,tools,enabled:enabled!==false}));}
  async list(client){return (await this.load()).filter(r=>r.enabled!==false&&r.client===client).map(({name,inventory})=>({name,configured:true,allowed_tools:inventory.map(t=>t.name),tools:inventory}));}
  async call(client,name,tool,args){
    if(!args||typeof args!=='object'||Array.isArray(args)||Buffer.byteLength(JSON.stringify(args))>8192)throw Error('Invalid arguments');
    const row=(await this.load()).find(r=>r.enabled!==false&&r.name===name&&r.client===client&&r.tools.includes(tool));
    if(!row)throw Error('Tool not authorized for this client');
    return this.transport(row.url,row.token,async send=>{
      const tools=await discover(send),current=tools.find(t=>t.name===tool),approved=row.inventory.find(t=>t.name===tool);
      if(!current?.read_only||JSON.stringify(current.inputSchema)!==JSON.stringify(approved.inputSchema)||current.description!==approved.description)throw Error('Tool changed; owner must review again');
      const result=await send('tools/call',{name:tool,arguments:args});
      const clean={integration:name,tool,is_error:!!result.isError,result:result.structuredContent??(result.content||[]).filter(x=>x.type==='text').map(x=>String(x.text))};
      let output=JSON.stringify(clean);
      if(row.token&&output.includes(row.token))throw Error('Credential-like output withheld');
      if(Buffer.byteLength(output)>64000)throw Error('Result exceeds limit');
      return clean;
    });
  }
}
export function broker(registry,token){
  let active=0;
  return createServer(async(req,res)=>{
    const given=Buffer.from(req.headers.authorization||''),expected=Buffer.from('Bearer '+token);
    res.setHeader('content-type','application/json');res.setHeader('cache-control','no-store');
    if(given.length!==expected.length||!timingSafeEqual(given,expected)){res.writeHead(401).end('{}');return;}
    if(req.method!=='POST'||!['/list','/call'].includes(req.url)){res.writeHead(404).end('{}');return;}
    if(active>=2){res.writeHead(429).end('{}');return;}
    active++;
    try{
      let bytes=0;const chunks=[];
      for await(const b of req){bytes+=b.length;if(bytes>12000){res.writeHead(413).end('{}');return;}chunks.push(b);}
      const body=JSON.parse(Buffer.concat(chunks));
      if(!clientPattern.test(body.client_id||''))throw Error('Invalid client');
      const result=req.url==='/list'?await registry.list(body.client_id):await registry.call(body.client_id,body.name,body.tool,body.arguments);
      const output=JSON.stringify(result);if(Buffer.byteLength(output)>96000)throw Error("Registry inventory exceeds limit");res.end(output);
    }catch{res.writeHead(400).end('{"error":"Integration unavailable or not authorized"}');}
    finally{active--;}
  });
}

export function resolveDestination(form,clients){
 const target=String(form.destination||'external');
 if(target==='external'){
   const id=String(form.client||'').trim();
   if(!clientPattern.test(id))throw Error('Invalid external client');
   return id;
 }
 const id=target.startsWith('native:')?target.slice(7):'';
 if(!clientPattern.test(id)||!clients.some(c=>c.client_id===id&&c.client_type==='hermes'))throw Error('Native client unavailable');
 return id;
}
