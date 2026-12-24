"use strict";
const $ = id => document.getElementById(id);
const glyphs = {
  search:'<circle cx="10.5" cy="10.5" r="6.9"/><path d="m16 16 5 5"/>',
  moon:'<path d="M20.5 15a9 9 0 0 1-11.6-11.6A9 9 0 1 0 20.5 15Z"/>',
  sun:'<circle cx="12" cy="12" r="4.5"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18M8 14h1m3 0h1m3 0h1M8 17h1m3 0h1"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  history:'<path d="M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l3.5 2"/>',
  chev:'<path d="m9 6 6 6-6 6"/>', down:'<path d="m6 9 6 6 6-6"/>',
  arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
  filter:'<path d="M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11"/><circle cx="10" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  saved:'<path d="M6 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17l-6-4-6 4Z"/>',
  check:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  source:'<path d="M10 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5M14 3h7v7M21 3 10 14"/>',
  star:'<path fill="currentColor" stroke-width="1" d="m12 2 3 6.4 7 1-5 5 1.2 7-6.2-3.5L5.8 21 7 14.4l-5-5 7-1Z"/>',
  bulb:'<path d="M9.5 18h5m-4 3h3M9 15.5c0-2-4-3.7-4-7a7 7 0 0 1 14 0c0 3.3-4 5-4 7"/><path d="M9.5 9.5 12 12l2.5-2.5M12 12v3"/>',
  book:'<path d="M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M5 16a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2"/>',
  change:'<path d="M3 10a9 9 0 0 1 15-4l3 3m0-6v6h-6M21 14a9 9 0 0 1-15 4l-3-3m0 6v-6h6"/>',
  办公:'<rect x="3" y="6.5" width="18" height="14" rx="2.5"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2M3 11q9 4 18 0m-9 1v3"/>',
  写作:'<path d="m16 4 4 4M4 20l5-1L21 7a2 2 0 0 0 0-3l-1-1a2 2 0 0 0-3 0L5 15zM13 20h8"/>',
  编程:'<path d="m7 7-5 5 5 5m10 0 5-5-5-5m-3-3-4 16"/>',
  设计:'<path d="m5 5 11 3 3 8-3 3-8-3zM5 5l7 7m2 9 7-7"/><circle cx="13" cy="13" r="1.5"/>',
  副业:'<path d="M4 20V10m6 10V4m6 16v-7M3 20h18"/>',
  调研:'<path d="M6 18V4h13v8m-10-4h6m-6 4h3m8 9-3-3"/><circle cx="15" cy="16" r="3"/>'
};
function icon(name) {
  const shape = Object.hasOwn(glyphs,name) ? glyphs[name] : glyphs.book;
  return `<svg viewBox="0 0 24 24" aria-hidden="true" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none">${shape}</svg>`;
}
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safe = url => {try {const p = new URL(url); return p.protocol==='https:' ? esc(p.href) : '#'} catch {return '#'}};
const uniq = xs => [...new Set(xs)];
const format = (iso,opts) => new Intl.DateTimeFormat("zh-CN",{timeZone:"Asia/Shanghai",...opts}).format(new Date(iso));
const stamp = iso => format(iso,{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).replace('/','-');
const dayKey = (time=Date.now()) => new Date(+time + 8*3600000).toISOString().slice(0,10);
const dayText = iso => format(iso,{year:'numeric',month:'long',day:'numeric'})+'　'+format(iso,{weekday:'long'});
const shortDate = iso => iso.replace(/^(\d{4})-(\d\d)-(\d\d)$/,(_,y,m,d)=> (y===dayKey().slice(0,4)?'':y+'年')+Number(m)+'月'+Number(d)+'日');
function readLocal(k, fallback){
  try { return JSON.parse(localStorage.getItem('sg:'+location.pathname+':'+k)) ?? fallback } catch { return fallback }
}
let toastTimer;
function toast(text) {
  ($('dialog').open ? $('dialog') : document.body).append($('toast'));
  clearTimeout(toastTimer); $('toast').textContent=text; $('toast').hidden=false;
  toastTimer=setTimeout(()=>$('toast').hidden=true,2600);
}
function persist(k, value) {
  try { localStorage.setItem('sg:'+location.pathname+':'+k,JSON.stringify(value)); }
  catch { toast("浏览器存储不可用，本次更改仅在当前页面生效") }
}
const saved=new Map(readLocal("saved",[])), seen=new Set(readLocal("read",[]));
const descriptions={home:"精选动态", methods:"实战方法",changes:"变化速览",saved:"我的收藏"};
let latest, issue, statusData, library, tab='home', query='', quick='', limit=15, fullHistory=[], current=[], archiveLoading=false;
const byId = new Map();
const offline = window.__EDITION__;
async function json(file){
  if (offline && offline[file]) return offline[file];
  const res = await fetch('data/'+file, {cache:'no-store'});
  if(!res.ok) throw new Error("读取文件失败");
  return res.json();
}
function remember(list){ for(const item of list) byId.set(item.id,item); return list }
function distinct(list){const keys=new Set();return list.filter(i=>!keys.has(i.id) && keys.add(i.id))}
function theme() {
  const dark=document.documentElement.dataset.theme==='dark';
  $('theme').innerHTML=icon(dark?'sun':'moon'); $('theme').title=dark?'切换到浅色模式':'切换到深色模式';
}
function renderHero(){
  const attempt=statusData.attempts[0], archived=issue!==latest;
  const t=Date.now(), today=dayKey(t), nextStr=statusData.schedule||'08:00';
  let nextDate=Date.parse(today+'T'+nextStr+':00+08:00');
  if(nextDate<=t) nextDate+=86400000;
  const due=nextDate-86400000;
  $('date').textContent=dayText(issue.updatedAt);
  $('headline').textContent=archived?'历史简报':'AI 每日简报';
  $('last').innerHTML=icon('clock')+'上次更新 '+esc(stamp(issue.updatedAt));
  $('next').textContent=offline?'部署后每天 '+nextStr+' 更新':'下次预计 '+(dayKey(nextDate)===today?'今天 ':'明天 ')+nextStr;
  const late=Date.parse(attempt.checkedAt)<due-60000 && t>due+5400000;
  const warn=['error','partial'].includes(attempt.state)||(attempt.state==='initial'&&attempt.ok<attempt.total)||late;
  $('logBtn').classList.toggle("warn",warn);
  const note=$('notice');
  note.hidden=false;
  if(archived) note.innerHTML='正在阅读历史归档 <button data-action="latest">返回最新一期</button>';
  else if(attempt.state==='error') note.innerHTML=esc(attempt.message)+' <button data-action="logs">查看原因</button>';
  else if(late && !offline) note.innerHTML='本次更新尚未完成，仍显示上期内容。<button data-action="logs">查看日志</button>';
  else if(attempt.state==="quiet" || (attempt.state==="partial"&&!attempt.added)) note.innerHTML=esc(attempt.message);
  else note.hidden=true;
}
function actions(item){
  const id=esc(item.id), marked=seen.has(item.id), kept=saved.has(item.id);
  return `<div class="actions">
    ${item.url ? `<a class="link" href="${safe(item.url)}" target="_blank" rel="noopener noreferrer">查看原文 ${icon("source")}</a>` : `<button class="link" data-action="copy" data-id="${id}">${icon("copy")}复制提示词</button>`}
    <button data-id="${id}" data-action="read" aria-pressed="${marked}">${icon("check")}${marked?'已读':'标记已读'}</button>
    <button data-id="${id}" data-action="save" aria-pressed="${kept}">${icon("saved")}${kept?'已收藏':'收藏'}</button></div>`;
}
function logo(name){
  if(/Google|Gemini/.test(name))return '<b class="google" aria-hidden="true">G</b>';
  if(/OpenAI|ChatGPT/.test(name))return `<svg class="open" aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.6" fill="none">${Array.from({length:6},(_,i)=>`<path transform="rotate(${60*i} 12 12)" d="M8.5 14V7.5a5.4 5.4 0 0 1 10.55-1.6"/>`).join('')}</svg>`;
  return `<b class="abbr ${/DeepSeek/.test(name)?'blue':''}">${esc(name.slice(0,1))}</b>`;
}
function source(n){
  return `<span class="source" title="${esc(n.originalTitle||n.source)}">${logo(n.source)}${esc(n.source)}</span><time class="pub" title="${esc(n.published)}" datetime="${esc(n.published)}">${shortDate(esc(n.published))}</time>`;
}
function chipsFor(n){
  return `<span class="tags">${n.tags.map(t=>`<button data-action="tag" data-value="${esc(t)}">${esc(t)}</button>`).join('')}</span>`;
}
function newsCard(n) {
  return `<article class="card news ${seen.has(n.id)?'seen':''}">
    <div class="row">${source(n)}${chipsFor(n)}<span class="score" title="重要性 ${n.score} / 5" aria-label="重要性 ${n.score} 分，满分 5 分">${icon("star")}${n.score}<small>/5</small></span></div>
    <h3>${esc(n.title)}</h3><p class="summary">${esc(n.summary)}</p>
    <div class="benefit">${icon("bulb")}<span><strong>对我有什么用</strong>${esc(n.benefit)}</span></div>
    ${actions(n)}</article>`;
}
function tile(item){return `<span class="tile" data-cat="${esc(item.category)}">${icon(item.category)}</span>`}
function methodBody(item){
  return `<div class="methodbody">
    <p class="summary">${esc(item.problem)}</p>
    <h4>操作步骤</h4><ol>${item.steps.map(step=>`<li>${esc(step)}</li>`).join('')}</ol>
    <h4>提示词模板</h4><pre id="p-${esc(item.id)}">${esc(item.prompt)}</pre>
    <div class="small">适用工具与版本　${esc(item.tools.join('、'))}</div>
    <div class="small">模板更新于 ${esc(item.updated)}</div>
    ${actions(item)}</div>`;
}
function methodCard(n) {
  return `<article class="card method ${seen.has(n.id)?'seen':''}"><div class="row">${tile(n)}<b>${esc(n.category)}</b>${chipsFor(n)}${issue.methods.some(m=>m.id===n.id)?'<span class="featured">本期精选</span>':''}</div>
    <h3>${esc(n.title)}</h3>${methodBody(n)}</article>`;
}
function diff(item){
  return `<div class="comparison"><p><b>以前</b>${esc(item.before)}</p><p><b>现在</b>${esc(item.after)}</p></div>`;
}
function changeCard(n){
  return `<article class="card change ${seen.has(n.id)?'seen':''}"><div class="row">${source(n)}${chipsFor(n)}</div><h3>${esc(n.title)}</h3>${diff(n)}${actions(n)}</article>`;
}
function renderAside(){
  let html='';
  if(tab!=='methods'){
    html+=`<section class="panel">
      <div class="panelhead"><h2>${icon('book')}实战方法</h2><button class="more" data-tab="methods">全部 ${icon('chev')}</button></div>
      ${issue.methods.map(m=>`<button class="methodrow" data-id="${esc(m.id)}" data-action="method">${tile(m)}<span><small>${esc(m.category)}</small><b>${esc(m.title)}</b></span>${icon('chev')}</button>`).join('')}
    </section>`;
  }
  if(tab!=='changes'){
    html+=`<section class="panel">
      <div class="panelhead"><h2>${icon('change')}变化速览</h2><button class="more" data-tab="changes">全部 ${icon('chev')}</button></div>
      ${issue.changes.slice(0,2).map(m=>`<button class="changerow" data-id="${esc(m.id)}" data-action="change"><strong>${esc(m.title)}</strong>${diff(m)}</button>`).join('')||'<p class="small">本期没有可核实的替代方法。</p>'}
    </section>`;
  }
  if(tab!=='home'){
    html+=`<section class="panel"><div class="panelhead"><h2>${icon('calendar')}本期动态</h2></div>
    ${issue.news.slice(0,4).map(n=>`<button class="newsrow" data-action="news" data-id="${esc(n.id)}">${esc(n.title)}${icon('chev')}</button>`).join('')}</section>`;
  }
  html+=`<button class="archiveLink" data-action="history">${icon('history')}历史归档 <span>共 ${statusData.issues.length} 期</span>${icon('chev')}</button>`;
  $('aside').innerHTML=html;
}
function options(id, label, values) {
  const sel=$(id), was=sel.value;
  sel.innerHTML=[`<option value="">${label}</option>`,...values.map(x=>`<option value="${esc(x)}">${esc(x)}</option>`)].join('');
  if(values.includes(was)) sel.value=was;
}
function includesTag(n,v){return n.category===v||n.tags.includes(v)}
function homeList(){
  if(query) return distinct([...issue.news,...issue.methods,...issue.changes,...library,...latest.news,...latest.changes,...fullHistory]);
  if($("timeframe").value!=='0' && !query) return distinct([...issue.news,...latest.news,...fullHistory.filter(x=>x.summary)]);
  return issue.news;
}
function render(){
  if(!issue) return;
  document.querySelectorAll('nav button').forEach(btn=>{
    btn.classList.toggle('active',btn.dataset.tab===tab);
    if(btn.dataset.tab===tab)btn.setAttribute('aria-current','page');else btn.removeAttribute('aria-current');
  });
  let list=tab==='home'?homeList():tab==='methods'?distinct([...issue.methods,...library]):
    tab==='changes'?distinct([...issue.changes,...latest.changes,...fullHistory.filter(x=>x.before)]):[...saved.values()].reverse();
  remember([...issue.news,...issue.methods,...issue.changes,...list]);
  const cats=uniq(list.map(i=>i.category)), tags=uniq(list.flatMap(i=>i.tags));
  options('category','全部分类',cats); options('tag','全部标签',tags);
  const chips=tab==='methods'?cats:uniq(['模型','工具','编程','效率','设计','视频',...cats,...tags]).filter(t=>list.some(n=>includesTag(n,t))).slice(0,6);
  if(quick&&!chips.includes(quick)) quick='';
  $("chips").innerHTML=['',...chips].map(t=>`<button data-action="quick" data-value="${esc(t)}" aria-pressed="${quick===t}">${esc(t||'全部')}</button>`).join('');
  $("chips").hidden=list.length===0;
  const time=Number($('timeframe').value), cat=$('category').value, tag=$('tag').value;
  $('filterBtn').classList.toggle("highlight",!!(cat||tag||$('unread').checked||$('order').value!=='default'));
  const start=dayKey(Date.now()-(time-1)*86400000);
  const words=query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  current=list.filter(i=>{
    if(quick&&!includesTag(i,quick))return false;
    if((cat&&cat!==i.category)||(tag&&!i.tags.includes(tag)))return false;
    if($("unread").checked&&seen.has(i.id))return false;
    if(time && (i.published||i.updated)<start) return false;
    const haystack=Object.values(i).join(' ').toLowerCase();
    return words.every(w=>haystack.includes(w));
  });
  if($('order').value==='recent')current.sort((a,b)=>(b.published||b.updated).localeCompare(a.published||a.updated));
  if($('order').value==='score') current.sort((a,b)=>(b.score||0)-(a.score||0));
  $('listLabel').textContent=query?'搜索结果':descriptions[tab];
  $('total').textContent=current.length;
  $('cards').innerHTML=current.slice(0,limit).map(n=>n.summary?newsCard(n):n.prompt?methodCard(n):changeCard(n)).join('')
    || `<div class="empty">${icon(tab==='saved'?'saved':'search')}<h3>${tab==='saved'&&!saved.size?'还没有收藏':'没有匹配的内容'}</h3><p>${tab==='saved'&&!saved.size?'点击动态或方法下方的「收藏」，就能在这里找到它。':'可以换一个关键词，或清除当前筛选。'}</p><button class="link" data-action="reset">${tab==='saved'&&!saved.size?'浏览本期简报':'清除筛选'}</button></div>`;
  if(current.length>limit)$('cards').insertAdjacentHTML("beforeend",'<button class="load" data-action="more">加载更多</button>');
  if(archiveLoading)$('cards').insertAdjacentHTML("beforeend",'<p class="small">正在检索历史归档…</p>');
  renderAside();
}
function reset(){
  query=quick=$('search').value=$('category').value=$('tag').value='';
  $('timeframe').value='0'; $('unread').checked=false;$('order').value='default';limit=15;
}
function go(name){
  if(!issue)return;
  $('dialog').close(); tab=name; reset(); $('filters').hidden=true;
  $('filterBtn').setAttribute('aria-expanded','false');
  render(); window.scrollTo(0,0);
  if(tab==='changes')readHistory();
}
function modal(title,content){
  $('dialogTitle').textContent=title; $('dialogBody').innerHTML=content;
  if(!$('dialog').open)$('dialog').showModal();
  $('dialogBody').scrollTop=0;
}
function logs(){
  const a=statusData.attempts[0];
  modal("更新日志",`<div class="logintro"><b>${a.ok} / ${a.total} 个源正常</b>　${a.fetched} 条去重资料　${a.state==='initial'?'首期整理':a.candidates+' 条候选'}<p>${esc(a.message)}</p><span class="small">最近检查　${esc(stamp(a.checkedAt))} · 北京时间</span></div>
  <h4>信息源状态</h4>${statusData.sources.map(r=>`<div class="logline"><i class="dot ${r.status!=='ok'?'warn':''}"></i><a target="_blank" rel="noopener noreferrer" href="${safe(r.url)}">${esc(r.name)} ${icon("source")}</a><span>${r.status==='ok'&&r.count?r.count+' 条':esc(r.message)}</span></div>`).join('')}
  <p class="small">各源列出近 60 天内有日期和正文的条数，合并去重后再按关注领域和新鲜度筛选。编辑建议和评分仅供参考，请核对原文。</p>
  <h4>最近运行记录</h4>${statusData.attempts.map(r=>`<p class="logrecord"><b>${esc(stamp(r.checkedAt))}</b>　${esc(r.message)}</p>`).join('')}
  <p class="small">每天 ${esc(statusData.schedule)} 触发，生成和发布需要时间。收藏与已读仅保存在当前浏览器。</p>`);
}
function historyDialog(){
  modal("历史归档",`<p class="small">共 ${statusData.issues.length} 期 · 北京时间</p>${statusData.issues.map((a,i)=>`<button class="archiverow" data-action="issue" data-value="${i}">${icon('calendar')}${esc(dayText(a.at))} ${esc(stamp(a.at).slice(-5))} <span>${i===0?'最新 · ':''}${a.count} 条</span>${icon('chev')}</button>`).join('')}`)
}
const cache=new Map();
async function archiveAt(index){
  if(index===0)return latest;
  const name=statusData.issues[index].file;
  if(!/^\d{8}-\d{6}\.json$/.test(name))throw new Error("归档文件名异常");
  if(!cache.has(name))cache.set(name,await json("archive/"+name));
  return cache.get(name);
}
async function readHistory(){
  if(archiveLoading||!statusData)return;
  const todo=statusData.issues.map((r,i)=>i).filter(i=>i>0&&!cache.has(statusData.issues[i].file));
  if(statusData.issues.length<=1)return;
  archiveLoading=true;render();
  let missed=0;
  const load=async()=>{while(todo.length){try{await archiveAt(todo.shift())}catch{missed++}}};
  await Promise.all(Array.from({length:4},load));
  archiveLoading=false;
  fullHistory=statusData.issues.map(r=>cache.get(r.file)).filter(Boolean).flatMap(i=>[...i.news,...i.changes]);
  if(missed)toast("有 "+missed+" 期未加载，稍后可再试");
  render();
}
async function copyText(item){
  try {await navigator.clipboard.writeText(item.prompt);toast('已复制提示词');return} catch {}
  const input=document.createElement('textarea');
  input.value=item.prompt; input.style.cssText="position:fixed;left:-10000px;top:0";
  ($('dialog').open?$('dialogBody'):document.body).append(input);
  input.select();let ok=false;
  try{ok=document.execCommand('copy')}catch{}
  input.remove(); if(ok)toast("已复制提示词");
  else {
    const p=($('dialog').open?$('dialogBody'):$('cards')).querySelector('pre[id="p-'+CSS.escape(item.id)+'"]');
    if(p){const sel=window.getSelection();sel.removeAllRanges();const range=document.createRange();range.selectNodeContents(p);sel.addRange(range)}
    toast("请手动复制已选中的提示词");
  }
}
function detail(item) {
  if(item.prompt)modal(item.title,methodBody(item));
  else if(item.before)modal(item.title,`<div class="row">${source(item)}</div>${diff(item)}${actions(item)}`);
}
document.addEventListener('click',async e=>{
  const btn=e.target.closest('button'); if(!btn)return;
  const {action,id,value}=btn.dataset;
  if(btn.id==='theme'){
    const t=document.documentElement.dataset.theme==='dark'?'light':'dark';
    document.documentElement.dataset.theme=t;try{localStorage.setItem("sg:theme",t)}catch{}theme();return;
  }
  if(!issue)return;
  if(btn.dataset.tab)return go(btn.dataset.tab);
  const item=byId.get(id);
  if(btn.id==='archive'||action==='history')return historyDialog();
  if(btn.id==='filterBtn'){
    $('filters').hidden=!$('filters').hidden; btn.setAttribute('aria-expanded',String(!$('filters').hidden));return;
  }
  switch(action){
    case 'method': case 'change': return detail(item);
    case 'news':
      go('home');$('cards').children[issue.news.findIndex(n=>n.id===id)]?.scrollIntoView({block:"start"});return;
    case 'issue': case 'latest':
      try{issue=await archiveAt(Number(value||0));go("home");renderHero()}catch{toast("归档暂时不可用，请稍后再试")}
      return;
    case 'more':limit+=15;render();return;
    case 'close':return $('dialog').close();
    case 'logs':return logs();
    case 'reset':if(tab==='saved'&&!saved.size)return go("home");reset();break;
    case 'quick': quick=quick===value?'':value; $('category').value=$('tag').value='';break;
    case 'tag':
      quick=''; $('tag').value=$('tag').value===value?'':value;
      $('filters').hidden=false;$('filterBtn').setAttribute('aria-expanded','true');
      $('filters').scrollIntoView({block:'nearest'});break;
    case 'copy':return copyText(item);
    case 'read':case 'save':{
      if(action==='read'){
        seen.has(id)?seen.delete(id):seen.add(id);persist('read',[...seen]);
      }else{
        saved.has(id)?saved.delete(id):saved.set(id,item);
        persist('saved',[...saved]);
      }
      const inDialog=$('dialog').open;
      render();
      if(inDialog){
        const old=$('dialogBody').scrollTop;detail(item);$('dialogBody').scrollTop=old;
      }
      return;
    }
    default:return;
  }
  limit=15;render();
});
$('dialog').addEventListener('click',e=>{if(e.target===$('dialog')){
  const b=$('dialog').getBoundingClientRect();
  if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)$('dialog').close()
}});
$('search').addEventListener('input',e=>{
  if(!issue)return;
  const v=e.target.value;
  if(!query){reset();$('search').value=v}
  query=v.trim();limit=15;render();if(query&&tab==='home')readHistory();
});
for (const key of ['timeframe','category','tag','order','unread'])$(key).addEventListener('change',()=>{
  if(key==='category'||key==='tag')quick='';
  limit=15;render();if(key==='timeframe'&&tab==='home'&&$('timeframe').value!=='0')readHistory();
});
document.addEventListener('keydown',e=>{
  if(e.key==='/'&&!e.metaKey&&!e.ctrlKey&&!$('dialog').open&&!['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)){
    e.preventDefault();$('search').focus()
  }
});
document.querySelectorAll('[data-i]').forEach(el=>el.innerHTML=icon(el.dataset.i));
theme();
async function boot(){
  try{
    [latest,statusData,library]=await Promise.all(['latest.json','status.json','library.json'].map(json));
    if(statusData.issues[0]?.at!==latest.updatedAt)throw new Error("正在更新数据");
    issue=latest;
    $('search').placeholder="搜索资讯、方法…";
    renderHero();render();setInterval(renderHero,60000);
    if(!offline){
      const check=async()=>{
        if(document.hidden||$('dialog').open||issue!==latest)return;
        try {
          const fresh=await json('status.json');
          if(fresh.attempts[0].checkedAt!==statusData.attempts[0].checkedAt){
            const [edition,methods]=await Promise.all(['latest.json','library.json'].map(json));
            if(edition.updatedAt!==fresh.issues[0].at)return;
            statusData=fresh;latest=issue=edition;library=methods;
            renderHero();render();if(query||tab==='changes'||$('timeframe').value!=='0')readHistory();
          }
        }catch{}
      };
      setInterval(check,300000); document.addEventListener('visibilitychange',check);
    }
  }catch(e){
    $('cards').innerHTML='<div class="empty"><h3>简报暂时无法载入</h3><p>'+(location.protocol==='file:'?'请打开随附的离线预览，或按 README 启动本地网站。':'请检查网络，稍后重新加载。')+'</p><a class="link" href="">重新加载</a></div>';
    console.error(e)
  }
}
boot();
