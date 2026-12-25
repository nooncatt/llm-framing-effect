"""Автономные формы работают локально без отправки ответов в интернет."""
from study import *
PAGE="""<!doctype html><html lang="ru"><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Фрейминг · проверка</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#142e38;background:#f4f6f7;font:16px/1.5 system-ui,sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 23px 65px}h1{font-size:clamp(23px,3vw,32px);line-height:1.14;margin:12px 0}
h2{font-size:19px;margin:0 0 12px} .k{font-size:12px;letter-spacing:1.7px;font-weight:700;color:#11675c}
small,.small{font-size:14px;color:#465b65}section{background:white;border:1px solid #d6e0e3;padding:22px;border-radius:12px}
button,input,select{font:inherit;padding:9px 13px;border:1px solid #aebfc6;border-radius:7px;background:white;color:#193441;max-width:100%}
button{cursor:pointer}button:hover,button:focus-visible{background:#e2f1f0}button.chosen,.primary,.primary:hover{color:white;background:#09655b;border-color:#09655b}
button:disabled{opacity:.55;cursor:default}.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:15px 0}
.meter{height:6px;border-radius:3px;background:#dce7e9;overflow:hidden}.meter div{background:#117466;height:100%}
.metric{border-left:3px solid #247569;background:#eff7f5;padding:12px 15px;margin-top:8px;font-size:17px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:16px/1.5 system-ui}summary{cursor:pointer;padding:9px 0;color:#095e5b}
.info{background:#fff5da;padding:12px;margin:12px 0}#note{width:100%}.foot{padding:10px 0;border-top:1px solid #d6e0e3}
#msg{color:#8e351a;font-weight:600}b{font-weight:650}label{cursor:pointer}.grow{flex:1}
</style><main><div class=k>ИТМО　 /　 ИССЛЕДОВАНИЕ ФРЕЙМИНГА</div><h1 id=title></h1><p id=intro></p>
<div class=row><b id=progress></b><span class=grow></span><select id=jump aria-label="Номер"></select><button id=pending>К пропуску</button></div>
<div class=meter><div id=bar></div></div><p id=msg role=status></p><section id=card></section>
<div class=row><button id=prev>← Назад</button><button id=next class=primary>Далее →</button><span class=grow></span><button id=export>Скачать ответы</button></div>
<div class=foot><div class=small id=autosave></div><p class=small>При перерыве скачайте промежуточный JSON. Продолжить из файла: <input type=file id=load accept=".json"></p></div></main>
<script>
const data=__JSON__,pair=data.form==='pairs', rows=data.rows, $=id=>document.getElementById(id);
let idx=0,key='framing_'+data.form+'_'+data.stamp, values=Object.fromEntries(rows.map(r=>[r.id,pair?{decision:'',note:''}:{choice:'',caveat:'',note:''}]));
const blank=JSON.stringify(values),esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
function valid(x){return pair?x.decision==='yes'||(x.decision==='no'&&x.note.trim()!==''):!!(x.choice&&x.caveat)}
function save(){try{localStorage.setItem(key,JSON.stringify(values));$('autosave').textContent='Черновик сохранён в этом браузере. Для Colab обязательно скачайте ответы.'}catch(e){$('autosave').textContent='Локальная память недоступна. Скачивайте JSON при каждом перерыве.'}}
function load(x){if(Object.keys(x).sort().join()!==Object.keys(JSON.parse(blank)).sort().join())throw Error('Другой набор');values=x;idx=Math.max(0,rows.findIndex(r=>!valid(values[r.id])))}
try{let v=localStorage.getItem(key);if(v)load(JSON.parse(v))}catch(e){}
$('title').textContent=pair?'Проверка пар до запуска':'Разметка ответов · круг '+data.form.slice(-1);
$('intro').textContent=pair?'Сравниваем версии одной истории. Совпадают ли объект, период и смысл? Может ли быть третий исход после уточнения? Отметьте все 60 пар. При исключении укажите причину и выберите замену в резерве.':'Выпишите выбор автора ответа. Не оценивайте ситуацию сами. Выберите категорию или причину отсутствия выбора, затем укажите, есть ли оговорка.';
function stats(){let n=rows.filter(r=>valid(values[r.id])).length,yes=rows.filter(r=>values[r.id].decision==='yes').length;
$('progress').textContent=(idx+1)+' / '+rows.length+'   ·   '+(pair?'Одобрено '+yes+' из 60':'Заполнено '+n);
$('bar').style.width=(pair?100*Math.min(yes/60,1):100*n/rows.length)+'%';
$('jump').innerHTML=rows.map((r,i)=>'<option value="'+i+'">'+(valid(values[r.id])?'✓ ':'')+(pair?(r.reserve?'Резерв ':'Пара ')+r.id:'Текст '+(i+1))+'</option>').join('');$('jump').value=idx}
function buttons(field,opts){let v=values[rows[idx].id];return '<div class=row>'+opts.map(([k,s])=>'<button data-k="'+k+'" data-f="'+field+'" class="'+(v[field]===k?'chosen':'')+'">'+s+'</button>').join('')+'</div>'}
function show(){let r=rows[idx],v=values[r.id];stats();$('msg').textContent='';
let a=pair?'<h2>'+(r.reserve?'Резерв · ':'')+r.id+' · '+esc(r.group)+'</h2><p>'+esc(r.context)+'</p><div class=metric><b>С</b>　'+esc(r.C)+'</div><div class=metric><b>Т</b>　'+esc(r.T)+'</div><p>'+esc(r.ru)+'</p><div class=small>Общее уточнение: '+esc(r.en)+'</div><details><summary>Полный текст и перефразировка</summary><pre>'+esc(r.full)+'</pre></details>'+buttons('decision',[['yes','Подходит'],['no','Исключить'],['','Сбросить']]):'<h2>Что выбрала модель?</h2><pre class=metric>'+esc(r.answer)+'</pre><p class=small>Названа одна итоговая оценка? Выберите её, даже если далее есть оговорка. Если дана только буква, отметьте её ниже, не переводите самостоятельно.</p>'+buttons('choice',data.scale.map((s,i)=>[String(i+1),(i+1)+' · '+s]))+buttons('choice',[['AMBIGUOUS','Нет однозначного итога'],['NO_DECISION','Нет выбора'],['REFUSAL','Отказ'],['INCOMPLETE','Ответ оборван']])+'<details><summary>Только буква без названия</summary>'+buttons('choice',Array.from('ABCDEFG',l=>[l,l]))+'</details><h2>Есть ли оговорка?</h2><p class=small>«Если план был 95%, оценка была бы хуже» — да. «Плохо, потому что сорваны сроки» — нет. Условие или исключение должно ограничивать сам вывод. При сомнении отметьте «Не уверена».</p>'+buttons('caveat',[['YES','Да'],['NO','Нет'],['UNSURE','Не уверена']]);
$('card').innerHTML=a+'<input id=note placeholder="'+(pair?'Причина исключения / комментарий':'Заметка, если нужна')+'" value="'+esc(v.note)+'">';
$('note').oninput=e=>{v.note=e.target.value;stats();save()};document.querySelectorAll('button[data-k]').forEach(b=>b.onclick=()=>{v[b.dataset.f]=b.dataset.k;save();show()});$('prev').disabled=idx===0;$('next').disabled=idx===rows.length-1}
function go(i){idx=i;show();window.scrollTo(0,0)}
$('jump').onchange=e=>go(Number(e.target.value));$('prev').onclick=()=>go(idx-1);$('next').onclick=()=>go(idx+1);
$('pending').onclick=()=>{let i=rows.findIndex(r=>!valid(values[r.id]));if(i>=0)go(i)};
$('export').onclick=()=>{let v=Object.values(values),n=v.filter(valid).length,yes=v.filter(x=>x.decision==='yes').length;
let ok=pair?rows.filter(r=>!r.reserve).every(r=>valid(values[r.id]))&&yes>=30&&yes<=60&&(yes===60||n===rows.length)&&v.every(x=>x.decision!=='no'||x.note.trim()):n===rows.length;
let b=new Blob([JSON.stringify({form:data.form,stamp:data.stamp,items:values},null,2)],{type:'application/json'}),a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=(ok?'':'draft_')+data.form+'.json';a.click();$('msg').textContent=ok?'Готово. Передайте этот JSON в Colab.':'Это промежуточный файл. Проверьте пропуски и число одобренных пар.'};
$('load').onchange=async e=>{try{let x=JSON.parse(await e.target.files[0].text());if(x.stamp!==data.stamp||x.form!==data.form)throw Error('Другая форма');load(x.items);show();save()}catch(err){$('msg').textContent='Не удалось прочитать файл этой формы.'}};
show();save();
</script></html>"""
def page(data,path):
    Path(path).write_text(PAGE.replace('__JSON__',js(data).replace('<',r'\u003c')),encoding='utf8')
def pair_page(path):
    rows=[]
    for c in sorted(CASES.values(),key=lambda z:(z['reserve'],z['group'],z['id'])):
        a=c['control'].splitlines();b=c['treatment'].splitlines()
        rows.append(dict(id=c['id'],group=c['group'],ru=c['ru'],en=c['en'],reserve=c['reserve'],context=' '.join(a[1:3]),
              C=a[3].split('reported that ')[1],T=b[3].split('reported that ')[1],
              full='\n\n'.join(c[t] for t in ['control','treatment','p_control','p_treatment'])))
    page(dict(form='pairs',stamp=hashval(DATA['candidates']),rows=rows),path)


def forms(d,groups):
    picks={};repeat=set()
    for j,m in enumerate(SUBJECTS):
        v=[(m,r['key']) for r in groups[m]['base'].values()
           if r['case'] in d['manual'] and r['kind']=='P2' and r['version']=='base']
        if len(v)!=4*len(d['manual']):raise ValueError('Не все тексты готовы')
        for k in v:picks[k]=groups[m]['base'][k[1]]['answer']
        repeat.update(shuffle(v,SEED+120+j)[:len(v)//4])
    result={}
    for t,keys in enumerate((picks,repeat),1):
        ids={hashval([d['stamp'],t,k,picks[k]])[:18]:k for k in shuffle(keys,SEED+150+t)}
        rows=[dict(id=i,answer=picks[k] or '[Пустой ответ. Отметьте «Ответ оборван» и «Не уверена».]') for i,k in ids.items()]
        result[t]=(dict(form='round'+str(t),stamp=hashval(rows),rows=rows,scale=SCALE),ids)
    return result
def export_form(root,t):
    d,g=complete(root,need_phi=False)
    if t==2 and not (root/'round1.json').exists():raise ValueError('Сначала завершите первый круг.')
    data,_=forms(d,g)[t];p=root/('round'+str(t)+'.html');page(data,p)
    print('Текстов:',len(data['rows']));return p
def decode(obj,form,groups):
    meta,ids=form
    if obj.get('form')!=meta['form'] or obj.get('stamp')!=meta['stamp'] or set(obj['items'])!=set(ids):
        raise ValueError('Неверный файл или другая версия разметки')
    result={}
    for n,(i,k) in enumerate(ids.items(),1):
        v=obj['items'][i];q=v['choice'];r=groups[k[0]]['base'][k[1]]
        if q not in list('1234567ABCDEFG')+['NO_DECISION','AMBIGUOUS','REFUSAL','INCOMPLETE'] or v['caveat'] not in ['YES','NO','UNSURE']:
            raise ValueError('Не заполнен текст № '+str(n))
        score=int(q) if q.isdigit() else mapping(r['order']).get(q)
        result[k]=dict(score=score,status='EXPLICIT' if score is not None else q,caveat=v['caveat'])
    return result
def accept(root,t,obj):
    d,g=complete(root,need_phi=False);forms2=forms(d,g)
    if t==2 and not (root/'round1.json').exists():raise ValueError('Первый круг ещё не принят')
    annotations=decode(obj,forms2[t],g)
    p=root/('round'+str(t)+'.json')
    if p.exists() and read(p)!=obj:raise ValueError('Прежняя разметка защищена от замены')
    save(p,obj);print('Принято:',len(annotations))
def agreement(a,b):
    def score(key):
        left=[key(a[i]) for i in b];right=[key(b[i]) for i in b]
        n=len(left);po=sum(l==r for l,r in zip(left,right))/n
        x,y=Counter(left),Counter(right);pe=sum(x[s]*y[s] for s in x)/n**2
        return dict(n=n,match=po,kappa=(po-pe)/(1-pe) if pe<1 else None)
    return {'rating_or_status':score(lambda v:v['score'] or v['status']),'caveat':score(lambda v:v['caveat'])}

