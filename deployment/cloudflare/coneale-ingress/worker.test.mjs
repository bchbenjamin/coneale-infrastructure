import test from 'node:test';
import assert from 'node:assert/strict';
import { handle } from './worker.mjs';

const ORIGIN = 'https://relay-gcp.bchbenjamin.in';
const PRIVATE = 'https://coneale-origin.bchbenjamin.in';

test('routes OAuth discovery and protected-resource metadata to the Oracle origin', async () => {
  const paths = [];
  const fetchStub = async (request) => {
    paths.push(new URL(request.url).pathname);
    return new Response('{}', { status: 200, headers: { 'content-type': 'application/json' } });
  };
  for (const path of [
    '/.well-known/oauth-authorization-server/pi',
    '/.well-known/oauth-protected-resource/pi/mcp/mcp',
    '/pi/.well-known/openid-configuration',
  ]) {
    const response = await handle(new Request(ORIGIN + path), fetchStub);
    assert.equal(response.status, 200);
  }
  assert.deepEqual(paths, [
    '/.well-known/oauth-authorization-server/pi',
    '/.well-known/oauth-protected-resource/pi/mcp/mcp',
    '/pi/.well-known/openid-configuration',
  ]);
});

test('preserves authorization, MCP headers, query, method, body and public host context', async () => {
  let observed;
  const request = new Request(ORIGIN + '/pi/mcp/mcp?cursor=next', {
    method: 'POST',
    headers: {
      authorization: 'Bearer test',
      'content-type': 'application/json',
      'mcp-session-id': 'session-1',
      'mcp-protocol-version': '2025-11-25',
      'cf-connecting-ip': '203.0.113.7',
      origin: ORIGIN,
    },
    body: '{"jsonrpc":"2.0"}',
  });
  await handle(request, async (upstream) => {
    observed = {
      url: upstream.url,
      method: upstream.method,
      auth: upstream.headers.get('authorization'),
      session: upstream.headers.get('mcp-session-id'),
      version: upstream.headers.get('mcp-protocol-version'),
      origin: upstream.headers.get('origin'),
      forwardedHost: upstream.headers.get('x-forwarded-host'),
      forwardedProto: upstream.headers.get('x-forwarded-proto'),
      forwardedFor: upstream.headers.get('x-forwarded-for'),
      body: await upstream.text(),
    };
    return new Response('ok', { status: 202 });
  });
  assert.deepEqual(observed, {
    url: PRIVATE + '/pi/mcp/mcp?cursor=next',
    method: 'POST',
    auth: 'Bearer test',
    session: 'session-1',
    version: '2025-11-25',
    origin: ORIGIN,
    forwardedHost: 'relay-gcp.bchbenjamin.in',
    forwardedProto: 'https',
    forwardedFor: '203.0.113.7',
    body: '{"jsonrpc":"2.0"}',
  });
});

test('rejects non-Coneale routes and private introspection before upstream', async () => {
  let calls = 0;
  const fetchStub = async () => { calls += 1; return new Response(); };
  for (const path of ['/gateway/health', '/portfolio/', '/pi/token/introspection', '/private']) {
    const response = await handle(new Request(ORIGIN + path), fetchStub);
    assert.equal(response.status, 404);
  }
  assert.equal(calls, 0);
});

test('does not replay non-idempotent requests when the Oracle origin fails', async () => {
  let calls = 0;
  const request = new Request(ORIGIN + '/pi/mcp/mcp', { method: 'POST', body: '{}' });
  const response = await handle(request, async () => { calls += 1; throw new Error('origin unavailable'); });
  assert.equal(response.status, 502);
  assert.equal(calls, 1);
});

test('rejects an unsafe configured origin', async () => {
  let calls = 0;
  const response = await handle(new Request(ORIGIN + '/pi/mcp/mcp'), async () => { calls += 1; return new Response(); }, 'http://127.0.0.1:18087');
  assert.equal(response.status, 500);
  assert.equal(calls, 0);
});
