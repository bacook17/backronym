"use strict";
const $=id=>document.getElementById(id);
const text=(id,s)=>$(id).textContent=s;
function add(parent,tag,s){let el=document.createElement(tag);el.textContent=s;parent.append(el);return el}
function round(n){return n%1===.5?2*Math.round(n/2):Math.round(n)}
const terms=id=>$(id).value.split(',').map(s=>s.trim()).filter(Boolean);
function request(){
  return {target:$('target').value.trim().toUpperCase(),description:$('brief').value.trim(),
    locks:terms('locks'),banned:terms('banned'),max_internal:$('budget').value===''?null:Number($('budget').value)}
}
function score(d,r){
  const allowSkips=!reviewing&&isUnconstrainedCreation(r);
  let m=align(r.target,d.phrase,r.max_internal,allowSkips), problems=[];
  if(!m) problems.push('Spelling fails under these rules');
  for(const l of r.locks) if(!matches(d.phrase,[l])) problems.push('Missing “'+l+'”');
  for(const b of r.banned) if(!matches(d.phrase,[],[b])) problems.push('Excluded “'+b+'”');
  let scale=5*r.target.length;
  let spelling=m?round(100*scale/(scale+m.cost)):null;
  let name=d.faithful===true?10*(d.precision+d.clarity+d.flair):null;
  const w=60;
  let overall=name!==null&&!problems.length?round(((100-w)*spelling+w*name)/100):null;
  return {...d,m,spelling,name,overall,problems};
}
function mark(parent,d){
  parent.replaceChildren();
  Array.from(d.phrase).forEach((c,i)=>{if(d.m?.positions.includes(i))add(parent,'strong',c);else parent.append(c)});
}
function scoreLabel(item){
  if(item.overall!==null)return item.overall+'/100';
  if(item.faithful===undefined&&item.spelling!==null&&!item.problems.length)
    return 'Spelling '+item.spelling+'/100';
  return '';
}
let base=null, imported=null, selected=null, active='';
// Only the current project in this tab can contribute to a follow-up.
let earlier=[], visible=[], moreRequest=false;
let reviewing=false, live='', attempt=null;
function currentOriginal(){
  return reviewing ? $('original').value.trim().replace(/\s+/g,' ') : '';
}
function showHelp(r,rows,ranked,manual){
  $('briefTip').hidden=!r.description||r.description.split(/\s+/).length>=7;
  $('relax').hidden=true;
  $('relax').onclick=null;
  $('guidance').hidden=!!ranked.length||(!rows.length&&!imported);
  if($('guidance').hidden)return;
  const question=imported?.question||'';
  const drafts=imported?.drafts;
  let message='';
  if(!question){
    if(drafts&&!drafts.returned)message='The writer returned no names. Add a detail about your project or try a different acronym.';
    else if(drafts&&!drafts.passed)message='No draft passed the spelling check, so the review was skipped. Change the acronym or spelling limit and generate again.';
    else if(rows.length&&rows.every(d=>d.problems.length))message='Try a different spelling limit or change a phrase in Advanced options.';
    else if(drafts&&rows.some(d=>d.incomplete||d.faithful===null))message='No match received a complete, favorable review. Check the request details.';
    else if(drafts&&rows.every(d=>!d.faithful))message='The reviewer found no names that fit your brief. Clarify what you measure or build and how.';
    else if(imported?.issues?.length)message='The model sent an incomplete reply. Check the request details.';
    else message=manual?'No stronger revision came through. What should the name emphasize?':'What are you measuring or building, and how?';
  }
  text('explain',message);
  text('question',question);
  $('editBrief').hidden=false;
  const near=rows.filter(d=>!d.m&&matches(d.phrase,r.locks,r.banned)&&
    d.faithful!==false&&d.faithful!==null&&!d.incomplete);
  for(const limit of [1,2,3,null]){
    if(!near.length||r.max_internal===null||(limit!==null&&limit<=r.max_internal))continue;
    const hits=near.filter(d=>align(r.target,d.phrase,limit));
    if(!hits.length)continue;
    const count=Math.min(...hits.map(d=>align(r.target,d.phrase,limit).internal));
    const label=!count?'Allow skipped words and 1 internal letter':limit===null?'Allow unlimited internal letters':'Allow '+limit+' internal letter'+(limit>1?'s':'');
    text('relax',label+' · recheck free');
    $('relax').hidden=false;
    $('relax').onclick=()=>{
      $('budget').value=limit??'';
      $('budget').oninput();
    };
    break;
  }
}
function render(){
  const r=request(), original=currentOriginal();
  const hint=!reviewing&&isStagedCreation(r)
    ? 'Up to 3 paid OpenRouter requests. You approve each one.'
    : 'One paid OpenRouter request, with your approval.';
  if($('notice').textContent!==hint)text('notice',hint);
  const using=!!base&&!imported, src=$('model').value;
  const raw=using?base[src].map(phrase=>({phrase})):imported?.reviews||[];
  $('model').hidden=!using;
  const advanced=[];
  if(r.locks.length)advanced.push('Keep '+r.locks.join(', '));
  if(r.banned.length)advanced.push('Exclude '+r.banned.join(', '));
  if(r.max_internal!==1)advanced.push($('budget').selectedOptions[0].textContent);
  text('summary',advanced.join(' · '));
  text('heading',reviewing?'Name review':'Suggestions');
  text('origin',(live&&earlier.length?'Last request · '+live:live)|| (using?'Recorded example · Spelling only':imported===beam.assessment?'Recorded example':imported?'Imported suggestions':''));
  $('origin').hidden=!$('origin').textContent;
  const rows=raw.map((draft,i)=>({...score(draft,r),i}));
  const passed=rows.filter(d=>!d.problems.length), byName=new Map();
  for(const draft of passed){
    const key=backronymFold(draft.phrase), previous=byName.get(key);
    // An incomplete review must not hide a later usable copy of the same title.
    if(!previous||(previous.overall===null&&draft.overall!==null))byName.set(key,draft);
  }
  const unique=[...byName.values()].sort((a,b)=>a.i-b.i);
  const isAlternative=d=>!original||backronymFold(original)!==backronymFold(d.phrase);
  const old=earlier.map((draft,i)=>({...score(draft,r),i:-2-i}));
  const seen=new Set(old.map(d=>backronymFold(d.phrase)));
  const matchesOnly=unique.filter(d=>d.faithful!==false&&d.faithful!==null&&isAlternative(d)&&!seen.has(backronymFold(d.phrase)));
  matchesOnly.sort((a,b)=>(b.overall??b.spelling)-(a.overall??a.spelling));
  const list=matchesOnly.slice(0,5);
  const manual=original?score(imported?.original||{phrase:original},r):null;
  const retained=old.filter(d=>!d.problems.length);
  visible=[...list,...retained];
  const d=visible.find(x=>x.i===selected)||manual||visible[0];
  $('more').hidden=!live||!d||d===manual;
  $('historyPanel').hidden=!retained.length;
  $('fresh').hidden=!retained.length||!!list.length;
  text('fresh',$('fresh').hidden?'':'No new matches this round. Your earlier choices are still here.');
  active=d?.phrase||'';
  $('improve').hidden=reviewing||!active;
  text('word',r.target||'Your acronym');
  text('source',d?.i < -1?'Earlier suggestion':d===manual&&d?'Your name':d?'Selected name':reviewing?'Name review':'Preview');
  const empty=!d&&!imported&&!raw.length&&!r.target&&!r.description&&!r.locks.length&&!r.banned.length&&r.max_internal===1;
  $('tryExample').hidden=!empty;
  showHelp(r,rows.filter(isAlternative),visible,manual);
  if(d){
    mark($('expansion'),d);
    const reason=d.problems[0]||d.reason||(d.m?.internal
      ? 'Uses '+d.m.internal+' internal letter'+(d.m.internal===1?'':'s')+'.'
      : 'Spells the acronym using initials.');
    text('detail',reason);
  }else if(empty){
    const example=reviewing?beam:cases.find(c=>c.target==='FRIDAY');
    const phrase=reviewing?example.assessment.reviews[0].phrase:example.astra[0];
    text('source',reviewing?'Example revision':'Example expansion');
    text('word',example.target);
    mark($('expansion'),score({phrase},{...example,banned:example.banned||[]}));
    text('detail',reviewing?'Changing “Brightness” to “Bayesian” identifies how the team estimates asteroid masses.':'The Y comes from Python. You can limit names to initials under Advanced options.');
    text('tryExample','Try the '+example.target+' example →');
    $('tryExample').onclick=()=>load(example);
  }else if(imported||raw.length){
    text('expansion','No matching names yet');
    text('detail','Try a small change below.');
  }else{
    text('expansion',reviewing?'Check the name you have.':'Find a name that fits.');
    text('detail',reviewing?'Enter the full name to check its spelling.':'Enter a project brief or load an example to get started.');
  }
  $('actions').hidden=!active;
  $('rows').replaceChildren();$('earlier').replaceChildren();
  function row(item,i){
    const button=add(i<-1?$('earlier'):$('rows'),'button','');
    const label=add(button,'span','');
    mark(label,item);
    if(i===-1)label.prepend('Original · ');
    const number=scoreLabel(item);
    if(number)add(button,'span',number).className='points';
    button.setAttribute('aria-pressed',item===d);
    button.onclick=()=>{
      selected=i;render();
      (i<-1?$('earlier'):$('rows')).querySelector('[aria-pressed=true]')?.focus({preventScroll:true});
    };
  }
  if(manual)row(manual,-1);
  list.forEach(item=>row(item,item.i));
  retained.forEach(item=>row(item,item.i));
  $('results').hidden=!manual&&!raw.length&&!imported&&!$('report').textContent;
  return {rows,matchesOnly,passed,unique};
}
function resetEarlier(){
  earlier=[];moreRequest=false;$('historyPanel').open=false;
}
function load(c){
  if(attempt)closePreview();
  resetEarlier();
  live='';$('advanced').open=false;
  showReport('');$('diagnostics').open=false;
  base=c;imported=c?.assessment||null;selected=null;
  $('case').value=c?.target||'';
  $('model').value='astra';
  for(const id of ['target','locks','banned','brief','original']){
    const v=c?.[id==='brief'?'description':id];$(id).value=Array.isArray(v)?v.join(', '):v||'';
  }
  $('budget').value=c?c.max_internal??'':1;
  render();
}
const sessions = new Map();
let started=false, transfer=null;
const fieldIds=['brief','target','locks','banned','budget','original','case','model'];
function route(){
  if($('send').open||attempt)closePreview();
  const next=location.hash==='#review';
  if(started&&next===reviewing)return;
  if(started){
    const fields=Object.fromEntries(fieldIds.map(id=>[id,$(id).value]));
    sessions.set(reviewing,{fields,base,imported,live,selected,earlier,report:$('report').textContent,stopped:$('stopped').textContent});
  }
  started=true;
  reviewing=next;
  for(let id of ['bridge','login'])if($(id).open)$(id).close();
  $('generate').setAttribute('aria-current',reviewing?'false':'page');
  $('revise').setAttribute('aria-current',reviewing?'page':'false');
  $('originalRow').hidden=!reviewing;
  $('original').required=reviewing;
  document.title=(reviewing?'Score & improve':'Generate names')+' · BACKRONYM';
  text('formTitle',reviewing?'Review a name':'Project brief');
  text('action',reviewing?'Score & improve':'Generate names');
  $('case').replaceChildren();
  $('case').add(new Option('Load example',''));
  for(let c of reviewing?[beam]:cases)$('case').add(new Option(c.target+' example',c.target));
  load(null);
  if(transfer&&reviewing){
    for(let [id,value] of Object.entries(transfer))$(id).value=value;
    transfer=null;
  }else if(sessions.has(reviewing)){
    const saved=sessions.get(reviewing);
    for(let [id,value] of Object.entries(saved.fields))$(id).value=value;
    ({base,imported,live,selected,earlier}=saved);
    showReport(saved.report,saved.stopped);
  }
  render();
}
window.addEventListener('hashchange',route);
$('improve').onclick=()=>{
  transfer=Object.fromEntries(['target','brief','locks','banned','budget'].map(id=>[id,$(id).value]));
  transfer.original=active;
  location.hash='review';
  $('target').scrollIntoView({block:'center'});
};
$('case').onchange=()=>load((reviewing?[beam]:cases).find(c=>c.target===$('case').value));
$('new').onclick=()=>{load(null);$('target').focus()};
$('model').onchange=()=>{selected=null;render()};
for(let id of ['brief','target','locks','banned','budget','original']){
  $(id).oninput=()=>{
    if(attempt)requestChanged();
    if(['brief','target','original'].includes(id)){resetEarlier();selected=null}
    if(id==='brief'||id==='target'){base=null;$('case').value=''}
    if(imported&&['brief','target','original'].includes(id)){imported=null;live='';base=null;$('case').value=''}
    render()
  }
}
$('how').onclick=$('read').onclick=()=>$('guide').showModal();
async function copy(id,value){
  let before=$(id).textContent;
  try{await navigator.clipboard.writeText(value);text(id,'Copied')}
  catch{if(id==='clip')$('prompt').select();text(id,'Copy manually')}
  setTimeout(()=>text(id,before),1600)
}
$('copy').onclick=()=>copy('copy',active);$('clip').onclick=()=>copy('clip',$('prompt').value);
$('ask').onclick=()=>{
  const r=project(false);
  if(!r)return;
  const original=r.original||'';
  $('prompt').value=router.instructions(r)+' Return only JSON '+JSON.stringify({
    question:'',reviews:[{phrase:'...',faithful:true,precision:4,clarity:4,flair:1,reason:'...'}],
    ...(original?{original:{phrase:original,faithful:false,precision:0,clarity:0,flair:0,reason:'...'}}:{})
  })+'\nProject data: '+JSON.stringify({...r,original});
  $('reply').value='';text('error','');$('bridge').showModal()
};
function review(item,staged=false){
  if(typeof item?.phrase!=='string'||!item.phrase.trim()||Array.from(item.phrase).length>256)return null;
  const phrase=item.phrase.trim().replace(/\s+/g,' ');
  const {faithful,precision,clarity,flair}=item;
  const reason=typeof item.reason==='string'?Array.from(item.reason.trim()).slice(0,500).join(''):'';
  const valid=[precision,clarity,flair].every((v,i)=>Number.isInteger(v)&&v>=0&&v<=(i===2?2:4));
  if((staged?typeof faithful!=='boolean':![true,false,null].includes(faithful))||!reason||(faithful===true&&!valid))
    return {phrase,faithful:faithful===false?false:null,incomplete:true,reason};
  return {phrase,faithful,precision,clarity,flair,reason};
}
$('import').onclick=()=>{
  try{
    const reply=JSON.parse($('reply').value.trim().replace(/^```(?:json)?\s*|\s*```$/gi,''));
    imported=readReply(reply,currentOriginal(),false);
    resetEarlier();showReport('');
    live='';
    selected=null;render();$('bridge').close();$('word').scrollIntoView({block:'center'})
  }catch{text('error','Check the reply format and ratings. If you supplied an original, include its exact wording in the original object.')}
};
let seed=27;
for(let i=0;i<125;i++){
  const star=document.createElementNS('http://www.w3.org/2000/svg','circle');
  for(let [k,m] of [['cx',640],['cy',300],['r',1.15],['opacity',.7]]){seed=seed*16807%2147483647;star.setAttribute(k,String(seed/2147483647*m))}
  star.setAttribute('fill','white');$('chart').prepend(star)
}

function readReply(reply,original,fromRouter,staged=false){
  if(!Array.isArray(reply?.reviews)||reply.reviews.length>50)throw Error();
  const issues=[];
  let draft=null;
  if(original){
    draft=review(fromRouter ? {...reply.original,phrase:original} : reply.original);
    if(draft?.phrase!==original){
      if(!fromRouter)throw Error();
      draft={phrase:original,faithful:null,incomplete:true};
    }
    if(draft.incomplete||draft.faithful===null){
      issues.push('The original did not receive a complete assessment.');
      draft.reason=draft.faithful===false?'Reviewer flagged a conflict with the brief.':'The model did not fully assess this name.';
    }
  }
  const reviews=reply.reviews.map(item=>review(item,staged)).filter(Boolean);
  const unreadable=reply.reviews.length-reviews.length;
  const incomplete=reviews.filter(d=>d.incomplete).length;
  if(unreadable)issues.push('Unreadable titles skipped: '+unreadable+'.');
  if(incomplete)issues.push('Titles with incomplete reviews: '+incomplete+'. Their spelling is still checked.');
  const question=typeof reply.question==='string'?reply.question.trim().slice(0,240):'';
  return {original:draft,reviews,question,issues,unreadable,incomplete};
}
$('editBrief').onclick=()=>{
  $('brief').focus();
  $('brief').setSelectionRange($('brief').value.length,$('brief').value.length);
};
function showReport(report,stopped=''){
  text('report',report||'');
  text('stopped',stopped);
  $('stopped').hidden=!stopped;
  $('diagnostics').hidden=!report;
  if(report)$('results').hidden=false;
}
for(const id of ['copyReport','copyError'])$(id).onclick=()=>copy(id,$('report').textContent);
function updateIssue(){
  const title='Feedback on the BACKRONYM web app';
  const details=$('share').checked ? $('report').textContent : '';
  const body='What happened?\n\nWhat did you expect?'+(details?'\n\nRequest summary\n'+details:'');
  text('issuePreview',title+'\n\n'+body);
  const url=new URL('https://github.com/bacook17/backronym/issues/new');
  url.search=new URLSearchParams({title,body});
  $('compose').href=url.href;
}
$('share').onchange=updateIssue;
$('issue').onclose=()=>{
  $('share').checked=false;
  $('compose').removeAttribute('href');
  text('issuePreview','');
};
for(const id of ['problem','reportIssue','errorIssue'])$(id).onclick=()=>{
  $('shareRow').hidden=!$('report').textContent;
  $('share').checked=false;
  updateIssue();
  $('issue').showModal();
};
function project(includeEarlier=moreRequest){
  function problem(id,message){
    if(['locks','banned'].includes(id))$('advanced').open=true;
    const el=$(id);
    el.setCustomValidity(message);el.reportValidity();el.setCustomValidity('');
    return null;
  }
  // Check raw controls before trim() or whitespace folding can remove them.
  for(const id of ['target','brief','locks','banned',...(reviewing?['original']:[])]){
    if(router.unsafe($(id).value))return problem(id,'Remove control or direction characters and invalid text.');
  }
  const r=request(),original=currentOriginal();
  if(!/^[a-zA-Z]{2,16}$/.test($('target').value.trim()))return problem('target','Use 2–16 letters A–Z.');
  if(!r.description)return problem('brief','Describe your project first.');
  if(reviewing&&!original)return problem('original','Enter the name you want to improve.');
  for(const id of ['locks','banned']){
    if(r[id].length>12||r[id].some(t=>t.length>120))
      return problem(id,'Use up to 12 phrases of 120 characters or fewer.');
  }
  if(r.locks.some(t=>!matches(t,[],r.banned)))return problem('banned','Remove the conflict with a required phrase.');
  if(original)r.original=original;
  if(includeEarlier){
    if(!live||!active||!visible.some(item=>item.phrase===active))return null;
    r.previous=[active,...visible.filter(item=>item.phrase!==active).map(item=>item.phrase)].slice(0,10);
  }
  return r;
}
function accountStatus(){
  const ready=router.connected();
  text('account',ready?'OpenRouter connected':'Connect OpenRouter');
}
async function login(proceed){
  const ready=router.connected();
  $('signin').hidden=ready;$('signed').hidden=!ready;
  text('loginTitle',ready?'OpenRouter connected':'Connect OpenRouter');
  text('loginStatus','');
  $('authorize').hidden=true;
  $('login').showModal();
  if(ready)return;
  try{
    const href=await router.prepare(error=>{
      if(!$('login').open)return;
      if(error){text('loginStatus',error);$('authorize').hidden=true;return}
      accountStatus();
      $('login').close();
      if(proceed)openPreview();
    });
    if(href&&$('login').open){$('authorize').href=href;$('authorize').hidden=false}
  }catch{
    text('loginStatus','Open this site in a regular browser tab with secure connections and cross-tab messaging enabled.');
  }
}
$('authorize').onclick=()=>{
  $('authorize').hidden=true;
  text('loginStatus','Waiting for authorization. If no tab opened or you declined, close this dialog and reconnect.');
};
$('login').onclose=()=>{router.cancelAuth();$('authorize').removeAttribute('href')};
$('account').onclick=()=>login(false);
$('disconnect').onclick=()=>{closePreview();router.disconnect();accountStatus();$('login').close()};
for(const [id,label] of router.models)$('provider').add(new Option(label,id));
const steps={
  expand:['Find terms','The model gets only your brief to suggest vocabulary.'],
  generate:['Draft names','The writer gets your acronym, spelling limit, brief and terms.'],
  evaluate:['Review names','A fresh request checks each distinct spelling match against your brief.'],
  direct:['Review request','']
};
function outgoing(run,task){
  const {input}=run;
  if(task.stage==='expand')return input.description;
  if(task.stage==='direct')return [input.target,input.description,input.original,$('summary').textContent,
    input.previous?'Style reference and titles to avoid repeating:\n'+input.previous.join('\n'):''].filter(Boolean).join('\n');
  const data=JSON.parse(JSON.parse(task.body).messages[1].content);
  if(task.stage==='generate')return [data.target+' · '+$('budget').selectedOptions[0].textContent,
    data.optional_vocabulary.join(' · ')||'No terms suggested',data.description].join('\n\n');
  return [...data.names.map(item=>item.id+' · '+item.phrase),data.description].join('\n\n');
}
function showStep(run,task){
  run.task=task;
  const number=run.calls.length+1;
  const [title,purpose]=steps[task.stage];
  text('step',run.staged?'Step '+number+' of 3':'');
  text('sendTitle',title);
  text('purpose',purpose);
  text('requestSummary',outgoing(run,task));
  text('billing',run.staged?'You approve each step. OpenRouter may charge for each send, even if you stop.':'OpenRouter may charge for this one request.');
  text('confirm',run.staged?'Send step '+number+' to OpenRouter':'Send to OpenRouter');
  text('payload',task.body||'Choose a model to see the full request.');
  text('sendStatus','');
  $('payload').scrollTop=$('requestSummary').scrollTop=0;
  $('confirm').disabled=!task.body;
  // A delayed response can replace the preview between press and release.
  // Keep the press with this exact preview. Keyboard and assistive clicks
  // have no pointer sequence and use a click count of zero.
  const button=$('confirm');
  let pressed=false;
  button.onpointerdown=e=>{pressed=e.isPrimary&&e.button===0&&!button.disabled};
  button.onpointercancel=()=>{pressed=false};
  button.onclick=e=>{
    const allowed=!e?.detail||pressed;
    pressed=false;
    if(allowed)return approve(run,task,e);
  };
  if(run.calls.length){
    $('send').scrollTop=0;
    $('sendTitle').focus({preventScroll:true});
  }
}
function refreshPreview(){
  const run=attempt;
  if(!run||!$('send').open)return;
  const model=$('provider').value;
  if(run.calls.length){
    if(run.model!==model)requestChanged();
    return;
  }
  run.model=model;
  text('rates','');
  if(router.rates.has(model)){
    const [inRate,outRate]=router.rates.get(model);
    text('rates','Listed rates per million tokens on '+router.ratesDate+' · $'+inRate+' input / $'+outRate+' output. Rates can change.');
  }
  try{
    if(!model)showStep(run,{stage:run.staged?'expand':'direct'});
    else if(run.staged)showStep(run,router.advance(model,run.input,[]));
    else showStep(run,{stage:'direct',body:router.payload(model,run.input)});
  }catch(e){
    stopAttempt(router.message(e),'preview');
  }
}
function openPreview(){
  const input=project();
  if(!input||$('send').open)return;
  // A native close event from a previous attempt may still be queued.
  closePreview();
  attempt={input,hash:location.hash,staged:isStagedCreation(input),calls:[],replies:[]};
  $('sendInfo').hidden=false;
  $('send').showModal();
  refreshPreview();
}
$('provider').onchange=refreshPreview;
function startRequest(more){
  if($('send').open||$('login').open)return;
  moreRequest=more;
  if(!project())return;
  if(router.connected())openPreview();else login(true);
}
$('action').onclick=()=>startRequest(false);
$('more').onclick=()=>startRequest(true);

function usage(calls){
  const totals={};
  for(const field of ['cost','prompt_tokens','completion_tokens']){
    const numbers=calls.map(call=>call[field]).filter(n=>Number.isFinite(n)&&n>=0);
    const sum=numbers.reduce((a,b)=>a+b,0);
    if(!Number.isFinite(sum))continue;
    if(numbers.length===calls.length)totals[field]=sum;
    else if(field==='cost'&&numbers.length)totals.knownCost=sum;
  }
  return totals;
}
function charges(calls){
  const {cost,knownCost}=usage(calls);
  const total=cost??knownCost;
  if(total===undefined)return 'Cost unavailable';
  const amount=total>0&&total<1e-12?'under $0.000000000001':
    '$'+total.toLocaleString('en-US',{minimumFractionDigits:5,maximumFractionDigits:12});
  return cost===undefined?'Partial cost '+amount+' · Some charges unavailable':'Total '+amount;
}
function diagnostics(run,stage,counts={}){
  const {input,model,calls}=run;
  const last=calls.at(-1);
  if(run.pending)last.elapsedMs=Date.now()-run.startedAt;
  // Only fixed status fields, counts and usage leave the dialog. Never copy a prompt or reply.
  const trace={version:run.staged?5:4,model,task:input.original?'review':'generate',targetLetters:input.target.length,
    words:input.description.split(/\s+/).length,locks:input.locks.length,bans:input.banned.length,
    internalLimit:input.max_internal,stage,...counts,...run.drafts};
  if(run.staged){
    trace.requests=calls;
    Object.assign(trace,usage(calls));
    for(const field of ['http','providerCode','finish'])if(field in last)trace[field]=last[field];
  }else Object.assign(trace,last,{stage});
  trace.elapsedMs=calls.reduce((sum,call)=>sum+(call.elapsedMs||0),0);
  const stopped=stage==='checked'?'':'Stopped after '+calls.length+' request'+(calls.length===1?'':'s')+' · '+charges(calls)+'. Check OpenRouter activity.';
  showReport(JSON.stringify(trace,null,2),stopped);
}
function clearPreview(){
  const run=attempt;
  attempt=null;
  if(run){
    if(run.pending)router.cancelRequest();
    run.replies.length=0;
    run.task=null;
  }
  $('confirm').disabled=true;
  $('confirm').hidden=false;
  $('confirm').onclick=()=>{};
  $('confirm').onpointerdown=$('confirm').onpointercancel=null;
  $('provider').disabled=false;
  $('errorIssue').hidden=$('copyError').hidden=true;
  $('exact').open=false;
  for(const id of ['payload','requestSummary','step','purpose','sendStatus','charges'])text(id,'');
  text('confirm','Send to OpenRouter');
  text('sendTitle','Review request');
  text('back','Cancel');
}
function closePreview(){
  if(attempt?.calls.length)diagnostics(attempt,'cancelled');
  clearPreview();
  if($('send').open)$('send').close();
}
function stopAttempt(message,stage){
  const calls=attempt.calls;
  if(calls.length)diagnostics(attempt,stage);
  clearPreview();
  $('sendInfo').hidden=$('confirm').hidden=true;
  text('sendTitle','Request stopped');
  text('back','Close');
  text('sendStatus',message);
  $('sendTitle').focus();
  if(calls.length){
    text('charges',charges(calls));
    $('errorIssue').hidden=$('copyError').hidden=false;
  }
}
function requestChanged(){
  stopAttempt('Request changed. Close and review it again.','changed');
}
$('back').onclick=closePreview;
$('send').onclose=()=>{if(!$('send').open)closePreview()};
$('send').oncancel=e=>{e.preventDefault();closePreview()};
$('confirm').onkeydown=e=>{if(e.repeat&&['Enter',' '].includes(e.key))e.preventDefault()};
window.addEventListener('pagehide',()=>{
  closePreview();
  if($('login').open)$('login').close();
});

function finish(run,reply){
  const {input,model,calls}=run;
  const previous=input.previous?.map(name=>visible.find(item=>item.phrase===name));
  // Keep only assessed names for later local checks. Rejected writer drafts never enter render().
  imported=readReply(reply,input.original,true,run.staged);
  imported.drafts=run.drafts;
  earlier=previous||[];
  $('historyPanel').open=false;
  moreRequest=false;
  live=model+' · '+charges(calls);
  selected=null;
  const {rows,matchesOnly,passed,unique}=render();
  const counts={returned:reply.reviews.length,unreadable:imported.unreadable,
    incomplete:imported.incomplete,spellingFailures:rows.filter(d=>!d.m).length,
    phraseFailures:rows.filter(d=>!matches(d.phrase,input.locks,input.banned)).length,
    passed:passed.length,distinct:unique.length,poorFit:unique.filter(d=>d.faithful!==true&&!d.incomplete).length,
    ranked:matchesOnly.length,shown:Math.min(matchesOnly.length,5)};
  if(previous){
    counts.previous=previous.length;
    counts.repeats=unique.filter(d=>previous.some(p=>backronymFold(p.phrase)===backronymFold(d.phrase))).length;
    // In review mode keep the original pinned but show the fresh revision.
    selected=visible[0]?.i??null;
    render();
  }
  diagnostics(run,'checked',counts);
  clearPreview();
  $('send').close();
  $('word').scrollIntoView({block:'start'});
}
function current(run,task){
  if(run!==attempt||!$('send').open)return false;
  if(run.hash!==location.hash||run.model!==$('provider').value||task.body!==$('payload').textContent||
     !router.connected()||JSON.stringify(run.input)!==JSON.stringify(project())){
    requestChanged();
    return false;
  }
  return true;
}
async function approve(run,task,event){
  if(event?.detail>1||run.pending||run.task!==task||!task.body||!current(run,task))return;
  run.pending=true;
  $('confirm').disabled=$('provider').disabled=true;
  text('sendStatus','Waiting for OpenRouter. Keep this tab open…');
  run.startedAt=Date.now();
  const call={stage:'authorization'};
  if(run.staged)call.step=task.stage;
  run.calls.push(call);
  try{
    const {reply}=await router.submit(task.body,call);
    if(!current(run,task))return;
    call.elapsedMs=Date.now()-run.startedAt;
    run.pending=false;
    if(!run.staged)return finish(run,reply);
    run.replies.push(reply);
    const next=router.advance(run.model,run.input,run.replies);
    call.stage='checked';
    run.drafts=next.counts;
    if(next.stage==='done')return finish(run,next.reply);
    text('charges',charges(run.calls));
    showStep(run,next);
  }catch(e){
    if(run!==attempt||!$('send').open)return;
    if(e instanceof router.PreviewSizeError){
      call.stage='preview';
      run.drafts=e.counts;
    }
    stopAttempt(router.message(e)+' No automatic retry. Check OpenRouter activity before trying again.',call.stage);
    accountStatus();
  }
}
window.addEventListener('pageshow',accountStatus);
route();
accountStatus();
