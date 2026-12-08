import test from 'node:test';
import assert from 'node:assert/strict';
import { initializeSameBotRelay } from '../src/same-bot-startup.js';

test('same-bot startup retries transient network failures with bounded backoff', async () => {
  let attempts = 0;
  const delays = [];
  const retryEvents = [];
  const relay = await initializeSameBotRelay({
    createRelay: () => ({ init: async () => { attempts += 1; if (attempts < 4) throw Object.assign(new TypeError('network failure'), { cause: { code: 'ECONNRESET' } }); } }),
    sleep: async ms => delays.push(ms),
    onRetry: attempt => retryEvents.push(attempt),
  });
  assert.ok(relay);
  assert.equal(attempts, 4);
  assert.deepEqual(delays, [500, 1500, 4000]);
  assert.deepEqual(retryEvents, [2, 3, 4]);
});

test('same-bot startup stops after its finite retry budget', async () => {
  let attempts = 0;
  const delays = [];
  await assert.rejects(initializeSameBotRelay({
    createRelay: () => ({ init: async () => { attempts += 1; throw Object.assign(new Error('rate limited'), { responseStatus: 429 }); } }),
    sleep: async ms => delays.push(ms),
  }));
  assert.equal(attempts, 4);
  assert.deepEqual(delays, [500, 1500, 4000]);
});

test('same-bot startup does not retry permanent credential or identity failures', async () => {
  let attempts = 0;
  const delays = [];
  await assert.rejects(initializeSameBotRelay({
    createRelay: () => ({ init: async () => { attempts += 1; throw Object.assign(new Error('unauthorized'), { responseStatus: 401 }); } }),
    sleep: async ms => delays.push(ms),
  }));
  assert.equal(attempts, 1);
  assert.deepEqual(delays, []);
});
