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
function completion(reply,usage={prompt_tokens:523,completion_tokens:174,cost:0.001}){
  return Response.json({choices:[{finish_reason:'stop',message:{content:JSON.stringify(reply)}}],usage});
}
function init(t){
  const w=page(root), calls=[], $=id=>w.document.getElementById(id);
  let respond=()=>completion({reviews:[example]});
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
  async function connect(banned=''){
    brief();
    if(banned)set('banned',banned);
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
  const data=()=>JSON.parse(JSON.parse($('payload').textContent).messages[1].content);
  async function send(reply,usage){
    const exact=$('payload').textContent, before=calls.length;
    assert.ok($('send').open&&!$('confirm').disabled);
    respond=()=>completion(reply,usage);
    await $('confirm').onclick();
    assert.equal(calls.length,before+1);
    assert.equal(calls.at(-1).body,exact);
  }
  async function create(reviews=[example]){
    await send({terms:['asteroid masses']});
    await send({names:reviews.map(item=>item.phrase)});
    await send({reviews:reviews.map(({phrase,...rest},id)=>({id,...rest}))});
    assert.ok(!$('send').open);
  }
  return {w,$,set,calls,connect,choose,data,send,create,replies:fn=>respond=fn};
}
test('distinct forms, optional controls and all saved replies',async t=>{
  const {w,$,set,calls}=init(t);
  assert.ok($('originalRow').hidden);
  assert.ok(!$('advanced').open);
  assert.ok($('advanced').contains($('locks'))&&$('advanced').contains($('banned')));
  for(const [name,expected] of [['FRIDAY',10],['DUST',6],['MIST',8],['LENS',8],['ORBIT',10],['PULSE',10]]){
    set('case',name,'change');
    assert.equal($('rows').children.length,Math.min(expected,5));
    set('model','qwen','change');
    assert.equal($('rows').querySelectorAll('button').length,name==='PULSE'?1:0);
  }
  w.location.hash='review';await tick();
  assert.equal($('originalRow').hidden,false);
  set('case','BEAM','change');
  assert.match($('detail').textContent,/Brightness was used/);
  $('rows').children[1].click();
  assert.equal($('rows').querySelector('[aria-pressed=true] .points').textContent,'88/100');
  w.location.hash='generate';await tick();
  assert.equal($('target').value,'PULSE');
  assert.equal($('original').value,'');
  assert.equal(calls.length,0);
});
test('sign in once, approve only the exact step on screen, revise and disconnect',async t=>{
  const {w,$,connect,calls,replies,data,send}=init(t);
  assert.match($('notice').textContent,/Up to 3 paid/);
  await connect();
  const description=$('brief').value;
  assert.deepEqual(data(),{description});
  assert.equal($('requestSummary').textContent,description);
  assert.match($('step').textContent,/1 of 3/);
  assert.match($('billing').textContent,/charge for each/);
  assert.match($('confirm').textContent,/step 1/);
  const terms=['Bayesian inference','asteroid masses'];
  replies(()=>completion({terms},{cost:0.00125}));
  const body=$('payload').textContent;
  assert.equal(calls.length,1);
  const first=$('confirm').onclick;
  $('confirm').click();$('confirm').click();
  await waitFor(()=>$('step').textContent.includes('2 of 3'));
  await first(); // Late activation of a replaced approval.
  $('confirm').dispatchEvent(new w.MouseEvent('click',{detail:1})); // Press began during the previous step.
  $('confirm').dispatchEvent(new w.MouseEvent('click',{detail:2}));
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
  assert.deepEqual(data(),{target:'BEAM',description,locks:[],banned:[],max_internal:1,optional_vocabulary:terms});
  assert.ok($('provider').disabled);
  assert.match($('requestSummary').textContent,/Bayesian inference/);
  assert.ok($('requestSummary').textContent.endsWith(description));
  assert.match($('charges').textContent,/\$0\.00125/);
  assert.match($('confirm').textContent,/step 2/);
  await send({names:[example.phrase]},{cost:0.002});
  assert.match($('step').textContent,/3 of 3/);
  assert.match($('charges').textContent,/\$0\.00325/);
  assert.match($('confirm').textContent,/step 3/);
  assert.equal(calls.length,3);
  assert.deepEqual(data(),{description,names:[{id:0,phrase:example.phrase}]});
  assert.equal($('requestSummary').textContent,'0 · '+example.phrase+'\n\n'+description);
  await send({reviews:[{id:0,...rating}]},{cost:0.003});
  assert.ok(!$('send').open);
  assert.match($('origin').textContent,/Total \$0\.00625/);
  const report=JSON.parse($('report').textContent);
  assert.equal(report.cost,0.00625);
  assert.deepEqual(report.requests.map(item=>item.step),['expand','generate','evaluate']);
  assert.equal($('payload').textContent+$('requestSummary').textContent,'');
  assert.ok(!$('provider').disabled);
  assert.equal($('rows').querySelector('[aria-pressed=true] .points').textContent,'88/100');
  assert.ok(!w.document.documentElement.innerHTML.includes(fake));
  assert.equal(w.localStorage.length+w.sessionStorage.length,0);
  $('improve').click();await tick();
  assert.equal($('original').value,example.phrase);
  const review={original:{...rating,faithful:false,reason:'This describes the wrong method.'},reviews:[example,{...example,phrase:'Incorrect'}]};
  replies(()=>Response.json({choices:[{finish_reason:'stop',message:{content:JSON.stringify(review)}}]}));
  $('action').click();$('confirm').click();
  await waitFor(()=>!$('send').open);
  assert.equal(calls.length,5);
  assert.match($('detail').textContent,/wrong method/);
  assert.equal($('rows').querySelector('[aria-pressed=true] .points'),null);
  assert.equal(JSON.parse($('report').textContent).passed,1);
  $('account').click();$('disconnect').click();
  assert.equal($('account').textContent,'Connect OpenRouter');
});
test('changing the model shows its dated reference rates without sending a request',async t=>{
  const {$,connect,set,calls}=init(t);
  await connect();
  const models=Array.from($('provider').options,option=>option.value).filter(Boolean);
  const references=new Set();
  for(const model of models){
    set('provider',model,'change');
    const reference=$('rates').textContent;
    assert.match(reference,/on [A-Z][a-z]{2} \d{1,2}, \d{4} · \$[\d.]+ input \/ \$[\d.]+ output\. Rates can change\./);
    assert.equal(JSON.parse($('payload').textContent).model,model);
    references.add(reference);
  }
  assert.ok(references.size>1);
  set('provider','','change');
  assert.equal($('rates').textContent,'');
  assert.equal(calls.length,1);
});
test('raw project controls, BOM and lone surrogates never disappear into trimmed prompts',async t=>{
  const {w,$,set,calls}=init(t);
  set('target','BEAM');set('brief','Line one\nLine two\t🌙');
  for(const id of ['target','brief','locks','banned','original']){
    if(id==='original'){
      w.location.hash='review';await tick();
      set('target','BEAM');set('brief','Two lines\nof text');set('original',example.phrase);
    }
    const safe=$(id).value;
    for(const control of ['\u0000','\u000b','\u0085','\ufeff','\u2028','\u202e','\ud800','\udfff']){
      set(id,control+safe);
      $('action').click();$('ask').click();
      assert.ok(!$('login').open&&!$('bridge').open,id+' '+control.codePointAt(0));
    }
    set(id,safe);
    $('ask').click();assert.ok($('bridge').open);
    $('bridge').close();
  }
  assert.equal(calls.length,0);
});
test('writer counts survive review, rechecks and opt-in reporting without leaking drafts or terms',async t=>{
  const {w,$,connect,send,data,calls,set}=init(t);
  await connect();
  const term='<img src=x>PrivateTerm';
  await send({terms:[term]});
  assert.ok($('requestSummary').textContent.includes(term));
  assert.equal($('requestSummary').querySelector('img'),null);
  const second='Brightness Estimates of Asteroid Masses';
  const drafts=[example.phrase,'Beam',example.phrase.toUpperCase().replace(' ','\t '),second,'Off topic'];
  await send({names:drafts});
  assert.deepEqual(data(),{description:$('brief').value,names:[{id:0,phrase:example.phrase},{id:1,phrase:second}]});
  assert.doesNotMatch($('send').textContent,/PrivateTerm|Off topic/);
  await send({reviews:[{id:1,...rating,faithful:false},{id:0,...rating,reason:'PrivateReason'}]});
  assert.equal($('rows').children.length,1);
  assert.equal($('expansion').textContent,example.phrase);
  assert.equal($('detail').textContent,'PrivateReason');
  const summary=$('report').textContent;
  const r=JSON.parse(summary);
  assert.deepEqual([r.returned,r.passed,r.spellingFailures,r.distinct,r.poorFit,r.ranked,r.shown],[5,3,2,2,1,1,1]);
  assert.deepEqual([r.prompt_tokens,r.completion_tokens,r.cost],[1569,522,0.003]);
  set('budget','');
  assert.equal($('rows').children.length,1);
  assert.equal($('report').textContent,summary);
  $('reportIssue').click();
  assert.ok(!$('share').checked);
  $('share').click();
  const shared=new URL($('compose').href).searchParams.get('body');
  assert.ok(shared.includes(summary));
  assert.doesNotMatch(shared,/Private|BEAM|asteroid|Brightness|Off topic|Bayesian|sk-or-|once/i);
  $('issue').close();
  assert.equal(w.localStorage.length+w.sessionStorage.length,0);
  assert.equal(calls.length,4);
});
test('missing charges cannot make a partial bill look complete, including on a failed review',async t=>{
  const {$,connect,send,replies,calls}=init(t);
  await connect();
  await send({terms:[]},{});
  assert.equal($('charges').textContent,'Cost unavailable');
  await send({names:[example.phrase]},{cost:0});
  assert.match($('charges').textContent,/Partial cost \$0\.00000/);
  await send({reviews:[{...rating,id:0}]},{cost:0.00000042});
  assert.match($('origin').textContent,/Partial cost \$0\.00000042/);
  const report=JSON.parse($('report').textContent);
  assert.ok(!('cost' in report));
  assert.equal(report.knownCost,0.00000042);
  $('action').click();
  await send({terms:['hidden']});
  await send({names:[example.phrase,'Invalid']});
  replies(()=>Response.json({error:{code:429,message:'private error'}}));
  await $('confirm').onclick();
  assert.match($('charges').textContent,/Partial cost \$0\.00200/);
  assert.doesNotMatch($('send').textContent,/private error|Bayesian/);
  assert.equal($('payload').textContent+$('requestSummary').textContent,'');
  assert.match($('sendStatus').textContent,/No automatic retry/);
  const failure=JSON.parse($('report').textContent);
  assert.deepEqual([failure.providerCode,failure.returned,failure.passed,failure.distinct],[429,2,1,1]);
  assert.equal($('expansion').textContent,example.phrase); // Last completed result remains.
  $('confirm').click();
  assert.equal(calls.length,7);
});
test('usage on a failed provider response is included without exposing the error text',async t=>{
  const {$,connect,send,replies,calls}=init(t);
  await connect();
  await send({terms:[]});
  await send({names:[example.phrase]});
  replies(()=>Response.json({error:{code:503,message:'private error'},
    usage:{cost:0.012,prompt_tokens:20,completion_tokens:-1,other:'private usage'}}));
  await $('confirm').onclick();
  assert.match($('charges').textContent,/Total \$0\.01400/);
  const r=JSON.parse($('report').textContent);
  assert.equal(r.requests[2].cost,0.012);
  assert.equal(r.prompt_tokens,1066);
  assert.ok(!('completion_tokens' in r));
  assert.doesNotMatch($('report').textContent,/private/);
  assert.equal(calls.length,4);
});
test('writer empties, spelling failures, unsupported names and incomplete reviews have distinct outcomes',async t=>{
  const {$,connect,send,calls,set}=init(t);
  await connect();
  for(const [names,assessment,message] of [
    [[],null,/returned no names/],
    [['Beam'],null,/spelling check/],
    [[example.phrase],{...rating,faithful:false},/reviewer found no names/],
    [[example.phrase],{...rating,faithful:null},/complete, favorable review/],
    [[example.phrase],{...rating,precision:99},/complete, favorable review/],
  ]){
    const start=calls.length;
    await send({terms:[]},{});
    await send({names},{});
    if(assessment)await send({reviews:[{id:0,...assessment}]},{});
    assert.ok(!$('send').open);
    assert.equal($('rows').children.length,0);
    assert.ok($('relax').hidden&&$('more').hidden);
    assert.match($('explain').textContent,message);
    assert.match($('origin').textContent,/Cost unavailable/);
    const r=JSON.parse($('report').textContent);
    assert.deepEqual([r.returned,r.passed,r.ranked,r.shown],[names.length,Number(!!assessment),0,0]);
    assert.equal(r.poorFit,Number(assessment?.faithful===false));
    assert.equal(r.incomplete,Number(assessment?.faithful===null||assessment?.precision===99));
    set('budget','');
    assert.equal($('rows').children.length,0); // Even "Beam" cannot return as an unreviewed option.
    assert.equal(calls.length-start,assessment?3:2);
    set('budget','1');
    $('action').click();
  }
});
test('invalid replies stop at each boundary and never expose data through errors or retries',async t=>{
  const {$,connect,send,calls,set}=init(t);
  await connect();
  for(const [index,malformed] of [
    {terms:['\ufeffhiddenTerm']},
    {names:['\ud800hiddenDraft']},
    {reviews:[{id:0,...rating,phrase:'Replacement title'}]},
  ].entries()){
    const start=calls.length;
    if(index>=1)await send({terms:['hiddenTerm']});
    if(index>=2)await send({names:[example.phrase]});
    const stale=$('confirm').onclick;
    await send(malformed);
    assert.match($('sendStatus').textContent,/No automatic retry/);
    assert.equal($('payload').textContent+$('requestSummary').textContent,'');
    assert.doesNotMatch($('send').textContent+$('report').textContent,/hiddenTerm|hiddenDraft|Replacement|Bayesian/);
    assert.match($('charges').textContent,/Total/);
    assert.equal(JSON.parse($('report').textContent).requests.length,index+1);
    set('provider','anthropic/claude-sonnet-5.5','change');
    await stale();await $('confirm').onclick();
    assert.ok($('confirm').disabled);
    $('back').click();$('action').click();
    assert.match($('step').textContent,/1 of 3/);
    assert.equal(calls.length,start+index+1);
  }
});
test('a large UTF-8 brief is checked before billing and again with the actual vocabulary',async t=>{
  const {$,connect,calls,set,send}=init(t);
  await connect();
  $('back').click();
  set('brief','星'.repeat(10700));
  $('action').click();
  assert.match($('sendStatus').textContent,/Shorten/);
  assert.ok($('confirm').disabled);
  assert.equal($('requestSummary').textContent+$('payload').textContent,'');
  assert.equal(calls.length,1);
  $('back').click();
  set('brief','星'.repeat(9000));
  $('action').click();
  await send({terms:Array(24).fill('光'.repeat(64))});
  assert.match($('sendStatus').textContent,/Shorten.*No automatic retry/);
  assert.match($('charges').textContent,/Total \$0\.00100/);
  assert.equal($('requestSummary').textContent+$('payload').textContent,'');
  assert.ok($('confirm').disabled);
  assert.equal(calls.length,2);
});
test('an oversized reviewer preview retains counts without sending names',async t=>{
  const {$,connect,calls,set,send}=init(t);
  await connect();
  $('back').click();
  set('brief','星'.repeat(9200));
  $('action').click();
  await send({terms:[]});
  const names=Array.from({length:5},(_,i)=>example.phrase+' '+i+' '+'星'.repeat(215));
  await send({names});
  assert.match($('sendStatus').textContent,/Shorten/);
  assert.ok($('confirm').disabled);
  const r=JSON.parse($('report').textContent);
  assert.equal(r.stage,'preview');
  assert.deepEqual([r.returned,r.passed,r.distinct,r.spellingFailures],[5,5,5,0]);
  assert.doesNotMatch($('report').textContent,/星|Bayesian/);
  assert.equal(calls.length,3);
});
test('changed model, settings, payload or project cancel further sends at any step',async t=>{
  const {$,connect,send,calls,set}=init(t);
  await connect();
  for(const change of [
    ()=>set('provider','anthropic/claude-sonnet-5.5','change'),
    ()=>{$('provider').value='openai/gpt-5.4-mini'},
    ()=>set('budget','2'),
    ()=>{$('payload').textContent='a different request'},
    ()=>{$('brief').value='silently changed'},
  ]){
    await send({terms:['PrivateVocabulary']});
    const stale=$('confirm').onclick, before=calls.length;
    change();await stale();
    assert.match($('sendStatus').textContent,/changed/);
    assert.equal($('payload').textContent+$('requestSummary').textContent,'');
    assert.equal(calls.length,before);
    $('back').click();$('action').click();
    await stale();
    assert.match($('step').textContent,/1 of 3/);
    assert.equal(calls.length,before);
  }
});
test('cancel, route change and pagehide discard previews and prevent stale approvals',async t=>{
  const {w,$,connect,send,calls}=init(t);
  await connect();
  await send({terms:['UnusedVocabulary']});
  const stale=$('confirm').onclick;
  $('send').dispatchEvent(new w.Event('cancel',{cancelable:true}));
  assert.ok(!$('send').open);
  assert.match($('stopped').textContent,/\$0\.00100/);
  assert.doesNotMatch(w.document.body.textContent,/UnusedVocabulary/);
  $('action').click();await stale();
  await send({terms:['SecretVocabulary']});
  await send({names:['Blinded Estimates of Asteroid Masses']});
  assert.match($('requestSummary').textContent,/Blinded Estimates/);
  const evaluate=$('confirm').onclick;
  w.location.hash='review';await tick();
  assert.ok(!$('send').open);
  assert.doesNotMatch(w.document.body.textContent,/SecretVocabulary|Blinded Estimates/);
  w.location.hash='generate';await tick();
  await evaluate();
  assert.equal($('rows').children.length,0);
  assert.equal(JSON.parse($('report').textContent).stage,'cancelled');
  assert.match($('stopped').textContent,/\$0\.00200/);
  $('action').click();
  await send({terms:['PrivateVocabulary']});
  w.dispatchEvent(new w.Event('pagehide'));
  assert.ok(!$('send').open);
  assert.doesNotMatch(w.document.body.textContent,/PrivateVocabulary/);
  await $('confirm').onclick();
  assert.equal(calls.length,5);
});
test('a late response cannot reopen, overwrite or advance a new attempt',async t=>{
  const {w,$,connect,send,calls,replies}=init(t);
  await connect();
  await send({terms:['OldTerms']});
  let resolve;
  replies(()=>new Promise(done=>{resolve=done}));
  const pending=$('confirm').onclick();
  const old=calls.at(-1);
  $('back').click();
  assert.ok(old.signal.aborted);
  assert.match($('stopped').textContent,/Partial cost/);
  $('action').click();
  await send({terms:['NewTerms']});
  const next=$('payload').textContent;
  resolve(completion({names:['Bayesian Estimates of Alien Masses']}));
  await pending;
  assert.equal($('payload').textContent,next);
  assert.match(next,/NewTerms/);
  assert.doesNotMatch(w.document.body.textContent,/OldTerms|Alien/);
  assert.match($('step').textContent,/2 of 3/);
  await send({names:[example.phrase]});
  replies(()=>new Promise(done=>{resolve=done}));
  const review=$('confirm').onclick();
  w.location.hash='review';await tick();
  assert.ok(calls.at(-1).signal.aborted);
  resolve(completion({reviews:[{...rating,id:0}]}));
  await review;
  assert.ok(!$('send').open&&!$('originalRow').hidden);
  w.location.hash='generate';await tick();
  assert.equal($('rows').children.length,0);
  assert.equal(calls.length,6);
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
    $('action').click();await $('confirm').onclick();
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
function feed(replies,reply){
  replies(()=>completion(reply));
}
test('phrase-constrained mixed response shows just the good names and one reason',async t=>{
  const {$,connect,replies,calls,set}=init(t);
  await connect('Comet');
  assert.match($('notice').textContent,/One paid/);
  $('send').close();set('brief','asteroid masses');$('action').click();
  assert.ok(!$('briefTip').hidden);
  const question='How are masses estimated?';
  feed(replies,{question,reviews:[example,
    {...example,phrase:'Brightness Estimates of Asteroid Masses',faithful:false},
    {...example,phrase:'Benchmarking Estimates of Asteroid Masses',faithful:null},
    {...example,phrase:'Bayesian Estimation of Asteroid Masses',clarity:56}, null]});
  await $('confirm').onclick();
  assert.equal(calls.length,2);
  assert.equal($('rows').querySelector('[aria-pressed=true] .points').textContent,'88/100');
  assert.equal($('detail').textContent,example.reason);
  assert.ok($('guidance').hidden);
  assert.equal($('rows').children.length,1);
  const r=JSON.parse($('report').textContent);
  assert.deepEqual([r.ranked,r.poorFit,r.incomplete,r.unreadable],[1,2,1,1]);
  assert.equal(r.completion_tokens,174);
  assert.equal(calls.length,2);
});
test('save no project text, no raw provider text, no key and require opt-in to attach diagnostics',async t=>{
  const {$,connect,replies,calls}=init(t);
  await connect('Comet');
  feed(replies,{question:'Which instrument?',reviews:[]});
  await $('confirm').onclick();
  assert.match($('expansion').textContent,/No matching names yet/);
  assert.match($('guidance').textContent,/Which instrument/);
  assert.equal(JSON.parse($('report').textContent).returned,0);
  $('reportIssue').click();
  const url=()=>new URL($('compose').href);
  assert.equal(url().origin,'https://github.com');
  assert.equal(url().pathname,'/bacook17/backronym/issues/new');
  assert.ok(!$('share').checked&&!url().searchParams.get('body').includes('returned'));
  $('share').click();
  const body=url().searchParams.get('body');
  assert.ok(body.includes('returned')&&!body.includes(fake));
  assert.doesNotMatch(body,/BEAM|asteroid|instrument|once|state/i);
  $('issue').close();
  assert.ok(!$('compose').hasAttribute('href'));
  $('action').click();
  replies(()=>Response.json({error:{code:404,message:fake}}));
  await $('confirm').onclick();
  assert.ok(!$('errorIssue').hidden);
  assert.equal(JSON.parse($('report').textContent).providerCode,404);
  assert.ok(!$('report').textContent.includes(fake));
  assert.equal(calls.length,3);
});
test('legacy unknown fit returns one prompt for detail, without extra lists',async t=>{
  const {$,connect,replies}=init(t);
  await connect('Comet');
  feed(replies,{reviews:[{...example,faithful:null,reason:'Requires confirmation.'}]});
  await $('confirm').onclick();
  assert.equal($('rows').children.length,0);
  assert.ok(!$('guidance').hidden);
  assert.match($('explain').textContent,/measuring/);
  assert.equal(JSON.parse($('report').textContent).ranked,0);
});
test('initials-only creation penalizes extra words unless reviewing or constraining a name',async t=>{
  const {$,connect,set,calls,send}=init(t);
  await connect();$('send').close();
  const phrase='Measuring Small Asteroid Rotation Periods';
  set('target','MAP');set('budget','0');set('brief',phrase);
  $('action').click();
  await send({terms:[]});
  const instructions=JSON.parse($('payload').textContent).messages[0].content;
  assert.match(instructions,/At max_internal=0 select only initials\. Extra words are allowed/);
  assert.doesNotMatch(instructions,/use every content initial/);
  $('send').close();$('ask').click();
  assert.match($('prompt').value,/select only initials\. Extra words are allowed/);
  assert.match($('prompt').value,/Return your best expansions in reviews/);
  set('reply',JSON.stringify({reviews:[{...rating,phrase,precision:4,flair:2}]}));
  $('import').click();
  assert.equal($('rows').querySelector('.points').textContent,'84/100');
  for(const [field,value] of [['locks','Asteroid'],['banned','Comet']]){
    set(field,value);
    assert.equal($('rows').children.length,0);
    $('ask').click();
    assert.match($('prompt').value,/use every content initial/);
    $('bridge').close();set(field,'');
    assert.equal($('rows').querySelector('.points').textContent,'84/100');
  }
  $('improve').click();
  await waitFor(()=>!$('originalRow').hidden);
  assert.match($('detail').textContent,/Spelling fails/);
  $('ask').click();
  assert.match($('prompt').value,/use every content initial/);
  assert.equal(calls.length,2); // Sign-in and vocabulary. Import is still local.
});
test('a reviewed near miss can still be rechecked in a single request flow',async t=>{
  const {$,connect,set,replies,calls}=init(t);
  await connect('Comet');
  $('send').close();
  set('target','FRIDAY');set('budget','0');
  set('brief','We fit radio interferometric data with autodiff in Python.');
  $('action').click();
  feed(replies,{reviews:[{...example,phrase:'Fitting Radio Interferometric Data with Autodiff in Python'}]});
  await $('confirm').onclick();
  assert.equal($('budget').value,'0');
  assert.ok(!$('relax').hidden);
  assert.equal($('rows').children.length,0);
  $('relax').click();
  assert.equal($('budget').value,'1');
  assert.equal($('rows').querySelectorAll('.points').length,1);
  assert.equal(calls.length,2);
  assert.equal(JSON.parse($('report').textContent).spellingFailures,1);
});
test('manual review still asks for a critique, replaces the last report and checks the original',async t=>{
  const {$,connect,w,set,replies}=init(t);
  await connect();$('send').close();
  w.location.hash='review';await tick();
  set('case','BEAM','change');
  $('action').click();
  feed(replies,{original:rating,reviews:[]});
  await $('confirm').onclick();
  assert.ok(!$('diagnostics').hidden);
  $('ask').click();
  assert.match($('prompt').value,/Assess the unchanged original/);
  set('reply',JSON.stringify({original:{...rating,phrase:$('original').value},reviews:[example]}));
  $('import').click();
  assert.ok($('diagnostics').hidden);
  assert.equal($('report').textContent,'');
});
test('one ranked list shows one score per suggestion, with free selection',async t=>{
  const {$,connect,create,calls}=init(t);
  await connect();
  await create([
    {...example,precision:2},
    {...example,phrase:'Bayesian Estimation of Asteroid Masses',precision:4,reason:'Clear method.'}
  ]);
  for(const id of ['specific','weight','counts','all'])assert.equal($(id),null);
  assert.equal($('rows').children.length,2);
  assert.equal($('rows').querySelectorAll('.points').length,2);
  assert.equal($('detail').textContent,'Clear method.');
  $('rows').children[1].click();
  assert.equal($('expansion').textContent,example.phrase);
  assert.equal($('detail').textContent,example.reason);
  assert.equal(calls.length,4);
});
test('phone users can leave review and generate without an existing name',async t=>{
  const {w,$,connect,calls,create}=init(t);
  w.location.hash='review';await tick();
  assert.ok($('original').required);
  assert.equal($('revise').getAttribute('aria-current'),'page');
  assert.match($('generate').textContent,/Start from a brief/);
  assert.match($('revise').textContent,/Start from a name/);
  // jsdom does not evaluate viewport media queries. Apply all max-width
  // rules that match a 375px phone in their original cascade order.
  const css=w.document.createElement('style');
  css.textContent=read('style.css');
  w.document.head.append(css);
  const phone=w.document.createElement('style');
  phone.textContent=Array.from(css.sheet.cssRules,rule=>{
    if(!rule.media)return rule.cssText;
    const limit=rule.conditionText.match(/max-width:\s*(\d+)px/);
    return limit&&Number(limit[1])>=375?Array.from(rule.cssRules,r=>r.cssText).join('\n'):'';
  }).join('\n');
  css.replaceWith(phone);
  for(const id of ['generate','revise']){
    for(let el=$(id);el;el=el.parentElement)assert.notEqual(w.getComputedStyle(el).display,'none',id);
  }
  $('generate').click();
  await waitFor(()=>$('originalRow').hidden);
  assert.equal($('original').required,false);
  assert.equal($('generate').getAttribute('aria-current'),'page');
  assert.equal($('action').textContent,'Generate names');
  await connect();
  assert.ok(!$('payload').textContent.includes('"original":'));
  await create();
  assert.equal(calls.length,4);
  assert.equal($('expansion').textContent,example.phrase);
});
test('an incomplete copy cannot hide a complete review for the same title',async t=>{
  const {$,connect,replies}=init(t);
  await connect('Comet');
  feed(replies,{reviews:[{phrase:example.phrase},example,example]});
  await $('confirm').onclick();
  assert.equal($('rows').children.length,1);
  assert.equal($('rows').querySelector('.points').textContent,'88/100');
  const report=JSON.parse($('report').textContent);
  assert.deepEqual([report.returned,report.distinct,report.ranked],[3,1,1]);
});
test('declined sign-in stops waiting and a stale callback cannot authorize a retry', async t=>{
  const {w,$,calls}=init(t);
  $('account').click();
  await waitFor(()=>!$('authorize').hidden);
  const state=new URL($('authorize').href).searchParams.get('state');
  function callback(query){
    const cb=page(root+'connect/?'+query,true);
    t.after(()=>cb.close());
    cb.eval(read('connect/return.js'));
    assert.equal(cb.location.search,'');
    return cb.document.getElementById('status').textContent;
  }
  callback('error=access_denied&state='+state+'&state='+state);
  await tick();
  assert.equal($('loginStatus').textContent,'');
  assert.match(callback('error=access_denied&error_description=private&code=ignored&state='+state),/not completed/);
  await waitFor(()=>$('loginStatus').textContent.includes('not completed'));
  assert.ok(!$('loginStatus').textContent.includes('private'));
  assert.ok($('authorize').hidden);
  assert.equal(calls.length,0);
  $('login').close();
  $('account').click();
  await waitFor(()=>!$('authorize').hidden);
  const fresh=new URL($('authorize').href).searchParams.get('state');
  assert.notEqual(fresh,state);
  const late=new BroadcastChannel('backronym-'+state);
  late.postMessage({state,code:'late'});
  await tick();
  late.close();
  assert.equal($('loginStatus').textContent,'');
  assert.match(callback('error=access_denied&state='+fresh),/not completed/);
  await waitFor(()=>$('loginStatus').textContent.includes('not completed'));
  $('login').close();
  assert.equal($('account').textContent,'Connect OpenRouter');
  assert.equal(calls.length,0);
  assert.ok(!$('authorize').hasAttribute('href'));
  w.dispatchEvent(new w.Event('pagehide'));
});

test('a stalled completion times out once and the next send needs fresh consent', async t=>{
  const {w,$,calls,connect,replies}=init(t);
  await connect();
  const schedule=w.setTimeout.bind(w);
  let timeout;
  w.setTimeout=(fn,ms,...args)=>{
    if(ms===120000){timeout=fn;return 0;}
    return schedule(fn,ms,...args);
  };
  replies(()=>new Promise((resolve,reject)=>{
    const signal=calls.at(-1).signal;
    signal.addEventListener('abort',()=>reject(signal.reason),{once:true});
  }));
  const pending=$('confirm').onclick();
  await waitFor(()=>!!timeout);
  timeout();
  await pending;
  assert.equal(calls.length,2);
  assert.ok(calls[1].signal.aborted);
  assert.match($('sendStatus').textContent,/timed out.*No automatic retry/);
  assert.ok($('confirm').disabled);
  await $('confirm').onclick();
  assert.equal(calls.length,2);
  $('send').close();
  $('action').click();
  assert.ok($('send').open);
  assert.equal(calls.length,2);
});
test('a repeated original is never offered as a free revision',async t=>{
  const {w,$,connect,set,replies,calls}=init(t);
  await connect();$('send').close();
  w.location.hash='review';await tick();
  const original='Fitting Radio Interferometric Data with Autodiff in Python';
  set('target','FRIDAY');set('budget','0');
  set('brief','We fit radio interferometric data with autodiff in Python.');
  set('original',original);
  $('action').click();
  feed(replies,{original:rating,reviews:[{...rating,phrase:original.toLowerCase()}]});
  await $('confirm').onclick();
  assert.equal($('rows').children.length,1);
  assert.ok($('relax').hidden);
  assert.equal(calls.length,2);
});
test('a missing assessment cannot read like a successful review',async t=>{
  const {w,$,connect,set,replies}=init(t);
  await connect();$('send').close();
  w.location.hash='review';await tick();
  set('case','BEAM','change');
  for(const [original,reason] of [
    [undefined,'The model did not fully assess this name.'],
    [{...rating,faithful:null},'The model did not fully assess this name.'],
    [{...rating,precision:99},'The model did not fully assess this name.'],
    [{faithful:false},'Reviewer flagged a conflict with the brief.'],
  ]){
    $('action').click();
    feed(replies,{original,reviews:[example]});
    await $('confirm').onclick();
    assert.equal($('detail').textContent,reason);
    assert.equal($('rows').children.length,2);
    assert.equal($('rows').children[0].querySelector('.points'),null);
    assert.equal($('rows').querySelectorAll('.points').length,1);
  }
});

test('poster examples stay local, separate and opt-in',async t=>{
  const {w,$,set,calls}=init(t);
  assert.equal($('word').textContent,'FRIDAY');
  assert.equal($('target').value,'');
  assert.ok($('actions').hidden);
  assert.equal(Array.from($('expansion').querySelectorAll('strong'),e=>e.textContent).join('').toUpperCase(),'FRIDAY');
  set('locks','Preserve this');
  assert.ok($('tryExample').hidden);
  $('new').click();
  $('tryExample').click();
  assert.equal($('target').value,'FRIDAY');
  assert.ok(!$('results').hidden);
  w.location.hash='review';await tick();
  assert.equal($('word').textContent,'BEAM');
  assert.equal($('original').value,'');
  $('tryExample').click();
  assert.equal($('original').value,'Brightness Estimates of Asteroid Masses');
  assert.equal(calls.length,0);
});

test('More options previews the selected name, keeps constraints and excludes repeats',async t=>{
  const {w,$,set,calls,connect,replies,create}=init(t);
  const second={...example,phrase:'Bayesian Estimation of Asteroid Masses'};
  const fresh={...example,phrase:'Bayesian Estimates for Asteroid Masses'};
  const answer=reviews=>replies(()=>Response.json({choices:[
    {finish_reason:'stop',message:{content:JSON.stringify({reviews})}}
  ]}));
  await connect();
  await create([example,second]);
  assert.ok(!$('more').hidden);
  $('rows').children[1].click();
  set('locks','Asteroid Masses');set('banned','Brightness');set('budget','0');
  $('more').click();
  assert.equal(calls.length,4);
  assert.match($('requestSummary').textContent,/Bayesian Estimation/);
  const follow=JSON.parse($('payload').textContent);
  assert.match(follow.messages[0].content,/fresh alternatives/);
  const brief=JSON.parse(follow.messages[1].content);
  assert.deepEqual(brief.previous,[second.phrase,example.phrase]);
  assert.equal(brief.max_internal,0);
  assert.deepEqual(brief.locks,['Asteroid Masses']);
  assert.deepEqual(brief.banned,['Brightness']);
  answer([{...example,phrase:example.phrase.toUpperCase()},fresh]);
  $('confirm').click();$('confirm').click();await waitFor(()=>!$('send').open);
  assert.equal(calls.length,5);
  assert.equal(calls[4].body,JSON.stringify(follow,null,2));
  assert.equal($('expansion').textContent,fresh.phrase);
  assert.equal($('rows').children.length,1);
  assert.equal($('earlier').children.length,2);
  assert.equal(JSON.parse($('report').textContent).repeats,1);
  assert.doesNotMatch($('report').textContent,/Bayesian/);
  $('more').click();answer([fresh]);
  $('confirm').click();await waitFor(()=>!$('send').open);
  assert.equal($('rows').children.length,0);
  assert.equal($('earlier').children.length,3);
  assert.ok(!$('fresh').hidden);
  assert.equal($('source').textContent,'Earlier suggestion');
  assert.match($('origin').textContent,/^Last request/);
  set('banned','Bayesian');
  assert.ok($('fresh').hidden&&$('historyPanel').hidden);
  set('banned','Brightness');
  $('action').click();
  assert.equal(JSON.parse($('payload').textContent).messages[1].content.includes('previous'),false);
  $('send').close();
  w.location.hash='review';await tick();
  assert.ok($('historyPanel').hidden);
  w.location.hash='generate';await tick();
  assert.equal($('earlier').children.length,3);
  set('brief','A different project.');
  assert.ok($('more').hidden&&$('historyPanel').hidden);
});

test('More options preserves initials-only creation with extra words',async t=>{
  const {$,connect,set,calls,replies,create}=init(t);
  await connect();
  $('send').close();
  set('target','MAP');set('budget','0');
  set('brief','Measure rotation periods of small asteroids.');
  const first={...rating,precision:4,flair:2,phrase:'Measuring Asteroid Periods'};
  const fresh={...first,phrase:'Measuring Small Asteroid Rotation Periods'};
  $('action').click();
  await create([first]);
  $('more').click();
  assert.equal(calls.length,4);
  const follow=JSON.parse($('payload').textContent);
  assert.match(follow.messages[0].content,/Extra words are allowed/);
  assert.deepEqual(JSON.parse(follow.messages[1].content).previous,[first.phrase]);
  feed(replies,{reviews:[first,fresh]});
  await $('confirm').onclick();
  assert.equal(calls.length,5);
  assert.equal($('expansion').textContent,fresh.phrase);
  assert.equal($('rows').querySelector('.points').textContent,'84/100');
  assert.equal($('earlier').children.length,1);
  const report=JSON.parse($('report').textContent);
  assert.deepEqual([report.returned,report.passed,report.distinct,report.ranked,report.shown],[2,2,2,1,1]);
});

test('More options keeps a review original and cannot reuse stale approval',async t=>{
  const {w,$,connect,calls,replies,set,create}=init(t);
  await connect();
  await create();
  $('improve').click();await tick();
  const alternative={...example,phrase:'Bayesian Estimation of Asteroid Masses'};
  replies(()=>Response.json({choices:[{finish_reason:'stop',message:{
    content:JSON.stringify({original:rating,reviews:[alternative]})
  }}]}));
  $('action').click();$('confirm').click();await waitFor(()=>!$('send').open);
  $('rows').children[1].click();$('more').click();
  const brief=JSON.parse(JSON.parse($('payload').textContent).messages[1].content);
  assert.equal(brief.original,example.phrase);
  assert.deepEqual(brief.previous,[alternative.phrase]);
  set('locks','Bayesian');
  $('confirm').click();
  assert.match($('sendStatus').textContent,/changed/);
  assert.equal(calls.length,5);
  $('send').close();
  $('ask').click();
  assert.ok(!$('prompt').value.includes('"previous"'));
  assert.equal($('original').value,example.phrase);
});
