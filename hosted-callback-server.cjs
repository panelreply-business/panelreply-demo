'use strict';

const { hostedOwnerConfig, startHostedOwner } = require('./hosted-owner-server.cjs');
const hostedCallbackConfig = env => hostedOwnerConfig('callback', env);
const startHostedCallback = env => startHostedOwner('callback', env);

if (require.main === module) {
  try {
    if (process.argv.length !== 2) throw new Error('Usage: node hosted-callback-server.cjs. Product identity is fixed.');
    const running = startHostedCallback();
    process.once('SIGINT', running.close);
    process.once('SIGTERM', running.close);
  } catch (error) {
    console.error(error && error.message || 'The hosted owner test could not start.');
    process.exitCode = 1;
  }
}

module.exports = { hostedCallbackConfig, startHostedCallback };
