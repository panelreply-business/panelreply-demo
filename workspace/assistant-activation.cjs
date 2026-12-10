'use strict';

// Used only by the explicit Callback AI entrypoint. Normal product startup does
// not import this module or read these environment settings.
const { prepareExternalAssistant } = require('./assistant-config.cjs');
const { validateUsagePolicy } = require('./usage.cjs');

const MODEL = 'gpt-6.2-astra';
const REASONING_EFFORT = 'low';
const TIMEOUT_MS = 15000;
// Conservative reservation for this bounded, standard-tier, tool-free adapter.
// This is not a provider invoice or a universal account spending limit.
const MINIMUM_RESERVE_MICROS = 2000000;

function prepareCallbackAi(env, fetchImpl) {
  if (!env || env.CALLBACK_AI_ENABLED !== 'true'
    || env.CALLBACK_AI_SPEND_APPROVED !== 'true'
    || env.CALLBACK_AI_DATA_TRANSFER_APPROVED !== 'true') {
    throw new Error('Callback AI requires explicit activation, spending approval and data-transfer approval.');
  }
  const model = env.OPENAI_MODEL || MODEL;
  const reasoningEffort = env.OPENAI_REASONING_EFFORT || REASONING_EFFORT;
  if (model !== MODEL || reasoningEffort !== REASONING_EFFORT) {
    throw new Error('This activation profile supports GPT-6.2 Astra with low reasoning. Revalidate cost and response limits before changing the profile.');
  }
  let policy;
  try {
    if (typeof env.CALLBACK_AI_USAGE_POLICY !== 'string' || env.CALLBACK_AI_USAGE_POLICY.length > 2048) throw new Error();
    policy = validateUsagePolicy(JSON.parse(env.CALLBACK_AI_USAGE_POLICY), { external: true });
  } catch (_) {
    throw new Error('Provide a complete, valid CALLBACK_AI_USAGE_POLICY with approved limits.');
  }
  if (policy.perAttemptReserveMicros < MINIMUM_RESERVE_MICROS) {
    throw new Error('The Astra activation profile requires at least USD 2 of conservative reserved allowance per attempt.');
  }
  const assistantConfiguration = prepareExternalAssistant({
    authorizationConfirmed: true, dataTransferApproved: true, apiKey: env.OPENAI_API_KEY,
    model, reasoningEffort, timeoutMs: TIMEOUT_MS, fetchImpl, usagePolicy: policy
  });
  return {
    assistantConfiguration,
    summary: Object.freeze({ model, reasoningEffort, requestTimeoutMs: TIMEOUT_MS,
      maxOutputTokens: 2048, configurationReady: true, liveVerified: false, usagePolicy: policy })
  };
}

module.exports = { prepareCallbackAi, MODEL, REASONING_EFFORT, TIMEOUT_MS, MINIMUM_RESERVE_MICROS };
