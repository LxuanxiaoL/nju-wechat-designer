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
vm.runInNewContext(code, {document}, {timeout:2000});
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
assert.equal(el('local').dataset.state, '');
paste('loop');
assert.equal(el('local').dataset.state, 'ok');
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
