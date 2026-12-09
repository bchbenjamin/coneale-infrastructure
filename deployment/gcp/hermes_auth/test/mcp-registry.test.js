import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,readFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {randomBytes} from 'node:crypto';
import {endpoint,publicIPv4,discover} from '../src/mcp-upstream.js';
import {Registry,broker,selection} from '../src/mcp-registry.js';
const schema={type:'object',properties:{query:{type:'string'}}};
const form={name:'docs',url:'https://docs.example.com/mcp',token:'fixture-upstream-secret',client:'oauth-fixture',tools:'search'};
function fixture(){
 let tools=[{name:'search',description:'Search',inputSchema:schema,annotations:{readOnlyHint:true}},{name:'delete',annotations:{readOnlyHint:false}}],calls=0;
 return {get calls(){return calls},set tools(v){tools=v},transport:async(_u,_t,fn)=>fn(async(method,args)=>{if(method==='tools/list')return {tools};if(method==='tools/call'){calls++;return {content:[{type:'text',text:'fixture result'}]};}throw Error('Unexpected method');})};
}
test('HTTPS and public IPv4 policy denies private, ambiguous or alternate origins',()=>{
 for(const u of ['http://example.com/mcp','https://127.0.0.1/mcp','https://[::1]/mcp','https://metadata.google.internal/mcp','https://a.example.com:1234/mcp','https://user:pw@a.example.com/mcp','https://a.example.com/mcp?token=secret','https://localhost/mcp','https://host.local./mcp'])assert.throws(()=>endpoint(u));
 assert.equal(endpoint(form.url).href,form.url);
 for(const ip of ['0.0.0.0','10.0.0.1','100.64.0.1','127.0.0.1','169.254.169.254','172.16.0.1','192.168.1.1','192.0.2.1','198.18.0.1','198.51.100.1','203.0.113.1','224.0.0.1','::1'])assert.equal(publicIPv4(ip),false,ip);
 assert.equal(publicIPv4('8.8.8.8'),true);
});
test('registry encrypts and binds tools to exact owner-selected client; revocation and drift fail closed',async()=>{
 const dir=await mkdtemp(join(tmpdir(),'coneale-registry-'));try{
 const f=fixture(),key=randomBytes(32),path=join(dir,'registry.enc'),r=new Registry(path,key,f.transport);
 assert.deepEqual(await r.adminList(),[]);
 assert.equal((await r.preview(form.url,form.token)).length,2);
 await assert.rejects(()=>r.add({...form,tools:'delete'}));
 await r.add(form);
 assert.equal((await readFile(path)).includes(Buffer.from(form.token)),false);
 assert.equal((await r.adminList())[0].token,undefined);
 assert.equal((await r.list('other')).length,0);
 assert.equal((await r.list(form.client))[0].tools[0].inputSchema.type,'object');
 assert.equal(await r.test('custom-docs'),true);
 await r.setEnabled('custom-docs',false);
 assert.equal((await r.adminList())[0].enabled,false);
 assert.deepEqual(await r.list(form.client),[]);
 await assert.rejects(()=>r.call(form.client,'custom-docs','search',{}));
 assert.equal(f.calls,0);
 await r.setEnabled('custom-docs',true);

 await assert.rejects(()=>r.call('other','custom-docs','search',{}));
 await assert.rejects(()=>r.call(form.client,'custom-docs','delete',{}));
 assert.equal(f.calls,0);
 assert.deepEqual((await r.call(form.client,'custom-docs','search',{query:'test'})).result,['fixture result']);
 assert.equal(f.calls,1);
 const fresh=new Registry(path,key,f.transport);assert.equal((await fresh.list(form.client)).length,1);
 await assert.rejects(()=>new Registry(path,randomBytes(32),f.transport).load());
 f.tools=[{name:'search',description:'Changed',inputSchema:schema,annotations:{readOnlyHint:true}}];
 assert.equal(await r.test('custom-docs'),false);
 await assert.rejects(()=>r.call(form.client,'custom-docs','search',{}));
 assert.equal(f.calls,1);
 await r.remove('custom-docs');assert.equal((await fresh.list(form.client)).length,0);
 }finally{await rm(dir,{recursive:true,force:true});}
});
test('private broker requires dedicated secret and validates identity',async()=>{
 const server=broker({list:async c=>[{name:c}],call:async()=>{throw Error('forbidden')}},'fixture-secret');
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const url='http://127.0.0.1:'+server.address().port;
 const post=(path,token,body)=>fetch(url+path,{method:'POST',headers:{authorization:'Bearer '+token,'content-type':'application/json'},body:JSON.stringify(body)});
 try{
 assert.equal((await post('/list','bad',{client_id:'oauth-fixture'})).status,401);
 assert.equal((await post('/other','fixture-secret',{})).status,404);
 const r=await post('/list','fixture-secret',{client_id:'oauth-fixture'});assert.deepEqual(await r.json(),[{name:'oauth-fixture'}]);
 assert.equal((await post('/call','fixture-secret',{client_id:'oauth-fixture'})).status,400);
 }finally{await new Promise(r=>server.close(r));}
});

test('native destination validates actual identity',async()=>{
 const {resolveDestination}=await import('../src/mcp-registry.js');
 const rows=[{client_id:'hermes-agent',client_type:'hermes'}];
 assert.equal(resolveDestination({destination:'native:hermes-agent'},rows),'hermes-agent');
 assert.throws(()=>resolveDestination({destination:'native:unknown'},rows));
 assert.throws(()=>resolveDestination({destination:'native:hermes-agent'},[]));
});
