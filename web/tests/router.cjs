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
  assert.equal($('rows').querySelector('[aria-pressed=true] .points').textContent,'88/100');
  assert.ok(!w.document.documentElement.innerHTML.includes(fake));
  assert.equal(w.localStorage.length+w.sessionStorage.length,0);
  $('improve').click();await tick();
  assert.equal($('original').value,example.phrase);
  const review={original:{...rating,faithful:false,reason:'This describes the wrong method.'},reviews:[example,{...example,phrase:'Incorrect'}]};
  replies(()=>Response.json({choices:[{finish_reason:'stop',message:{content:JSON.stringify(review)}}]}));
  $('action').click();$('confirm').click();
  await waitFor(()=>!$('send').open);
  assert.equal(calls.length,3);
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
function feed(replies,reply){
  replies(()=>Response.json({choices:[{finish_reason:'stop',message:{content:JSON.stringify(reply)}}],
    usage:{prompt_tokens:523,completion_tokens:174,cost:0.001}}));
}
test('mixed response shows just the good names and one reason',async t=>{
  const {$,connect,replies,calls,set}=init(t);
  await connect();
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
  await connect();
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
  await connect();
  feed(replies,{reviews:[{...example,faithful:null,reason:'Requires confirmation.'}]});
  await $('confirm').onclick();
  assert.equal($('rows').children.length,0);
  assert.ok(!$('guidance').hidden);
  assert.match($('explain').textContent,/measuring/);
  assert.equal(JSON.parse($('report').textContent).ranked,0);
});
test('initials-only creation penalizes extra words unless reviewing or constraining a name',async t=>{
  const {$,connect,set,calls}=init(t);
  await connect();$('send').close();
  const phrase='Measuring Small Asteroid Rotation Periods';
  set('target','MAP');set('budget','0');set('brief',phrase);
  $('action').click();
  const instructions=JSON.parse($('payload').textContent).messages[0].content;
  assert.match(instructions,/At max_internal=0 select only initials\. Extra words are allowed/);
  assert.doesNotMatch(instructions,/use every content initial/);
  $('send').close();$('ask').click();
  assert.ok($('prompt').value.startsWith(instructions));
  set('reply',JSON.stringify({reviews:[{...rating,phrase,precision:4,flair:2}]}));
  $('import').click();
  assert.equal($('rows').querySelector('.points').textContent,'68/100');
  for(const [field,value] of [['locks','Asteroid'],['banned','Comet']]){
    set(field,value);
    assert.equal($('rows').children.length,0);
    $('ask').click();
    assert.match($('prompt').value,/use every content initial/);
    $('bridge').close();set(field,'');
    assert.equal($('rows').querySelector('.points').textContent,'68/100');
  }
  $('improve').click();
  await waitFor(()=>!$('originalRow').hidden);
  assert.match($('detail').textContent,/Spelling fails/);
  $('ask').click();
  assert.match($('prompt').value,/use every content initial/);
  assert.equal(calls.length,1); // Simulated sign-in only.
});
test('a near miss is rechecked only on request without another API call',async t=>{
  const {$,connect,set,replies,calls}=init(t);
  await connect();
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
  const {$,connect,replies,calls}=init(t);
  await connect();
  feed(replies,{reviews:[
    {...example,precision:2},
    {...example,phrase:'Bayesian Estimation of Asteroid Masses',precision:4,reason:'Clear method.'}
  ]});
  await $('confirm').onclick();
  for(const id of ['specific','weight','counts','all'])assert.equal($(id),null);
  assert.equal($('rows').children.length,2);
  assert.equal($('rows').querySelectorAll('.points').length,2);
  assert.equal($('detail').textContent,'Clear method.');
  $('rows').children[1].click();
  assert.equal($('expansion').textContent,example.phrase);
  assert.equal($('detail').textContent,example.reason);
  assert.equal(calls.length,2);
});
test('phone users can leave review and generate without an existing name',async t=>{
  const {w,$,connect,calls}=init(t);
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
  await $('confirm').onclick();
  assert.equal(calls.length,2);
  assert.equal($('expansion').textContent,example.phrase);
});
test('an incomplete copy cannot hide a complete review for the same title',async t=>{
  const {$,connect,replies}=init(t);
  await connect();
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
  const {w,$,set,calls,connect,replies}=init(t);
  const second={...example,phrase:'Bayesian Estimation of Asteroid Masses'};
  const fresh={...example,phrase:'Bayesian Estimates for Asteroid Masses'};
  const answer=reviews=>replies(()=>Response.json({choices:[
    {finish_reason:'stop',message:{content:JSON.stringify({reviews})}}
  ]}));
  await connect();
  answer([example,second]);
  $('confirm').click();await waitFor(()=>!$('send').open);
  assert.ok(!$('more').hidden);
  $('rows').children[1].click();
  set('locks','Asteroid Masses');set('banned','Brightness');set('budget','0');
  $('more').click();
  assert.equal(calls.length,2);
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
  assert.equal(calls.length,3);
  assert.equal(calls[2].body,JSON.stringify(follow,null,2));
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
  const {$,connect,set,calls,replies}=init(t);
  await connect();
  $('send').close();
  set('target','MAP');set('budget','0');
  set('brief','Measure rotation periods of small asteroids.');
  const first={...rating,precision:4,flair:2,phrase:'Measuring Asteroid Periods'};
  const fresh={...first,phrase:'Measuring Small Asteroid Rotation Periods'};
  $('action').click();
  feed(replies,{reviews:[first]});
  await $('confirm').onclick();
  $('more').click();
  assert.equal(calls.length,2);
  const follow=JSON.parse($('payload').textContent);
  assert.match(follow.messages[0].content,/Extra words are allowed/);
  assert.deepEqual(JSON.parse(follow.messages[1].content).previous,[first.phrase]);
  feed(replies,{reviews:[first,fresh]});
  await $('confirm').onclick();
  assert.equal(calls.length,3);
  assert.equal($('expansion').textContent,fresh.phrase);
  assert.equal($('rows').querySelector('.points').textContent,'68/100');
  assert.equal($('earlier').children.length,1);
  const report=JSON.parse($('report').textContent);
  assert.deepEqual([report.returned,report.passed,report.distinct,report.ranked,report.shown],[2,2,2,1,1]);
});

test('More options keeps a review original and cannot reuse stale approval',async t=>{
  const {w,$,connect,calls,replies,set}=init(t);
  await connect();
  $('confirm').click();await waitFor(()=>!$('send').open);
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
  assert.equal(calls.length,3);
  $('send').close();
  $('ask').click();
  assert.ok(!$('prompt').value.includes('"previous"'));
  assert.equal($('original').value,example.phrase);
});
