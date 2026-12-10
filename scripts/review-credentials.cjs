'use strict';
const fs = require('node:fs');
const { openStore } = require('../workspace/store.cjs');
const { readProductBinding } = require('../workspace/products.cjs');
const { existingDatabasePath, assertUnusedPath, assertPrivateDirectory } = require('../workspace/file-safety.cjs');
const path = require('node:path');

async function main(args = process.argv.slice(2), input = process.stdin) {
  const [action, ...rest] = args;
  const required = action === 'inspect' ? ['--data-dir', '--username']
    : action === 'evidence' ? ['--data-dir', '--username', '--kind', '--output']
      : action === 'review' ? ['--data-dir', '--username', '--kind', '--version'] : null;
  if (!required || rest.length !== required.length * 2) throw new Error('Use inspect, evidence or review with the exact options documented in docs/CREDENTIAL_VERIFICATION.md.');
  const options = {};
  for (let i = 0; i < rest.length; i += 2) {
    if (!required.includes(rest[i]) || Object.hasOwn(options, rest[i]) || !rest[i + 1]) throw new Error('Unsupported or repeated option.');
    options[rest[i]] = rest[i + 1];
  }
  existingDatabasePath(options['--data-dir']);
  if (readProductBinding(options['--data-dir'])?.product !== 'callback') throw new Error('Use the explicitly bound Callback workspace. Other products cannot be reviewed.');
  if (options['--kind'] && !['license', 'insurance'].includes(options['--kind'])) throw new Error('Choose license or insurance.');
  const store = openStore({ dataDir: options['--data-dir'], create: false });
  try {
    const user = store.findUser(options['--username']);
    if (!user) throw new Error('The existing owner was not found.');
    const actor = { id: user.id, businessId: user.business_id };
    if (action === 'inspect') return store.listCredentials(actor);
    if (action === 'evidence') {
      const target = assertUnusedPath(options['--output']); assertPrivateDirectory(path.dirname(target));
      const evidence = store.credentialEvidence(actor, options['--kind']);
      const fd = fs.openSync(target, 'wx', 0o600);
      try { fs.writeFileSync(fd, evidence.bytes); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
      return { written: true, bytes: evidence.bytes.length };
    }
    if (!/^[1-9]\d*$/.test(options['--version'])) throw new Error('Use the current positive credential revision.');
    let body = '';
    for await (const chunk of input) { body += chunk.toString('utf8'); if (Buffer.byteLength(body) > 8192) throw new Error('The review is too large.'); }
    const result = store.reviewCredential(actor.businessId, options['--kind'], Number(options['--version']), JSON.parse(body));
    return { kind: result.kind, version: result.version, status: result.status, review: result.review };
  } finally { store.close(); }
}
module.exports = { main };
if (require.main === module) main().then(result => console.log(JSON.stringify(result))).catch(error => {
  console.error(error?.code === 'invalid_credential' || error?.code === 'version_conflict' || error?.code === 'upgrade_required'
    ? error.message : 'Credential review could not be completed. Check the documented options, private Callback path and review input.');
  process.exitCode = 1;
});
