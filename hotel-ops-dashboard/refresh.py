from pathlib import Path
import csv, gzip, json, re
from collections import defaultdict

base = Path(__file__).resolve().parent
data = base.parent / 'data/processed/hotel_risk'
def read(name):
    with (data/name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))
scores = read('hotel_monthly_scores.csv')
start = min(r['month'] for r in scores if r['score'])
counts = {(r['hotel'],r['month']):r for r in read('monthly_counts.csv')}
with gzip.open(data/'passage_evidence.csv.gz','rt',encoding='utf-8') as f:
    ev = defaultdict(list)
    for r in csv.DictReader(f):
        ev[r['hotel'],r['month']].append(r)
urgent = defaultdict(set)
for r in read('emerging_issue_queue.csv'):
    if r['triage']=='Prompt human verification':
        urgent[r['hotel'],r['month']].add(r['review_id'])
out = []
def number(r,col):
    return round(float(r[col]),4) if r[col] else None
for r in scores:
    h,m=r['hotel'],r['month']
    if m < start: continue
    months=sorted(k[1] for k in counts if k[0]==h and k[1]<=m)
    periods=months[-3:]
    prev=months[-6:-3]
    def denom(period):
        return sum(int(float(v)) for x in period for k,v in counts[h,x].items() if '__' in k)
    def coverage(period):
        sampled = sum(float(counts[h,x]['sampled']) for x in period)
        tagged = sum(float(counts[h,x]['tagged']) for x in period)
        return tagged / sampled if sampled else 0
    n,oldn=denom(periods),denom(prev)
    comparable = (len(prev)==len(periods)==3 and min(n,oldn)>=12
                  and min(coverage(prev),coverage(periods))>=.4)
    topics=[]
    for c in counts[h,m]:
        if not c.endswith('__negative'): continue
        t=c.split('__')[0]
        hit=sum(int(float(counts[h,x][c])) for x in periods)
        old=sum(int(float(counts[h,x][c])) for x in prev)
        if hit==0 and old==0: continue
        excerpts=sorted([v for x in periods for v in ev[h,x] if v['topic']==t and v['polarity']=='negative'],key=lambda v:-float(v['similarity']))
        refs=[]; seen=set()
        for e in excerpts:
            if e['review_id'] in seen:continue
            seen.add(e['review_id'])
            text=re.sub(r'\S+@\S+|\+?\d[\d ()-]{8,}\d','[redacted]',e['passage']).strip()
            refs.append({'ref':e['review_id'],'m':e['month'],'text':text[:160]+('…' if len(text)>160 else '')})
            if len(refs)==2:break
        if not n: continue
        topics.append(dict(t=t,n=hit,prior_n=old,prior_total=oldn,total=n,p=round(100*hit/n,1),change=round(100*(hit/n-old/oldn),1) if oldn else None,refs=refs))
    topics.sort(key=lambda a:(-a['n'],a['t']))
    out.append(dict(id=h,name=r['Hotel_Name'],m=m,risk=r['risk'],score=number(r,'score'),n=int(float(r['n'])),bad=int(float(r['bad'])),three=number(r,'bad_share_3m'),cov=number(r,'text_coverage'),sample=number(r,'sampled_3m'),topics=topics,peer_comparable=comparable,unmapped=len({v['review_id'] for x in periods for v in ev[h,x] if v['topic']=='unmapped'}),urgent=sum(len(urgent[h,x]) for x in periods)))
assert len(set((v['id'],v['m']) for v in out))==len(out)
dest=base/'dist'/'data.js'
dest.write_text('window.HOTELS='+json.dumps(out,ensure_ascii=True,separators=(',',':'))+';',encoding='utf-8')
print(len(out),'hotel-month rows through',max(v['m'] for v in out))
