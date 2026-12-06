import test from 'node:test';
import assert from 'node:assert/strict';
import { renderInteraction } from '../src/interaction-ui.js';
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
