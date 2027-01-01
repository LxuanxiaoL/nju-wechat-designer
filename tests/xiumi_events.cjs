// Test only the generated, self-contained template, with a memory-only clipboard.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const html = require('node:fs').readFileSync(0, 'utf8');
const code = html.match(/<script nonce="[^"]+">([\s\S]*?)<\/script>/)[1];
class Element {
  events = new Map();
  dataset = {};
  children = [];
  value = '';
  addEventListener(name, f) { this.events.set(name, f); }
  removeEventListener(name, f) { if (f === this.events.get(name)) this.events.delete(name); }
  emit(name, e = {}) { e.currentTarget = this; this.events.get(name)(e); }
  focus() {}
  append(child) { this.children.push(child); }
  replaceChildren() { this.children = []; }
}
const document = new Element(), store = new Map(), nodes = {};
const el = id => nodes[id] ||= Object.assign(new Element(), {id});
document.getElementById = el;
document.createElement = () => new Element();
const dt = {
  setData: (key, val) => store.set(key,val), getData: key => store.get(key),
  get types() { return [...store.keys()]; }
};
const event = () => ({clipboardData:dt, preventDefault(){this.prevented = true;}});
function paste(id) {
  const e = event();
  el(id).emit('paste', e);
  assert(e.prevented);
}
const config = JSON.parse(code.match(/const config = (.*);/)[1]);
vm.runInNewContext(code, {document}, {timeout:2000});
const desktop = config.client === 'doubaowork';
if (desktop) {
  assert.equal(el('layoutAdvice').hidden, false);
  assert.equal(el('layoutAdvice').textContent, config.layoutAdvice);
  assert(!config.payload.includes(config.layoutAdvice));
  assert.match(el('sendTitle').textContent, /Windows 豆包工作/);
  assert.match(el('how').textContent, /正文只走桌面控制.*结果不明时不要重贴/);
  assert.match(el('how').textContent, config.direct ? /回读一致.*不用点复制/ : /本页上框核对/);
}
function checkDesktopNotice() {
  if (desktop) assert.match(el('local').textContent,
    /尚未核实秀米插入或保存.*桌面控制.*正文输入区.*系统级 Ctrl\+V.*释放桌面控制.*禁止重贴.*确认未插入/);
}
assert.match(el('summary').textContent, /两张横图禁止静态并排/);
assert.match(el('summary').textContent, /逐处核对 2 个入口的插画箭头或明确点击文字/);
if (config.direct) {
  // No preceding button click for the direct path.
  dt.setData(config.mime, config.payload);
  paste('loop');
  assert.equal(el('local').dataset.state, 'ok');
  assert.match(el('local').textContent,/正文输入区/);
  checkDesktopNotice();
  store.clear();
}
document.execCommand = () => true;
el('copy').emit('click');
assert.equal(el('local').dataset.state, 'bad');
assert.equal(document.events.size, 0);
document.execCommand = op => {
  assert.equal(op,'copy');
  store.clear();
  const e = event();
  document.emit('copy', e);
  assert(e.prevented);
  return false; // the paste payload, not the return value, is the evidence
};
el('copy').emit('click');
assert.equal(document.events.size, 0);
const mime = 'application/xiumi-comps; category=paper.comp';
assert.deepEqual(dt.types, [mime]);
const raw = dt.getData(mime);
if (config.client === 'antigravity') {
  assert.equal(el('loop').hidden, true);
  assert.equal(el('readback').hidden, true);
  // No routine local paste in this mode. A failed copy return must not trigger a paste.
  assert.equal(el('local').dataset.state, 'bad');
  const invoke = document.execCommand;
  document.execCommand = op => { invoke(op); return true; };
  el('copy').emit('click');
  assert.equal(el('loop').hidden, true);
  assert.equal(el('local').dataset.state, 'ok');
  assert.match(el('local').textContent, /切回本篇秀米.*正文输入区.*先尝试粘贴.*仅失败且确认未插入/);
  el('diagnose').emit('click');
  assert.equal(el('loop').hidden, false);
  assert.equal(el('readback').hidden, false);
} else {
  assert.equal(el('local').dataset.state, '');
}
paste('loop');
assert.equal(el('local').dataset.state, 'ok');
checkDesktopNotice();
paste('received');
assert.match(el('check').textContent,/原稿/);
assert.equal(el('check').dataset.state, 'review');
assert.match(el('tally').textContent,/累计读出 0 /);
const edited = JSON.parse(raw);
edited.slices[1]._comp._$uuid = 'a-different-id';
dt.setData(mime,JSON.stringify(edited));
paste('received');
assert.equal(el('check').dataset.state,'ok');
assert.match(el('tally').textContent,/累计读出 3 /);
assert.match(el('tally').textContent,/2 \/ 2/);
assert.match(el('catalog').children[0].textContent, /图 1.png、图 2.png/);
edited.slices[1]._comp.link[0].href = 'https://example.org/new';
dt.setData(mime,JSON.stringify(edited));
paste('received');
assert.equal(el('check').dataset.state,'bad');
assert.match(el('check').textContent,/组件链接/);
edited.slices[1].img1.src = 'https://img.xiumi.us/private/a.jpg?token=PRIVATE';
dt.setData(mime,JSON.stringify(edited));
paste('received');
assert.match(el('tally').textContent,/未展示/);
assert(!JSON.stringify(el('catalog').children).includes('PRIVATE'));
el('copy').emit('click');
dt.setData(mime, JSON.stringify(edited));
paste('loop');
assert.equal(el('local').dataset.state, 'bad');
el('copy').emit('click');
dt.setData('text/plain','private text');
paste('loop');
assert.equal(el('local').dataset.state, 'bad');
store.delete(mime);
paste('received');
assert.equal(el('check').dataset.state, 'bad');
assert(!el('check').textContent.includes('private text'));
for (const val of ['bad json', '{}', '{"slices":[]}', raw.slice(0, -2)]) {
  store.clear();
  dt.setData(mime,val);
  paste('received');
  assert.equal(el('check').dataset.state, 'bad');
}
