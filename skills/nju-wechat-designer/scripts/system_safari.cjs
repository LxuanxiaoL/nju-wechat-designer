'use strict';
/* Use the system Safari W3C driver on macOS. Only the local, sanitized test
   fixture and this skill's own functions reach the automation window. */
const {spawn}=require('node:child_process');
const {randomUUID}=require('node:crypto');
const fs=require('node:fs'), http=require('node:http');
const {setTimeout:delay}=require('node:timers/promises');

const host='127.0.0.1', executable='/usr/bin/safaridriver', name='Safari (WebKit)';
function listen(server){
  return new Promise((resolve,reject)=>{
    server.once('error',reject);
    server.listen(0,host,()=>{server.off('error',reject);resolve(server.address().port)});
  });
}
async function closeServer(server){
  if(!server.listening)return;
  await new Promise(resolve=>{server.close(resolve);server.closeAllConnections()});
}

/* Browser routing is unavailable in SafariDriver. Bind to the loopback
   interface and serve an unguessable path, never a filesystem directory. */
async function fixture(wrapper,assets,widths){
  const prefix='/'+randomUUID()+'/', allowed=new Set(widths.map(String));
  const body=wrapper.replace(/ (src|href)="\/local\//g,(_,key)=>' '+key+'="'+prefix+'local/');
  let blocked=0;
  function respond(req,res){
    res.setHeader('Cache-Control','no-store');
    res.setHeader('Referrer-Policy','no-referrer');
    res.setHeader('X-Content-Type-Options','nosniff');
    res.setHeader('Cross-Origin-Resource-Policy','same-origin');
    const reject=()=>{res.writeHead(404);res.end()};
    if(req.method!=='GET'||req.headers.host!==host+':'+port||!req.url.startsWith(prefix))return reject();
    const resource=req.url.slice(prefix.length);
    if(allowed.has(resource)){
      // Safari has a minimum window width. This same-origin frame gives an
      // exact CSS viewport without resizing the user's normal windows.
      res.setHeader('Content-Security-Policy',"default-src 'none';style-src 'unsafe-inline';frame-src 'self';frame-ancestors 'none';base-uri 'none';form-action 'none'");
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});
      return res.end('<!doctype html><meta charset="utf-8"><title>本机交互检查</title>'+
        '<style>html,body{margin:0;padding:0;overflow:hidden}iframe{border:0;display:block;width:'+resource+'px;height:100vh}</style>'+
        '<iframe title="本机文章测试" src="'+prefix+'article"></iframe>');
    }
    if(resource==='article'){
      res.setHeader('Content-Security-Policy',"default-src 'none';style-src 'unsafe-inline';img-src 'self' data:;font-src data:;frame-ancestors 'self';base-uri 'none';form-action 'none'");
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});
      return res.end(body);
    }
    const a=assets.get('/'+resource);
    if(!a){blocked++;return reject()}
    res.setHeader('Content-Security-Policy',"default-src 'none';sandbox");
    res.setHeader('Content-Type',a.contentType);
    if(!a.path)return res.end(a.body);
    const stream=fs.createReadStream(a.path);
    stream.on('error',()=>{blocked++;res.destroy()});
    res.on('close',()=>stream.destroy());
    stream.pipe(res);
  }
  const server=http.createServer(respond),port=await listen(server);
  return {url:w=>'http://'+host+':'+port+prefix+w,blocked:()=>blocked,close:()=>closeServer(server)};
}

/* Do not use a user-supplied URL, a configured HTTP proxy, or the user's
   normal Safari profile. The child is only the driver launched by this run. */
function command(port,method,path,data,timeout=15000){
  return new Promise((resolve,reject)=>{
    const payload=data===undefined?null:Buffer.from(JSON.stringify(data));
    const headers=payload?{'Content-Type':'application/json; charset=utf-8','Content-Length':payload.length}:{};
    const req=http.request({host,port,method,path,headers,agent:false},res=>{
      const chunks=[];let size=0;
      res.on('error',reject);
      res.on('data',chunk=>{
        size+=chunk.length;
        if(size>16*1024*1024){res.destroy(new Error('response too large'));return}
        chunks.push(chunk);
      });
      res.on('end',()=>{
        try{
          const result=JSON.parse(Buffer.concat(chunks).toString('utf8')||'{}');
          if(res.statusCode<200||res.statusCode>=300||result.value?.error)throw Error('driver command failed');
          resolve(result.value);
        }catch(e){reject(e)}
      });
    });
    req.setTimeout(timeout,()=>req.destroy(new Error('driver timeout')));
    req.on('error',reject);
    req.end(payload);
  });
}
async function launch(){
  if(process.platform!=='darwin'||!fs.existsSync(executable))throw Error('driver unavailable');
  const reservation=http.createServer(),port=await listen(reservation);
  await closeServer(reservation);
  const child=spawn(executable,['-p',String(port)],{stdio:'ignore',shell:false});
  let exited=false,sessionId;
  child.on('error',()=>{exited=true});child.on('exit',()=>{exited=true});
  const stop=()=>{if(!exited&&!child.killed)child.kill('SIGTERM')};
  process.once('exit',stop);
  const session=(method,route,data,timeout)=>command(port,method,'/session/'+sessionId+route,data,timeout);
  async function close(){
    if(sessionId&&!exited)await session('DELETE','',undefined,3000).catch(()=>{});
    stop();process.off('exit',stop);
  }
  try{
    let ready=false;
    for(let i=0;i<60&&!exited;i++){
      await delay(140);
      try{
        const status=await command(port,'GET','/status',undefined,550);
        if(status?.ready!==false){ready=true;break}
      }catch{}
    }
    if(!ready||exited)throw Error('driver not ready');
    const sessionInfo=await command(port,'POST','/session',{capabilities:{alwaysMatch:{browserName:'safari'}}},35000);
    if(!/^[a-zA-Z0-9_-]+$/.test(sessionInfo?.sessionId||''))throw Error('invalid session');
    sessionId=sessionInfo.sessionId;
    if(String(sessionInfo.capabilities?.browserName).toLowerCase()!=='safari')throw Error('unexpected browser');
    await session('POST','/timeouts',{script:11000,pageLoad:25000});
    return {session,version:String(sessionInfo.capabilities.browserVersion||''),close};
  }catch(e){await close();throw e}
}

/* Only local functions from browser_check.cjs are converted to JS source.
   Coordinates and plans travel separately as WebDriver arguments. */
function adapter(session){
  async function evaluate(fn,arg){
    const script='const finish=arguments[arguments.length-1];'+
      'Promise.resolve().then(()=>('+fn.toString()+')(arguments[0]))'+
      '.then(v=>finish({ok:true,data:v===undefined?null:v}),()=>finish({ok:false}))';
    const answer=await session('POST','/execute/async',{script,args:[arg??null]});
    if(!answer?.ok)throw Error('evaluation failed');
    return answer.data;
  }
  async function click(x,y){
    if(!Number.isInteger(x)||!Number.isInteger(y)||x<0||y<0)throw Error('invalid coordinates');
    await session('POST','/actions',{actions:[{
      type:'pointer',id:'reader',parameters:{pointerType:'mouse'},
      actions:[{type:'pointerMove',origin:'viewport',x,y,duration:0},{type:'pointerDown',button:0},{type:'pointerUp',button:0}]
    }]});
  }
  return {evaluate,mouse:{click}};
}
async function inspectWidth(driver,site,w,startRun,inspectPage){
  const run=startRun(name,driver.version,w,'mouse'),{session}=driver;
  const before=site.blocked();
  run.scope='系统 Safari 桌面鼠标测试。窄屏仅表示布局宽度，未模拟 iPhone 触屏。';
  try{
    await session('POST','/frame',{id:null});
    await session('POST','/url',{url:site.url(w)},30000);
    const bounds=()=>session('POST','/execute/sync',{script:'const t=document.querySelector("iframe").getBoundingClientRect();return [innerWidth,innerHeight,t.x,t.y,t.width,outerWidth];',args:[]});
    let [vw,vh,x,y,width,outer]=await bounds();
    if(vw<w||vh<250){
      await session('POST','/window/rect',{width:Math.max(w+outer-vw,850),height:850});
      [vw,vh,x,y,width]=await bounds();
    }
    if(vw<w||x!==0||y!==0||width!==w||vh<250)throw Error('viewport unavailable');
    await session('POST','/frame',{id:0});
    const page=adapter(session);
    const frame=await page.evaluate(()=>[innerWidth,innerHeight,document.readyState]);
    if(frame[0]!==w||frame[1]<240||frame[2]!=='complete')throw Error('frame unavailable');
    run.viewportHeight=frame[1];
    await inspectPage(page,run,()=>site.blocked()-before);
  }catch{
    run.status='unavailable';
    run.errors.push({reason:'Safari 未能完成该宽度的渲染或点按。请检查测试窗口、屏幕宽度及 WebDriver 会话。'});
  }
  return run;
}
async function runSafari({wrapper,assets,widths,startRun,inspectPage}){
  let driver,site;
  const runs=[];
  try{
    driver=await launch();
    site=await fixture(wrapper,assets,widths);
    for(const w of widths)runs.push(await inspectWidth(driver,site,w,startRun,inspectPage));
  }catch{
    const reason=driver?'无法启动本机临时检测页。请检查本机回环端口。':
      '系统 Safari 未能启动自动化会话。请在 Mac 上确认 Safari 允许远程自动化，且没有其他 WebDriver 测试占用。';
    for(const w of widths.slice(runs.length)){
      const run=startRun(name,driver?.version||'',w,'mouse');
      run.status='unavailable';run.errors.push({reason});runs.push(run);
    }
  }finally{
    if(driver)await driver.close();
    if(site)await site.close();
  }
  return runs;
}
module.exports={runSafari};
