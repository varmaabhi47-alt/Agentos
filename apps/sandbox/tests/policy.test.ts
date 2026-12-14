import assert from "node:assert/strict";
import test from "node:test";
import { SANDBOX_EXECUTION_POLICY, validateSandboxRequest } from "../src/policy";

test("accepts a bounded Python execution request", () => {
  assert.deepEqual(validateSandboxRequest({
    taskId: "task_123",
    language: "python",
    source: "print(2 + 2)",
  }), []);
});

test("accepts JavaScript without a shell command", () => {
  assert.deepEqual(validateSandboxRequest({
    taskId: "task-js",
    language: "javascript",
    source: "console.log(2 + 2)",
    timeoutMs: 5000,
    maxOutputBytes: 1000,
  }), []);
});

test("rejects malformed identifiers and unsupported runtimes", () => {
  const errors = validateSandboxRequest({
    taskId: "../other-task",
    language: "bash",
    source: "echo unsafe",
  });
  assert.ok(errors.some((item) => item.includes("task ID")));
  assert.ok(errors.some((item) => item.includes("Language")));
});

test("rejects empty and oversized source", () => {
  assert.ok(validateSandboxRequest({ taskId: "a", language: "python", source: " " }).length > 0);
  assert.ok(validateSandboxRequest({
    taskId: "a",
    language: "python",
    source: "x".repeat(SANDBOX_EXECUTION_POLICY.maxSourceBytes + 1),
  }).some((item) => item.includes("size limit")));
});

test("rejects timeouts and output caps beyond policy", () => {
  const errors = validateSandboxRequest({
    taskId: "a",
    language: "python",
    source: "print(1)",
    timeoutMs: SANDBOX_EXECUTION_POLICY.maxTimeoutMs + 1,
    maxOutputBytes: SANDBOX_EXECUTION_POLICY.maxOutputBytes + 1,
  });
  assert.equal(errors.length, 2);
});

test("rejects attempts to add network access or pass secrets", () => {
  assert.ok(validateSandboxRequest({ taskId: "a", language: "python", source: "print(1)", networkAccess: true }).length > 0);
  assert.ok(validateSandboxRequest({ taskId: "a", language: "python", source: "print(1)", secrets: { KEY: "value" } }).length > 0);
});

test("network, secrets, and external actions remain hard-disabled", () => {
  assert.equal(SANDBOX_EXECUTION_POLICY.networkAccess, false);
  assert.equal(SANDBOX_EXECUTION_POLICY.secretInjection, false);
  assert.equal(SANDBOX_EXECUTION_POLICY.externalActions, false);
});
