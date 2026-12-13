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
  let m=align(r.target,d.phrase,r.max_internal), problems=[];
  if(!m) problems.push('Spelling fails under these rules');
  for(const l of r.locks) if(!matches(d.phrase,[l])) problems.push('Missing “'+l+'”');
  for(const b of r.banned) if(!matches(d.phrase,[],[b])) problems.push('Excluded “'+b+'”');
  let scale=5*r.target.length;
  let spelling=m?round(100*scale/(scale+m.cost)):null;
  let name=d.faithful===true?10*(d.precision+d.clarity+d.flair):null;
  let w=Number($('weight').value);
  let overall=name!==null&&!problems.length?round(((100-w)*spelling+w*name)/100):null;
  return {...d,m,spelling,name,overall,problems};
}
function mark(parent,d){
  parent.replaceChildren();
  Array.from(d.phrase).forEach((c,i)=>{if(d.m?.positions.includes(i))add(parent,'strong',c);else parent.append(c)});
}
function info(d){
  let parts=[...d.problems];
  if(d.m) parts.push('Spelling '+d.spelling+'/100',d.m.internal+' internal letter'+(d.m.internal===1?'':'s'));
  if(d.duplicate)parts.push('Repeat');
  if(d.name!==null)parts.push('Name '+d.name+'/100');
  if(d.overall!==null)parts.push('Overall '+d.overall+'/100');
  if(d.faithful===false)parts.push('Science conflict');
  if(d.incomplete)parts.push('Incomplete model review');
  else if(d.faithful===null)parts.push('Needs confirmation');
  return parts.join(' · ');
}
let base=null, imported=null, selected=null, showAll=false, active='';
let reviewing=false, live='', busy=false, preview=null;
function currentOriginal(){
  return reviewing ? $('original').value.trim().replace(/\s+/g,' ') : '';
}
function showHelp(r,rows,ranked,manual){
  const diagnostics=imported?.issues||[];
  const question=imported?.question||'';
  const quantity=rows.length;
  let message='';
  $('relax').hidden=true;
  const sparse=r.description.length>0&&r.description.split(/\s+/).length<7;
  $('briefTip').hidden=!sparse;
  const tentative=rows.filter(d=>!d.problems.length&&d.faithful===null&&!d.incomplete);
  if(!ranked.length&&(quantity||imported)){
    if(!quantity){
      message=diagnostics.length?'The reply had no usable new titles.':manual?'The model offered no revisions.':'The model returned no titles.';
    }else if(tentative.length){
      message='Some titles spell the target but depend on assumptions. Check the reasons below before using one.';
    }else if(rows.every(d=>d.problems.length)){
      message='No draft passed the spelling and phrase checks.';
    }else{
      message='No new title passed review. See the reasons beside each draft.';
    }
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
        showAll=false;render();
      };
      break;
    }
    if(!question&&!quantity)message+=' Add the object, measurement or method, or relax a phrase constraint.';
  }
  text('explain',[message,...diagnostics].filter(Boolean).join(' '));
  text('question',question?'From the model · '+question:'');
  $('editBrief').hidden=!question&&!!ranked.length;
  $('guidance').hidden=!message&&!question&&!diagnostics.length;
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
  text('heading',live?'OpenRouter results':imported===beam.assessment?'Scored revisions':imported?'Assistant reply':using?'Model drafts':'Your drafts');
  text('origin',live?live+' · Check the model’s scientific judgment.':using?'Recorded first reply for '+base.target+'. Edits recheck the same drafts. Science is unreviewed.':imported===beam.assessment?'Recorded assistant review. Select a revision to compare it with the original.':imported?'Imported ratings reflect the assistant’s judgment. Confirm the science yourself.':reviewing?'Enter your existing expansion to check spelling. Run a review to score the name and get revisions.':'Use an example to explore recorded drafts or generate new names with your account.');
  let seen=new Set(), rows=raw.map((draft,i)=>{
    const d=score(draft,r),key=backronymFold(d.phrase);
    if(!d.problems.length){d.duplicate=seen.has(key);seen.add(key)}
    return {...d,i};
  });
  const passed=rows.filter(d=>!d.problems.length), unique=passed.filter(d=>!d.duplicate);
  const matchesOnly=unique.filter(d=>d.faithful!==false&&d.faithful!==null&&
    (!original||backronymFold(original)!==backronymFold(d.phrase)));
  matchesOnly.sort((a,b)=>(b.overall??b.spelling)-(a.overall??a.spelling));
  const tentative=unique.filter(d=>d.faithful===null&&!d.incomplete&&
    (!original||backronymFold(original)!==backronymFold(d.phrase)));
  const fallback=!matchesOnly.length&&rows.length>0&&!!imported;
  const list=showAll||fallback?rows:matchesOnly;
  let manual=original?score(imported?.original||{phrase:original},r):null;
  const d=selected===-1&&manual?manual:rows.find(x=>x.i===selected)||manual||matchesOnly[0]||(showAll?rows[0]:null);
  const precise=matchesOnly.filter(item=>item.name!==null)
    .sort((a,b)=>b.precision-a.precision)[0];
  $('specific').hidden=!precise||precise===d||precise.precision<=matchesOnly[0].precision;
  $('specific').onclick=()=>{
    if(!precise)return;
    selected=precise.i;render();
    $('word').scrollIntoView({block:'center'});
  };
  active=d?.phrase||'';
  $('improve').hidden=reviewing||!active;
  text('word',r.target||'Your acronym');
  $('adjust').hidden=!imported;
  text('source',d===manual&&d?'Existing expansion':live?'OpenRouter draft':imported===beam.assessment?'Recorded revision':imported?'Imported draft':using?'Recorded draft':'Live spelling check');
  showHelp(r,rows,matchesOnly,manual);
  if(d){mark($('expansion'),d);text('detail',info(d)+(d.reason?' — '+d.reason:''))}
  else if(imported||raw.length){
    text('expansion',raw.length?'No confirmed matches':imported?.issues?.length?'No readable titles':'No titles returned');
    text('detail',raw.length?'Review the drafts and their checks below.':'Try adding detail about the science before sending another request.');
  }else{
    text('expansion',reviewing?'Check the name you have.':'Find a name that fits.');
    text('detail',reviewing?'Enter the full name to see its spelling score.':'Enter a project brief or choose an example to get started.');
  }
  $('counts').replaceChildren();
  if(raw.length){
    for(let s of [passed.length+'/'+rows.length+' passed validation ('+Math.round(100*passed.length/rows.length)+'%)',rows.length-passed.length+' failed',passed.length-unique.length+' repeats',unique.length+' distinct'])add($('counts'),'span',s)
  }
  if(imported&&rows.length)add($('counts'),'span',matchesOnly.length+' ranked');
  $('filters').hidden=!rows.length&&!manual;
  $('eligible').hidden=$('all').hidden=fallback||!rows.length;
  $('eligible').setAttribute('aria-pressed',!showAll);$('all').setAttribute('aria-pressed',showAll);
  $('copy').disabled=!active;
  $('rows').replaceChildren();
  function row(item,i){
    const b=add($('rows'),'button','');mark(b,item);
    add(b,'small',(i===-1?'Your original · ':'')+info(item));
    if(item.name!==null)add(b,'small','Precision '+item.precision+'/4 · Clarity '+item.clarity+'/4 · Flair '+item.flair+'/2');
    if(item.reason&&(fallback||showAll||item.faithful!==true))add(b,'small',item.reason).className='reason';
    b.setAttribute('aria-pressed',item===d);
    b.onclick=()=>{selected=i;render();$('rows').querySelector('[aria-pressed=true]')?.focus({preventScroll:true})};
  }
  if(manual)row(manual,-1);
  if(fallback)add($('rows'),'h3','Unranked drafts');
  list.forEach(item=>row(item,item.i));
  if(!fallback&&!showAll&&tentative.length){
    add($('rows'),'h3','Needs your confirmation');
    tentative.forEach(item=>row(item,item.i));
  }
  if(!list.length&&rows.length)add($('rows'),'p','Open All drafts to inspect individual checks.');
  if(!rows.length&&!manual&&!imported)add($('rows'),'p','No drafts yet.');
  return {rows,matchesOnly,passed,unique};
}
function load(c){
  live='';$('advanced').open=false;
  text('report','');$('diagnostics').hidden=true;$('diagnostics').open=false;
  base=c;imported=c?.assessment||null;selected=null;showAll=false;
  $('case').value=c?.target||'';
  $('model').value='astra';
  for(const id of ['target','locks','banned','brief','original']){
    const v=c?.[id==='brief'?'description':id];$(id).value=Array.isArray(v)?v.join(', '):v||'';
  }
  $('weight').value=60;text('weightLabel','60%');
  $('budget').value=c?c.max_internal??'':1;
  render();
}
const sessions = new Map();
let started=false, transfer=null;
const fieldIds=['brief','target','locks','banned','budget','original','case','model','weight'];
function route(){
  if(busy)return;
  const next=location.hash==='#review';
  if(started&&next===reviewing)return;
  if(started){
    const fields=Object.fromEntries(fieldIds.map(id=>[id,$(id).value]));
    sessions.set(reviewing,{fields,base,imported,live,selected,showAll,report:$('report').textContent});
  }
  started=true;
  reviewing=next;
  for(let id of ['bridge','login','send'])if($(id).open)$(id).close();
  preview=null;
  $('generate').setAttribute('aria-current',reviewing?'false':'page');
  $('revise').setAttribute('aria-current',reviewing?'page':'false');
  $('originalRow').hidden=!reviewing;
  $('original').required=reviewing;
  text('subtitle',reviewing?'Check an existing name and explore better wording.':'Choose an acronym and describe the science.');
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
    ({base,imported,live,selected,showAll}=saved);
    showReport(saved.report);
    text('weightLabel',$('weight').value+'%');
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
    if(id==='brief'||id==='target'){base=null;$('case').value=''}
    if(imported&&['brief','target','original'].includes(id)){imported=null;live='';base=null;$('case').value=''}
    selected=null;render()
  }
}
$('all').onclick=()=>{showAll=true;selected=null;render()};
$('eligible').onclick=()=>{showAll=false;selected=null;render()};
$('how').onclick=$('read').onclick=()=>$('guide').showModal();
async function copy(id,value){
  let before=$(id).textContent;
  try{await navigator.clipboard.writeText(value);text(id,'Copied')}
  catch{if(id==='clip')$('prompt').select();text(id,'Copy manually')}
  setTimeout(()=>text(id,before),1600)
}
$('copy').onclick=()=>copy('copy',active);$('clip').onclick=()=>copy('clip',$('prompt').value);
$('ask').onclick=()=>{
  const r=project();
  if(!r)return;
  const original=r.original||'';
  $('prompt').value=router.instructions(r)+' Return only JSON '+JSON.stringify({
    question:'',reviews:[{phrase:'...',faithful:true,precision:4,clarity:4,flair:1,reason:'...'}],
    ...(original?{original:{phrase:original,faithful:null,precision:0,clarity:0,flair:0,reason:'...'}}:{})
  })+'\nProject data: '+JSON.stringify({...r,original});
  $('reply').value='';text('error','');$('bridge').showModal()
};
$('weight').oninput=()=>{text('weightLabel',$('weight').value+'%');render()};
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
    showReport('');
    live='';
    selected=null;showAll=false;render();$('bridge').close();$('word').scrollIntoView({block:'center'})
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
    if(draft.incomplete)issues.push('The original did not receive a complete assessment.');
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
function project(){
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
  return original?{...r,original}:r;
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
    text('rates','Listed rates per million tokens on Dec 13, 2026 · $'+inRate+' input / $'+outRate+' output. Rates can change.');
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
  text('requestSummary',[input.target,input.description,input.original||'', $('summary').textContent].filter(Boolean).join('\n'));
  refreshPreview();
  $('send').showModal();
}
$('provider').onchange=refreshPreview;
$('action').onclick=()=>{
  if(!project()||busy)return;
  if(router.connected())openPreview();else login(true);
};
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
  busy=true;
  $('provider').disabled=$('back').disabled=true;
  text('sendStatus','Waiting for OpenRouter. Keep this tab open…');
  const startedAt=Date.now();
  const trace={version:3,model,task:input.original?'review':'generate',targetLetters:input.target.length,
    words:input.description.split(/\s+/).length,locks:input.locks.length,bans:input.banned.length,
    internalLimit:input.max_internal,stage:'authorization'};
  try{
    const {reply,cost}=await router.submit(body,trace);
    imported=readReply(reply,input.original,true);
    live=model+(Number.isFinite(cost)?' · $'+cost.toFixed(5):'');
    selected=null;showAll=false;
    const {rows,matchesOnly,passed,unique}=render();
    Object.assign(trace,{stage:'checked',returned:reply.reviews.length,unreadable:imported.unreadable,
      incomplete:imported.incomplete,spellingFailures:rows.filter(d=>!d.m).length,
      phraseFailures:rows.filter(d=>!matches(d.phrase,input.locks,input.banned)).length,
      passed:passed.length,distinct:unique.length,unconfirmed:unique.filter(d=>d.faithful===null&&!d.incomplete).length,
      scienceConflicts:unique.filter(d=>d.faithful===false).length,ranked:matchesOnly.length});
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
