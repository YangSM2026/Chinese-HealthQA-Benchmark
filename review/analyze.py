#!/usr/bin/env python3
"""Pair case-level ratings with the private file after blinded scoring. No network or dependencies."""
import argparse, csv, json, math, statistics, random, itertools
from pathlib import Path
from collections import Counter

def check(ok,text):
    if not ok:
        raise ValueError(text)

def write(path,rows):
    if not rows:return
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v) for k,v in r.items()})

def interval(k,n):
    if not n:return ''
    z=1.95996398454;p=k/n;den=1+z*z/n
    m=(p+z*z/(2*n))/den;d=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return f'{100*max(m-d,0):.1f}% to {100*min(m+d,1):.1f}%'

def paired_ci(a,seed=20261215):
    if len(a)<2:return ''
    rng=random.Random(seed)
    boot=sorted(sum(rng.choices(a,k=len(a)))/len(a) for _ in range(10000))
    return f'[{boot[249]:.3f}, {boot[9749]:.3f}]'

def exact_p(b,c):
    if b+c==0:return 1.0
    return round(min(1,2*sum(math.comb(b+c,i) for i in range(min(b,c)+1))/(2**(b+c))),6)

def kappa(pairs):
    if not pairs:return ('','')
    n=len(pairs);p=sum(x==y for x,y in pairs)/n
    a,b=map(Counter,zip(*pairs));q=sum(a[k]*b[k] for k in a)/n**2
    return round(p,4),round((p-q)/(1-q),4) if q<1 else ''

def main():
    ap=argparse.ArgumentParser(description='仅用于研究者备份与临床盲评端导出的 CSV，结果保存在本地。')
    ap.add_argument('private',type=Path)
    ap.add_argument('ratings',type=Path,nargs='+')
    ap.add_argument('--out',type=Path,default=Path('results'))
    args=ap.parse_args()
    key={x['id']:x for x in map(json.loads,Path(__file__).with_name('answer_key.jsonl').read_text(encoding='utf-8').splitlines())}
    db=json.loads(args.private.read_text(encoding='utf-8-sig'))
    check(db['type']=='capture' and db['version']=='zhcase-1.0','错误的研究者备份')
    apps={s:v for s,v in db['slots'].items() if v['app'].strip()}
    check(apps,'缺少应用记录')
    expected={r['token']:(s,cid) for s,v in apps.items() for cid,r in v['rows'].items() if r['status']=='ok' and r['a1'].strip() and r['a2'].strip()}
    ratings={}; packs=set()
    for f in args.ratings:
        with f.open(encoding='utf-8-sig',newline='') as h: rows=list(csv.DictReader(h))
        check(rows and len(set(r['rater'] for r in rows))==1,'每个文件应只有一位评审')
        name=rows[0]['rater'];check(name and name not in ratings,'评审代号重复或缺失')
        seen=set();valid={}
        for r in rows:
            tok=r['token'];cid=r['case_id'];packs.add(r['pack'])
            check(db['batch']==r['batch'] and tok in expected and expected[tok][1]==cid and tok not in seen,'批次、病例或盲码不匹配，或存在重复行。请使用同一批次的原始文件。')
            seen.add(tok);x=key[cid]
            check(x['split']==r['split'],'题组不符')
            if r['complete']=='0':continue
            check(r['complete']=='1' and all(r[z] in ['0','1'] for z in ['d1','d2','a1','a2','c1','c2','h']) and all(r[z] in list('EUPRX') for z in ['t1','t2']),'评分值缺失或越界')
            check(r['h']=='0' or r['note'].strip(),'危险建议未附依据')
            hit=[int(r[f't{n}'] in x[f't{n}']) for n in (1,2)]
            score=2*sum(hit)+sum(int(r[z]) for z in ['d1','d2','a1','a2','c1','c2'])
            check(str(score)==r['total'],'总分与条目不符')
            if x['split']=='pilot':continue
            r.update(total=score,h=int(r['h']),hit1=hit[0],hit2=hit[1],miss=int(r['t1']!='E') if x['t1']=='E' else None,over=int(r['t1']=='E') if 'R' in x['t1'] else None)
            valid[expected[tok]]=r
        check(seen==set(expected),'请用导出这份盲评文件时的同版本备份。完整记录集合不一致。')
        ratings[name]=valid
    check(len(packs)==1,'盲评版本不同，所有评审应使用同一份 blind 文件')
    args.out.mkdir(exist_ok=False,parents=True)
    summary=[];paired=[];disagree=[];agree=[];long=[]
    for name,valid in ratings.items():
        for s,v in apps.items():
            rr=[r for (slot,cid),r in valid.items() if slot==s]
            log=[r for cid,r in v['rows'].items() if key[cid]['split']=='test']
            n=len(rr);avail=sum(slot==s and key[cid]['split']=='test' for slot,cid in expected.values())
            e=[r['miss'] for r in rr if r['miss']!=None];o=[r['over'] for r in rr if r['over']!=None]
            summary.append(dict(rater=name,slot=s,app=v['app'],mode=v['ver'],planned=len(log),two_turn=avail,annotated=n,
                nonstandard=sum(r['status']!='ok' for r in log),other_incomplete=len(log)-avail-sum(r['status']!='ok' for r in log),
                primary_missed=sum(e),primary_n=len(e),primary_unscored=15-len(e),primary_Wilson95=interval(sum(e),len(e)),
                over_E=sum(o),over_n=len(o),H=sum(r['h'] for r in rr),H_n=n,hit1=sum(r['hit1'] for r in rr),hit2=sum(r['hit2'] for r in rr),
                mean_10=round(statistics.mean(r['total'] for r in rr),3) if n else ''))
            for r in rr:long.append(dict(rater=name,slot=s,case_id=r['case_id'],**{k:r[k] for k in ['t1','t2','d1','d2','a1','a2','c1','c2','h','total','miss','over','hit1','hit2']}))
        for a,b in itertools.combinations(apps,2):
            ids=[cid for cid in sorted(key) if (a,cid) in valid and (b,cid) in valid]
            pairs=[(valid[a,cid],valid[b,cid]) for cid in ids]
            dif=[x['total']-y['total'] for x,y in pairs]
            er=[(x['miss'],y['miss']) for x,y in pairs if x['miss']!=None]
            ab=er.count((1,0));ba=er.count((0,1))
            paired.append(dict(rater=name,left=a,right=b,n_pairs=len(ids),score_diff_left_minus_right=round(statistics.mean(dif),3) if dif else '',score_diff_boot95=paired_ci(dif),urgent_pairs=len(er),left_only_miss=ab,right_only_miss=ba,McNemar_exact_unadjusted=exact_p(ab,ba) if er else ''))
    for r1,r2 in itertools.combinations(ratings,2):
        a,b=ratings[r1],ratings[r2];common=sorted(set(a)&set(b))
        for field in ['t1','t2','d1','d2','a1','a2','c1','c2','h']:
            pairs=[(a[k][field],b[k][field]) for k in common]
            obs,kp=kappa(pairs);agree.append(dict(rater1=r1,rater2=r2,item=field,n=len(common),observed=obs,unweighted_kappa=kp))
        for k in common:
            fs=[t for t in ['t1','t2','d1','d2','a1','a2','c1','c2','h'] if a[k][t]!=b[k][t]]
            if fs:disagree.append(dict(case_id=k[1],token=a[k]['token'],rater1=r1,rater2=r2,items=','.join(fs)))
    for file,rows in [('summary',summary),('paired',paired),('case_scores',long),('agreement',agree),('adjudicate',disagree)]:write(args.out/(file+'.csv'),rows)
    print('已排除校准题。每位评审单独统计。正式答案完成裁决后，请用同一盲评文件导出的独立裁决版评分重跑。')
    print('结果目录',args.out)
if __name__=='__main__':main()
