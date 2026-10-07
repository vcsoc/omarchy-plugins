// Run with: node --test timez/tests/panel-lifecycle.test.cjs
// Exercise the actual QML JavaScript without mapping a desktop input overlay.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '..', 'Panel.qml'), 'utf8');
const lifecycle = source.slice(source.indexOf('  function setCenterHoverRevealSuppressed('),
  source.indexOf('  function switchPanel('));

function panel(bar) {
  const deferred = [], events = [], warnings = [];
  const context = {
    bar, editingZone: false,
    controller: {
      show() { events.push('show'); context.opened = true; },
      hide() { events.push('hide'); context.opened = false; }
    },
    opened: false,
    refresh() { events.push('refresh'); },
    cancelAdd() { events.push('cancel'); context.editingZone = false; },
    Qt: { callLater(fn) { deferred.push(fn); } },
    console: { warn(message) { warnings.push(message); } }
  };
  context.root = context;
  vm.createContext(context);
  vm.runInContext('"use strict";\n' + lifecycle, context);
  return { context, events, warnings, flush() { deferred.splice(0).forEach(fn => fn()); } };
}

function readonlyBar(setter) {
  const bar = {};
  Object.defineProperty(bar, 'centerHoverRevealSuppressed', { value: false, writable: false });
  if (setter) bar.setCenterHoverRevealSuppressed = setter;
  return bar;
}

test('open and close use the setter, never the read-only property', () => {
  const states = [];
  const p = panel(readonlyBar(value => states.push(value)));
  p.context.open(); p.flush();
  assert.equal(p.context.opened, true);
  p.context.close();
  assert.equal(p.context.opened, false);
  assert.deepEqual(states, [true, false]);
  assert.equal(p.warnings.length, 0);
});

test('closing works without a setter or bar', () => {
  for (const bar of [null, readonlyBar()]) {
    const p = panel(bar);
    p.context.open(); p.flush(); p.context.close();
    assert.equal(p.context.opened, false);
    assert.equal(p.warnings.length, 0);
  }
});

test('throwing cosmetic setter cannot trap keyboard or pointer ownership', () => {
  let p;
  p = panel(readonlyBar(() => {
    assert.equal(p.context.opened, false, 'overlay must already be released');
    throw new Error('unsupported API');
  }));
  p.context.open();
  p.context.editingZone = true;
  p.context.close();
  assert.equal(p.context.opened, false);
  assert.deepEqual(p.events, ['refresh', 'show', 'hide', 'cancel']);
  assert.equal(p.warnings.length, 1);
});

test('a deferred open callback cannot suppress hover after dismissal', () => {
  const states = [];
  const p = panel(readonlyBar(value => states.push(value)));
  p.context.open(); p.context.close(); p.flush();
  assert.deepEqual(states, [false]);
  assert.equal(p.context.opened, false);
});

test('repeated toggle cycles always release the overlay', () => {
  const p = panel(readonlyBar(() => {}));
  for (let i = 0; i < 20; i++) {
    p.context.toggle(); p.flush();
    assert.equal(p.context.opened, true);
    p.context.toggle();
    assert.equal(p.context.opened, false);
  }
});
