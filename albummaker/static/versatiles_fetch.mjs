const MAX_ATTEMPTS = 4;
const MAX_RETRY_AFTER_MS = 60_000;
const RETRYABLE_STATUSES = new Set([408, 429, 500, 502, 503, 504]);

function wait(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

function retryAfterMilliseconds(response) {
  const value = response.headers.get("retry-after");
  if (!value) return null;

  const seconds = Number(value);
  if (Number.isFinite(seconds) && seconds >= 0) return seconds * 1000;

  const timestamp = Date.parse(value);
  return Number.isNaN(timestamp) ? null : Math.max(0, timestamp - Date.now());
}

function isTransientFetchError(error) {
  return error instanceof TypeError || error?.name === "AbortError" || error?.name === "TimeoutError";
}

// A tile (.../z/x/y) that does not exist is normal at the edge of the data (open sea, poles):
// it is handed back so the renderer draws an empty tile. A missing style or sprite is an error.
function isTileUrl(url) {
  return /\/\d+\/\d+\/\d+(\.[A-Za-z0-9]+)?(\?.*)?$/.test(String(url));
}

function backoffMilliseconds(attempt, random) {
  const exponentialDelay = Math.min(8_000, 500 * 2 ** (attempt - 1));
  return exponentialDelay + Math.floor(random() * 250);
}

function httpError(response, retryAfter) {
  const hint = response.status === 429 && retryAfter !== null
    ? ` Retry after ${Math.ceil(retryAfter / 1000)} seconds.`
    : "";
  return new Error(`VersaTiles returned HTTP ${response.status}.${hint}`);
}

export async function fetchWithRetry(url, optionsForAttempt, {
  fetchImpl = globalThis.fetch,
  sleep = wait,
  random = Math.random,
} = {}) {
  for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt += 1) {
    let response;
    try {
      response = await fetchImpl(url, optionsForAttempt());
    } catch (error) {
      if (!isTransientFetchError(error)) throw error;
      if (attempt === MAX_ATTEMPTS) {
        throw new Error(
          `Could not fetch VersaTiles resource after ${MAX_ATTEMPTS} attempts: ${error.message}`,
          { cause: error },
        );
      }
      await sleep(backoffMilliseconds(attempt, random));
      continue;
    }

    if (response.ok) return response;
    if (response.status === 404 && isTileUrl(url)) return response;

    const retryAfter = retryAfterMilliseconds(response);
    const error = httpError(response, retryAfter);
    if (!RETRYABLE_STATUSES.has(response.status) || attempt === MAX_ATTEMPTS) {
      throw error;
    }
    if (retryAfter !== null && retryAfter > MAX_RETRY_AFTER_MS) {
      throw new Error(
        `${error.message} The server requested a longer wait; retry the export later.`,
      );
    }

    const delay = Math.max(
      retryAfter ?? 0,
      backoffMilliseconds(attempt, random),
    );
    await sleep(delay);
  }

  throw new Error("VersaTiles request ended unexpectedly.");
}
