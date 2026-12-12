'use strict';
const rows=window.HOTELS;
const months=[...new Set(rows.map(r=>r.m))].sort();
const el=id=>document.getElementById(id);
const safe=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=(m,offset=0,short=false)=>{const [y,k]=m.split('-').map(Number);return new Date(Date.UTC(y,k-1+offset,1)).toLocaleDateString('en-US',{timeZone:'UTC',month:short?'short':'long',year:'numeric'});};
const pct=(a,b)=>b?(100*a/b).toFixed(1)+'%':'—';
const diff=x=>(x>0?'+':'')+x.toFixed(1)+' pp';
const title={wifi:'Wi-Fi',maintenance:'Maintenance',room_comfort:'Room comfort',cleanliness:'Cleanliness',location_access:'Location & access',food:'Food & breakfast',noise:'Noise',other:'Other issues',staff_service:'Staff service'};
const checks={wifi:'Ask reception to check the Wi-Fi terms guests were quoted, then test access in the rooms mentioned.',maintenance:'Ask engineering to compare the reported faults with the maintenance log and check whether repairs were verified.',room_comfort:'Ask the rooms manager to inspect the conditions guests described and compare them with the room specifications.',cleanliness:'Ask housekeeping to inspect the conditions mentioned and check the room-release records.',location_access:'Review the arrival instructions and accessibility information against the difficulties guests described.',food:'Ask the food and beverage manager to review the service periods and specific complaints in the excerpts.',noise:'Check the reported areas and times against maintenance, event and night-shift records.',other:'Contact the duty manager to establish what happened in the cited reviews.',staff_service:'Review the reported interaction with the shift lead and agree on one service check.'};
const state={m:months.at(-1),id:null,topic:null};
const params=new URLSearchParams(location.search);
if(months.includes(params.get('month'))) state.m=params.get('month');
state.id=params.get('hotel');
state.topic=params.get('issue');
el('month').innerHTML=[...months].reverse().map(m=>'<option value="'+m+'">'+fmt(m)+(m===months.at(-1)?' · latest':'')+'</option>').join('');
el('month').value=state.m;
const badge=r=>'<span class="pill '+r.toLowerCase().split(' ')[0]+'">'+safe(r)+'</span>';
function peerCases(property, topic) {
 if (!topic || topic==='other') return [];
 const candidates=[];
 for (const peer of rows) {
  if (peer.id===property.id || peer.m>property.m || !peer.peer_comparable) continue;
  const issue=peer.topics.find(item=>item.t===topic);
  if (!issue || issue.prior_n<3 || issue.n>=issue.prior_n) continue;
  const drop=100*(issue.prior_n/issue.prior_total-issue.n/issue.total);
  if (drop>=2) candidates.push({peer,issue,drop});
 }
 candidates.sort((a,b)=>b.drop-a.drop||b.peer.m.localeCompare(a.peer.m)||a.peer.name.localeCompare(b.peer.name));
 const peers=new Map();
 for (const c of candidates) if (!peers.has(c.peer.id)) peers.set(c.peer.id,c);
 return [...peers.values()].slice(0,3);
}
function peerSection(property, topic) {
 if (!topic) return '';
 const cases=peerCases(property,topic);
 const heading='<section class="peer-section" aria-labelledby="peer-title"><h3 id="peer-title">Hotels to contact about '+safe(title[topic].toLowerCase())+'</h3>';
 if (!cases.length) return heading+'<p class="sub">No comparable improvement cases in this dataset by '+fmt(property.m)+'. Ask your regional operations team for a property with relevant experience.</p></section>';
 const cards=cases.map(({peer,issue,drop})=>{
  const earlier=fmt(peer.m,-5,true)+' – '+fmt(peer.m,-3,true);
  const later=fmt(peer.m,-2,true)+' – '+fmt(peer.m,0,true);
  const link='?'+new URLSearchParams({month:peer.m,hotel:peer.id,issue:topic});
  return '<li class="peer-case"><div class="peer-name"><strong>'+safe(peer.name)+'</strong><span class="pill">'+drop.toFixed(1)+' pp lower</span></div>'+
   '<dl><div><dt>Issue reported · '+earlier+'</dt><dd>'+issue.prior_n+' of '+issue.prior_total+' mentions ('+pct(issue.prior_n,issue.prior_total)+')</dd></div>'+
   '<div><dt>Later feedback · '+later+'</dt><dd>'+issue.n+' of '+issue.total+' mentions ('+pct(issue.n,issue.total)+')</dd></div></dl>'+
   '<a href="'+safe(link)+'">View peer results</a></li>';
 }).join('');
 return heading+'<p>Contact these property managers. Ask what they changed between the two periods, how they checked that it helped, and what could work at your hotel.</p>'+
  '<ol class="peer-cases">'+cards+'</ol><p class="sub">These hotels had fewer complaints in the same theme. The dataset records guest feedback. Ask each hotel to confirm the underlying issue and any changes it made.</p></section>';
}
function render(){
 const current=rows.filter(r=>r.m===state.m).sort((a,b)=>(b.score??-1)-(a.score??-1));
 const total=current.reduce((n,r)=>n+r.n,0),bad=current.reduce((n,r)=>n+r.bad,0);
 el('coverage').textContent='Historical review data · '+fmt(state.m)+' reporting close';
 const metrics=[['Properties',current.length,current.filter(r=>r.score!==null).length+' with a priority score'],['High priority',current.filter(r=>r.risk==='High').length,'for '+fmt(state.m,1)],['Guest reviews',total.toLocaleString(),'in the selected month'],['Low-rating share',pct(bad,total),bad+' ratings below 6 / 10']];
 el('metrics').innerHTML=metrics.map(([k,v,s])=>'<div class="metric"><b>'+k+'</b><strong>'+v+'</strong><span>'+s+'</span></div>').join('');
 const visible=current.filter(r=>(el('bucket').value==='All priorities'||el('bucket').value===r.risk)&&r.name.toLowerCase().includes(el('search').value.trim().toLowerCase()));
 if(!visible.some(r=>r.id===state.id)){state.id=visible[0]?.id??null;state.topic=null}
 el('hotels').innerHTML=visible.length?visible.map(r=>'<button class="hotel '+(r.id===state.id?'active':'')+'" data-id="'+r.id+'" aria-pressed="'+(r.id===state.id)+'"><strong>'+safe(r.name)+'</strong><div>'+badge(r.risk)+'<b>'+(r.score?.toFixed(1)??'—')+'</b></div></button>').join(''):'<p class="empty">No properties match these filters.</p>';
 const r=visible.find(r=>r.id===state.id);
 if(!r){el('detail').innerHTML='<h2>No matching property</h2><p>Change the priority filter or search term to see hotel details.</p>';return}
 const historyRows=rows.filter(v=>v.id===r.id&&v.m<=r.m).sort((a,b)=>a.m.localeCompare(b.m));
 const prior=historyRows.at(-2), change=prior&&prior.n&&r.n?100*(r.bad/r.n-prior.bad/prior.n):null;
 const strongest=[...r.topics].filter(t=>t.n>=3&&t.change>=2&&t.t!=='other').sort((a,b)=>b.change-a.change)[0];
 const better=[...r.topics].filter(t=>t.change<=-2&&t.prior_n>=3).sort((a,b)=>a.change-b.change)[0];
 const t=r.topics.find(t=>t.t===state.topic)||strongest||r.topics[0];
 const url=new URL(location.href);url.searchParams.set('month',state.m);url.searchParams.set('hotel',r.id);
 if(t) url.searchParams.set('issue',t.t);else url.searchParams.delete('issue');
 history.replaceState(null,'',url);
 const span=fmt(r.m,-2,true)+' – '+fmt(r.m,0,true);
 const previousWindow=fmt(r.m,-5,true)+' – '+fmt(r.m,-3,true);
 let action=r.risk==='Insufficient evidence'?'Contact the property for more evidence before assigning an investigation priority.':strongest?'Investigate '+title[strongest.t].toLowerCase()+'. '+checks[strongest.t]:'Contact the hotel to verify the sampled feedback. The data show no theme meeting the rising-issue threshold.';
 if(r.urgent)action='Prompt human review of '+r.urgent+' flagged report'+(r.urgent===1?'':'s')+' in this window. Check the incident records with the duty manager. '+action;
 const top='<div class="eyebrow">PROPERTY BRIEF</div><div class="sectionhead"><h2>'+safe(r.name)+'</h2>'+badge(r.risk)+'</div>';
 const why='<p><b>'+(r.score===null?'Insufficient evidence for a score':r.score.toFixed(1)+' / 100 priority for '+fmt(r.m,1))+'</b></p><p>In '+fmt(r.m)+', '+r.bad+' of '+r.n+' reviews scored below 6 ('+pct(r.bad,r.n)+'). '+(change===null?'':'The share changed by '+diff(change)+' from the prior month. ')+'The three-month low-rating share was '+(r.three===null?'unavailable':(100*r.three).toFixed(1)+'%')+'.</p>';
 const trend=historyRows.slice(-6).map(v=>'<div class="barcol"><b>'+(v.score?.toFixed(1)??'—')+'</b><div class="stick" style="height:'+((v.score??0)*1.4)+'px"></div>'+fmt(v.m,0,true).split(' ')[0]+'</div>').join('');
 el('detail').innerHTML=top+why+'<div class="action"><b>Recommended follow-up</b>'+safe(action)+'</div><h3>Monthly priority trend</h3><div class="chart">'+trend+'</div><h3>Issues guests reported</h3><p class="sub">'+span+' compared with '+previousWindow+'. Shares use classified mentions. Change is in percentage points.</p>'+
 (r.topics.length?r.topics.map(x=>'<button class="issuePick '+(x.t===t.t?'chosen':'')+'" data-topic="'+x.t+'" aria-pressed="'+(x.t===t.t)+'"><span>'+safe(title[x.t])+'</span><b>'+x.p.toFixed(1)+'%</b><small>'+(x.change===null?'—':diff(x.change))+'</small><span class="bar"><i style="width:'+x.p+'%"></i></span></button>').join(''):'<p>No classified negative mentions in this window.</p>')+
 (t?'<h3>'+safe(title[t.t])+' evidence</h3><p class="sub">'+t.n+' negative mentions / '+t.total+' classified mentions. Model-assigned excerpts for verification.</p>'+t.refs.map(v=>'<blockquote>“'+safe(v.text)+'”<small>Review '+safe(v.ref)+' · '+fmt(v.m)+'</small></blockquote>').join(''):'')+
 peerSection(r,t?.t)+'<h3>Signs of improvement</h3><p>'+(better?safe(title[better.t])+' fell by '+Math.abs(better.change).toFixed(1)+' percentage points among classified mentions. Ask the property what changed.':'The displayed themes provide insufficient evidence of improvement. Check with the hotel.')+'</p><div class="sub">Text coverage: '+(r.cov===null?'unavailable':(r.cov*100).toFixed(0)+'%')+' of '+(r.sample??0)+' sampled reviews · '+r.unmapped+' sampled reviews with unfamiliar wording · '+r.urgent+' reports flagged for prompt verification.</div>';
}
el('hotels').onclick=e=>{const b=e.target.closest('[data-id]');if(b){state.id=b.dataset.id;state.topic=null;render()}};
el('detail').onclick=e=>{const b=e.target.closest('[data-topic]');if(b){state.topic=b.dataset.topic;render();el('detail').querySelector('[data-topic="'+state.topic+'"]')?.focus({preventScroll:true})}};
el('month').onchange=e=>{state.m=e.target.value;state.topic=null;render()};
el('bucket').onchange=render;el('search').oninput=render;render();
