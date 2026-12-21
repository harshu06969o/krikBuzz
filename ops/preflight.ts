import { ApiError, GoogleGenAI } from '@google/genai';
import { z } from 'zod';

const modelName = z.string().regex(/^gemini-[a-zA-Z0-9._-]{1,96}$/);
const reply = z.strictObject({ runs: z.literal(4) });
export const projection = {
  single: { perMinute: 24, perHour: 1440, perDay: 34560, fiveDays: 172800 },
  fourPerBatch: { perMinute: 6, perHour: 360, perDay: 8640, fiveDays: 43200 },
};

export function summarize(response: {
  text: string | undefined;
  modelVersion?: string;
  sdkHttpResponse?: { headers?: Record<string, string> };
  usageMetadata?: {
    promptTokenCount?: number;
    candidatesTokenCount?: number;
    totalTokenCount?: number;
  };
}) {
  const headers = response.sdkHttpResponse?.headers ?? {};
  function numericHeader(key: string) {
    const value = headers[key];
    return value && /^\d{1,12}$/.test(value) ? Number(value) : null;
  }
  const actual = modelName.safeParse(response.modelVersion);
  const usage = response.usageMetadata;
  let valid = false;
  try {
    valid = reply.safeParse(JSON.parse(response.text ?? '')).success;
  } catch {
    /* Invalid or truncated output. */
  }
  return {
    status: valid ? 'ok' : 'invalid_output',
    actualModel: actual.success ? actual.data : null,
    quota: {
      requestLimit: numericHeader('x-ratelimit-limit-requests'),
      requestsRemaining: numericHeader('x-ratelimit-remaining-requests'),
      tokenLimit: numericHeader('x-ratelimit-limit-tokens'),
      tokensRemaining: numericHeader('x-ratelimit-remaining-tokens'),
    },
    tokens: {
      input: usage?.promptTokenCount ?? null,
      output: usage?.candidatesTokenCount ?? null,
      total: usage?.totalTokenCount ?? null,
    },
  };
}

async function run() {
  const key = process.env.GEMINI_API_KEY?.trim();
  const model = modelName.safeParse(process.env.GEMINI_MODEL);
  const base = {
    requestedModel: model.success ? model.data : null,
    actualModel: null,
    quota: null,
    projection,
    unknowns: ['project tier', 'RPM', 'TPM', 'RPD', 'billing and cost'],
  };
  if (!key || !model.success) {
    console.error(
      JSON.stringify({
        ...base,
        status: 'missing_or_invalid_config',
        required: ['GEMINI_API_KEY', 'GEMINI_MODEL'],
        attempts: 0,
      }),
    );
    process.exitCode = 1;
    return;
  }
  const watchdog = setTimeout(() => {
    console.error(JSON.stringify({ ...base, status: 'deadline' }));
    process.exit(1);
  }, 15000);
  try {
    const sdk = new GoogleGenAI({
      apiKey: key,
      vertexai: false,
      httpOptions: {
        baseUrl: 'https://generativelanguage.googleapis.com',
        timeout: 12000,
        retryOptions: { attempts: 1 },
      },
    });
    const result = await sdk.models.generateContent({
      model: model.data,
      contents:
        'Synthetic cricket delivery. The batter scored four runs. Return the number of runs.',
      config: {
        abortSignal: AbortSignal.timeout(12000),
        maxOutputTokens: 256,
        candidateCount: 1,
        responseMimeType: 'application/json',
        responseJsonSchema: {
          type: 'object',
          properties: { runs: { type: 'integer' } },
          required: ['runs'],
          additionalProperties: false,
        },
      },
    });
    const report = summarize(result);
    console.log(JSON.stringify({ ...base, ...report }));
    if (report.status !== 'ok') process.exitCode = 1;
  } catch (error) {
    const status = error instanceof ApiError ? error.status : null;
    console.error(
      JSON.stringify({
        ...base,
        status: status === 429 ? 'rate_limited' : 'request_failed',
        httpStatus: status,
      }),
    );
    process.exitCode = 1;
  } finally {
    clearTimeout(watchdog);
  }
}
if (import.meta.main) await run();
