"""Telefonsiz sinov serveri (127.0.0.1:8765): haqiqiy sahifalar va core/, lekin AI, ovoz, Google va yangi versiya javoblari soxta."""
import sys,os,shutil
from pathlib import Path
P=str(Path(__file__).resolve().parents[1])
sys.path.insert(0,P); H='/tmp/dev'; shutil.rmtree(H,ignore_errors=True); os.makedirs(H); os.environ['DEV_HOME']=H
import dev_server as d
from mobile import state
# Yangi versiyalar sahifasi: haqiqiy core/updates.py shu yerdagi soxta relizni yuklaydi. /tmp/upd: "ok", "bad" (buzilgan fayl), "net" (aloqa yo‘q), bo‘sh (yangisi yo‘q)
import hashlib,json,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
APK=os.urandom(3_000_000)
class Releases(BaseHTTPRequestHandler):
    def do_GET(self):
        mode=open('/tmp/upd').read().strip() if os.path.exists('/tmp/upd') else ''
        if mode=='net': self.connection.close(); return
        if self.path.endswith('.json'):
            body=json.dumps(dict(version='99.0.0' if mode else config.APP_VERSION,notes=['Sinov izohi'],files=dict(android=dict(name='DeutschMaster_AI_99.0.0.apk',size=len(APK),sha256=hashlib.sha256(APK).hexdigest())))).encode()
        else: body=APK if mode!='bad' else bytes(len(APK))
        self.send_response(200); self.send_header('Content-Length',str(len(body))); self.end_headers()
        try:
            for k in range(0,len(body),300_000): self.wfile.write(body[k:k+300_000]); time.sleep(.25)
        except OSError: pass
    def log_message(self,*a): pass
page=ThreadingHTTPServer(('127.0.0.1',0),Releases); threading.Thread(target=page.serve_forever,daemon=True).start()
state.start(H,str(d.MAIN/'assets/res'),d.Browser())
from core import tts_stt,config
config.UPDATE_PAGE=f'http://127.0.0.1:{page.server_port}'
from core.ai_client import AIError
wav=(d.MAIN/'assets/res/assets/sounds/marimba.wav').read_bytes()[:30000]
def syn(ph):
    for p in ph: p.cache_path().write_bytes(wav)
    return []
tts_stt.synthesize_parts=syn
from core import srs
E=state.State.engine
from core import tutor as shape
def talk(h,**k):
    """Haqiqiy javobning tuzilishi: ikki tilli bo‘laklar, savol, namuna va yordam bosqichi."""
    words=k['practice']; wanted=shape.help_wanted(h,k['tutor_id']); example=dict(text='Ich fahre morgen mit dem Bus zur Arbeit.',meaning='Men ertaga ishga avtobusda boraman.')
    lines=shape.helped_lines([dict(text='Das ist schön!',meaning='Bu juda yaxshi!')],shape.last_example(h),wanted)
    parts=[dict(kind='line',**one) for one in lines]+[dict(kind='explain',text='mit dan keyin doim Dativ keladi.',meaning=''),dict(kind='question',text='Wie fährst du morgen zur Arbeit?',meaning='Ertaga ishga qanday borasan?')]
    return dict(parts=parts,segments=shape.segments(parts,'de','uz','uz'),text=shape.as_text(parts),example=example,asked=words[-1]['id'] if words else 0,helped=wanted,
        correction=None if wanted else dict(you_said='Ich bin heißen',correct='Ich heiße Ali',why='heißen fe’li o‘zi yetadi.'),new_words=[] if wanted else [dict(lemma='Rakete',pos='n',article='die',plural='Raketen',uz='raketa')],
        used=[] if wanted else [w['id'] for w in words[:1]],missed=[] if wanted else [w['id'] for w in words[1:2]])
E.tutor_reply=talk
def find(text,level,topic):
    if 'qqq' in text: return None
    if 'net' in text: raise AIError('network','Internet yo‘q.')
    return dict(level=level,topic='',lemma='Stauraum',pos='n',article='der',plural='Stauräume',forms='',uz='yuk joyi',example_de='Der Stauraum ist groß.',example_uz='Yuk joyi katta.')
E.find_word=find
from core import own_words
E.make_own_items=lambda lesson,words: [dict(exercise=n,word=srs.headword(w),prompt=f'Das ___ {srs.headword(w)}. (sein)',answer='ist',wrong=['bin','sind'],sentence=f'Das ist {srs.headword(w)}.',note='sein: das ist')
    for w in words for n,x in own_words.usable(lesson) if x.kind in ('fill','choice')]
E.solve_own_items=lambda lesson,items: [True]*len(items)
E_old=lambda l,w,g: dict(uz='Men har kuni nemis tilini o‘rganaman.',de='Ich lerne jeden Tag Deutsch.',hint='Fe’l ikkinchi o‘rinda.',words=[srs.headword(x) for x in w])
ok=dict(ok=True,note='');E.analyse_sentence=lambda *a,**k:dict(message='',status='minor',artikel=ok,wortstellung=dict(ok=False,note='Fe’l 2-o‘rinda turadi.'),verb=ok,kasus=ok,natural='Ich lerne jeden Tag Deutsch.',natural_note='',wrong_words=[])
E.second_opinion=lambda i,a,l:dict(ok=True,note='Bu ham to‘g‘ri variant.')
state.State.client.has_any_key=lambda *a:True
E.grade_writing=lambda *a:dict(total=72,scores=[dict(title='Grammatika',score=18,max=25,comment='Yaxshi')],checks=[dict(label='Punkt 1',ok=True,comment='bor')],corrections=[dict(original='Ich bin gehen',corrected='Ich gehe',type='Fe’l',why='bin ortiqcha')],model_text='Liebe Anna,\nich komme.',summary='Yaxshi harakat.')
def read_page(jpeg,book):
    from PIL import Image; import io
    size=Image.open(io.BytesIO(jpeg)).size; print('RASM',size,len(jpeg),flush=True)
    if os.path.exists('/tmp/noai'): raise AIError('network','Internet yo‘q.')
    return [dict(code='1.1',answers={1:'b',2:'A)',3:'c'},unsure=[2]),dict(code='2.3',answers={1:'Ich bin Arzt',2:'Haus das ist alt',3:'Wir sind heute zu Hause.'},unsure=[1])]
E.read_page=read_page
def review(lesson,prompts,text):
    if os.path.exists('/tmp/noai'): raise AIError('network','Internet yo‘q.')
    return dict(corrected=text+' (tuzatilgan)',mistakes=[dict(original='Ich bin heißen',corrected='Ich heiße',why='bin ortiqcha.')],praise='Zo‘r!')
E.review_own=review
E.explain_word=lambda w,s,l:dict(lemma=w,pos='x',article='',plural='',forms='',uz='AI ma’nosi',note='Shu gapdagi izoh.')
E.translate=lambda s,l:dict(uz='Bu gapning tarjimasi.',note='Izoh.')
state.State.client.available=lambda:dict(gemini=True,groq=False)
from core import dates
from datetime import datetime,timedelta
dates.now=lambda:datetime.now()+timedelta(days=int(open('/tmp/days').read()) if os.path.exists('/tmp/days') else 0)
real=E.grade_exam
def down():
    if os.path.exists('/tmp/noai'): raise AIError('network','Internet yo‘q.')
E.grade_letter=lambda l,t,v:(down(),dict(share=.8,marks=[(u.title,'half' if i else 'full','Izoh '+u.title) for i,u in enumerate(l.units)],corrected='Ich heiße Ali.',summary='Yaxshi.'))[1]
E.check_translation=lambda t,a:(down(),dict(lines=[dict(result=['full','half','none'][i%3],comment='AI izohi.' if i%3 else '',better='',missed=[l.de.split()[-1].strip('.?!')] if i%3 else []) for i,l in enumerate(t.lines)],summary='Umumiy xulosa.'))[1]
def grade(a,g):
    if not os.path.exists('/tmp/grade'): return real(a,g)
    for u in a.waiting()[g]: a.mark(u,.75,'AI izohi','Besser so.')
    return dict(summary='Umumiy maslahat '+g,corrected='Korrigiert')
E.grade_exam=grade
import requests,threading,time
from urllib.parse import urlsplit,parse_qs
from core import google_drive as g
class R:
    def __init__(s,c,b=None,content=b''): s.status_code,s._b,s.content,s.ok=c,b or {},content,c<400
    def json(s): return s._b
drive={}; opened=[]; flags={'api':0}
def request(m,u,**k):
    if u==g.PROFILE: return R(200,{'email':'test@example.com'})
    flags['api']+=1
    if flags['api']<2: return R(403,{'error':{'status':'SERVICE_DISABLED'}})
    if m=='GET' and u==g.FILES: return R(200,{'files':[{'id':'1'}] if 'f' in drive else []})
    if m=='GET': return R(200,content=drive['f'])
    if 'multipart' in str(k.get('params')): drive['f']=b''; return R(200)
    drive['f']=k['data']; return R(200)
A=state.State.sync.account; A._http.request=request
if os.path.exists('/tmp/onestep'): A._shared=dict(client_id='99-shared',client_secret='z')
A._http.post=lambda u,data,timeout: R(200,{'access_token':'a','refresh_token':'r','scope':g.SCOPES,'expires_in':3600})
def openUrl(self,u):
    opened.append(u); print('OPEN',u[:90],flush=True)
    if u.startswith(g.AUTH):
        q=parse_qs(urlsplit(u).query)
        threading.Timer(2.5,lambda: requests.get(q['redirect_uri'][0],params=dict(code='c',state=q['state'][0]))).start()
d.Browser.openUrl=openUrl
if len(sys.argv)>1: state.State.db.set_setting('tutor','friend_f')
d.ThreadingHTTPServer(('127.0.0.1',8765),d.Handler).serve_forever()
