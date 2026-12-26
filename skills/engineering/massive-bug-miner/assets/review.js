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
document.querySelector('thead th:nth-child(2)').textContent=say('finding_effect');
document.querySelector('thead th:nth-child(3)').textContent=say('result');
$('search').placeholder=say('search_review');
$('search').setAttribute('aria-label',$('search').placeholder);
for(const [label,value] of [[say('run'),review.run],[say('version'),review.version],[say('table_sha_short'),review.operator_sha256]]){
  $('definitions').append(el('dt','',label),el('dd','',value));
}
$('about').hidden=false;
const existing = new Set(rows.map(r=>r.review.existing).filter(Boolean));
const summary = [say('investigated',{n:rows.length})];
if(existing.size)summary.push(say('linked',{n:existing.size}));
toolbar.append(el('span','',summary.join(' · ')));
if(tickets.size){
  const totals=[];
  if(filed)totals.push(say('opened_count',{n:filed}));
  if(filed<tickets.size)totals.push(say('draft_count',{n:tickets.size-filed}));
  const go = el('a','',totals.join(' · ')+' ↓');
  go.href='#issues';toolbar.append(go);
  issues.append(el('h2','',say('tickets')));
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
  cell.replaceChildren(el('b','diagnosis',say('found')+say('between')),note.analysis);
  const details=el('details','evidence');
  details.append(el('summary','',say('how_checked')));
  for(const [name,value] of [[say('reproduction'),note.reproduction],[say('evidence'),note.evidence],[say('limits'),note.limits]]){
    const p=el('p','');p.append(el('b','',name+say('between')),value);details.append(p);
  }
  cell.append(details);
  if(note.proposal){
    const t=tickets.get(note.proposal);
    const a=el('a','proposal',t.id+' · '+(t.receipt?t.receipt.key:say('draft'))+' ↓');
    a.href='#ticket-'+t.id;
    a.onclick=()=>{$('ticket-'+t.id).open=true;discard(false)};
    cell.append(a);
  }else if(note.existing){
    const id=new URL(note.existing).pathname.split('/').filter(Boolean).pop();
    const suffix=/^[0-9]+$/.test(id)?' #'+id:(/^[A-Za-z]+-\d+$/.test(id)?' '+id:'');
    cell.append(remote(say('existing')+suffix,note.existing));
  }
  else cell.append(el('p','consequence',say('no_ticket')+say('between')+note.no_issue));
}

function jumpToRow(num){
  $('area').value='';$('who').value='';$('search').value='';filter='all';render();
  openRow(displayed.findIndex(r=>r.num===num));
}

for(const t of tickets.values()){
  const d=el('details','ticket'),sum=el('summary','');
  d.id='ticket-'+t.id;
  sum.append(el('b','',t.id),el('span','',t.title),el('small','',t.receipt?t.receipt.key:say('draft')));
  const nav=el('div','case-actions');
  if(t.receipt)nav.append(remote(say('opened')+' · '+t.receipt.key,t.receipt.url));
  for(const num of t.rows){
    const b=el('button','',say('table_row',{n:tw(num)}));
    b.title=rows[num-1].headline;b.prepend(icon('play'));
    b.onclick=()=>jumpToRow(num);nav.append(b);
  }
  const copy=el('button','',say('copy')),save=el('a','',say('download'));
  const manual=el('textarea','');manual.readOnly=true;manual.hidden=true;
  manual.setAttribute('aria-label',say('body_of',{id:t.id}));manual.value=t.body;
  copy.onclick=async()=>{
    try{await navigator.clipboard.writeText(t.body);copy.textContent=say('copied')}
    catch(_){manual.hidden=false;manual.focus();manual.select();copy.textContent=say('copy_selected')}
    setTimeout(()=>{copy.textContent=say('copy')},2500);
  };
  save.download=t.id+'.md';
  save.href=URL.createObjectURL(new Blob([t.body+'\n'],{type:'text/markdown;charset=utf-8'}));
  nav.append(copy,save);
  const body=el('div','issue-body');
  const source=el('details','provenance');
  source.append(el('summary','',say('provenance')));
  const lines=t.body.split('\n');
  for(const [target,section] of [[body,lines.slice(t.source_lines)],[source,lines.slice(0,t.source_lines)]]){
    for(const line of section){
      if(!line||line==='## '+say('ticket_source'))continue;
      if(line.startsWith('## '))target.append(el('h3','',line.slice(3)));
      else if(line.startsWith('### '))target.append(el('h4','',line.slice(4)));
      else if(line.startsWith(say('table_sha')))target.append(el('code','',line.replaceAll('`','')));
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
