/**
 * Read and parse a JSON response without buffering more than the allowed size.
 * Requires the standard Fetch ReadableStream response body supported by Wix Velo.
 */
export const MAX_COLUMN_RESPONSE_BYTES = 1024 * 1024;

export async function readBoundedJson(response, maxBytes = MAX_COLUMN_RESPONSE_BYTES) {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 1) {
    throw new TypeError("maxBytes must be a positive safe integer");
  }

  const declaredLength = response?.headers?.get?.("content-length");
  if (declaredLength !== null && declaredLength !== undefined) {
    if (!/^\\d+$/.test(declaredLength.trim())) {
      throw new Error("Column API returned an invalid response length");
    }
    if (Number(declaredLength) > maxBytes) {
      throw new Error("Column API response exceeds the permitted size");
    }
  }

  const body = response?.body;
  if (!body || typeof body.getReader !== "function") {
    throw new Error("Column API response body is unavailable");
  }

  const reader = body.getReader();
  const chunks = [];
  let totalBytes = 0;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (!(value instanceof Uint8Array)) {
        throw new Error("Column API returned an invalid response body");
      }
      totalBytes += value.byteLength;
      if (totalBytes > maxBytes) {
        try {
          await reader.cancel();
        } catch (_) {
          // Preserve the size-limit error if cancellation itself fails.
        }
        throw new Error("Column API response exceeds the permitted size");
      }
      chunks.push(value);
    }
  } finally {
    try {
      reader.releaseLock();
    } catch (_) {
      // A failed stream may already have released its reader.
    }
  }

  const bytes = new Uint8Array(totalBytes);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }

  return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
}
