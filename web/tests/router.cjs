// Unit tests only. Node 22+, jsdom 26.1.0. Every fetch is intercepted.
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const test = require('node:test');
const read = file=>fs.readFileSync(path.join(__dirname,'../public/',file),'utf8');
const root='https://backronym.example/';
const tick=()=>new Promise(resolve=>setTimeout(resolve,10));
async function waitFor(fn){
  for(let i=0;i<100&&!fn();i++)await tick();
  assert.ok(fn());
}
function page(url,callback=false){
  const {window:w}=new JSDOM(read(callback?'connect/index.html':'index.html'),{url,runScripts:'outside-only'});
  Object.assign(w,{BroadcastChannel,TextEncoder,TextDecoder,AbortController});
  Object.defineProperty(w,'crypto',{value:crypto});
  w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new w.Event('close'))};
  return w;
}
const rating={faithful:true,precision:3,clarity:4,flair:1,reason:'A good fit.'};
const example={phrase:'Bayesian Estimates of Asteroid Masses',...rating};
const fake='sk-or-'+crypto.randomUUID();
function init(t){
  const w=page(root), calls=[], $=id=>w.document.getElementById(id);
  let respond=()=>Response.json({choices:[{finish_reason:'stop',message:{content:JSON.stringify({reviews:[example]})}}],usage:{cost:0.002}});
  w.fetch=async(url,init)=>{
    calls.push({url,...init});
    if(url.endsWith('/auth/keys'))return Response.json({key:fake});
    return respond();
  };
  w.eval([...w.document.scripts].map(el=>read(el.getAttribute('src'))).join('\n'));
  t.after(()=>{w.dispatchEvent(new w.Event('pagehide'));w.close()});
  const set=(id,v,type='input')=>{$(id).value=v;$(id).dispatchEvent(new w.Event(type))};
  const brief=()=>{set('target','BEAM');set('brief','We use Bayesian inference for asteroid masses.')};
  const choose=()=>set('provider','openai/gpt-5.4-mini','change');
  async function connect(){
    brief();
    $('action').click();
    await waitFor(()=>!$('authorize').hidden);
    const auth=new URL($('authorize').href), params=auth.searchParams;
    assert.equal(auth.origin,'https://openrouter.ai');
    assert.equal(params.get('callback_url'),root+'connect/');
    assert.equal(params.get('limit'),'1.00');
    assert.equal(params.get('expiration'),'1-hour');
    assert.equal(params.get('code_challenge_method'),'S256');
    assert.ok(!auth.href.includes('asteroid'));
    const state=params.get('state');
    const bc=new BroadcastChannel('backronym-'+state);
    bc.postMessage({state:'unexpected',code:'bad'});
    await tick();
    assert.equal(calls.length,0);
    const cb=page(root+'connect/?code=once&state='+state,true);
    let cleaned;
    cb.close=()=>{cleaned=cb.location.search};
    cb.eval(read('connect/return.js'));
    await waitFor(()=>$('send').open&&cleaned==='');
    cb.dispatchEvent(new cb.Event('pagehide'));
    cb.clearTimeout(1);
    bc.postMessage({state,code:'again'});bc.close();
    await tick();
    assert.equal(calls.length,1);
    const exchange=JSON.parse(calls[0].body);
    assert.equal(exchange.code,'once');
    assert.equal(createHash('sha256').update(exchange.code_verifier).digest('base64url'),params.get('code_challenge'));
    assert.equal(calls[0].headers.Authorization,undefined);
    assert.equal($('confirm').disabled,true);
    choose();
  }
  return {w,$,set,calls,connect,choose,replies:fn=>respond=fn};
}
test('distinct forms, optional controls and all saved replies',async t=>{
  const {w,$,set,calls}=init(t);
  assert.ok($('originalRow').hidden);
  assert.ok(!$('advanced').open);
  assert.ok($('advanced').contains($('locks'))&&$('advanced').contains($('banned')));
  for(const [name,expected] of [['FRIDAY',10],['DUST',6],['MIST',8],['LENS',8],['ORBIT',10],['PULSE',10]]){
    set('case',name,'change');
    assert.equal($('rows').children.length,expected);
    set('model','qwen','change');
    assert.equal($('rows').querySelectorAll('button').length,name==='PULSE'?1:0);
  }
  w.location.hash='review';await tick();
  assert.equal($('originalRow').hidden,false);
  set('case','BEAM','change');
  assert.match($('detail').textContent,/Science conflict/);
  $('rows').children[1].click();
  assert.match($('detail').textContent,/Overall 88/);
  w.location.hash='generate';await tick();
  assert.equal($('target').value,'PULSE');
  assert.equal($('original').value,'');
  assert.equal(calls.length,0);
});
test('sign in once, preview the exact request, one simulated completion, revise and disconnect',async t=>{
  const {w,$,connect,calls,replies}=init(t);
  await connect();
  const body=$('payload').textContent;
  assert.equal(calls.length,1);
  $('confirm').click();$('confirm').click();
  await waitFor(()=>!$('send').open);
  assert.equal(calls.length,2);
  const call=calls[1];
  assert.equal(call.url,'https://openrouter.ai/api/v1/chat/completions');
  assert.equal(call.body,body);
  assert.equal(call.credentials,'omit');
  assert.equal(call.redirect,'error');
  assert.equal(call.headers.Authorization,'Bearer '+fake);
  const payload=JSON.parse(body);
  assert.equal(payload.provider.allow_fallbacks,false);
  assert.equal(payload.response_format.json_schema.strict,true);
  assert.ok(!payload.messages[1].content.includes('original'));
  assert.match($('detail').textContent,/Overall 88/);
  assert.ok(!w.document.documentElement.innerHTML.includes(fake));
  assert.equal(w.localStorage.length+w.sessionStorage.length,0);
  $('improve').click();await tick();
  assert.equal($('original').value,example.phrase);
  const review={original:{...rating,faithful:false},reviews:[example,{...example,phrase:'Incorrect'}]};
  replies(()=>Response.json({choices:[{finish_reason:'stop',message:{content:JSON.stringify(review)}}]}));
  $('action').click();$('confirm').click();
  await waitFor(()=>!$('send').open);
  assert.equal(calls.length,3);
  assert.match($('detail').textContent,/Science conflict/);
  assert.match($('counts').textContent,/1\/2 passed/);
  $('account').click();$('disconnect').click();
  assert.equal($('account').textContent,'Connect OpenRouter');
});
test('changed brief invalidates consent, provider errors never retry or echo credentials',async t=>{
  const {$,set,calls,connect,replies}=init(t);
  await connect();
  set('brief','An edited project');$('confirm').click();
  assert.equal(calls.length,1);
  assert.match($('sendStatus').textContent,/changed/);
  for(const status of [402,429,503,200,401]){
    $('send').close();
    replies(()=>Response.json({error:{message:fake,code:status}},{status}));
    $('action').click();$('confirm').click();
    await waitFor(()=>!$('back').disabled);
    assert.match($('sendStatus').textContent,/No automatic retry/);
    assert.ok(!$('sendStatus').textContent.includes(fake));
  }
  assert.equal(calls.length,6);
  assert.equal($('account').textContent,'Connect OpenRouter');
});
test('invalid request is stopped before login, and no approval survives closing the dialog',async t=>{
  const {$,calls,w,connect,set}=init(t);
  $('action').click();
  assert.ok(!$('login').open);
  await connect();
  $('send').close();
  await $('confirm').onclick();
  assert.equal(calls.length,1);
  w.location.hash='review';await tick();
  set('target','BEAM');set('brief','An asteroid project');
  $('action').click();
  assert.equal($('send').open,false);
  set('original','Bayesian Estimates of Asteroid Masses');
  set('locks','Asteroid Masses');set('banned','Masses');
  $('action').click();
  assert.ok($('advanced').open&&!$('send').open);
  set('banned','');
  $('action').click();
  assert.ok($('send').open);
  w.dispatchEvent(new w.Event('pagehide'));
  await $('confirm').onclick();
  assert.equal(calls.length,1);
});
