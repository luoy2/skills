// Loaded only for a separate investigation. Keep original user observations intact.
const review = report.review;
const tickets = new Map(review.tickets.map(t=>[t.id,t]));
const filed = review.tickets.filter(t=>t.receipt).length;
for(const row of rows)row.review.receiptKey=tickets.get(row.review.proposal)?.receipt?.key;
const toolbar = el('section','review-nav');
const issues = el('section','review-issues');
issues.id='issues';
$('scope').after(toolbar);
document.querySelector('.sheet').after(issues);
document.querySelector('thead th:nth-child(2)').textContent='用户卡点与影响';
document.querySelector('thead th:nth-child(3)').textContent='调查结果';
$('search').placeholder='搜索卡点、调查或草案编号';
$('search').setAttribute('aria-label',$('search').placeholder);
for(const [label,value] of [['取证',review.run],['版本与环境',review.version],['原表 SHA-256',review.operator_sha256]]){
  $('definitions').append(el('dt','',label),el('dd','',value));
}
$('about').hidden=false;
const existing = new Set(rows.map(r=>r.review.existing).filter(Boolean));
const summary = [rows.length+' 条调查'];
if(existing.size)summary.push('关联 '+existing.size+' 张已有工单');
toolbar.append(el('span','',summary.join(' · ')));
if(tickets.size){
  const totals=[];
  if(filed)totals.push(filed+' 张已开票');
  if(filed<tickets.size)totals.push((tickets.size-filed)+' 张草案');
  const go = el('a','',totals.join(' · ')+' ↓');
  go.href='#issues';toolbar.append(go);
  issues.append(el('h2','','工单与验收条件'));
}

function remote(label,url){
  const a=el('a','',label+' ↗');
  a.href=url;a.rel='noreferrer noopener';a.target='_blank';
  return a;
}

function decorateReview(tr,row){
  const note=row.review;
  const cell=tr.querySelector('.effect');
  tr.querySelector('.headline').append(el('p','consequence',row.impact));
  cell.replaceChildren(el('b','diagnosis','调查　'),note.analysis);
  const details=el('details','evidence');
  details.append(el('summary','','复现与证据'));
  for(const [name,value] of [['复现',note.reproduction],['证据',note.evidence],['边界',note.limits]]){
    const p=el('p','');p.append(el('b','',name+'　'),value);details.append(p);
  }
  cell.append(details);
  if(note.proposal){
    const t=tickets.get(note.proposal);
    const a=el('a','proposal',t.id+' · '+(t.receipt?t.receipt.key:'草案')+' ↓');
    a.href='#ticket-'+t.id;
    a.onclick=()=>{$('ticket-'+t.id).open=true;discard(false)};
    cell.append(a);
  }else if(note.existing){
    const id=new URL(note.existing).pathname.split('/').filter(Boolean).pop();
    const suffix=/^[0-9]+$/.test(id)?' #'+id:(/^[A-Za-z]+-\d+$/.test(id)?' '+id:'');
    cell.append(remote('已有工单'+suffix,note.existing));
  }
  else cell.append(el('p','consequence','不另开票　'+note.no_issue));
}

function jumpToRow(num){
  $('area').value='';$('who').value='';$('search').value='';filter='all';render();
  openRow(displayed.findIndex(r=>r.num===num));
}

for(const t of tickets.values()){
  const d=el('details','ticket'),sum=el('summary','');
  d.id='ticket-'+t.id;
  sum.append(el('b','',t.id),el('span','',t.title),el('small','',t.receipt?t.receipt.key:'草案'));
  const nav=el('div','case-actions');
  if(t.receipt)nav.append(remote('已开票 · '+t.receipt.key,t.receipt.url));
  for(const num of t.rows){
    const b=el('button','','原表 '+tw(num));
    b.title=rows[num-1].headline;b.prepend(icon('play'));
    b.onclick=()=>jumpToRow(num);nav.append(b);
  }
  const copy=el('button','','复制正文'),save=el('a','','下载 Markdown');
  const manual=el('textarea','');manual.readOnly=true;manual.hidden=true;
  manual.setAttribute('aria-label',t.id+' 正文');manual.value=t.body;
  copy.onclick=async()=>{
    try{await navigator.clipboard.writeText(t.body);copy.textContent='已复制'}
    catch(_){manual.hidden=false;manual.focus();manual.select();copy.textContent='已选中，请复制'}
    setTimeout(()=>{copy.textContent='复制正文'},2500);
  };
  save.download=t.id+'.md';
  save.href=URL.createObjectURL(new Blob([t.body+'\n'],{type:'text/markdown;charset=utf-8'}));
  nav.append(copy,save);
  const body=el('div','issue-body');
  const source=el('details','provenance');
  source.append(el('summary','','问题来源与逐条证据'));
  const lines=t.body.split('\n');
  for(const [target,section] of [[body,lines.slice(t.source_lines)],[source,lines.slice(0,t.source_lines)]]){
    for(const line of section){
      if(!line||line==='## 问题来源')continue;
      if(line.startsWith('## '))target.append(el('h3','',line.slice(3)));
      else if(line.startsWith('### '))target.append(el('h4','',line.slice(4)));
      else if(line.startsWith('试用表 SHA-256'))target.append(el('code','',line.replaceAll('`','')));
      else target.append(el('p','',line.replace(/^- \[ \] /,'□ ')));
    }
  }
  body.append(source);
  d.append(sum,nav,manual,body);issues.append(d);
}
function openTicketLink(){
  const target=$(location.hash.slice(1));
  if(target?.classList.contains('ticket')){target.open=true;target.scrollIntoView()}
}
window.addEventListener('hashchange',openTicketLink);
if(location.hash)requestAnimationFrame(openTicketLink);
