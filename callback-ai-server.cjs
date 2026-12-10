'use strict';

// Explicit activation path. The existing Callback and Spreadsheet entrypoints
// retain their deterministic defaults, even when an API key exists.
const { prepareCallbackAi } = require('./workspace/assistant-activation.cjs');
const { callbackConfig } = require('./callback-server.cjs');
const { hostedOwnerConfig, bootstrapHostedOwner } = require('./hosted-owner-server.cjs');
const { startConfiguredWorkspace } = require('./workspace-server.cjs');
const { configurationFromEnv } = require('./workspace/calendar-providers.cjs');

function prepareStart(env, { mode, fetchImpl = globalThis.fetch } = {}) {
  if (!['local', 'hosted'].includes(mode)) throw new Error('Choose explicit local or hosted Callback AI startup.');
  const config = mode === 'hosted'
    ? { ...hostedOwnerConfig('callback', env), runtimeMode: 'owner-assisted-test' }
    : callbackConfig(env);
  const prepared = prepareCallbackAi(env, fetchImpl);
  const calendarConfiguration = configurationFromEnv(env);
  // Validate calendar encryption setup even for --check, without touching data.
  if (calendarConfiguration) require('./workspace/calendar-rules.cjs').vault(calendarConfiguration.encryptionKey);
  return { config, ...prepared, calendarConfiguration };
}

function startCallbackAi(env = process.env, options = {}) {
  const prepared = prepareStart(env, options);
  if (options.mode === 'hosted') bootstrapHostedOwner(prepared.config, env);
  return startConfiguredWorkspace(prepared.config, {
    assistantConfiguration: prepared.assistantConfiguration,
    calendarConfiguration: prepared.calendarConfiguration,
    ...(options.mode === 'hosted' ? { ocrIsolation: 'required' } : {})
  });
}

if (require.main === module) {
  try {
    const args = process.argv.slice(2);
    if (args.length < 1 || args.length > 2 || !['--local', '--hosted'].includes(args[0])
      || (args.length === 2 && args[1] !== '--check')) throw new Error('Usage: node callback-ai-server.cjs --local|--hosted [--check]');
    const mode = args[0].slice(2);
    if (args[1] === '--check') {
      const prepared = prepareStart(process.env, { mode });
      console.log(JSON.stringify({ product: 'callback', mode, ...prepared.summary, providerCalls: 0 }));
    } else {
      const running = startCallbackAi(process.env, { mode });
      process.once('SIGINT', running.close);
      process.once('SIGTERM', running.close);
    }
  } catch (error) {
    console.error(error && error.message || 'Callback AI startup could not complete.');
    process.exitCode = 1;
  }
}

module.exports = { prepareStart, startCallbackAi };
