import type { ModelProvider, ModelRequest, ModelResponse } from './types';

/**
 * Hard gates are intentionally conservative. A provider is not enabled merely
 * because a key exists: the operator must also attest that billing is disabled
 * and that the selected model is available on the provider's free tier.
 *
 * Provider free-tier terms and model availability can change. These gates do
 * not guarantee a provider will never charge; configure keys only on accounts
 * where paid usage is disabled and monitor provider usage independently.
 */
export interface ProviderEnvironment {
  GEMINI_API_KEY?: string;
  GEMINI_FREE_TIER_ACK?: string;
  GROQ_API_KEY?: string;
  GROQ_ZERO_BILLING_ACK?: string;
  GEMINI_MODEL?: string;
  GROQ_MODEL?: string;
}

const GEMINI_MODELS = new Set(['gemini-2.5-flash']);
const GROQ_MODELS = new Set(['llama-3.3-70b-versatile']);

function retryDelay(response: Response): number {
  const retryAfter = response.headers.get('Retry-After');
  if (retryAfter) {
    const seconds = Number(retryAfter);
    if (Number.isFinite(seconds)) return Math.min(Math.max(seconds * 1000, 250), 30_000);
    const date = Date.parse(retryAfter);
    if (Number.isFinite(date)) return Math.min(Math.max(date - Date.now(), 250), 30_000);
  }
  return 2_000;
}

async function requestWith429Retry(url: string, init: RequestInit): Promise<Response> {
  let response = await fetch(url, { ...init, signal: AbortSignal.timeout(25_000) });
  if (response.status === 429) {
    await new Promise((resolve) => setTimeout(resolve, retryDelay(response)));
    response = await fetch(url, { ...init, signal: AbortSignal.timeout(25_000) });
  }
  if (!response.ok) {
    const detail = response.status === 429 ? 'Provider rate limit reached after one retry.' : `Provider request failed with HTTP ${response.status}.`;
    throw new Error(detail);
  }
  return response;
}

class GeminiFreeProvider implements ModelProvider {
  readonly id = 'gemini';
  readonly label = 'Google Gemini (free-tier opt-in)';
  readonly paid = false;

  constructor(private readonly key: string, private readonly model: string) {}

  async isAvailable() {
    return { available: Boolean(this.key) && GEMINI_MODELS.has(this.model), reason: 'Missing key or model is not on the hard-coded free-model allowlist.' };
  }

  async generate(request: ModelRequest): Promise<ModelResponse> {
    const response = await requestWith429Retry(
      `https://generativelanguage.googleapis.com/v1beta/models/${this.model}:generateContent?key=${encodeURIComponent(this.key)}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          systemInstruction: { parts: [{ text: request.system }] },
          contents: [{ role: 'user', parts: [{ text: request.prompt }] }],
          generationConfig: { maxOutputTokens: Math.min(Math.max(request.maxOutputTokens, 1), 2048) },
        }),
      },
    );
    const data = await response.json() as {
      candidates?: Array<{ content?: { parts?: Array<{ text?: string }> } }>;
      usageMetadata?: { promptTokenCount?: number; candidatesTokenCount?: number };
    };
    const text = data.candidates?.[0]?.content?.parts?.map((part) => part.text || '').join('') || '';
    if (!text) throw new Error('Gemini returned no text.');
    return {
      provider: this.id, model: this.model, text,
      inputTokens: data.usageMetadata?.promptTokenCount,
      outputTokens: data.usageMetadata?.candidatesTokenCount,
    };
  }
}

class GroqFreeProvider implements ModelProvider {
  readonly id = 'groq';
  readonly label = 'Groq (free-plan opt-in)';
  readonly paid = false;

  constructor(private readonly key: string, private readonly model: string) {}

  async isAvailable() {
    return { available: Boolean(this.key) && GROQ_MODELS.has(this.model), reason: 'Missing key or model is not on the hard-coded free-model allowlist.' };
  }

  async generate(request: ModelRequest): Promise<ModelResponse> {
    const response = await requestWith429Retry('https://api.groq.com/openai/v1/chat/completions', {
      method: 'POST',
      headers: { Authorization: `Bearer ${this.key}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model: this.model,
        messages: [{ role: 'system', content: request.system }, { role: 'user', content: request.prompt }],
        max_tokens: Math.min(Math.max(request.maxOutputTokens, 1), 2048),
      }),
    });
    const data = await response.json() as {
      choices?: Array<{ message?: { content?: string } }>;
      usage?: { prompt_tokens?: number; completion_tokens?: number };
    };
    const text = data.choices?.[0]?.message?.content || '';
    if (!text) throw new Error('Groq returned no text.');
    return {
      provider: this.id, model: this.model, text,
      inputTokens: data.usage?.prompt_tokens,
      outputTokens: data.usage?.completion_tokens,
    };
  }
}

export function createFreeProviders(env: ProviderEnvironment): ModelProvider[] {
  const providers: ModelProvider[] = [];
  if (env.GEMINI_API_KEY && env.GEMINI_FREE_TIER_ACK === 'I_ACCEPT_FREE_TIER_DATA_TERMS') {
    providers.push(new GeminiFreeProvider(env.GEMINI_API_KEY, env.GEMINI_MODEL || 'gemini-2.5-flash'));
  }
  if (env.GROQ_API_KEY && env.GROQ_ZERO_BILLING_ACK === 'I_CONFIRMED_BILLING_DISABLED') {
    providers.push(new GroqFreeProvider(env.GROQ_API_KEY, env.GROQ_MODEL || 'llama-3.3-70b-versatile'));
  }
  return providers;
}

export function getProviderSetupStatus(env: ProviderEnvironment) {
  return {
    gemini: {
      configured: Boolean(env.GEMINI_API_KEY && env.GEMINI_FREE_TIER_ACK === 'I_ACCEPT_FREE_TIER_DATA_TERMS'),
      modelAllowed: GEMINI_MODELS.has(env.GEMINI_MODEL || 'gemini-2.5-flash'),
      privacyNote: 'Gemini free-tier prompts may be used to improve Google products. Do not send confidential or sensitive data.',
    },
    groq: {
      configured: Boolean(env.GROQ_API_KEY && env.GROQ_ZERO_BILLING_ACK === 'I_CONFIRMED_BILLING_DISABLED'),
      modelAllowed: GROQ_MODELS.has(env.GROQ_MODEL || 'llama-3.3-70b-versatile'),
      billingNote: 'Only configure a key after confirming paid billing is disabled for that provider account.',
    },
  };
}
