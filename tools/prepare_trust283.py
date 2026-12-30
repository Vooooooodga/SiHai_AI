"""Guard two country-to-country changes in a private copy of the local event."""
from prepare_dpe46 import block, compact, need, read
from prepare_eed80 import event_spans

REL = 'events/shroud_events.txt'


def prepare(game, base):
    path = base / REL
    need(not path.exists() and not path.is_symlink(), 'Review shroud event provider')
    original = read(game, REL)
    spans = [(i, j) for key, kind, i, j in event_spans(original)
             if key == 'shroud.4241' and kind == 'country_event']
    need(len(spans) == 1, 'Review shroud raid event')
    i, j = spans[0]
    event = original[i:j]
    changed = event
    for name, sign in (('mindwarden', 'positive'), ('shroudwalker', 'negative')):
        owner = block(event, 'event_target:' + name + '_enclave_country')
        trust = block(owner, 'add_trust')
        need(compact(trust) == 'add_trust={who=rootamount=@' + sign + '_opinion}'
             and changed.count(trust) == 1, 'Review raid trust scope ' + name)
        pad = trust[:trust.index('add_trust')]
        guarded = (pad + 'if = {\n' + pad + '\tlimit = { NOT = { is_same_value = root } }\n'
                   + '\n'.join('\t' + line for line in trust.splitlines()) + '\n' + pad + '}')
        changed = changed.replace(trust, guarded, 1)
    data = (original[:i] + changed + original[j:]).encode('utf-8')
    with path.open('xb') as stream:
        stream.write(data)
    need(path.read_bytes() == data, 'Could not verify local trust guards')
