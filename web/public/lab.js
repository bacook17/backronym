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
let reviewing=false, live='', busy=false, preview=null;
function currentOriginal(){
  return reviewing ? $('original').value.trim().replace(/\s+/g,' ') : '';
}
function showHelp(r,rows,ranked,manual){
  $('briefTip').hidden=!r.description||r.description.split(/\s+/).length>=7;
  $('relax').hidden=true;
  $('guidance').hidden=!!ranked.length||(!rows.length&&!imported);
  if($('guidance').hidden)return;
  const question=imported?.question||'';
  let message='';
  if(!question){
    if(rows.length&&rows.every(d=>d.problems.length))message='Try a different spelling limit or change a phrase in Advanced options.';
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
  resetEarlier();
  live='';$('advanced').open=false;
  text('report','');$('diagnostics').hidden=true;$('diagnostics').open=false;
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
  if(busy)return;
  const next=location.hash==='#review';
  if(started&&next===reviewing)return;
  if(started){
    const fields=Object.fromEntries(fieldIds.map(id=>[id,$(id).value]));
    sessions.set(reviewing,{fields,base,imported,live,selected,earlier,report:$('report').textContent});
  }
  started=true;
  reviewing=next;
  for(let id of ['bridge','login','send'])if($(id).open)$(id).close();
  preview=null;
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
    showReport(saved.report);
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
function review(item){
  if(typeof item?.phrase!=='string'||!item.phrase.trim()||Array.from(item.phrase).length>256)return null;
  const phrase=item.phrase.trim().replace(/\s+/g,' ');
  const {faithful,precision,clarity,flair}=item;
  const reason=typeof item.reason==='string'?item.reason.trim().slice(0,500):'';
  const valid=[precision,clarity,flair].every((v,i)=>Number.isInteger(v)&&v>=0&&v<=(i===2?2:4));
  if(![true,false,null].includes(faithful)||!reason||(faithful===true&&!valid))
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

function readReply(reply,original,fromRouter){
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
  const reviews=reply.reviews.map(review).filter(Boolean);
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
function showReport(report){
  text('report',report||'');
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
  const r=request(),original=currentOriginal();
  function problem(id,message){
    if(['locks','banned'].includes(id))$('advanced').open=true;
    const el=$(id);
    el.setCustomValidity(message);el.reportValidity();el.setCustomValidity('');
    return null;
  }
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
  text('notice',ready?'You’ll review the request before sending.':'Connect your OpenRouter account to run a model.');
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
$('disconnect').onclick=()=>{router.disconnect();accountStatus();$('login').close()};
for(const [id,label] of router.models)$('provider').add(new Option(label,id));
function refreshPreview(){
  $('errorIssue').hidden=$('copyError').hidden=true;preview=null;$('confirm').disabled=true;text('payload','Choose a model to see the full request.');text('sendStatus','');
  const input=project(), model=$('provider').value;
  text('rates','');
  if(router.rates.has(model)){
    const [inRate,outRate]=router.rates.get(model);
    text('rates','Listed rates per million tokens on '+router.ratesDate+' · $'+inRate+' input / $'+outRate+' output. Rates can change.');
  }
  if(!input||!model)return;
  try{
    const body=router.payload(model,input);
    preview={body,model,input};
    text('payload',body);
    $('confirm').disabled=false;
  }catch(e){text('sendStatus',router.message(e))}
}
function openPreview(){
  const input=project();
  if(!input)return;
  text('requestSummary',[input.target,input.description,input.original||'', $('summary').textContent,
    input.previous?'Style reference and titles to avoid repeating:\n'+input.previous.join('\n'):''].filter(Boolean).join('\n'));
  refreshPreview();
  $('send').showModal();
}
$('provider').onchange=refreshPreview;
function startRequest(more){
  if(busy)return;
  moreRequest=more;
  if(!project())return;
  if(router.connected())openPreview();else login(true);
}
$('action').onclick=()=>startRequest(false);
$('more').onclick=()=>startRequest(true);
$('send').onclose=()=>{preview=null;text('payload','');text('requestSummary','')};
$('send').oncancel=e=>{if(busy)e.preventDefault()};
$('confirm').onclick=async()=>{
  if(busy||!preview||!$('send').open)return;
  const {model,body,input}=preview;
  preview=null;
  $('confirm').disabled=true;
  const now=project();
  if(!now||model!==$('provider').value||JSON.stringify(input)!==JSON.stringify(now)){
    text('sendStatus','Request changed. Cancel and review it again.');return;
  }
  const previous=input.previous?.map(name=>visible.find(item=>item.phrase===name));
  busy=true;
  $('provider').disabled=$('back').disabled=true;
  text('sendStatus','Waiting for OpenRouter. Keep this tab open…');
  const startedAt=Date.now();
  const trace={version:4,model,task:input.original?'review':'generate',targetLetters:input.target.length,
    words:input.description.split(/\s+/).length,locks:input.locks.length,bans:input.banned.length,
    internalLimit:input.max_internal,stage:'authorization'};
  try{
    const {reply,cost}=await router.submit(body,trace);
    imported=readReply(reply,input.original,true);
    earlier=previous||[];
    $('historyPanel').open=false;
    moreRequest=false;
    if(previous)trace.previous=previous.length;
    live=model+(Number.isFinite(cost)?' · $'+cost.toFixed(5):'');
    selected=null;
    const {rows,matchesOnly,passed,unique}=render();
    if(previous){
      trace.repeats=unique.filter(d=>previous.some(p=>backronymFold(p.phrase)===backronymFold(d.phrase))).length;
      // In review mode keep the original pinned but show the fresh revision.
      selected=visible[0]?.i??null;
      render();
    }
    Object.assign(trace,{stage:'checked',returned:reply.reviews.length,unreadable:imported.unreadable,
      incomplete:imported.incomplete,spellingFailures:rows.filter(d=>!d.m).length,
      phraseFailures:rows.filter(d=>!matches(d.phrase,input.locks,input.banned)).length,
      passed:passed.length,distinct:unique.length,poorFit:unique.filter(d=>d.faithful!==true&&!d.incomplete).length,
      ranked:matchesOnly.length,shown:Math.min(matchesOnly.length,5)});
    $('send').close();
    $('word').scrollIntoView({block:'center'});
  }catch(e){
    $('errorIssue').hidden=$('copyError').hidden=false;
    text('sendStatus',router.message(e)+' No automatic retry. Check OpenRouter activity before trying again.');
  }finally{
    trace.elapsedMs=Date.now()-startedAt;
    showReport(JSON.stringify(trace,null,2));
    busy=false;
    $('provider').disabled=$('back').disabled=false;
    accountStatus();
    route();
  }
};
window.addEventListener('pageshow',accountStatus);
route();
accountStatus();
