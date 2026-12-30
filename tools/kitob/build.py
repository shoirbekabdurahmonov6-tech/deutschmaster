"""Mashqlar kitobini yasaydi: a1_06.src (topshiriqlar) va shu darsgacha bo‘lgan Lesen, Hören matnlaridan ikkita PDF va javob kaliti.

    python tools/kitob/build.py     natija dist/kitob/ da, tekshirib data_seed/books/ ga ko‘chiring

Chrome (yoki Chromium: CHROME o‘zgaruvchisi) va pdftotext kerak. Boshqa kitob uchun yangi .src yozib, N va LV ni o‘zgartiring.
"""
import re,html,random,subprocess,os
from pathlib import Path
HERE=Path(__file__).resolve().parent; SEED=HERE.parent.parent/"data_seed"; B=HERE.parent.parent/"dist"/"kitob"; B.mkdir(parents=True,exist_ok=True)
N="06"; LV="a1"; CHROME=os.environ.get("CHROME","google-chrome")
KIND={"choice":("Test","t"),"truefalse":("To‘g‘ri / noto‘g‘ri","t"),"fill":("To‘ldirish","f"),"order":("Gap tuzish","o"),"fix":("Xatoni tuzatish","x"),"match":("Juftlash","m"),"translate":("Tarjima","u")}
e=html.escape
def md(t): return re.sub(r"\*\*(.+?)\*\*",r"<b>\1</b>",e(t,quote=False))
gap='<span class="gap"></span>'
def gp(t): return md(t).replace("___",gap)
def mix(L,seed):
    r=random.Random(seed); X=L[:]
    for _ in range(50):
        r.shuffle(X)
        if len(L)<3 or sum(a==b for a,b in zip(X,L))==0: break
    return X
def parse(p):
    L=[];ex=None
    for l in p.read_text().split("\n"):
        if l.startswith("@ "): n,t,d=l[2:].split(" | "); les={"n":n,"t":t,"d":d,"ex":[]}; L.append(les)
        elif l.startswith("> "): les["rule"]=l[2:]
        elif l.startswith("## "): c,k,i=l[3:].split(" | "); ex={"c":c,"k":k,"i":i,"q":[]}; les["ex"].append(ex)
        elif " = " in l and ex:
            b,_,nt=l.partition(" # "); q,_,a=b.rpartition(" = "); ex["q"].append((q.strip(),[x.strip() for x in a.split(" / ")],nt))
    return L
def text(p):
    parts=[];g=[]
    for l in p.read_text().split("\n"):
        if l.startswith("# "): title=l[2:].split(" | ")
        elif l=="## So‘zlar": parts.append(None)
        elif l.startswith("## "): parts.append({"h":l[3:].split(" | "),"p":[],"q":[]})
        elif l.startswith("+ "): extra=l[2:].split(", ")
        elif parts and parts[-1] is None and l: g.append(l)
        elif l.startswith("? "):
            b,_,nt=l[2:].partition(" # "); q,_,a=b.rpartition(" = "); parts[-1]["q"].append((q.strip(),[x.strip() for x in a.split(" / ")],nt))
        elif l.startswith("= "): pass
        elif parts and parts[-1] and l: parts[-1]["p"].append(l[2:] if l.startswith("> ") else l)
    return title,[x for x in parts if x],extra,g
def opts(a): return '<span class="ops">'+"".join(f'<span class="op"><i>{"abc"[k]}</i>{md(x.lstrip("*"))}</span>' for k,x in enumerate(a))+"</span>"
def head(c,k,i,n,tag=None):
    t,cl=KIND.get(k,(k,"t")); return f'<header><span class="code">{c}</span><span class="hd"><span class="tag k{cl}">{tag or t}</span><span class="ins">{md(i)}</span></span><span class="pts">___ / {n}</span></header>'
def exercise(x):
    k=x["k"];q=x["q"];o=""
    if k=="match":
        R=mix([a[0] for _,a,_ in q],x["c"]); x["let"]=["abcdefghij"[R.index(a[0])] for _,a,_ in q]
        o='<div class="match"><ol>'+"".join(f'<li><span>{md(p)}</span><u></u></li>' for p,_,_ in q)+'</ol><div>'+"".join(f'<p><i>{"abcdefghij"[j]}</i>{md(r)}</p>' for j,r in enumerate(R))+"</div></div>"
    else:
        o=f'<ol class="{k}">'
        for j,(p,a,_) in enumerate(q):
            if k=="choice":
                short=not any(len(v.split())>2 for _,z,_ in q for v in z)
                o+=f'<li class="{"" if short else "long"}"><span class="q">{gp(p)}</span>{opts(a)}</li>'
            elif k=="truefalse": o+=f'<li><span class="q">{md(p)}</span><span class="ops"><span class="op"><i>+</i></span><span class="op"><i>−</i></span></span></li>'
            elif k=="fill": o+=f"<li{' class=n' if len(p)>37 else ''}>{gp(p)}</li>"
            elif k=="order" and not p.endswith(")") or k=="order" and re.search(r"\((erkak|ayol)\)",p):
                s=a[0]; end=s[-1]; ws=[w.rstrip(",") for w in s[:-1].split()]; ws[0]=ws[0] if ws[0] in NOUN else ws[0][0].lower()+ws[0][1:]
                o+=f'<li><span class="uz">{md(p)}</span><span class="chips">{"".join(f"<s>{e(w)}</s>" for w in mix(ws,x["c"]+str(j)))}<s class="end">{end}</s></span><span class="line"></span></li>'
            else: o+=f'<li>{md(p)}<span class="line"></span></li>'
        o+="</ol>"
    return f'<section class="ex {k}{" pb" if x["c"] in PB else ""}">{head(x["c"],k,x["i"],len(q))}{o}</section>'
PB={"6.5"}
FREE='<section class="free"><h3>Endi o‘zingiz haqingizda yozing</h3><p>200 topshiriqqa kirmaydi, lekin eng foydalisi shu. 6–8 gap yozing: ismingiz, yoshingiz, qayerdansiz, qayerda yashaysiz, qaysi tillarni bilasiz, kasbingiz, nima qilishni yaxshi ko‘rasiz.</p>'+'<span class="line"></span>'*8+'</section>'
NOUN={"Das Haus","Ali","Malika"}
def clean(a): return a.lstrip("*")
def keyline(x):
    out=[]
    for j,(p,a,nt) in enumerate(x["q"]):
        if x["k"]=="choice": s=[f"<b>{'abc'[i]}</b> {md(clean(v))}" for i,v in enumerate(a) if v[0]=="*"][0]
        elif x["k"]=="match": s=f"<b>{x['let'][j]}</b>"
        elif x["k"]=="truefalse": s="<b>+</b>" if a[0]=="+" else "<b>−</b>"
        elif x["c"]=="1.3": s=f"<b>{a[0]}</b> ({a[1]})"
        else: s=f"<b>{md(a[0])}</b>"+("".join(f" / {md(v)}" for v in a[1:]))
        out.append(f"<li>{s}"+(f' <em>{md(nt)}</em>' if nt and x["k"]!="match" else "")+"</li>")
    return f'<div class="key"><h4>{x["c"]}</h4><ol class="{"in" if x["k"]=="match" else ""}">{"".join(out)}</ol></div>'
def main():
    L=parse(HERE/f"{LV}_{N}.src"); le=text(SEED/f"lesen/{LV}/{N}.md"); ho=text(SEED/f"hoeren/{LV}/{N}.md"); six=str(int(N))
    book=sum(len(x["q"]) for l in L for x in l["ex"])
    def gaps(t):
        G=re.findall(r"\[(\w+)\]"," ".join(p for s in t[1] for p in s["p"])); return G
    Q=lambda t:[q for s in t[1] for q in s["q"]]
    total=book+len(Q(le))+len(Q(ho))+len(gaps(le))+len(gaps(ho)); print("jami",total); assert total==200
    b=[]
    rows=""
    for l in L:
        rows+=f'<tr class="l{l["n"]}"><th><b>{l["n"]}</b></th><td>{l["t"]}<small>{l["d"]}</small></td><td class="cs">'+"".join(f'<span>{x["c"]}<u></u>/{len(x["q"])}</span>' for x in l["ex"])+f'</td><td class="r">/ {sum(len(x["q"]) for x in l["ex"])}</td></tr>'
    for c,nm,t in(("L","Lesen",le),("H","Hören",ho)):
        a,g=len(Q(t)),len(gaps(t)); rows+=f'<tr class="l{c}"><th><b>{c}</b></th><td>{nm}<small>{t[0][0]}</small></td><td class="cs"><span>{c}{six}.1<u></u>/{a}</span><span>{c}{six}.2<u></u>/{g}</span></td><td class="r">/ {a+g}</td></tr>'
    b.append(f'''<div class="cover"><div class="ctop"><span>DeutschMaster AI</span><span>A1</span></div><div class="ttl"><h1>Mashqlar<br>kitobi</h1><p><b>200</b>topshiriq</p></div><p class="sub">1–6-darslar · birinchi oraliq imtihongacha</p><p class="nm">Ism: <u></u> Boshlangan sana: <u class="s"></u></p><h2>Kitob bilan qanday ishlanadi</h2><ol class="how"><li><b>Avval dars, keyin kitob.</b> Ilovada darsni o‘ting, shundan keyin shu raqamli bo‘limni ishlang.</li><li><b>Qalam bilan, qoidaga qaramay yozing.</b> Esingizga tushirishga urinish so‘zni xotirada mustahkamlaydi.</li><li><b>Tekshiring.</b> Javoblar kitob oxirida. Yoki sahifani ilovada rasmga oling (Kutubxona → Mashqlar kitobi → Javoblarni tekshirish). Har mashqning kodi bor (masalan <b class="cd">2.3</b>), ilova shu kod bo‘yicha topadi. Rasmda kod ham, hamma javoblar ham ko‘rinsin.</li><li><b>Xatoni qayta ishlang.</b> Xato qilgan savolingizni belgilab qo‘ying va ertasi kuni qoidaga qaramay yana bajaring.</li></ol><h2>Mundarija va natijalarim</h2><table class="res">{rows}<tr class="tot"><th></th><td>Jami</td><td></td><td class="r">/ 200</td></tr></table><p class="lvl"><span><b>180–200</b> a’lo, oraliq imtihonga tayyorsiz</span><span><b>140–179</b> yaxshi, xatolarni qayta ishlang</span><span><b>140 dan kam</b> eng ko‘p xato qilgan darsingizni ilovada takrorlang</span></p></div>''')
    for l in L:
        b.append(f'<div class="lesson brk l{l["n"]}"><div class="start"><div class="lh"><span class="no">{l["n"]}</span><div><h2>{l["t"]}</h2><p>{l["d"]}</p></div></div><p class="rule"><span>Qoida</span>{md(l["rule"])}</p>'+exercise(l["ex"][0])+"</div>"+"".join(exercise(x) for x in l["ex"][1:])+"</div>")
    def tablet(t,seed): return '<div class="tab">'+"".join(f"<span>{w}</span>" for w in mix(gaps(t)+t[2],seed))+"</div>"
    def qs(t): return '<ol class="choice rd">'+"".join(f'<li><span class="q">{md(q)}</span>{opts(a)}</li>' for q,a,_ in Q(t))+"</ol>"
    # Lesen
    k=[0]
    def num(m): k[0]+=1; return f'<span class="ng"><i>{k[0]}</i></span>'
    body="".join(f'<h3>{s["h"][0]}</h3>'+"".join(f"<p>{re.sub(r'\[(\w+)\]',num,md(p))}</p>" for p in s["p"]) for s in le[1])
    gl="".join(f"<span><b>{e(x.split(' = ')[0])}</b> {e(x.split(' = ')[1])}</span>" for x in le[3])
    b.append(f'<div class="lesson lL go"><div class="lh"><span class="no">L</span><div><h2>Lesen: {le[0][0]}</h2><p>{le[0][1]}</p></div></div><p class="rule"><span>Vazifa</span>Matnni ikki marta o‘qing. Birinchi marta mazmunini tushuning, ikkinchi marta har raqamli bo‘sh joyga lavhadan so‘z tanlang. 16 ta so‘zdan 8 tasi ortiqcha.</p>{tablet(le,"L")}<div class="txt">{body}</div><p class="gl">{gl}</p></div>')
    slots=lambda n:'<ol class="slots">'+"<li><u></u></li>"*n+"</ol>"
    b.append(f'<div class="lesson lL brk"><section class="ex">{head(f"L{six}.1","choice","Matn bo‘yicha to‘g‘ri davomini doiraga oling.",len(Q(le)),"Lesen")}{qs(le)}</section><section class="ex">{head(f"L{six}.2","fill","Matndagi 1–8-bo‘sh joylarga tushadigan so‘zlarni shu yerga ko‘chiring.",len(gaps(le)),"Lesen")}{slots(len(gaps(le)))}</section>{FREE}</div>')
    hs=""
    for s in ho[1]:
        for p in s["p"]:
            if "[" in p:
                who,t=re.match(r"(\w+) \([mf]\): (.+)",p).groups(); S=re.split(r"(?<=[.!?]) ",t); i=[j for j,x in enumerate(S) if "[" in x][0]; sn=" ".join(S[max(0,i-1):i+1]) if len(S[i].split())<6 else S[i]
                hs+=f"<li><b>{who}:</b> {re.sub(r'\[\w+\]',gap,md(sn))}</li>"
    gl="".join(f"<span><b>{e(x.split(' = ')[0])}</b> {e(x.split(' = ')[1])}</span>" for x in ho[3])
    b.append(f'<div class="lesson lH brk"><div class="lh"><span class="no">H</span><div><h2>Hören: {ho[0][0]}</h2><p>{ho[0][1]}</p></div></div><p class="rule"><span>Vazifa</span>Suhbatni ilovada tinglang: Hören bo‘limi, 6-dars. Birinchi tinglashda H{six}.1 ni, ikkinchisida H{six}.2 ni bajaring.</p><p class="gl">{gl}</p><section class="ex">{head(f"H{six}.1","choice","Eshitganingiz bo‘yicha to‘g‘ri davomini doiraga oling.",len(Q(ho)),"Hören")}{qs(ho)}</section><section class="ex">{head(f"H{six}.2","fill","Eshiting va lavhadan mos so‘zni yozing. 16 ta so‘zdan 8 tasi ortiqcha.",len(gaps(ho)),"Hören")}{tablet(ho,"H")}<ol class="fill">{hs}</ol></section></div>')
    keys="".join(f'<h3 class="l{l["n"]}">{l["n"]}. {l["t"]}</h3>'+"".join(keyline(x) for x in l["ex"]) for l in L)
    for c,t,nm in(("L",le,"Lesen"),("H",ho,"Hören")):
        keys+=f'<h3>{nm}: {t[0][0]}</h3>'+keyline({"c":f"{c}{six}.1","k":"choice","q":Q(t)})+f'<div class="key"><h4>{c}{six}.2</h4><ol class="in">'+"".join(f"<li><b>{w}</b></li>" for w in gaps(t))+"</ol></div>"
    keys+='<h3>Namuna: o‘zim haqimda</h3><p class="smp">Guten Tag! Ich heiße Aziz Karimov. Ich bin 25 Jahre alt. Ich komme aus Usbekistan. Jetzt wohne ich in Bonn. Ich spreche Usbekisch, Russisch und Deutsch. Ich bin Arzt von Beruf und arbeite jeden Tag. Mein Hobby ist Kochen, und ich spiele auch gern Fußball.</p>'
    b.append(f'<div class="keys"><h2>Javoblar</h2><p class="kn">“ / ” belgisi bir nechta javob to‘g‘ri ekanini bildiradi. Boshqa to‘g‘ri so‘z tartibi ham bo‘lishi mumkin.</p><div class="cols">{keys}</div></div>')
    css=(HERE/"book.css").read_text(); out={}
    for v in("rang","qora"):
        h=B/f"{v}.html"; h.write_text(f'<!doctype html><html lang="uz" class="{v}"><meta charset="utf-8"><title>DeutschMaster AI. A1 mashqlar kitobi, 1–6-darslar</title><style>{css}</style><body>{"".join(b)}</body></html>')
        p=B/f"mashqlar_{LV}_{N}{'' if v=='rang' else '_oq-qora'}.pdf"
        subprocess.run([CHROME,"--headless=new","--no-sandbox","--disable-gpu","--no-pdf-header-footer",f"--print-to-pdf={p}",str(h)],check=True,capture_output=True); out[v]=p
    # kalit
    P={}
    for v,p in out.items():
        pg=subprocess.run(["pdftotext","-layout",p,"-"],capture_output=True,text=True).stdout.split("\f"); P[v]={}
        for i,t in enumerate(pg,1):
            if re.search(r"(?m)^\s*Javoblar",t) and i>7: break
            if i<2: continue
            for c in re.findall(r"(?m)^\s*([LH]?\d\.\d)(?=\s)",t): P[v].setdefault(c,i)
        print(v,len(pg)-1,"bet",p.stat().st_size//1024,"KB")
    assert P["rang"]==P["qora"],(P)
    K=["# A1 mashqlar kitobi, 1–6-darslar",""]
    for l in L:
        for x in l["ex"]:
            K.append(f'## {x["c"]} | {x["k"]} | {x["i"]} | {P["rang"][x["c"]]}')
            for j,(q,a,nt) in enumerate(x["q"]):
                q=q.replace("**",""); 
                if x["k"]=="match": a=[a[0],x["let"][j]]
                K.append(f'{q} = {" / ".join(a)}'+(f" # {nt}" if nt else ""))
            K.append("")
    (B/f"mashqlar_{LV}_{N}.md").write_text("\n".join(K)); print(P["rang"])
main()
