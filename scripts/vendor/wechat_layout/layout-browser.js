/* Browser adaptation of Greatbeing/wechat-layout, MIT (see LICENSE).
 * Compare with the original using the upstream Python checker when available.
 * The input is only tokenized, never rendered. Keep locations, not raw attribute values. */
function layoutCheck(raw){
  const {VOID,BLOCK,DELETE_TAGS,UNWRAP_TAGS,MAY_BE_IMPLICIT,WX_HOSTS,WX_ARTICLE,GREY_PROPS}=layoutRules;
  const lib=Object.create(null),stack=[],depth=new Map(),cnt=Object.create(null);
  let totalText=0,br=0,body=true,ctx;
  function report(code,f){
    const row=lib[code]??={code,level:code[0]==='F'?'FAIL':'WARN',count:0,places:[]};
    row.count++;
    if(row.places.length<10)row.places.push({line:f.line,at:f.tag+' #'+f.n});
  }
  const isWX=u=>WX_HOSTS.some(k=>u.toLowerCase().includes(k));
  const template=v=>/(?:^|[^\p{L}\p{N}_])(?:PRIMARY|SECONDARY|ACCENT|TEXTCOLOR|TEXT|MUTED|QBG|QUOTEBG|BORDER)(?![\p{L}\p{N}_])/u.test(v);
  function evaluate(f){
    const len=totalText-f.t;
    for(const a of f.flags){
      if(a==='line-height'?(len>30||br>f.br):len>0)report('F11',f);
    }
  }
  function end(tag,line){
    if(tag==='body')body=false;
    if(!depth.get(tag)){
      if(!['html','head','body'].includes(tag)&&!VOID.includes(tag))report('W09',{tag,line,n:cnt[tag]||0});
      return;
    }
    while(stack.length){
      const frame=stack.pop();
      depth.set(frame.tag,depth.get(frame.tag)-1);
      if(frame.tag===tag){evaluate(frame);break}
      if(!MAY_BE_IMPLICIT.includes(frame.tag)||['div','section','body','html'].includes(tag))report('W09',frame);
    }
  }
  function style(s,a){
    for(const decl of s.split(';')){
      const i=decl.indexOf(':');if(i<1)continue;
      const k=decl.slice(0,i).trim().toLowerCase(),v=decl.slice(i+1).trim();
      if(!(k&&v))continue;
      if(template(v))report('F14',a);
      if(k==='position')report('F04',a);
      else if(k==='filter')report('F05',a);
      else if(k.startsWith('--'))report('F06',a);
      else if(k==='text-align'&&/^(?:start|end)$/i.test(v))report('F07',a);
      else if(['width','min-width'].includes(k)&&/^\d+(?:\.\d+)?px$/.test(v)&&parseFloat(v)>677)report('F08',a);
      if(/calc\([^)]*\*|calc\([^)]*\s[+-]\s|(?:^|[^\d.])-\d+%/.test(v))report('F09',a);
      const u=/url\(\s*["']?([^"')]+)/.exec(v)?.[1]?.trim();
      if(u){
        if(/^data:/i.test(u))report('F10',a);
        else if(u.startsWith('#'))report('W08',a);
        else if(!isWX(u))report('F10',a);
      }
      if(GREY_PROPS.includes(k)||k.endsWith('transform'))report('W03',a);
      if(k==='display'&&/^(?:inline-)?(?:flex|grid)$/i.test(v))report('W04',a);
      if(['font-size','height','line-height'].includes(k)&&['0','0px'].includes(v))stack.at(-1)?.flags.push(k);
    }
  }
  function start(tok){
    const tag=tok.tagName,attrs=Object.fromEntries(tok.attrs.map(p=>[p.name,p.value])),line=tok.location?.startLine||1;
    if(tag==='br')br++;
    if(tag==='body')body=true;
    const f={tag,line,n:cnt[tag]=(cnt[tag]||0)+1,t:totalText,br,flags:[]};
    if((depth.get(tag)||0)>=10)report('F12',f);
    if(DELETE_TAGS.includes(tag))report('F01',f);
    if(UNWRAP_TAGS.includes(tag))report('F02',f);
    if(tag==='style')report('W01',f);
    if(['meta','title'].includes(tag)&&body)report('W11',f);
    if(BLOCK.includes(tag)&&depth.get('span'))report('F13',f);
    for(const [k,v]of Object.entries(attrs)){
      if(k.startsWith('on'))report('F03',f);
      else if(k==='id'||k==='class')report('W02',f);
      else if(k==='xlink:href')report('W08',f);
      if(['src','href'].includes(k)&&template(v))report('F14',f);
      if(k==='href'&&/^(?:javascript|vbscript|data):/i.test(v.trim()))report('F03',f);
    }
    if(!VOID.includes(tag)){stack.push(f);depth.set(tag,(depth.get(tag)||0)+1)}
    style(attrs.style||'',f);
    if(tag==='img'){
      if(!isWX(attrs.src||''))report('W05',f);
      if(!attrs.alt)report('W10',f);
    }else if(tag==='a'){
      const h=(attrs.href||'').trim().toLowerCase();
      if(h&&!WX_ARTICLE.some(v=>h.startsWith(v)))report('W06',f);
    }else if(tag==='pre'){
      if(!/white-space:pre-(?:wrap|line)/.test((attrs.style||'').toLowerCase().replace(/ /g,'')))report('W07',f);
    }else if(tag==='svg'||tag==='defs')report('W08',f);
    if(tok.selfClosing){if(!VOID.includes(tag))end(tag,line)}
    else if(tag==='script'||tag==='style')ctx.state=tag==='script'?WeCheck.TokenizerMode.SCRIPT_DATA:WeCheck.TokenizerMode.RAWTEXT;
  }
  function chars(tok){for(const c of tok.chars)if(!/[\s\u200b\u200c\u200d\ufeff]/.test(c))totalText++}
  ctx=new WeCheck.Tokenizer({sourceCodeLocationInfo:true},{
    onStartTag:start,onEndTag:t=>end(t.tagName,t.location?.startLine||1),
    onCharacter:chars,onWhitespaceCharacter(){},onNullCharacter:chars,onComment(){},onDoctype(){},onEof(){}
  });
  ctx.write(raw,true);
  for(const f of stack){
    if(!MAY_BE_IMPLICIT.includes(f.tag)&&!['html','head','body'].includes(f.tag))report('W09',f);
    evaluate(f);
  }
  const groups=Object.keys(lib).sort().map(k=>lib[k]);
  return {engine:'browser', fail:groups.reduce((v,g)=>v+(g.level==='FAIL'?g.count:0),0),
    warn:groups.reduce((v,g)=>v+(g.level==='WARN'?g.count:0),0),groups};
}
