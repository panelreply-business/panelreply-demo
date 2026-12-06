'use strict';

const { hostedOwnerConfig, startHostedOwner } = require('./hosted-owner-server.cjs');
const hostedSpreadsheetConfig = env => hostedOwnerConfig('spreadsheet', env);
const startHostedSpreadsheet = env => startHostedOwner('spreadsheet', env);

if (require.main === module) {
  try {
    if (process.argv.length !== 2) throw new Error('Usage: node hosted-spreadsheet-server.cjs. Product identity is fixed.');
    const running = startHostedSpreadsheet();
    process.once('SIGINT', running.close);
    process.once('SIGTERM', running.close);
  } catch (error) {
    console.error(error && error.message || 'The hosted owner test could not start.');
    process.exitCode = 1;
  }
}

module.exports = { hostedSpreadsheetConfig, startHostedSpreadsheet };
