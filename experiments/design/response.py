"""Read-only replay for the controlled report trials. No game access."""
from check import audit,qa
import json
if not __debug__: raise SystemExit('requires assertions')

q=qa('T4')
file='sihai_qa/events/assign.txt'
assert q[file].count(b'limit = { always = yes } sh_screen_learn = yes')==1
q[file]=q[file].replace(b'limit = { always = yes } sh_screen_learn = yes',b'limit = { always = no } sh_screen_learn = yes')
assert q==qa('T5')
for n in ('T3','T4','T5'):
    assert b'set_policy' not in qa(n)[file]
short=audit('T3',[4,6,30,52,90],90)
assert not short['signals'] and not short['callbacks']
assert (50,1,'ok owner') not in short['diagnostics']
dates=[4,6,30,90,152,180,360,540,720]
a,b=(audit(n,dates) for n in ('T4','T5'))
assert a['hosts']==b['hosts']
for d in dates[:4]: assert a['observations'][d]==b['observations'][d]
assert a['signals']==[(107,'first'),(127,'review'),(151,'policy locked')]
assert b['signals']==[(107,'first')]
assert a['callbacks']==[(151,1)] and not b['callbacks']
for x in (a,b):
    for d in (6,30,90): assert (d,1,'resetting') in x['diagnostics']
    for d in (107,109):
        for body in ('simulate 4','qualified','identifiable'):
            assert (d,1,body) in x['diagnostics']
    assert (127,1,'later 4') in x['diagnostics']
    assert (150,1,'preflight 4') in x['diagnostics']
    for flag in ('owner','war','gap','means','combat','intel','yard','stock','energy','alloys','capacity'):
        assert (150,1,'ok '+flag) in x['diagnostics']
    assert ((150,1,'ok pending') in x['diagnostics'])==(x is a)
    for d in dates[4:]:
        state=x['observations'][d][1]
        assert state['policy']==('strike_wing' if x is a else 'battleline')
        assert state['lock']==('locked' if x is a else 'unlocked')
    assert x['observations'][152][1]['plan']==(['screen'] if x is a else ['gunship'])

def builds(x): return [(d,role,c) for d,i,role,c in x['builds'] if i==1]
assert builds(a)[:2]==builds(b)[:2]==[(113,'gunship','unobserved'),(173,'gunship','unobserved')]
assert builds(a)[2:]==[(d,'screen','found') for d in (233,293,413,473,533)]
assert builds(b)[2:]==[(d,'gunship','unobserved') for d in (233,353,413,473)]
for t in [233,413,473]:
    assert any(s[0]==t for s in builds(a)) and any(s[0]==t for s in builds(b))
print(json.dumps(dict(ships={'T4':builds(a),'T5':builds(b)},T3=short,T4=a,T5=b),ensure_ascii=False,indent=2))
