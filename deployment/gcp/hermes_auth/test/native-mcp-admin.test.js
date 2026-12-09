import {test} from 'node:test';
import assert from 'node:assert/strict';
import {nativeForm,callbackRequest,renderNative} from '../src/native-mcp-admin.js';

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
