"""Private diagnostic profile only. Avoid concurrent orders of five common holdings.

4.6.2 common/buildings/00_example.txt distinguishes allow from cancellation
and destruction. The engine still chooses, queues, pays and owns completion.
Never copy the generated stock file to the repository or a public package.
"""
import re
from prepare_dpe46 import need, read, masked
from prepare_owners80 import PREFIX, spans

REL = 'common/buildings/15_overlord_holdings.txt'
KINDS = ('holding_garrison','holding_orbital_assembly_complex',
         'holding_propaganda_office','holding_satellite_campus','holding_emporium')


ELIGIBLE = '''                exists = owner
                owner = {
                    is_ai = yes
                    is_country_type = default
                    is_subject = yes
                    exists = overlord
                    overlord = { is_ai = yes is_country_type = default }
                }
'''


def queued(key):
    # 4.6.2 rejects has_building_construction for non-normal owner types.
    return ('num_buildings = { type = ' + key +
            ' owner_type = subject_holding in_construction = yes value > 0 }')


def peer_tests(this):
    # The same order must not reject itself when construction is rechecked.
    # All five have planet_limit=1. Leave same-type duplication to the game.
    return '\n'.join('                    ' + queued(key)
                      for key in KINDS if key != this)


def guard(this):
    peers = peer_tests(this)
    return '''
        NOT = {
            AND = {
''' + ELIGIBLE + '''                OR = {
''' + peers + '''
                }
            }
        }
'''


def prepare(game,entries,order):
    need(len(order)==15 and order[-1]=='mod/sihai_local80.mod'
         and not any(k.endswith('/'+REL) for k in entries),'Review holding provider')
    src=read(game,REL)
    rows=list(spans(src))
    need(tuple(k for k,_,_ in rows[:5])==KINDS and len(rows)==30,'Review 4.6.2 holdings')
    changes=[]
    result=src
    for key,start,end in reversed(rows[:5]):
        block=src[start:end]
        body=masked(block)
        need('owner_type = subject_holding' in body and re.search(r'\bplanet_limit\s*=\s*1\b',body)
             and 'has_building_construction' not in body,'Review construction constraints '+key)
        offset=body.index('{')+1
        allows=[(i,j) for k,i,j in spans(body[offset:-1]) if k=='allow']
        need(len(allows)==int(key=='holding_propaganda_office'),'Review existing allow '+key)
        if allows:
            pos=start+offset+allows[0][1]-1
            new=guard(key)
        else:
            pos=end-1
            new='    allow = {'+guard(key)+'    }\n'
        result=result[:pos]+new+result[pos:]
        changes.append((pos,new))
    need([k for k,_,_ in spans(result)]==[k for k,_,_ in rows],'Changed holding definition set')
    check=result
    for pos,new in reversed(changes):
        need(check[pos:pos+len(new)]==new,'Order guard moved')
        check=check[:pos]+check[pos+len(new):]
    need(check==src,'Unexpected changes outside holding guard')
    entries[PREFIX+REL]=result.encode('utf-8')
    print('Test only: guard simultaneous AI orders for five common subject holdings on one colony')
