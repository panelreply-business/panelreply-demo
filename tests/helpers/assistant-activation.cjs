'use strict';
const policy = Object.freeze({ perMinute: 5, perDay: 5, lifetimeAttempts: 5,
  globalConcurrent: 1, businessConcurrent: 1, perAttemptReserveMicros: 2000000,
  dailyReserveLimitMicros: 10000000, lifetimeReserveLimitMicros: 10000000 });
function environment(overrides = {}) {
  return { CALLBACK_AI_ENABLED: 'true', CALLBACK_AI_SPEND_APPROVED: 'true',
    CALLBACK_AI_DATA_TRANSFER_APPROVED: 'true', OPENAI_API_KEY: 'synthetic-key-not-a-real-credential',
    OPENAI_MODEL: 'gpt-6.2-astra', OPENAI_REASONING_EFFORT: 'low',
    CALLBACK_AI_USAGE_POLICY: JSON.stringify(policy), ...overrides };
}
function response(output = { changes: [{ field: 'job', value: 'panel upgrade', evidence: 'panel upgrade', operation: 'set' }], clarify: [], answerTopics: [], intent: 'continue' }) {
  return new Response(JSON.stringify({ status: 'completed', output: [{ type: 'message', role: 'assistant', status: 'completed', content: [{ type: 'output_text', text: JSON.stringify(output) }] }] }), { headers: { 'Content-Type': 'application/json' } });
}
module.exports = { policy, environment, response };
