import assert from "node:assert/strict";
import test from "node:test";
import { RemoteSandboxRuntime, SandboxUnavailableError } from "../../api/src/agents/sandbox-runtime.ts";

const request = {
  taskId: "task_123",
  language: "python" as const,
  source: "print(2 + 2)",
  timeoutMs: 15_000,
  maxOutputBytes: 20_000,
};

function response(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

test("records a sandbox timeout as an execution result, not a retryable transport error", async () => {
  const previousFetch = globalThis.fetch;
  globalThis.fetch = async () => response({
    stdout: "partial output",
    stderr: "",
    exitCode: 124,
    timedOut: true,
    truncated: false,
    durationMs: 15_000,
  }, 408);

  try {
    const runtime = new RemoteSandboxRuntime("https://sandbox.example", "server-token", true);
    const result = await runtime.execute(request);
    assert.equal(result.timedOut, true);
    assert.equal(result.stdout, "partial output");
    assert.equal(result.exitCode, 124);
  } finally {
    globalThis.fetch = previousFetch;
  }
});

test("rejects malformed successful sandbox responses", async () => {
  const previousFetch = globalThis.fetch;
  globalThis.fetch = async () => response({ stdout: "missing fields" });

  try {
    const runtime = new RemoteSandboxRuntime("https://sandbox.example", "server-token", true);
    await assert.rejects(() => runtime.execute(request), /invalid execution result/i);
  } finally {
    globalThis.fetch = previousFetch;
  }
});

test("rejects non-timeout HTTP errors", async () => {
  const previousFetch = globalThis.fetch;
  globalThis.fetch = async () => response({ error: "disabled" }, 423);

  try {
    const runtime = new RemoteSandboxRuntime("https://sandbox.example", "server-token", true);
    await assert.rejects(() => runtime.execute(request), /HTTP 423/);
  } finally {
    globalThis.fetch = previousFetch;
  }
});

test("refuses insecure endpoints before making a request", async () => {
  const previousFetch = globalThis.fetch;
  let called = false;
  globalThis.fetch = async () => {
    called = true;
    return response({});
  };

  try {
    const runtime = new RemoteSandboxRuntime("http://sandbox.example", "server-token", true);
    await assert.rejects(() => runtime.execute(request), SandboxUnavailableError);
    assert.equal(called, false);
  } finally {
    globalThis.fetch = previousFetch;
  }
});

test("refuses execution unless explicitly enabled and configured", async () => {
  const runtime = new RemoteSandboxRuntime("https://sandbox.example", undefined, true);
  await assert.rejects(() => runtime.execute(request), SandboxUnavailableError);
});
