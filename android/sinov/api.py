"""A1 ning 1–6-darslarini o‘tilgan qilib to‘ldiradi. fake.py ishlab turganda."""
import requests,json
def c(m,**a):
    r=requests.post('http://127.0.0.1:8765/api/'+m,data=json.dumps(a)).json()
    if 'error' in r: raise SystemExit(f'{m} {a}: {r}')
    return r['ok']
h=c('home');print(json.dumps(h,ensure_ascii=False)[:1800])
def answer(kind,**k):
    x=c('exercise_start',type=kind,**k)
    for i,it in enumerate(x['items']):
        if it['kind']=='match': c('exercise_match',session=x['session'],index=i,ok=True)
        else: c('exercise_answer',session=x['session'],index=i,answer=it['answer'])
    return c('exercise_finish',session=x['session'])
for n in range(1,7):
    l=c('lesson',number=n)
    c('finish_step',number=n,step='video')
    c('finish_step',number=n,step='words')
    if n==1:
        assert not l['test_open']
    t=c('cloze_text',level='A1',number=n)
    from itertools import permutations
    import sys; from pathlib import Path; sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app/src/main/python')); sys._MEIPASS=str(Path(__file__).resolve().parents[1]/'app/src/main/assets/res')
    from core import cloze
    good=[g.answers[0] for g in cloze.of('A1',n).gaps]
    q=c('cloze_check',level='A1',number=n,answers=good); assert q['score']==100
    c('finish_step',number=n,step='cloze',score=q['score'])
    r=answer('test',lesson=n);assert r['score']==100,r
print('exam',r['lesson']['exam'],r['lesson']['following'],r['lesson']['days'] if 'days' in r['lesson'] else '')
p=c('course_path');print(p['exam'],p['stages'][0]['lessons'][0])
print(c('checkpoint_page',level='A1',number=6)); b=c('checkpoint_begin',level='A1',number=6);print(b)
answer('questions');t=c('cloze_text');q=c('cloze_check',level=t['level'],number=t['number'],answers=t['bank'][:len(t['parts'])-1],in_run=True);print(q);answer('tasks')
print(c('checkpoint_finish',text='Ich heiße Ali'))
print(c('topic_start',level='A1',number=2));answer('topic');t=c('cloze_text');c('cloze_check',level=t['level'],number=t['number'],answers=t['bank'][:len(t['parts'])-1],in_run=True);print(c('topic_finish'))
for m in ('home','next_task','alarm_state','schedule','cards_today','cards','video_home','translate_home','settings','games','sentence_topics','mistakes','words'):print(m,str(c(m))[:700])
for i in range(1,104):
    try:c('grammar_video',number=i)
    except SystemExit as e:print(e);break
for u in c('video_home')['talk']['rows']:c('unit',number=u['number'])
for L in ('A1','A2','B1','B2'):
    for g in c('translate_home',chosen=L)['groups']:
        for x in g['texts']:c('translate_open',id=x['id'])
x=c('video_home')['grammar'];print(answer('video',number=24))
