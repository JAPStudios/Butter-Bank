import test from "node:test";
import assert from "node:assert/strict";
import { readBoundedJson } from "../src/backend/column_response.js";

test("reads a valid JSON response within the byte limit", async () => {
  const response = new Response(JSON.stringify({ entities: [] }), {
    headers: { "content-type": "application/json" },
  });
  assert.deepEqual(await readBoundedJson(response, 64), { entities: [] });
});

test("rejects a response whose declared length exceeds the limit", async () => {
  const response = new Response("{}", {
    headers: { "content-length": "100" },
  });
  await assert.rejects(
    readBoundedJson(response, 8),
    /response exceeds the permitted size/,
  );
});

test("rejects a streamed response that exceeds the limit without reading the rest", async () => {
  let canceled = false;
  let pulls = 0;
  const body = new ReadableStream({
    pull(controller) {
      pulls += 1;
      controller.enqueue(new Uint8Array(5));
      if (pulls > 1) controller.close();
    },
    cancel() {
      canceled = true;
    },
  });
  const response = new Response(body);

  await assert.rejects(
    readBoundedJson(response, 4),
    /response exceeds the permitted size/,
  );
  assert.equal(canceled, true);
  assert.equal(pulls, 1);
});

test("rejects invalid response lengths and unavailable bodies", async () => {
  const invalidLength = new Response("{}", {
    headers: { "content-length": "not-a-number" },
  });
  await assert.rejects(readBoundedJson(invalidLength), /invalid response length/);
  await assert.rejects(readBoundedJson(new Response(null)), /body is unavailable/);
});
