const RETRYABLE_HTTP = new Set([408, 425, 429]);
const MAX_RETRYABLE_HTTP = 599;
const TRANSIENT_CODES = new Set([
  'ECONNRESET', 'ECONNREFUSED', 'EHOSTUNREACH', 'ENETUNREACH',
  'EAI_AGAIN', 'ETIMEDOUT', 'UND_ERR_CONNECT_TIMEOUT', 'UND_ERR_SOCKET',
]);
const BACKOFF_MS = [500, 1500, 4000];

function isTransient(error) {
  const status = Number(error?.responseStatus);
  if (RETRYABLE_HTTP.has(status) || (status >= 500 && status <= MAX_RETRYABLE_HTTP)) return true;
  if (['AbortError', 'TimeoutError'].includes(error?.name) || error instanceof TypeError) return true;
  return TRANSIENT_CODES.has(error?.code) || TRANSIENT_CODES.has(error?.cause?.code);
}

/** Retry only bounded transport/service failures; configuration and identity
 * failures stay fail-closed. Delays are finite and callers can observe only
 * attempt numbers, never the underlying error or credential-bearing request.
 */
export async function initializeSameBotRelay({ createRelay, sleep = ms => new Promise(resolve => setTimeout(resolve, ms)), onRetry = () => {} }) {
  for (let attempt = 1; ; attempt += 1) {
    const relay = createRelay();
    try {
      await relay.init();
      return relay;
    } catch (error) {
      const delay = BACKOFF_MS[attempt - 1];
      if (!delay || !isTransient(error)) throw error;
      onRetry(attempt + 1);
      await sleep(delay);
    }
  }
}
