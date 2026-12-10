'use strict';
// Browser-only synthetic transport through the real activation/Responses path.
// No provider credentials or external network calls are used by this fixture.
if (process.env.PANELREPLY_SYNTHETIC_ASSISTANT_TEST !== '1') throw new Error('Explicit synthetic-test mode is required.');
const { initializeCallback } = require('../../callback-server.cjs');
const { startCallbackAi } = require('../../callback-ai-server.cjs');
const { environment, response } = require('../helpers/assistant-activation.cjs');
const { createFakeAssistantProvider } = require('../helpers/fake-assistant.cjs');
if (process.argv.length === 3 && process.argv[2] === '--init') {
  console.log(JSON.stringify(initializeCallback(process.env)));
} else {
  const fake = createFakeAssistantProvider();
  const running = startCallbackAi({ ...process.env, ...environment() }, { mode: 'local', fetchImpl: async (url, options) => {
    if (url !== 'https://api.openai.com/v1/responses') throw new Error('Unexpected test endpoint');
    const body = JSON.parse(options.body);
    if (body.model !== 'gpt-6.2-astra' || body.reasoning.effort !== 'low') throw new Error('Unexpected test model');
    const output = await fake.generate({ data: JSON.parse(body.input[1].content) }, { signal: options.signal });
    return response(output);
  } });
  process.once('SIGINT', running.close);
  process.once('SIGTERM', running.close);
}
