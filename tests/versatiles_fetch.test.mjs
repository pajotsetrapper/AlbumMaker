import assert from "node:assert/strict";
import { test } from "node:test";
import { fetchWithRetry } from "../albummaker/static/versatiles_fetch.mjs";

test("retries temporary network failures with fresh request options", async () => {
  let fetchCount = 0;
  let optionCount = 0;
  const delays = [];
  const response = await fetchWithRetry(
    "https://tiles.example/test",
    () => ({ attempt: ++optionCount }),
    {
      fetchImpl: async (_url, options) => {
        fetchCount += 1;
        if (fetchCount < 3) throw new TypeError("fetch failed");
        assert.equal(options.attempt, 3);
        return new Response("ok");
      },
      sleep: async (milliseconds) => delays.push(milliseconds),
      random: () => 0,
    },
  );

  assert.equal(await response.text(), "ok");
  assert.equal(fetchCount, 3);
  assert.deepEqual(delays, [500, 1000]);
});

test("honors Retry-After when retrying rate-limited tile requests", async () => {
  let fetchCount = 0;
  const delays = [];

  await fetchWithRetry("https://tiles.example/test", () => ({}), {
    fetchImpl: async () => {
      fetchCount += 1;
      return fetchCount === 1
        ? new Response("", { status: 429, headers: { "retry-after": "2" } })
        : new Response("ok");
    },
    sleep: async (milliseconds) => delays.push(milliseconds),
    random: () => 0,
  });

  assert.equal(fetchCount, 2);
  assert.deepEqual(delays, [2000]);
});

test("does not retry non-transient HTTP errors", async () => {
  let fetchCount = 0;

  await assert.rejects(
    fetchWithRetry("https://tiles.example/test", () => ({}), {
      fetchImpl: async () => {
        fetchCount += 1;
        return new Response("", { status: 403 });
      },
      sleep: async () => assert.fail("unexpected retry"),
    }),
    /VersaTiles returned HTTP 403/,
  );

  assert.equal(fetchCount, 1);
});

test("stops after the configured number of failed network attempts", async () => {
  let fetchCount = 0;
  const delays = [];

  await assert.rejects(
    fetchWithRetry("https://tiles.example/test", () => ({}), {
      fetchImpl: async () => {
        fetchCount += 1;
        throw new TypeError("fetch failed");
      },
      sleep: async (milliseconds) => delays.push(milliseconds),
      random: () => 0,
    }),
    /after 4 attempts: fetch failed/,
  );

  assert.equal(fetchCount, 4);
  assert.deepEqual(delays, [500, 1000, 2000]);
});

test("defers retries when the server requests a long wait", async () => {
  let fetchCount = 0;

  await assert.rejects(
    fetchWithRetry("https://tiles.example/test", () => ({}), {
      fetchImpl: async () => {
        fetchCount += 1;
        return new Response("", { status: 429, headers: { "retry-after": "120" } });
      },
      sleep: async () => assert.fail("must not retry before Retry-After"),
    }),
    /retry the export later/,
  );

  assert.equal(fetchCount, 1);
});

test("returns a missing tile (404) so the renderer can draw it empty", async () => {
  const response = await fetchWithRetry("https://tiles.example/osm/5/10/12", () => ({}), {
    fetchImpl: async () => new Response("", { status: 404 }),
    sleep: async () => assert.fail("unexpected retry"),
  });
  assert.equal(response.status, 404);
});

test("still fails for a missing style or other non-tile resource", async () => {
  await assert.rejects(
    fetchWithRetry("https://tiles.example/style.json", () => ({}), {
      fetchImpl: async () => new Response("", { status: 404 }),
      sleep: async () => assert.fail("unexpected retry"),
    }),
    /HTTP 404/,
  );
});
