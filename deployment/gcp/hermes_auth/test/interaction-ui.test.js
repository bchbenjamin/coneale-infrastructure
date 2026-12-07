import test from 'node:test';
import assert from 'node:assert/strict';
import { renderInteraction, loginBody } from '../src/interaction-ui.js';
import { PORTFOLIO_REDIRECT, PORTFOLIO_AGENT_REDIRECT } from '../src/policy.js';

test('interaction CSP allows only the fixed callback for the requesting portfolio client',()=>{
  const policy=clientId=>renderInteraction({title:'Consent',body:'',clientId}).policy;
  assert.ok(policy('portfolio-admin').includes("form-action 'self' "+PORTFOLIO_REDIRECT+";"));
  assert.ok(policy('portfolio-agent').includes("form-action 'self' "+PORTFOLIO_AGENT_REDIRECT+";"));
  assert.ok(policy('portfolio-admin').includes("default-src 'none'"));
  assert.ok(!policy('portfolio-admin').includes('https://chatgpt.com'));
  assert.ok(!policy('portfolio-admin').includes(PORTFOLIO_AGENT_REDIRECT));
  assert.ok(!policy('portfolio-agent').includes(PORTFOLIO_REDIRECT));
  assert.ok(policy('https://evil.invalid').includes("form-action 'self' https://chatgpt.com;"));
  assert.ok(!policy('https://evil.invalid').includes('evil.invalid'));
});

test('login motion layout keeps nonce-only CSP and escaped CSRF',()=>{
  const body='<div class="panel"><form data-login method="post" action="/pi/auth/sessions/login"><input name="csrf" value="{{CSRF}}"></form></div>';
  const {html,policy}=renderInteraction({title:'Manage sessions',subtitle:'Verify your identity.',body,csrf:'<unsafe>'});
  assert.ok(html.includes('<main class="login-layout">'));
  assert.ok(html.includes('value="&lt;unsafe&gt;"'));
  assert.ok(html.includes('prefers-reduced-motion:reduce'));
  assert.ok(html.includes('aria-busy'));
  assert.ok(policy.includes("default-src 'none'"));
  assert.ok(!policy.includes('unsafe-inline'));
  assert.ok(!renderInteraction({title:'Consent',body:'<p>Consent</p>'}).html.includes('<main class="login-layout">'));
});

test('login uses native radio methods with unchanged submitted values',()=>{
  const html=loginBody('fixture');
  assert.match(html,/type="radio" name="method" value="totp" checked/);
  assert.match(html,/type="radio" name="method" value="password"/);
  assert.match(html,/action="\/pi\/auth\/interaction\/fixture\/login"/);
});
