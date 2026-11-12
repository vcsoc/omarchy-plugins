const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');

const base = path.join(__dirname, '..');
const parser = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(base, 'PowerEvents.js'), 'utf8')
  .replace('.pragma library', ''), parser);
const header = member => `signal time=1 sender=:1.2 -> destination=(null destination) serial=1 path=/org/freedesktop/login1; interface=org.freedesktop.login1.Manager; member=${member}`;

for (const kind of ['Sleep', 'Shutdown']) {
  for (const active of [true, false]) {
    test(`parses PrepareFor${kind} ${active}`, () => {
      const first = parser.consume(header(`PrepareFor${kind}`), '');
      const result = parser.consume(`   boolean ${active}`, first.pending);
      assert.equal(result.event.kind, kind.toLowerCase());
      assert.equal(result.event.active, active);
      assert.equal(result.pending, '');
    });
  }
}

test('ignores unrelated signals, stray booleans, and malformed bodies', () => {
  assert.equal(parser.consume('boolean true', '').event, null);
  assert.equal(parser.consume(header('NameAcquired'), '').pending, '');
  assert.equal(parser.consume(header('PrepareForSleep').replace('/login1;', '/other;'), '').pending, '');
  assert.equal(parser.consume('string "true"', 'PrepareForSleep').event, null);
  assert.equal(parser.consume(header('NameAcquired'), 'PrepareForSleep').pending, '');
});

const service = fs.readFileSync(path.join(base, 'Service.qml'), 'utf8');
function powerContext(locked) {
  const calls = [];
  const context = vm.createContext({
    powerState: '', previewVisible: true, locked, lockRequested: locked,
    resetAuthenticationState: () => calls.push('reset'),
    idleBlankTimer: { stop: () => calls.push('stop-blank') },
    beginLock: () => calls.push('lock'),
    logEvent: value => calls.push(value),
    armBlankTimer: () => calls.push('arm-blank'),
    startFingerprint: () => calls.push('fingerprint'),
  });
  const fn = service.match(/  function handlePowerEvent\(event\) \{[\s\S]*?\n  \}/)[0];
  vm.runInContext(fn, context);
  return { context, calls };
}

test('sleep requests a secure lock; shutdown does not', () => {
  for (const kind of ['sleep', 'shutdown']) {
    const { context, calls } = powerContext(false);
    context.handlePowerEvent({ kind, active: true });
    assert.equal(context.powerState, kind);
    assert.equal(context.previewVisible, false);
    assert.equal(calls.includes('lock'), kind === 'sleep');
    assert.ok(calls.includes('reset'));
  }
});

test('sleep does not reset an existing lock and resume keeps it locked', () => {
  const { context, calls } = powerContext(true);
  context.handlePowerEvent({ kind: 'sleep', active: true });
  assert.ok(!calls.includes('lock'));
  context.handlePowerEvent({ kind: 'sleep', active: false });
  assert.equal(context.powerState, '');
  assert.equal(context.lockRequested, true);
  assert.ok(calls.includes('fingerprint'));
});

test('cancellation clears only the matching power state', () => {
  const { context } = powerContext(false);
  context.handlePowerEvent({ kind: 'shutdown', active: true });
  context.handlePowerEvent({ kind: 'sleep', active: false });
  assert.equal(context.powerState, 'shutdown');
  context.handlePowerEvent({ kind: 'shutdown', active: false });
  assert.equal(context.powerState, '');
});

test('profile is centered and password is visible without an activation click', () => {
  const view = fs.readFileSync(path.join(base, 'LockView.qml'), 'utf8');
  assert.match(view, /property bool passwordVisible: true/);
  assert.match(view, /Column \{\s*anchors.verticalCenter: parent.verticalCenter/);
  assert.doesNotMatch(view, /anchors.bottom: parent.bottom/);
  assert.match(view, /visible: root.passwordVisible && root.powerMessage.length === 0/);
});

test('power surfaces cannot intercept desktop input', () => {
  assert.match(service, /WlrLayershell.keyboardFocus: WlrKeyboardFocus.None/);
  assert.match(service, /mask: Region \{\}/);
  assert.match(service, /function finishUnlock\(\) \{\s*if \(powerState.length > 0\) return/);
  assert.match(service, /!lockRequested \|\| powerState.length > 0 \|\| authenticatingPassword/);
  assert.match(service, /!lockRequested \|\| powerState.length > 0 \|\| !sessionLock.secure/);
});
