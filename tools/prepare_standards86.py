"""Private 4.6.2, 15-entry overlay. Guard Base pop-class tables and colony age."""
import re

from prepare_dpe46 import block, compact, need, read
from prepare_owners80 import PREFIX, spans

BASE = 'mod/local_2994821528/'
CLASSES = 'common/pop_categories/00_social_classes.txt'
GUARD = '\t\texists = owner'
RULE = re.compile(
    r'produces\s*=\s*\{\s*trigger\s*=\s*\{\s*'
    r'has_living_standard\s*=\s*\{\s*type\s*=\s*(living_standard_\w+)\s*\}\s*\}'
    r'\s*trade\s*=\s*(@trade_value_\w+)\s*\}')


def checked_table(game, entries, kind, length):
    key = 'pop_categories/living_standard_'+kind+'_production'
    rel = 'common/inline_scripts/'+key+'.txt'
    providers = [p for p in entries if p.endswith('/'+rel)]
    need(providers == [BASE+rel], 'Review living standard providers: '+kind)
    # Inspect the actual caller after owner resolution. Both the shadowed
    # and effective classes must still call this table as pop production.
    callers = {p for p,data in entries.items() if p.endswith('.txt') and key.encode() in data}
    need(callers == {BASE+CLASSES, PREFIX+CLASSES}, 'Review inline callers: '+kind)
    resources = block(block(read(game, CLASSES), kind), 'resources')
    need('category = pop_category_'+kind+'s\n' in resources
         and resources.count('inline_script = "'+key+'"') == 1, 'Changed class resources: '+kind)
    for name in callers:
        caller = entries[name].decode('utf-8-sig').replace('\r\n','\n')
        need(caller.count(key) == 1 and block(block(caller, kind), 'resources') == resources,
             'Review trade resource scope in '+name)

    raw = entries[BASE+rel].decode('utf-8')
    eol = '\r\n' if '\r\n' in raw else '\n'
    source = raw.replace('\r\n','\n')
    original = read(game, rel, length)
    items = list(spans(source))
    need(source.startswith(original) and len(items) == 17 and items[-1][1] == len(original)
         and all(name == 'produces' for name,_,_ in items), 'Review Base table: '+kind)
    rows = [source[start:end] for _,start,end in items]
    matches = [RULE.fullmatch(row) for row in rows]
    need(all(matches) and len({m[1] for m in matches}) == 17
         and matches[-1].groups() == ('living_standard_utilitarian', '@trade_value_very_high'),
         'Review living standard conditions or trades: '+kind)
    # Do not change implicit country resolution, standards or amounts.
    before = '\ttrigger = {\n\t\thas_living_standard = {'
    after = '\ttrigger = {\n'+GUARD+'\n\t\thas_living_standard = {'
    need(all(row.count(before) == 1 for row in rows), 'Review trade trigger layout')
    changed = source.replace(before, after)
    revised = [changed[i:j] for _,i,j in spans(changed)]
    need(len(revised) == 17 and all(row.count(after) == 1 for row in revised)
         and changed.count(GUARD) == 17 and changed.replace(GUARD+'\n','').replace('\n',eol) == raw,
         'Unexpected change outside the owner guards: '+kind)
    return PREFIX+rel, changed.replace('\n',eol).encode('utf-8')


def prepare(game, entries, order):
    need(len(order) == 15 and order[0] == 'mod/local_2994821528.mod'
         and order[-1] == 'mod/sihai_local80.mod', 'Expected 15-entry Base profile')
    # Stage neither table unless both pass.
    updates = dict(checked_table(game, entries, kind, size)
                   for kind,size in (('ruler',2038), ('specialist',1996)))
    # 4.6.2 checks that colonization has finished before asking the
    # colony's age. Keep Base's separate population/capital exceptions.
    path = PREFIX+'common/game_rules/expanded_undercoat_rules.txt'
    rules = entries[path].decode('utf-8')
    current = block(rules,'can_colony_auto_migrate')
    vanilla = block(read(game,'common/game_rules/00_rules.txt'),'can_colony_auto_migrate')
    guard = 'AND = { is_under_colonization = no colony_age > 60 }'
    need(compact(guard) in compact(vanilla)
         and 'fail_text=AUTO_MIGRATE_COLONY_TOO_NEWOR={colony_age>60pop_amount>2000is_capital=yes' in compact(current)
         and rules.count(current)==1 and current.count('colony_age > 60')==1,
         'Review effective migration eligibility in Base and game')
    revised=rules.replace(current,current.replace('colony_age > 60',guard))
    list(spans(revised))
    updates[path]=revised.encode('utf-8')
    entries.update(updates)
