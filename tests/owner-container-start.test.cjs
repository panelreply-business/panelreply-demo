'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const { spawnSync } = require('node:child_process');
const docker = fs.readFileSync(path.join(__dirname, '../Dockerfile.owner-test'), 'utf8');
const script = docker.match(/COPY --chmod=0755 <<'SH' \/usr\/local\/bin\/panelreply-owner-start\r?\n([\s\S]*?)\r?\nSH/)[1];
const quote = value => "'" + value.replace(/'/g, "'\\''") + "'";
const cases = [
  { args: ['callback'], product: 'callback', entry: 'hosted-callback-server.cjs', tail: [] },
  { args: ['callback-ai'], product: 'callback', entry: 'callback-ai-server.cjs', tail: ['--hosted'] },
  { args: ['spreadsheet'], product: 'spreadsheet', entry: 'hosted-spreadsheet-server.cjs', tail: [] },
  { args: ['callback-ai'], dir: '/var/data/spreadsheet' },
  { args: ['spreadsheet-ai'] },
  { args: ['callback-ai', '--local'] },
  { args: [] }
];
for (const scenario of cases) test('owner container startup routing ' + JSON.stringify(scenario), { skip: process.platform === 'win32' ? 'POSIX shell routing runs on Linux CI.' : false }, t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'owner-container-start-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const prepare = path.join(dir, 'prepare.cjs'), launch = path.join(dir, 'launch.cjs');
  fs.writeFileSync(prepare, 'console.log(JSON.stringify({stage:"prepare",args:process.argv.slice(2),keys:Object.keys(process.env).sort()}));\n');
  fs.writeFileSync(launch, '#!' + process.execPath + '\nconsole.log(JSON.stringify({stage:"launch",args:process.argv.slice(2),preload:process.env.NODE_OPTIONS||null,nodePath:process.env.NODE_PATH||null}));\n', { mode: 0o700 });
  // Replace only external executables with recorders. Exercise the actual shell
  // selector and its arguments without requiring root or touching a real disk.
  const runnable = script.replace('/usr/local/bin/node /usr/local/lib/panelreply/prepare-disk.cjs', quote(process.execPath) + ' ' + quote(prepare)).replace('/usr/bin/setpriv', quote(launch));
  const result = spawnSync('/bin/sh', ['-s', '--', ...scenario.args], { input: runnable, encoding: 'utf8', env: { PATH: process.env.PATH, CALLBACK_DATA_DIR: scenario.dir || '/var/data/callback', SPREADSHEET_DATA_DIR: '/var/data/spreadsheet', NODE_OPTIONS: '--require=/must-not-load.cjs', NODE_PATH: '/must-not-load' } });
  if (!scenario.product) { assert.notEqual(result.status, 0); assert.equal(result.stdout, ''); return; }
  assert.equal(result.status, 0, result.stderr);
  const records = result.stdout.trim().split('\n').map(line => JSON.parse(line));
  assert.deepEqual(records[0], { stage: 'prepare', args: [scenario.product], keys: ['PATH'] });
  assert.deepEqual(records[1], { stage: 'launch', args: ['--reuid=1000', '--regid=1000', '--clear-groups', '--no-new-privs', '--inh-caps=-all', '--ambient-caps=-all', '--bounding-set=-all', '/usr/local/bin/node', '/opt/panelreply/' + scenario.entry, ...scenario.tail], preload: null, nodePath: null });
});
