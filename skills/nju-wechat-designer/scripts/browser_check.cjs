'use strict';
/* Isolated rendering tests, no persistent browser or live account. The project plan is data, never executable code. */
const fs = require('node:fs'), path = require('node:path');
const core = require('./wechat_preflight.cjs');
const {webkit,chromium} = require(process.argv[2]);
const options = JSON.parse(fs.readFileSync(0,'utf8'));
if (options.automation !== true && options.dual !== true) throw Error('独立测试需要 --automation 或 --dual');
if (options.backend === 'edge' && process.platform !== 'win32') throw Error('仅 Windows 诊断可调用系统 Edge');
if (options.backend === 'iab') throw Error('Codex 内置标签由当前会话操作，不能由 Playwright 启动');
const {plan,local}=options;
const assets = new Map(), stats = {matched:0,placeholder:0,skipped:0,styleAssets:0};
if(options.localPreview){
  // Only Python's locally rebuilt, inert view is accepted. Never navigate to the input URL.
  if(!options.article.startsWith('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy"')||
     !options.article.includes("script-src 'none'")||/<(?:script|iframe|object|base|form|link|embed)\b|<a\b[^>]*\s(?:xlink:)?href\s*=/i.test(options.article)){
    throw Error('Invalid offline article view');
  }
  stats.matched=options.embedded;stats.missingSize=options.missing;
  stats.styleAssets=options.styleGaps;stats.skipped=options.motionGaps;
}else delete plan.localPairs;
const words = s=>new Set(s.trim().split(/\s+/));
const htmlTags = words('section article div p span a em strong code pre ul ol li br hr b u i s del ins blockquote small big sub sup h1 h2 h3 h4 h5 h6 font img figure figcaption table thead tbody th td tr tfoot caption col colgroup center label mark ruby rt rp');
const svgTags = words('svg g desc title switch defs symbol clippath mask lineargradient radialgradient pattern stop path rect circle ellipse line polygon polyline text tspan textpath image use animate animatetransform animatemotion set marker mpath');
const voidTags = words('img br hr col');
const ignored = words('script style iframe object embed base link meta form textarea input button select audio video canvas template foreignobject noscript');
const attrs = words('lang dir role class id title alt valign color size face colspan rowspan aria-label aria-hidden width height version x y x1 y1 x2 y2 d fill stroke stroke-width fill-opacity stroke-opacity opacity transform keypoints keytimes keysplines calcmode attributename attributetype repeatcount repeatdur begin end dur values type from to by additive accumulate restart viewbox preserveaspectratio rx ry cx cy r dx dy points clip-path clip-rule fill-rule stroke-linecap stroke-linejoin stroke-dasharray stroke-dashoffset vector-effect mask gradientunits gradienttransform offset stop-color stop-opacity display visibility pointer-events text-anchor font-size font-weight textlength lengthadjust path rotate');
const animKeys = words('width height x y cx cy rx ry r d points transform opacity visibility fill fill-opacity stroke stroke-opacity stroke-width stroke-dasharray stroke-dashoffset viewbox display pointer-events font-size color offset');
const esc = s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const allowRef = /^#[a-zA-Z_][\w:.-]{0,159}$/;
function mediaFor(a){
  const i=assets.size+1;
  if(local)for(const ext of ['jpg','jpeg','png','webp','gif']){
    const f=path.join(local,i+'.'+ext);
    if(!fs.existsSync(f)||fs.lstatSync(f).isSymbolicLink())continue;
    const st=fs.statSync(f);
    if(!st.isFile()||st.size>48000000)continue;
    const key='/local/'+i+'.'+ext;
    assets.set(key,{path:f,contentType:'image/'+(ext==='jpg'?'jpeg':ext)});stats.matched++;
    return key;
  }
  const w=parseFloat(a['data-w']||a.width)||720;
  const wh=String((core.splitStyle(a.style)['aspect-ratio']||'')).split('/').map(parseFloat);
  const ratio=parseFloat(a['data-ratio'])||(wh[1]/wh[0])||(parseFloat(a.height)/w);
  if(!Number.isFinite(ratio)||ratio<=0)stats.missingSize=(stats.missingSize||0)+1;
  let width=Math.max(1,Math.min(4096,Math.round(w))),height=Math.max(1,Math.min(32768,Math.round(width*(ratio>0?ratio:.66))));
  const key='/local/'+i+'.svg';
  assets.set(key,{contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="'+height+'"></svg>'});
  stats.placeholder++;
  return key;
}
function inert(article){
  const d=core.doc(article);
  function render(n){
    if(n.nodeName==='#text')return esc(n.value);
    const m=d.index.get(n);
    if(!m)return '';
    const {t,a}=m, svg=n.namespaceURI==='http://www.w3.org/2000/svg';
    if(ignored.has(t)){stats.skipped++;return ''}
    const children=()=> (n.childNodes||[]).map(render).join('');
    if(!(svg?svgTags:htmlTags).has(t)){stats.skipped++;return children()}
    if(core.ANIM.has(t)&&t!=='animatemotion'&&!animKeys.has(String(a.attributename||'').toLowerCase())){stats.skipped++;return ''}
    const out=[];
    for(const [k,v]of Object.entries(a)){
      if(k==='style'){
        const clean=[];
        for(const [prop,value]of Object.entries(m.css)){
          if(!/^(?:-?[a-z][a-z0-9-]*|--[\w-]+)$/i.test(prop))continue;
          if(/url\s*\(/i.test(value)&&!/^url\(#[\w-]+\)$/i.test(value)){stats.styleAssets++;continue}
          if(/[\\{}@<>]|image-set|expression\s*\(|javascript:|-moz-binding|(?:^|\W)image\s*\(/i.test(value))continue;
          clean.push(prop+':'+value);
        }
        if(clean.length)out.push('style="'+esc(clean.join(';'))+';"');
      }else if((k==='href'||k==='xlink:href')&&svg&&t!=='image'&&allowRef.test(v)){
        out.push(k+'="'+esc(v)+'"');
      }else if((attrs.has(k)||/^data-(?:w|ratio|qa|qa-[\w-]+|role|index|ignore-width)$/.test(k))&&!/javascript:|vbscript:|data:|https?:|url\((?!#)/i.test(v)){
        out.push(k+'="'+esc(v)+'"');
      }
    }
    if(t==='img'||t==='image')out.push((t==='img'?'src':'href')+'="'+mediaFor(a)+'"');
    if(t==='a')out.push('href="#safe"');
    const s='<'+t+(out.length?' '+out.join(' '):'')+'>';
    return voidTags.has(t)?s:s+children()+'</'+t+'>';
  }
  return (d.root.childNodes||[]).map(render).join('');
}
const sample = '<section id="sample" style="display:flex;flex-direction:column;align-items:flex-start;overflow:hidden;width:100%;font-size:0;line-height:0">'+
  '<svg width="100%" viewBox="0 0 400 60" style="flex:none;pointer-events:none;display:block;margin-bottom:-15%"><animate attributeName="width" begin="click" values="0%;0%" dur=".025s" fill="freeze"></animate><rect width="400" height="60" style="pointer-events:all;cursor:pointer"></rect></svg>'+
  '<svg width="50%" viewBox="0 0 200 60" style="flex:none;pointer-events:none;overflow:visible;display:block;margin-bottom:-15%"><animate attributeName="width" begin="click" values="100%;100%" dur=".025s" fill="freeze"></animate><path d="M0 0h400v60h-400Z" style="pointer-events:all;cursor:pointer"><animateTransform attributeName="transform" type="translate" begin="click" values="0 0;-500 0" dur=".025s" fill="freeze"></animateTransform></path></svg>'+
  '<svg width="100%" viewBox="0 0 400 60" style="flex:none;pointer-events:none;display:block"><rect width="1" height="1" fill="none"></rect></svg></section>';
const paneSample='<section id="sample-switch" style="line-height:0;position:relative">'+
  '<svg viewBox="0 0 100 25" width="100%" style="display:block;overflow:hidden">'+
  '<g><rect width="100" height="25" fill="#627763"></rect><rect x="100" width="100" height="25" fill="#635674"></rect>'+
  '<animateTransform attributeName="transform" type="translate" begin="s1.click" dur=".01s" values="-100 0;-100 0" fill="freeze"></animateTransform>'+
  '<animateTransform attributeName="transform" type="translate" begin="s2.click" dur=".01s" values="0 0;0 0" fill="freeze"></animateTransform></g>'+
  '<rect id="s1" width="50" height="25" fill="transparent" style="cursor:pointer;pointer-events:all"></rect>'+
  '<rect id="s2" x="50" width="50" height="25" fill="transparent" style="cursor:pointer;pointer-events:all"></rect></svg></section>';
if(options.selfTest){
  plan.folds=[{box:'#sample',rounds:1}];
  plan.switches=[{box:'#sample-switch',watch:'svg g',rounds:1,instant:true,settle:145,burst:{from:1,to:2,gap:100},
    steps:[{tap:[.25,.5],state:'other',rect:[-1,0,2,1]},{tap:[.75,.5],state:'start',rect:[0,0,2,1]}]}];
}
const markup=options.localPreview?'':inert(options.selfTest?sample+paneSample:options.article);
const wrapper=options.localPreview?options.article:'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\';style-src \'unsafe-inline\';img-src \'self\';script-src \'none\';connect-src \'none\';form-action \'none\';base-uri \'none\';frame-src \'none\'"><style>html,body{padding:0;margin:0}body{padding:15px 0 115vh}main{margin:auto;width:100%;max-width:100%;line-height:1.6;font-size:17px;overflow-anchor:none}</style></head><body><main>'+markup+'</main></body></html>';
const wait=n=>new Promise(resolve=>setTimeout(resolve,n));
const clamp=(v,lo,hi,fallback)=>Number.isFinite(v)?Math.min(hi,Math.max(lo,v)):fallback;
/* Read display geometry, never infer success from an event count. */
function setup(config){
  const root=document.querySelector('main');
  const all=(sel,base=root)=>[...base.querySelectorAll(sel)];
  const unique=(sel,base=root)=>{
    if(typeof sel!=='string'||!sel||sel.length>512)throw Error('selector');
    const hit=all(sel,base);if(hit.length!==1)throw Error('unique');
    return hit[0];
  };
  const events=all('[begin]').filter(n=>/(?:^|[.;\s])(?:click|touchstart|mousedown|pointerdown)\b/i.test(n.getAttribute('begin')||''));
  const svgs=[...new Set(events.map(el=>el.closest('svg')).filter(Boolean))];
  const rect=e=>e.getBoundingClientRect();
  const zone=svg=>{
    let el=svg.parentElement;
    while(el&&el!==root){
      if(['hidden','clip'].includes(getComputedStyle(el).overflowY)||el.hasAttribute('data-qa-fold')||el.hasAttribute('data-qa-switch'))return el;
      el=el.parentElement;
    }
    return svg.parentElement===root?svg:svg.parentElement;
  };
  const regions=[...new Set(svgs.map(zone))];
  const actions=[],covered=new Set(),errors=[];
  function register(type,spec,box,index){
    try{
      if(!box)box=unique(spec.box);
      const trigger=spec.trigger?unique(spec.trigger,box):null;
      const closer=spec.closeTrigger?unique(spec.closeTrigger,box):null;
      const watches=spec.watch?all(spec.watch,box):[box];
      if(!watches.length||watches.length>256)throw Error('watch');
      const area=spec.cover?all(spec.cover,box):[];
      if(spec.insideFold!=null&&(type!=='switch'||!Number.isInteger(spec.insideFold)||spec.insideFold<1))throw Error('parent');
      actions.push({type,box,spec,trigger,closer,watches});
      for(let el of regions){
        if(el===box||area.includes(el)||el.contains(box)&&el!==root&&el.querySelectorAll('svg').length===1)covered.add(el);
      }
    }catch(e){errors.push({type,index,reason:'定位不唯一、选择器无效或观察元素缺失'})}
  }
  for(const [key,type]of [['folds','fold'],['switches','switch']]){
    const list=config[key]||[];
    if(!Array.isArray(list)||list.length>100){errors.push({type,reason:'测试项需要数组'});continue}
    list.forEach((a,i)=>register(type,a,null,i+1));
  }
  if(config.auto!==false){
    const testedPairs=new Set();
    for(const el of regions){
      if(covered.has(el))continue;
      const pairs=(config.localPairs||[]).filter(a=>el.contains(document.getElementById(a.open_id))&&el.contains(document.getElementById(a.close_id)));
      if(pairs.length===1){
        if(testedPairs.has(pairs[0].open_id)){covered.add(el);continue}
        testedPairs.add(pairs[0].open_id);
        register('fold',{trigger:'#'+pairs[0].open_id,closeTrigger:'#'+pairs[0].close_id,open:[.5,.5],close:[.5,.5],settle:1400},el,actions.length+1);
        continue;
      }
      const r=rect(el),img=el.querySelector('img'),pic=img&&rect(img);
      const same=pic&&pic.width>=r.width*.75&&Math.abs(pic.top-r.top)<2&&Math.abs(pic.height-r.height)<2;
      const widths=svgs.filter(u=>zone(u)===el&&[...u.children].some(a=>a.localName==='animate'&&/^(?:width|height)$/i.test(a.getAttribute('attributeName'))));
      if(el.hasAttribute('data-qa-fold')||same&&r.height>15&&widths.length>=2){
        register('fold',{},el,actions.length+1);
      }
    }
  }
  let lastHit,tracking=false,hitList=[];
  root.addEventListener('click',e=>{
    lastHit=e.target;
    if(tracking)hitList.push(lastHit);
    if(lastHit.closest('a'))e.preventDefault();
  },true);
  const view=async(el,dx,dy,h)=>{
    // Reveal a nested target only when its parent contains a scrollable layout.
    el.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});
    let r=rect(el);
    scrollBy(0,r.y+dy*(h||r.height)-innerHeight*.4);
    await new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)));
    r=rect(el);
    const x=Math.round(r.x+dx*r.width),y=Math.round(r.y+dy*(h||r.height));
    const target=document.elementFromPoint(x,y);
    if(!target||!r.width||!(h||r.height)||x<0||y<0||x>=innerWidth||y>=innerHeight)return null;
    let singular=false;
    if(target.getScreenCTM){
      const m=target.getScreenCTM();
      singular=!!m&&Math.abs(m.a*m.d-m.c*m.b)<1e-12;
    }
    lastHit=null;
    return {x,y,tag:target.localName,svg:svgs.indexOf(target.closest('svg'))+1,singular};
  };
  const rounded=v=>Math.round(v*10)/10;
  const snapshot=i=>{
    const {box,watches}=actions[i],r=rect(box);
    const info=watches.map(el=>{
      const t=rect(el),cs=getComputedStyle(el);
      return [rounded(t.x-r.x),rounded(t.y-r.y),rounded(t.width),rounded(t.height),rounded(el.scrollLeft),rounded(el.scrollTop),
        cs.display,cs.visibility,cs.opacity,cs.fill,cs.color,cs.backgroundColor];
    });
    return {height:rounded(r.height),width:rounded(r.width),info,got:!!lastHit&&box.contains(lastHit)};
  };
  const point=async(i,coords,isClose,initial)=>{
    const a=actions[i];
    const trigger=(isClose&&a.closer)||a.trigger;
    return view(trigger||a.box,coords[0],coords[1],trigger?null:initial);
  };
  const sequencer=(i,coords)=>view(actions[i].box,coords[0],coords[1],null);
  let ticking=0, trace=[], full=false, frameCount=0;
  function record(i){
    if(ticking)cancelAnimationFrame(ticking);
    trace=[];full=false;frameCount=0;
    tracking=true;hitList=[];
    let last='';
    const step=()=>{
      const s=snapshot(i);
      frameCount++;
      const key=JSON.stringify([s.info,s.height,s.width]);
      if(key!==last){
        if(trace.length*s.info.length>=10000){full=true;return}
        trace.push(s);last=key;
      }
      ticking=requestAnimationFrame(step);
    };
    ticking=requestAnimationFrame(step);
  }
  function finish(i){
    if(ticking)cancelAnimationFrame(ticking);
    ticking=0;
    tracking=false;
    const out={trace,full,frameCount,hits:hitList.filter(t=>actions[i].box.contains(t)).length};
    hitList=[];
    trace=[];return out;
  }
  const targets=(i,points)=>{
    let box=actions[i].box,r=rect(box);
    return points.map(([x,y])=>{
      const u=Math.round(r.x+x*r.width),v=Math.round(r.y+y*r.height);
      return u>=0&&u<innerWidth&&v>=0&&v<innerHeight?{x:u,y:v}:null;
    });
  };
  window.__njuCase={snapshot,point,sequencer,record,finish,targets};
  return {events:events.length,regions:regions.length,uncovered:regions.filter(r=>!covered.has(r)).length,
          svg:all('svg').length,smil:all('animate,animateTransform,animateMotion,set,animateColor').length,
          foreignObjects:all('foreignObject').length,cssAnimations:typeof document.getAnimations==='function'?document.getAnimations().length:null,
          actions:actions.map(({type,spec},i)=>({type,spec,index:i})),errors,
          overflow:Math.max(0,document.documentElement.scrollWidth-innerWidth),loaded:[...document.images].filter(im=>im.naturalWidth>0).length,images:document.images.length};
}
const coord=v=>Array.isArray(v)&&v.length===2&&v.every(x=>typeof x==='number'&&x>0&&x<1);
const same=(a,b,eps=1.5)=>a.info.length===b.info.length&&a.info.every((r,i)=>r.every((v,j)=>typeof v==='number'?Math.abs(v-b.info[i][j])<=eps:v===b.info[i][j]));
async function exercise(p,run,action,children=[]){
  const {spec,index,type}=action;
  const rounds=Math.floor(clamp(spec.rounds,1,100,type==='fold'?options.rounds:2));
  const settle=clamp(spec.settle,25,5000,255);
  const idle=clamp(spec.idle,0,15000,360);
  const test={type,index:index+1,attempts:0,completed:0,frames:0,idleFrames:0,log:[]};
  run.actions.push(test);
  const issue=(why,round,step,pt={},before,after)=>{
    run.errors.push({type,index:index+1,round,step,reason:why,hit:pt?.tag,svg:pt?.svg,
      singular:pt?.singular,heightBefore:before?.height,heightAfter:after?.height});
  };
  const snap=()=>p.evaluate(n=>window.__njuCase.snapshot(n),index);
  const beginTrace=()=>p.evaluate(n=>window.__njuCase.record(n),index);
  const endTrace=()=>p.evaluate(n=>window.__njuCase.finish(n),index);
  const press=async(pt,pause=settle)=>{
    if(run.input==='touch')await p.touchscreen.tap(pt.x,pt.y);
    else await p.mouse.click(pt.x,pt.y);
    if(pause)await wait(pause);
  };
  const initial=await snap();
  if(!initial.width||!initial.height){issue('测试区域不可见，请先提供前置步骤',0,0);return}
  const stable=async(state,round,step,pt)=>{
    if(!idle)return true;
    await beginTrace();
    await wait(idle);
    const {trace,frameCount,full}=await endTrace();
    test.idleFrames+=frameCount;
    if(full||!frameCount){issue('未完整采样静置状态，请延长观察或缩小范围',round,step,pt);return false}
    trace.push(await snap());
    const eps=clamp(spec.tolerance,.1,4,.65);
    if(trace.some(s=>!same(state,s,eps)||Math.abs(state.height-s.height)>eps||Math.abs(state.width-s.width)>eps)){
      issue('停止点按后，观察区域仍有位移或状态变化',round,step,pt);return false;
    }
    return true;
  };
  const stepSpec=type==='fold'?[{tap:spec.open||[.82,.58]},{tap:spec.close||spec.open||[.82,.58]}]:spec.steps;
  if(!Array.isArray(stepSpec)||!stepSpec.length||stepSpec.length>500||stepSpec.some(q=>!coord(q?.tap)||(type==='switch'&&(!(typeof q.state==='string')||!q.state.length)))){
    issue('检查点击坐标或预期状态',0,0);return;
  }
  const states=new Map([['start',initial]]);
  if(type==='switch'&&(!stepSpec.some(q=>q.state!=='start')||stepSpec.at(-1).state!=='start')){
    issue('页面切换需经过另一状态并返回 start',0,0);return
  }
  const burst=spec.burst;
  if(burst&&(type!=='switch'||!spec.instant||![burst.from,burst.to].every(Number.isInteger)||
            burst.from<1||burst.to<=burst.from||burst.to>stepSpec.length)){
    issue('快速连点需要瞬切和同屏的连续步骤区间',0,0);return
  }
  const total=rounds+(burst?1:0);
  for(let round=1;round<=total;round++){
    for(let n=0;n<stepSpec.length;n++){
      const step=stepSpec[n],isClose=n===1;
      const pt=await p.evaluate(({i,xy,close,h,kind})=>kind==='fold'?window.__njuCase.point(i,xy,close,h):window.__njuCase.sequencer(i,xy),
        {i:index,xy:step.tap,close:isClose,h:initial.height,kind:type});
      if(!pt){issue('未找到可见点击位置',round,n+1);return}
      const before=await snap();
      if(burst&&round===total&&n+1===burst.from){
        const moves=stepSpec.slice(n,burst.to);
        const targets=await p.evaluate(({i,points})=>window.__njuCase.targets(i,points),{i:index,points:moves.map(t=>t.tap)});
        if(targets.some(t=>!t)){issue('连点步骤超出同一屏幕，请缩小区间',round,n+1,pt);return}
        const allowed=[before,...moves.map(t=>states.get(t.state))];
        const delay=clamp(burst.gap,0,1000,55);
        await beginTrace();
        for(const t of targets){test.attempts++;await press(t,delay)}
        await wait(settle);
        const captured=await endTrace();
        const after=await snap();
        test.frames+=captured.frameCount;
        test.burst={from:burst.from,to:burst.to,gap:delay,taps:targets.length,hits:captured.hits,frames:captured.frameCount};
        if(captured.full||!captured.frameCount||captured.hits!==targets.length){
          issue('快速连点有漏击或未采样完整',round,n+1,pt,before,after);return
        }
        let at=0;
        for(const frame of captured.trace){
          const next=allowed.findIndex((s,j)=>j>=at&&same(s,frame));
          if(next<0){issue('连点时出现计划外画面或回跳',round,n+1,pt,before,after);return}
          at=next;
        }
        if(!same(allowed.at(-1),after)){issue('连点未停在最后的指定状态',round,burst.to,pt,before,after);return}
        if(!(await stable(after,round,burst.to,pt)))return;
        run.steps+=moves.length;
        n=burst.to-1;
        continue;
      }
      const instant=type==='switch'&&spec.instant===true;
      const captureFold=options.localPreview&&type==='fold';
      if(instant||captureFold)await beginTrace();
      test.attempts++;
      await press(pt);
      const captured=instant||captureFold?await endTrace():null;
      const after=await snap();
      test.log.push([round,n+1,pt.svg,after.height,after.got]);
      if(!after.got){issue('点击未到达指定区域',round,n+1,pt,before,after);return}
      if(type==='fold'){
        if(captureFold){
          test.frames+=captured.frameCount;
          if(captured.full||!captured.frameCount){issue('未能完整采样开合过程',round,n+1,pt,before,after);return}
          const heights=captured.trace.map(s=>s.height);
          (test.transitions??=[]).push({round,action:isClose?'close':'open',frames:captured.frameCount,
            distinctHeights:new Set(heights).size,min:Math.min(before.height,after.height,...heights),
            max:Math.max(before.height,after.height,...heights),end:after.height});
        }
        if(!isClose&&after.height<=initial.height+2||isClose&&Math.abs(after.height-initial.height)>2){
          issue(pt.singular?'点击仍命中缩为零的 SVG 热区':isClose?'收起未复位':'展开后高度未增加',round,n+1,pt,before,after);return
        }
        if(isClose)run.cycles++;
        if(!isClose&&round===1&&children.length){
          for(const child of children)await exercise(p,run,child);
        }
      }else{
        if(captured){
          test.frames+=captured.frameCount;
          if(captured.full||!captured.frameCount){issue('未完整采样切换中间帧，请延长观察或缩小范围',round,n+1,pt);return}
          let arrived=false;
          for(const frame of captured.trace){
            const prev=same(before,frame),next=same(after,frame);
            if(!next&&(!prev||arrived)){
              issue('瞬切出现额外画面或回跳',round,n+1,pt,before,after);return
            }
            if(next&&!prev)arrived=true;
          }
        }
        const expected=states.get(step.state);
        if(expected&&!same(expected,after)||!expected&&[...states.values()].some(s=>same(s,after))){
          issue('切换结果与预期状态不符，请核对目标与观察元素',round,n+1,pt,before,after);return
        }
        if(step.rect){
          const rect=after.info[0];
          if(!Array.isArray(step.rect)||step.rect.length!==4||step.rect.some((z,j)=>z!==null&&(!Number.isFinite(z)||Math.abs(z*(j%2?after.height:after.width)-rect[j])>2))){
            issue('目标位置或尺寸未对应预期页面',round,n+1,pt,before,after);
            run.errors.at(-1).observed=rect.slice(0,4).map((v,j)=>+(v/(j%2?after.height:after.width)).toFixed(4));
            return
          }
        }
        states.set(step.state,after);
        run.steps++;
      }
      if(round===total&&(type==='fold'||n===stepSpec.length-1)&&!(await stable(after,round,n+1,pt)))return;
    }
    test.completed++;
  }
}
function startRun(engine,version,width,input){
  return {engine,version,width,input,actions:[],cycles:0,steps:0,errors:[]};
}
async function inspectPage(pag,run,blocked){
  const {actions,errors,...meta}=await pag.evaluate(setup,plan);
  Object.assign(run,meta);
  run.errors.push(...errors);
  if(meta.overflow>2)run.errors.push({reason:'整页横向溢出',px:meta.overflow});
  if(meta.loaded!==meta.images)run.errors.push({reason:'测试图片加载不完整'});
  const folds=actions.filter(a=>a.type==='fold');
  for(const [j,action] of folds.entries()){
    const nested=actions.filter(a=>a.spec.insideFold===j+1);
    await exercise(pag,run,action,nested);
  }
  for(const action of actions.filter(a=>a.type==='switch'&&a.spec.insideFold==null))await exercise(pag,run,action);
  for(const a of actions){
    if(!run.actions.some(t=>t.index===a.index+1))run.errors.push({type:a.type,index:a.index+1,reason:'前置展开未完成，未执行依赖动作'});
  }
  run.frames=run.actions.reduce((n,t)=>n+t.frames+t.idleFrames,0);
  run.blocked=blocked();
  run.status=run.errors.length?'fail':(meta.uncovered||meta.events>0&&!actions.length||stats.skipped||stats.missingSize||stats.styleAssets||run.blocked)?'partial':'pass';
  if(!meta.events&&!actions.length)run.scope='未检测到可自动验证的点击动作，仅检查静态布局';
}
async function one(engine,b,w){
  const touch=w<=500, run=startRun(engine,b.version(),w,touch?'touch':'mouse');
  const context=await b.newContext({viewport:{width:w,height:touch?812:900},isMobile:touch,hasTouch:touch,
    deviceScaleFactor:touch?2:1,acceptDownloads:false,serviceWorkers:'block'});
  try{
    const pag=await context.newPage();
    pag.setDefaultTimeout(10000);
    let blocked=0;
    await context.route('**/*',route=>{
      const req=route.request(), url=new URL(req.url());
      if(url.origin==='https://fixture.invalid'){
        if(url.pathname==='/'&&req.resourceType()==='document')return route.fulfill({contentType:'text/html; charset=utf-8',body:wrapper});
        if(assets.has(url.pathname)&&req.resourceType()==='image')return route.fulfill(assets.get(url.pathname));
      }
      blocked++;return route.abort();
    });
    await pag.goto('https://fixture.invalid/',{waitUntil:'load',timeout:25000});
    await inspectPage(pag,run,()=>blocked);
  }catch(err){
    run.status='unavailable';run.errors.push({reason:'无法完成渲染或动作验证，检查环境、测试计划与输入格式',error:err.name});
    if(process.env.NJU_QA_DEBUG==='1')console.error(err.message?.slice(0,220));
  }finally{await context.close()}
  return run;
}
async function suite(name,lib,launch={}){
  const runs=[];
  let b;
  try{
    b=await lib.launch({headless:true,...launch});
    for(const w of options.widths)runs.push(await one(name,b,w));
  }catch(err){
    if(process.env.NJU_QA_DEBUG==='1')console.error(name,err.message?.slice(0,220));
    const reason=launch.channel==='msedge'
      ?'系统 Microsoft Edge 无法启动。请确认已安装稳定版且允许本机自动化测试。不会自动安装其他浏览器。'
      :'Playwright 引擎不可用，请检查运行环境并执行 --prepare'+(options.dual?' --dual':' --automation')+'。';
    runs.push({engine:name,width:null,input:'-',status:'unavailable',errors:[{reason}]});
  }finally{if(b)await b.close()}
  return runs;
}
(async()=>{
 const mac=options.backend==='safari', win=options.backend==='edge';
 const blink=win ? suite('Microsoft Edge',chromium,{channel:'msedge'}) : suite('Chromium',chromium);
 const requested=[blink];
 if(options.dual===true) requested.push(mac ? require('./system_safari.cjs').runSafari({
   wrapper,assets,widths:options.widths,startRun,inspectPage
 }) : suite('WebKit',webkit));
 const runs=(await Promise.all(requested)).flat();
 const status=['fail','unavailable','partial'].find(v=>runs.some(r=>r.status===v))||'pass';
 stats.mode=options.localPreview?'正文图片与背景内嵌 '+stats.matched+' 处，缺图 '+stats.missingSize+' 处，样式资源缺失 '+stats.styleAssets+' 处。':'本地图片 '+stats.matched+' 张，等比例或估算占位 '+stats.placeholder+' 张。';
 const out={status,engines:options.dual?'chromium+webkit':'chromium',scope:options.kind,hash:options.digest,media:stats,runs};
 process.stdout.write(JSON.stringify(out));
})().catch(e=>{console.error('执行浏览器测试时发生异常。');process.exitCode=2});
