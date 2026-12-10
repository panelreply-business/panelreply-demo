'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path'), http = require('node:http');
const { execFileSync } = require('node:child_process');
const { prepareCallbackAi } = require('../workspace/assistant-activation.cjs');
const { prepareStart } = require('../callback-ai-server.cjs');
const { resolveAssistantConfiguration } = require('../workspace/assistant-config.cjs');
const { providerInput } = require('../workspace/assistant.cjs');
const { blankState } = require('../workspace/conversation.cjs');
const { openProductStore } = require('../workspace/products.cjs');
const { createWorkspaceApp } = require('../workspace/api.cjs');
const { hashPassword } = require('../workspace/auth.cjs');
const { environment, policy, response } = require('./helpers/assistant-activation.cjs');
const linux = { skip: process.platform === 'win32' ? 'Private POSIX storage and HTTP are verified on Linux CI.' : false };
const root = path.resolve(__dirname, '..');

test('AI.activation | every approval is required before reading a credential', () => {
  for (const name of ['CALLBACK_AI_ENABLED', 'CALLBACK_AI_SPEND_APPROVED', 'CALLBACK_AI_DATA_TRANSFER_APPROVED']) {
    for (const value of [undefined, 'false', 'TRUE', '1']) {
      const env = environment({ [name]: value });
      Object.defineProperty(env, 'OPENAI_API_KEY', { get() { assert.fail('Must not read a key before approval'); } });
      assert.throws(() => prepareCallbackAi(env, () => assert.fail('No network')), /approval/);
    }
  }
});

test('AI.activation | malformed limits, insufficient allowance and unvalidated profiles fail without leaking values', () => {
  for (const changes of [{ CALLBACK_AI_USAGE_POLICY: 'private-invalid-json' }, { CALLBACK_AI_USAGE_POLICY: '{}' },
    { CALLBACK_AI_USAGE_POLICY: JSON.stringify({ ...policy, perAttemptReserveMicros: 1 }) },
    { OPENAI_MODEL: 'another-model' }, { OPENAI_REASONING_EFFORT: 'none' }, { OPENAI_API_KEY: '' }]) {
    assert.throws(() => prepareCallbackAi(environment(changes), () => assert.fail('No network')), error => !error.message.includes('private-invalid-json') && !error.message.includes('synthetic-key'));
  }
});

test('AI.activation | Astra profile reaches the bounded Responses adapter without creation-time network activity', async () => {
  let calls = 0, body;
  const prepared = prepareCallbackAi(environment(), async (_url, options) => { calls++; body = JSON.parse(options.body); return response(); });
  assert.equal(calls, 0);
  const config = resolveAssistantConfiguration(prepared.assistantConfiguration);
  assert.equal(config.assistantTimeoutMs, 15000);
  assert.equal(prepared.summary.liveVerified, false);
  assert.doesNotMatch(JSON.stringify(prepared), /synthetic-key|Authorization|Bearer/);
  await config.conversationProvider.generate(providerInput('I need a panel upgrade', blankState(), {}));
  assert.equal(calls, 1); assert.equal(body.model, 'gpt-6.2-astra');
  assert.deepEqual(body.reasoning, { effort: 'low', mode: 'standard' });
  assert.equal(body.service_tier, 'default'); assert.equal(body.max_output_tokens, 2048);
  assert.equal(body.store, false); assert.equal(body.tools, undefined);
});

test('AI.activation | check command reports only safe metadata and creates no data directory', () => {
  const dir = path.join(os.tmpdir(), 'panelreply-ai-check-' + require('node:crypto').randomUUID());
  const env = environment({ CALLBACK_DATA_DIR: dir, CALLBACK_PORT: '10001', CALLBACK_ORIGIN: 'http://127.0.0.1:10001' });
  const output = execFileSync(process.execPath, ['callback-ai-server.cjs', '--local', '--check'], { cwd: root, env: { ...process.env, ...env }, encoding: 'utf8' });
  const result = JSON.parse(output);
  assert.equal(result.configurationReady, true); assert.equal(result.liveVerified, false); assert.equal(result.providerCalls, 0);
  assert.equal(result.product, 'callback'); assert.equal(fs.existsSync(dir), false);
  assert.doesNotMatch(output, /synthetic-key|apiKey|Authorization/);
  assert.throws(() => prepareStart(env, { mode: 'spreadsheet' }));
  assert.throws(() => prepareStart(env, { mode: 'hosted' }));
});

async function fixture(t, overrides = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'panelreply-ai-activation-')); fs.chmodSync(dir, 0o700);
  const store = openProductStore({ product: 'callback', dataDir: path.join(dir, 'data') });
  const password = 'Synthetic AI activation password 2026!';
  const actor = store.createBusinessOwner({ businessName: 'Synthetic Electric', username: 'fixture', passwordHash: await hashPassword(password) });
  let calls = 0;
  const prepared = prepareCallbackAi(environment(overrides.env), overrides.fetchImpl || (async () => { calls++; return response(); }));
  const server = http.createServer(); await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;
  const app = createWorkspaceApp({ store, product: 'callback', origin, ...resolveAssistantConfiguration(prepared.assistantConfiguration), ...overrides.app });
  server.on('request', app.handler);
  t.after(async () => { app.close(); await new Promise(resolve => server.close(resolve)); store.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  let auth = {};
  async function request(route, input, headers = auth) {
    const result = await fetch(origin + route, { redirect: 'manual', method: input === undefined ? 'GET' : 'POST',
      headers: { origin, 'Content-Type': 'application/json', ...headers }, ...(input === undefined ? {} : { body: JSON.stringify(input) }) });
    const body = await result.json(); return { status: result.status, headers: result.headers, body };
  }
  const login = await request('/api/login', { username: 'fixture', password }); assert.equal(login.status, 200);
  auth = { cookie: login.headers.get('set-cookie').split(';')[0], 'x-csrf-token': login.body.csrfToken, 'x-workspace-session': login.body.csrfToken };
  return { store, actor, prepared, request, auth, calls: () => calls };
}

test('AI.activation | real HTTP preserves auth, STOP and durable allowance before provider work', linux, async t => {
  const once = { ...policy, perMinute: 1, perDay: 1, lifetimeAttempts: 1, dailyReserveLimitMicros: 2000000, lifetimeReserveLimitMicros: 2000000 };
  const f = await fixture(t, { env: { CALLBACK_AI_USAGE_POLICY: JSON.stringify(once) } });
  assert.equal((await f.request('/api/assistant', undefined, {})).status, 401);
  assert.equal((await f.request('/api/preview', { message: 'panel upgrade', state: null }, { cookie: f.auth.cookie })).status, 403);
  const stop = await f.request('/api/preview', { message: 'STOP', state: null });
  assert.equal(stop.body.assistance.mode, 'deterministic'); assert.equal(f.calls(), 0);
  const first = await f.request('/api/preview', { message: 'I need a panel upgrade', state: null });
  assert.equal(first.body.assistance.mode, 'external-provider'); assert.equal(first.body.state.job, 'panel upgrade');
  assert.equal(f.calls(), 1); assert.equal(f.store.getAssistantUsage(f.actor).lifetimeAttempts, 1);
  const second = await f.request('/api/preview', { message: 'I need an EV charger', state: null });
  assert.equal(second.body.assistance.code, 'assistant_usage_limit'); assert.equal(f.calls(), 1);
  assert.deepEqual(f.store.listLeads(f.actor), []);
});

test('AI.activation | configured timeout reaches the orchestrator and preserves existing fields', linux, async t => {
  const f = await fixture(t, { app: { assistantTimeoutMs: 25 }, fetchImpl: (_url, options) => new Promise((_resolve, reject) => options.signal.addEventListener('abort', () => reject(new Error('aborted')), { once: true })) });
  const started = Date.now();
  const result = await f.request('/api/preview', { message: 'I need a panel upgrade', state: null });
  assert.equal(result.body.assistance.code, 'assistant_timeout'); assert.ok(Date.now() - started < 3000);
  assert.equal(result.body.state.job, '');
});

test('AI.activation | hosted assisted mode keeps HTTPS, fixed product and approved transport requirements', linux, async t => {
  const f = await fixture(t), config = resolveAssistantConfiguration(f.prepared.assistantConfiguration);
  const base = { store: f.store, product: 'callback', origin: 'https://owner.example.test', runtimeMode: 'owner-assisted-test', ...config };
  const app = createWorkspaceApp(base); app.close();
  for (const change of [{ origin: 'http://127.0.0.1:10001' }, { allowExternalProvider: false }, { conversationProvider: null }, { conversationProvider: { kind: 'fake', generate: async () => ({}) } }, { assistantUsagePolicy: undefined }, { previewMessage() {} }, { runtimeMode: 'owner-test' }]) {
    assert.throws(() => createWorkspaceApp({ ...base, ...change }));
  }
  assert.equal(f.calls(), 0);
});
