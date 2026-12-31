'use strict';
// Optional, isolated, human-operated verification. No existing profile, storage export,
// browser extensions, challenge interaction, page evaluation, screenshots or login.
const readline = require('node:readline');
const ORIGIN = 'https://mp.weixin.qq.com';
const CHECK = '/mp/wappoc_appmsgcaptcha';
const MAX = 32*1024*1024;
const plain = u => u.origin===ORIGIN && !u.username && !u.password && !u.port;
function key(u) {
  if (!plain(u)) return '';
  if (/^\/s\/[\w~-]+\/?$/.test(u.pathname)) return u.pathname.replace(/\/$/,'');
  if (!['/s','/mp/appmsg/show','/mp/appmsg/show/'].includes(u.pathname)) return '';
  const v = ['__biz','mid','idx','sn'].map(n => u.searchParams.getAll(n));
  if (v.some(a => a.length!==1)) return '';
  const [biz,mid,idx,sn] = v.flat();
  if (!/^[\w+/=-]+$/.test(biz) || !/^\d+$/.test(mid) || !/^\d+$/.test(idx) ||
      !/^[\da-f]{32}$/i.test(sn)) return '';
  return [biz,mid,idx,sn].join(':');
}
function publicLink(u) {
  if (!key(u)) return false;
  if (u.pathname.startsWith('/s/')) return !u.search;
  const checksum=u.searchParams.getAll('chksm');
  return (checksum.length===0 || (checksum.length===1 && /^[a-f0-9]{76}$/i.test(checksum[0]))) &&
    [...u.searchParams.keys()].every(n => ['__biz','mid','idx','sn','chksm'].includes(n));
}
function checkpoint(u) { return plain(u) && u.pathname===CHECK; }
function send(msg, data) {
  process.stdout.write(JSON.stringify({...msg, bytes:data?.length||0})+'\n');
  if(data) process.stdout.write(data);
}
async function bodyOf(r) {
  const type=r.headers()['content-type']||'';
  if(r.status()!==200 || !/^text\/html\b|^application\/xhtml\+xml\b/i.test(type) ||
      Number(r.headers()['content-length'])>MAX) throw Error('non-article');
  const data=await r.body();
  if(!data.length || data.length>MAX) throw Error('length');
  return {data, charset:/charset=["']?([\w.-]+)/i.exec(type)?.[1]||null};
}
async function manual(ctx, target, check, timeout) {
  if (!checkpoint(check)) throw Error('redirect');
  const page=await ctx.newPage();
  let finish, fail, timer, settled=false;
  const result=new Promise((resolve,reject)=>{ finish=resolve; fail=reject; });
  const stop=(reason='stopped')=>{ if (!settled) {settled=true; fail(Error(typeof reason==='string'?reason:'closed'));} };
  const success=item=>{ if (!settled) {settled=true; finish(item);} };
  page.on('close',()=>stop('closed'));
  page.on('popup',popup=>popup.close().catch(()=>{}));
  // Only WeChat itself presents the challenge. Return the requested document to
  // the local parser, without displaying or executing the article as a preview.
  await page.route('**/*',async route=>{
    const req=route.request();
    try {
      if (!req.isNavigationRequest() || req.frame()!==page.mainFrame()) return await route.continue();
      const u=new URL(req.url());
      if (checkpoint(u)) return await route.continue();
      if (key(u)!==key(target) || req.method()!=='GET') {
        await route.abort(); stop('unexpected-navigation'); return;
      }
      const r=await route.fetch({maxRedirects:0,timeout:30000});
      try {
        if (r.status()>=300 && r.status()<400 && checkpoint(new URL(r.headers().location,u))) {
          await route.fulfill({response:r}); return;
        }
        const item=await bodyOf(r);
        await route.fulfill({status:200,contentType:'text/plain; charset=UTF-8',body:'正在核对正文，请稍候。'});
        success(item);
      } finally { await r.dispose(); }
    } catch { await route.abort().catch(()=>{}); stop('return-failed'); }
  });
  page.on('framenavigated',frame=>{
    if (frame!==page.mainFrame() || frame.url()==='about:blank') return;
    const u=new URL(frame.url());
    if (!checkpoint(u) && key(u)!==key(target)) stop('different-page');
  });
  timer=setTimeout(()=>stop('timeout'),timeout);
  // Use the verifier issued to this same temporary context. Do not request
  // the article again as an unfiltered top-level document.
  page.goto(check.href,{waitUntil:'commit',timeout:30000}).then(()=>{
    if (checkpoint(new URL(page.url()))) send({event:'verify'});
  }).catch(()=>stop('network'));
  try { return await result; }
  finally { clearTimeout(timer); await page.close().catch(()=>{}); }
}
async function read(ctx,url,timeout) {
  const target=new URL(url);
  if (!publicLink(target)) throw Error('link');
  const r=await ctx.request.get(target.href,{timeout:30000,maxRedirects:0});
  let check;
  try {
    if (r.status()===200) return await bodyOf(r);
    if (![301,302,303,307,308].includes(r.status())) throw Error('http');
    check=new URL(r.headers().location,target);
    if (!checkpoint(check)) throw Error('redirect');
  } finally {await r.dispose();}
  return manual(ctx,target,check,timeout);
}
async function main() {
  const pw=require(process.argv[2]);
  const engine=process.platform==='win32'?'msedge':process.argv[3];
  if (process.platform!=='win32' && engine==='msedge') throw Error('仅 Windows 人工验证使用 Edge');
  // Keep the OS window resizable. Fixed emulated desktop viewports can crop the
  // bottom of the official widget on scaled Windows displays.
  const args=['--window-size=500,780'];
  if (process.platform==='win32') args.push('--force-device-scale-factor=1');
  const opts={headless:false,chromiumSandbox:true,args};
  if (['msedge','chrome'].includes(engine)) opts.channel=engine;
  const browser=await pw.chromium.launch(opts);
  try {
    const ctx=await browser.newContext({viewport:null,acceptDownloads:false,serviceWorkers:'block',locale:'zh-CN'});
    // Install the iterator synchronously. Reading before newContext resolves loses the first line.
    const input=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
    browser.on('disconnected',()=>input.close());
    for await (const line of input) {
      const req=JSON.parse(line);
      if(req.stop)break;
      const item=await read(ctx,req.url,Math.min(3600,Math.max(30,Number(req.seconds)||900))*1000);
      send({event:'html',charset:item.charset},item.data);
    }
    await ctx.close();
  } finally {await browser.close();}
}
module.exports={key,publicLink,checkpoint,read};
if (require.main===module) main().catch(e=>{
  const known=['closed','unexpected-navigation','different-page','return-failed','timeout','network','http','redirect','non-article'];
  send({event:'stopped',reason:known.includes(e.message)?e.message:'unavailable'});process.exitCode=1;
});
