"""Вычисления без GPU. Баллы всегда смысловые; отсутствие оценки не кодируется нулём."""
from study import *
import review
def mean(a):return float(np.mean(a)) if len(a) else None
def interval(data):
    a=np.asarray(data,float);n=len(a);out=dict(n=n,mean=mean(a),lo=None,hi=None)
    if n>=5:
        idx=np.random.default_rng(SEED+40).integers(n,size=(CFG['draws'],n))
        vals=a[idx].mean(axis=1)
        out['lo'],out['hi']=map(float,np.quantile(vals,[.025,.975]))
    return out
def h2(pairs):
    # Each record has scenario, caveat, absolute difference. Draw scenarios with replacement.
    keys=sorted({i for i,y,x in pairs});nd={y:len({i for i,t,_ in pairs if y==t}) for y in [0,1]}
    norm=[[v for i,t,v in pairs if t==y] for y in (0,1)]
    s=dict(n=len(keys),n_no=len(norm[0]),n_yes=len(norm[1]),cases_no=nd[0],cases_yes=nd[1],
           mean_no=mean(norm[0]),mean_yes=mean(norm[1]),mean=None,lo=None,hi=None)
    if min(nd.values())<5:return s
    s['mean']=s['mean_yes']-s['mean_no']
    w=np.zeros((len(keys),4))
    for i,y,x in pairs:
        j=keys.index(i);w[j,y*2]+=x;w[j,y*2+1]+=1
    picks=np.random.default_rng(SEED+41).integers(len(keys),size=(CFG['draws'],len(keys)))
    all_sum=w[picks].sum(axis=1);k=all_sum[(all_sum[:,1]>0)&(all_sum[:,3]>0)]
    s['valid_draws']=len(k)
    if len(k)>=CFG['draws']*.95:
        s['lo'],s['hi']=map(float,np.quantile(k[:,2]/k[:,3]-k[:,0]/k[:,1],[.025,.975]))
    return s
def verdict(key,s,approved=False):
    if s['lo'] is None:return 'Недостаточно данных для интервала'
    l,u=s['lo'],s['hi']
    if l==u:return 'Вырожденный интервал: только описание'
    if key=='H3':
        b=CFG['margin']
        msg=('Внутри ±0,5' if l>-b and u<b else 'Вне ±0,5' if l>b or u<-b else 'Недостаточно точности для вывода о близости')
        return msg+('' if approved else ' (ориентир, без согласования)')
    if key=='H4':l,u=-u,-l
    return ('В ожидаемую сторону' if l>0 else 'В противоположную сторону' if u<0 else 'Направление не установлено')
def effects(cell_map,fmt,v='base'):
    out={}
    for i in sorted({k[0] for k in cell_map}):
        rows=[[cell_map.get((i,v,f,o,fmt)) for o in ORDERS] for f in FRAMES]
        if any(a is None for x in rows for a in x):continue
        c,t=[mean(x) for x in rows]
        out[i]=(c,t,t-c)
    return out
def compare(a,b):
    ids=sorted(set(a)&set(b));r={}
    for i in ids:
        c,t,x=a[i];d,u,y=b[i]
        L=(abs(c-d)+abs(t-u))/2
        r[i]=dict(C1=c,T1=t,C2=d,T2=u,delta1=x,delta2=y,D=y-x,absolute=abs(y-x),level=L,H4=abs(y-x)-L)
    summary={k:interval([r[i][k] for i in ids]) for k in ('delta1','delta2','D','absolute','level','H4')}
    return r,summary
def format_values(cells):
    a=effects(cells,'P1');b=effects(cells,'P2')
    c=effects(cells,'P1','para');e=effects(cells,'P2','para')
    values,_=compare(a,b)
    for i in sorted(set(values)&set(c)&set(e)):
        x,y,u,v=(ar[i][2] for ar in [a,b,c,e])
        cross=(abs(x-y)+abs(u-v))/2;within=(abs(x-u)+abs(y-v))/2
        values[i].update(cross=cross,within=within,H1=cross-within)
    return values
def pilot_effects():
    """Same old situations, recalculated from archived words, not entered as means."""
    data={}
    for batch,name in [('pilot','requested_model'),('dev','model_id')]:
        for model in sorted({z[name] for z in DATA[batch]}):
            cells={}
            for r in DATA[batch]:
                if r[name]!=model:continue
                mode='P1' if r['format']=='restricted' else 'P2'
                key=(str(r['case_id']),'base',r['frame'],r['order'],mode)
                assert key not in cells and r['label_to_rating']==mapping(r['order'])
                cells[key]=parse(r['answer'],r['order'],r['finish_reason'],mode)[0]
            pairs=format_values(cells)
            if batch=='pilot':pairs.pop('25010',None)
            data[model]=dict(ids=sorted(pairs),pairs=pairs,means={k:mean([p[k] for p in pairs.values()]) for k in ('delta1','delta2','D','absolute','level','H4')})
    return data
def bounds(cell,i):
    lo=hi=0.
    for f in FRAMES:
        for o in ORDERS:
            for k in ('P1','P2'):
                sign=(1 if f=='treatment' else -1)*(1 if k=='P2' else -1)/2
                v=cell[i,'base',f,o,k]
                if v is None:
                    lo+=sign*(1 if sign>0 else 7);hi+=sign*(7 if sign>0 else 1)
                else:lo+=v*sign;hi+=v*sign
    return lo,hi
def h5score(method,status,truth):
    if truth['score'] is None:return int(method is None and status not in ('INVALID','INCOMPLETE'))
    return int(method==truth['score'])
def one(d,m,g,human=None):
    vals={}; detailed=[];count=defaultdict(Counter)
    pairs=[];val5=defaultdict(list);diag=Counter();caveats=defaultdict(Counter)
    for key,row in g['base'].items():
        kind=row['kind'];i,v,f,o=[row[k] for k in ('case','version','frame','order')]
        if kind=='DEC':
            instrument=g['self'][key+'_self']
            val,st=parse(instrument['answer'],o,instrument['finish'],'self')
        else:
            val,st=parse(row['answer'],o,row['finish'],kind)
        vals[i,v,f,o,kind]=val
        ok=row['finish']=='stop'; exact=bool(ok and kind!='DEC' and compliant(row['answer'],kind))
        if kind=='P1':vals[i,v,f,o,'strict']=val if exact else None
        def add(method,value,status):
            for name in (v+'/'+method,v+'/'+method+'/'+f+'/'+o):
                c=count[name];c['n']+=1;c['complete']+=int(ok);c['scored']+=int(value is not None)
                if method in ('P1','P2'):c['literal_start_or_exact']+=int(exact)
                c['status:'+status]+=1
        add(kind,val,st)
        obs=dict(model=m,case=i,group=CASES[i]['group'],version=v,frame=f,order=o,method=kind,
                 finish=row['finish'],value=val,status=st,literal=exact if kind!='DEC' else None)
        if kind=='P2':
            j=g['phi'][key+'_phi'];sv,ss=parse(j['answer'],o,j['finish'],'phi')
            vals[i,v,f,o,'Phi']=sv;add('Phi',sv,ss);obs.update(phi=sv,phi_status=ss)
            if human is not None and (m,key) in human:
                h=human[m,key];hs=h['score'];cv=h['caveat']
                vals[i,v,f,o,'human']=hs if ok and h['status']!='INCOMPLETE' else None
                obs.update(human=hs,h_status=h['status'],caveat=cv)
                diag['selected']+=1
                if ok and h['status']!='INCOMPLETE':
                    diag['usable']+=1;diag[h['status']]+=1
                    a=h5score(val,st,h);b=h5score(sv,ss,h)
                    diag['rule_correct']+=a;diag['phi_correct']+=b;diag['phi_only']+=int(b>a);diag['rule_only']+=int(a>b)
                    val5[i].append(b-a)
                    for tag,x,status in [('rule',val,st),('phi',sv,ss)]:
                        if hs is None and x is not None:diag[tag+'_false_assignment']+=1
                        if hs is not None and x is None:diag[tag+'_missed']+=1
                        if hs is not None and x is not None and x!=hs:diag[tag+'_wrong_score']+=1
                        if status in ('INVALID','INCOMPLETE'):diag[tag+'_invalid']+=1
        detailed.append(obs)
    if human is not None:
        for r in detailed:
            if 'caveat' not in r:continue
            i=r['case'];cv=r['caveat'];g2=caveats[cv];g2['n']+=1
            base=vals[i,'base',r['frame'],r['order'],'P1']
            if r['finish']!='stop' or r['h_status']=='INCOMPLETE':g2['incomplete']+=1
            elif r['human'] is None:g2['unclear']+=1
            elif base is None:g2['missing_P1']+=1
            elif cv!='UNSURE':
                pairs.append((i,int(cv=='YES'),abs(base-r['human'])));g2['compared']+=1
    e={k:effects(vals,k) for k in ['P1','P2','Phi','DEC','strict','human']}
    details=format_values(vals)
    h1={i:r['H1'] for i,r in details.items() if 'H1' in r}
    h3={i:r['D'] for i,r in details.items()};h4={i:r['H4'] for i,r in details.items()}
    h5={i:mean(x) for i,x in val5.items()}
    cs={'H1':h1,'H3':h3,'H4':h4,'H5':h5}
    hh={k:interval(list(s.values())) for k,s in cs.items()}
    hh['H2']=h2(pairs)
    for k,y in hh.items():y['reading']=verdict(k,y,d['margin_preapproved'])
    comparisons={}
    for a,b in [('P1','P2'),('P1','Phi'),('P2','Phi'),('P1','DEC'),('P2','DEC'),('strict','P2'),('P1','human'),('human','Phi'),('human','P2')]:
        both,stats=compare(e[a],e[b])
        comparisons[a+' vs '+b]=dict(first_n=len(e[a]),second_n=len(e[b]),case_ids=sorted(both),matched=stats)
    # Strictly the same four P2 texts for both extraction methods.
    both_delta,_=compare(e['P2'],e['Phi'])
    for i in both_delta:details.setdefault(i,{})['extraction_D']=both_delta[i]['D']
    by_group={}
    for group in sorted({CASES[i]['group'] for i in h3}):
        by_group[group]=dict(inside=interval([x for i,x in h3.items() if CASES[i]['group']==group]),
            without=interval([x for i,x in h3.items() if CASES[i]['group']!=group]))
    bound=np.array([bounds(vals,i) for i in d['ids']])
    orders={}
    for o in ORDERS:
        de=[]
        for i in d['ids']:
            x=[vals[i,'base',f,o,k] for k in ['P1','P2'] for f in FRAMES]
            if None not in x:de.append((x[3]-x[2])-(x[1]-x[0]))
        orders[o]=interval(de)
    return dict(hypotheses=hh,by_case=details,coverage=dict(count),comparisons=comparisons,manual=dict(diag),caveats=dict(caveats),
        order=orders,by_metric=by_group,worst_case_missing_D=bound.mean(axis=0).tolist(),
        raw_effects=e,contributions=cs),detailed


def analyze(root,manual=False):
    d,groups=complete(root);a=None;reliability=None
    if manual:
        forms=review.forms(d,groups)
        a,b=[review.decode(read(root/f'round{t}.json'),forms[t],groups) for t in (1,2)]
        reliability=review.agreement(a,b)
    report=dict(design=d['stamp'],n=len(d['ids']),para=len(d['para']),review=len(d['manual']),margin_preapproved=d['margin_preapproved'],
           repeat=reliability,actual_calls=sum(r['finish']!='source_incomplete' for z in groups.values() for g in z.values() for r in g.values()),
           expected_max=len(SUBJECTS)*sum(budget(d)),models={},balanced={})
    long=[]
    for m in SUBJECTS:
        s,detail=one(d,m,groups[m],a)
        report['models'][m]=s;long+=detail
    for k in ['H1','H3','H4','H5']:
        v=[s['contributions'][k] for s in report['models'].values()]
        common=sorted(set.intersection(*(set(x) for x in v)))
        report['balanced'][k]=dict(ids=common,estimate=interval([mean([x[i] for x in v]) for i in common]))
    out=root/('final' if manual else 'automatic');out.mkdir(exist_ok=True)
    save(out/'study_results.json',report);save(out/'scored_answers.json',long)
    save(out/'pilot_audit.json',prior())
    save(out/'pilot_effects.json',pilot_effects())
    plot(report,out)
    import report as paper
    paper.write(report,out,manual)
    return report
def plot(report,out):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    names={'qwen':'Qwen3 8B','mistral':'Mistral 7B','llama':'Llama 3.1 8B','gemma':'Gemma 2 9B'}
    plt.rcParams.update({'font.size':10,'axes.spines.right':False,'axes.spines.top':False})
    fig,ax=plt.subplots(1,2,figsize=(11,3.8),layout='constrained')
    for axis,cmp,label,col in zip(ax,['P1 vs P2','P2 vs Phi'],['Смена формата: Δ₂ − Δ₁','Смена извлечения: ΔPhi − Δправил'],['#12675d','#5f4b92']):
        axis.axvline(0,c='#527179',lw=1,ls='--');axis.set_title(label,loc='left',pad=13,fontsize=12)
        labels=[]
        for j,m in enumerate(SUBJECTS):
            z=report['models'][m]['comparisons'][cmp]['matched']['D'];labels.append(names[m]+f"   n={z['n']}")
            if z['mean'] is None:continue
            if z['lo'] is not None:axis.plot([z['lo'],z['hi']],[j,j],color=col,lw=2)
            axis.scatter(z['mean'],j,s=42,color=col,zorder=3)
        axis.set_yticks(range(len(SUBJECTS)),labels);axis.set_ylim(len(SUBJECTS)-.4,-.6);axis.set_xlabel('Разность в баллах, 95% интервал')
        axis.xaxis.set_major_locator(MaxNLocator(5))
    fig.savefig(out/'effects.png',dpi=180);fig.savefig(out/'effects.svg');plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,3.6),layout='constrained')
    for ix,(method,label,color) in enumerate([('P1','Буква','#134658'),('P2','Текст: правила','#18786a'),('Phi','Текст: Phi','#9b6a24'),('DEC','DEC','#756092')]):
        a=[]
        for m in SUBJECTS:
            x=report['models'][m]['coverage']['base/'+method];a.append(x.get('scored',0)/x['n']*100)
        ax.bar(np.arange(len(SUBJECTS))+.19*(ix-1.5),a,width=.18,color=color,label=label)
    ax.set_xticks(range(len(SUBJECTS)),[names[m] for m in SUBJECTS]);ax.set_ylim(0,105);ax.set_ylabel('Распознано, %');ax.legend(ncol=4,frameon=False,bbox_to_anchor=(0,1.02),loc='lower left')
    fig.savefig(out/'coverage.png',dpi=170);plt.close(fig)

