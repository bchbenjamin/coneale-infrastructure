import {test} from 'node:test';
import assert from 'node:assert/strict';
import {portfolioClients,resourceScopesFor,consentRequest,canIntrospect,PORTFOLIO_RESOURCE,PORTFOLIO_REDIRECT,MCP_RESOURCE} from '../src/policy.js';
test('portfolio clients are opt-in, use distinct credentials and exact redirect',()=>{
 assert.deepEqual(portfolioClients({}),[]);
 assert.throws(()=>portfolioClients({PORTFOLIO_AUTH_ENABLED:'1'}));
 const env={PORTFOLIO_AUTH_ENABLED:'1',PORTFOLIO_ADMIN_CLIENT_SECRET:'a'.repeat(32),PORTFOLIO_AGENT_CLIENT_SECRET:'b'.repeat(32),PORTFOLIO_INTROSPECTION_SECRET:'c'.repeat(32)};
 const clients=portfolioClients(env);assert.equal(clients.length,3);assert.deepEqual(clients[0].redirect_uris,[PORTFOLIO_REDIRECT]);assert.equal(PORTFOLIO_REDIRECT,'https://admin.bchbenjamin.in/oauth/callback');
 assert.throws(()=>portfolioClients({...env,PORTFOLIO_AGENT_CLIENT_SECRET:env.PORTFOLIO_ADMIN_CLIENT_SECRET}));
});
test('portfolio admin and agent scopes cannot be exchanged across resources or clients',()=>{
 assert.equal(resourceScopesFor('portfolio-admin',PORTFOLIO_RESOURCE,false),null);
 assert.equal(resourceScopesFor('portfolio-agent',MCP_RESOURCE,true),null);
 assert.equal(resourceScopesFor('ordinary-client',PORTFOLIO_RESOURCE,true),null);
 assert.deepEqual(resourceScopesFor('portfolio-admin',PORTFOLIO_RESOURCE,true),['portfolio:admin']);
 assert.deepEqual(resourceScopesFor('portfolio-agent',PORTFOLIO_RESOURCE,true),['portfolio:read','portfolio:edit','portfolio:resume']);
 const p={client_id:'portfolio-agent',resource:PORTFOLIO_RESOURCE,scope:'portfolio:resume'};
 assert.equal(consentRequest({...p,scope:'portfolio:admin'},true),null);
 assert.equal(consentRequest({...p,scope:'terminal:execute'},true),null);
 assert.equal(consentRequest({...p,resource:[PORTFOLIO_RESOURCE,MCP_RESOURCE]},true),null);
 assert.equal(consentRequest({client_id:'legacy',resource:MCP_RESOURCE,scope:'portfolio:resume'},true),null);
 assert.deepEqual(consentRequest(p,true).requested,['portfolio:resume']);
});
test('introspection is isolated by token kind, audience and client',()=>{
 const agent={kind:'AccessToken',aud:PORTFOLIO_RESOURCE,clientId:'portfolio-agent'};
 const worker={kind:'AccessToken',aud:MCP_RESOURCE,clientId:'ordinary-client'};
 assert.equal(canIntrospect('portfolio-introspection',agent,'legacy',true),true);
 assert.equal(canIntrospect('legacy',agent,'legacy',true),false);
 assert.equal(canIntrospect('portfolio-introspection',worker,'legacy',true),false);
 assert.equal(canIntrospect('legacy',worker,'legacy',true),true);
 assert.equal(canIntrospect('portfolio-introspection',{...agent,kind:'RefreshToken'},'legacy',true),false);
 assert.equal(canIntrospect('portfolio-introspection',{...agent,clientId:'portfolio-admin'},'legacy',true),false);
});
