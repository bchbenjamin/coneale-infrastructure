import {test} from 'node:test';
import assert from 'node:assert/strict';
import {nativeForm,callbackRequest,renderNative,startNativeConnection} from '../src/native-mcp-admin.js';

test('native form only forwards explicit reviewed tool selections',()=>{
 assert.deepEqual(nativeForm({operation:'native-select',name:'demo','read:search':'yes','write:send':'yes',write_ack:'yes',command:'ignored'}),{operation:'select',name:'demo',reads:['search'],writes:['send'],write_ack:true});
 for(const form of [{operation:'native-exec',name:'demo'},{operation:'native-remove',name:'../personal_ai'},{operation:'native-select',name:'demo','read:*':'yes'}])assert.throws(()=>nativeForm(form));
});
test('callback requires exact managed identity, state and a single outcome',()=>{
 assert.deepEqual(callbackRequest('coneale-admin-demo',{code:'fixture',state:'nonce'}),{operation:'callback',name:'demo',code:'fixture',state:'nonce'});
 for(const q of [{code:'x'},{code:'x',state:['a','b']},{code:'x',error:'bad',state:'y'}])assert.throws(()=>callbackRequest('coneale-admin-demo',q));
 assert.throws(()=>callbackRequest('personal_ai',{code:'x',state:'y'}));
});

test('native UI escapes provider metadata and never displays stored credentials',()=>{
 const data={connections:[{name:'demo',url:'https://example.com/mcp',auth:'oauth',enabled:false,tools:[],writes:[]}],flow:{name:'demo',status:'authorization_required',authorization_url:'javascript:alert(1)'}};
 const html=renderNative(data,{name:'demo',tools:[{name:'send',description:'<script>alert(1)</script>',read_only:false}]});
 assert.match(html,/native-authorize/);
 assert.match(html,/native-select/);
 assert.match(html,/write:send/);
 assert.match(html,/write_ack/);
 assert.doesNotMatch(html,/<script>|javascript:/);
 assert.match(html,/type="password"/);
 assert.match(renderNative(null),/not installed or unavailable/);
});

test('URL-first flow starts OAuth and uses generated stable connector ID',async()=>{
 const req=nativeForm({operation:'native-create',url:'https://provider.example/mcp'});
 assert.match(req.name,/^provider-[0-9a-f]{8}$/);assert.equal(req.auth,'oauth');
 const calls=[];const url='https://provider.example/authorize?state=fixture';
 const result=await startNativeConnection(req,async body=>{
  calls.push(body.operation);return body.operation==='authorize'?{flow:{name:req.name,status:'authorization_required',authorization_url:url}}:{ok:true};
 });
 assert.deepEqual(calls,['create','authorize']);assert.deepEqual(result,{url});
});
test('manual token remains optional and discovers tools without OAuth',async()=>{
 const req=nativeForm({operation:'native-create',url:'https://provider.example/mcp',auth:'header',bearer:'fixture'});
 const calls=[];const result=await startNativeConnection(req,async body=>{
  calls.push(body.operation);return {tools:[{name:'search'}]};
 });
 assert.deepEqual(calls,['create','discover']);assert.deepEqual(result.tools,[{name:'search'}]);
});
