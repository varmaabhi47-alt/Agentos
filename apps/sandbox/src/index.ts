import { getSandbox, type Sandbox as SandboxInstance } from "@cloudflare/sandbox";
import { validateSandboxRequest, type SandboxExecutionRequest } from "./policy";

export { Sandbox } from "@cloudflare/sandbox";

interface Env {
  Sandbox: DurableObjectNamespace<SandboxInstance>;
  SANDBOX_API_TOKEN?: string;
  SANDBOX_ENABLED?: string;
}

const MAX_BODY_BYTES = 32_000;
const MAX_TIMEOUT_MS = 15_000;
const MAX_OUTPUT_BYTES = 20_000;

function json(data: unknown, status = 200): Response {
  return Response.json(data, {
    status,
    headers: { "Cache-Control": "no-store" },
  });
}

function isAuthorized(request: Request, env: Env): boolean {
  const expected = env.SANDBOX_API_TOKEN;
  const supplied = request.headers.get("Authorization") ?? "";
  return Boolean(expected) && supplied === `Bearer ${expected}`;
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname === "/health") {
      return json({ ok: true, service: "agentos-sandbox", enabled: env.SANDBOX_ENABLED === "true" });
    }

    if (request.method !== "POST" || url.pathname !== "/internal/execute") {
      return json({ error: "Not found" }, 404);
    }
    if (!isAuthorized(request, env)) return json({ error: "Unauthorized" }, 401);
    if (env.SANDBOX_ENABLED !== "true") return json({ error: "Sandbox execution is disabled." }, 423);
    if (!request.headers.get("Content-Type")?.toLowerCase().includes("application/json")) {
      return json({ error: "Content-Type must be application/json." }, 415);
    }

    const raw = await request.arrayBuffer();
    if (raw.byteLength > MAX_BODY_BYTES) return json({ error: "Request body is too large." }, 413);

    let parsed: unknown;
    try {
      parsed = JSON.parse(new TextDecoder().decode(raw));
    } catch {
      return json({ error: "Invalid JSON." }, 400);
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return json({ error: "A JSON object is required." }, 400);
    }

    const body = parsed as Record<string, unknown>;
    const allowedKeys = new Set(["taskId", "language", "source", "timeoutMs", "maxOutputBytes"]);
    if (Object.keys(body).some((key) => !allowedKeys.has(key))) {
      return json({ error: "Unsupported request field. Network, secrets, and external actions are not configurable." }, 400);
    }

    const candidate = {
      taskId: body.taskId,
      language: body.language,
      source: body.source,
      timeoutMs: body.timeoutMs,
      maxOutputBytes: body.maxOutputBytes,
    };
    const errors = validateSandboxRequest(candidate);
    if (errors.length) return json({ error: "Sandbox policy rejected the request.", details: errors }, 400);

    const execution = candidate as SandboxExecutionRequest;
    const timeoutMs = execution.timeoutMs ?? MAX_TIMEOUT_MS;
    const outputLimit = execution.maxOutputBytes ?? MAX_OUTPUT_BYTES;
    const sandboxId = `job-${crypto.randomUUID()}`;
    const startedAt = Date.now();
    const sandbox = getSandbox(env.Sandbox, sandboxId);

    try {
      // @cloudflare/sandbox@next starts containers with outbound Internet disabled by default.
      // Never pass credentials or environment variables into the sandbox.
      const argv: [string, ...string[]] = execution.language === "python"
        ? ["python3", "-I", "-c", execution.source]
        : ["node", "--input-type=commonjs", "-e", execution.source];

      const process = await sandbox.exec(argv, { timeout: timeoutMs });
      const result = await process.output({
        encoding: "utf8",
        maxBytes: Math.max(1, Math.floor(outputLimit / 2)),
        timeout: timeoutMs + 2_000,
      });

      return json({
        taskId: execution.taskId,
        language: execution.language,
        stdout: result.stdout,
        stderr: result.stderr,
        exitCode: result.exitCode,
        timedOut: result.timedOut,
        truncated: result.truncated,
        durationMs: Date.now() - startedAt,
        networkAccess: false,
        externalActions: false,
      }, result.timedOut ? 408 : 200);
    } catch (error) {
      return json({
        error: "Sandbox execution failed.",
        detail: error instanceof Error ? error.message.slice(0, 500) : "Unknown sandbox error.",
      }, 500);
    } finally {
      // One isolated container per task; remove its files and processes after every run.
      await sandbox.destroy().catch(() => undefined);
    }
  },
};
