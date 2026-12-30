"""Offline bilateral fixtures. Read the real branches, never the game or a save."""
from decimal import Decimal
from pathlib import Path
import operator
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need


def read(folder, files):
    for filename in files.split():
        yield from statements(DEFAULT / folder, f'sihai_{filename}.txt')


EFFECT = {k: v for k, v, _ in read('common/scripted_effects', 'plan player ratify79')}
GATE = {k: v for k, v, _ in read('common/scripted_triggers', 'player anchor79 ratify79')}
EVENT = {int(named(v, 'id').split('.')[1]): v for k, v, _ in read('events', 'ratify79 player')
         if k == 'country_event'}
# Hold the unrelated eligibility, authority, peace, consent and preferences constant.
YES = {'has_communications', 'sh_028_active', 'sh_pass37_consent', 'is_democratic_authority',
       'has_global_flag', 'exists'}
NO = {'is_imperial_authority', 'is_gestalt', 'is_at_war', 'is_at_war_with', 'is_hostile',
      'is_same_value', 'is_multiplayer', 'sh_ratify97_follow',  # notification only
      'has_rival', 'has_closed_borders', 'has_defensive_pact', 'is_in_federation_with',
      'sh_muster_peer', 'sh_sensitive_link', 'sh_hurt28_unresolved', 'sh_transit83_veto',
      'sh_anchor79_limit', 'is_militarist', 'is_xenophobe', 'is_xenophile', 'sh_anchor79_interest',
      'sh_pass37_security', 'sh_pass37_interest', 'sh_contested79', 'sh_assured',
      'sh_rep28_reliable', 'sh_rep28_cautious', 'sh_route56_credit'}
OPS = {'=': operator.eq, '>': operator.gt, '<': operator.lt}
TRADE, SCIENCE, PASSAGE = 'sh_ratify89_trade', 'sh_ratify89_science', 'sh_ratify88_passage'


class Pair:
    """root is the observer, from is the human. Reverse the pact callback when requested."""
    def __init__(self, level, source=TRADE, ai_peer=False):
        self.level, self.source, self.day = level, source, 0
        self.ai_peer = ai_peer
        self.flags, self.variables, self.due = {}, {}, []
        self.run(EFFECT['sh_d35_init'])

    def has(self, flag, here='root'):
        return self.flags.get((here, flag), 0) > self.day

    def mark(self, flag, here='root', days=99999):
        self.flags[here, flag] = self.day + days

    def holds(self, rows, here='root'):
        return all(self.test(row, here) for row in rows)

    def test(self, row, here):
        k, v, loc = row
        if k in ('OR', 'NOR', 'AND', 'NOT', 'NAND'):
            hits = (self.test(r, here) for r in v)
            return all(hits) == (k == 'AND') if k in ('AND', 'NAND') else any(hits) == (k == 'OR')
        if k in ('root', 'from', '$PEER$'):
            return self.holds(v, 'from' if k == '$PEER$' else k)
        if k == 'has_country_flag':
            return self.has(v.replace('$PEER$', 'from'), here)
        if k == 'is_difficulty':
            return OPS[row.operator](self.level, int(v))
        if k == 'check_variable':
            return self.variables[named(v, 'which')] == Decimal(named(v, 'value'))
        if k == 'is_ai':
            return (here == 'root' or self.ai_peer) == (v == 'yes')
        if k == 'sh_player28':
            return (here == 'from' and not self.ai_peer) == (v == 'yes')
        if k in ('has_commercial_pact', 'has_research_agreement'):
            return (k == 'has_commercial_pact') == (self.source == TRADE)
        if k in YES or k in NO:
            return (k in YES) == (v != 'no')
        if k in GATE:
            if isinstance(v, list):
                need(named(v, 'PEER') in ('from', '$PEER$'), f'Unexpected partner {k} {loc}')
            return self.holds(GATE[k], here) == (v != 'no')
        raise ValueError(f'Unsupported condition {k} at {loc}')

    def run(self, rows, here='root'):
        taken = False
        for k, v, loc in rows:
            if k in ('limit', 'log', 'sh_d77_profile'):
                continue
            if k in ('if', 'else_if', 'else'):
                if k == 'if':
                    taken = False
                if not taken and self.holds(named(v, 'limit', []), here):
                    self.run(v, here)
                    taken = True
            elif k == 'from':
                self.run(v, 'from')
            elif k == 'set_variable':
                self.variables[named(v, 'which')] = Decimal(named(v, 'value'))
            elif k == 'set_country_flag':
                self.mark(v, here)
            elif k == 'set_timed_country_flag':
                days = int(named(v, 'days', 0)) + 360 * int(named(v, 'years', 0))
                self.mark(named(v, 'flag').replace('$PEER$', 'from'), here, days)
            elif k == 'remove_country_flag':
                self.flags.pop((here, v.replace('$PEER$', 'from')), None)
            elif k == 'country_event':
                need(named(v, 'id') == 'sihaiwater.7901' and named(named(v, 'scopes'), 'from')
                     in ('from', '$PEER$'), 'Hearing changed partner')
                self.due.append(self.day + int(named(v, 'days')))
            elif k in EFFECT:
                need(v == 'yes' or named(v, 'PEER') == 'from', 'Unexpected effect partner')
                self.run(EFFECT[k], here)
            else:
                raise ValueError(f'Unsupported effect {k} at {loc}')

    def event(self, number):
        rows = EVENT[number]
        if self.holds(named(rows, 'trigger')):
            self.run(named(rows, 'immediate'))

    def offer(self):
        # Conditional on reaching .7420 with room to send an invitation.
        draw = named(named(EVENT[7420], 'immediate'), 'random_list')
        offer, wait = draw
        need(named(named(offer[1], 'from'), 'sh_route28_send') == 'yes', 'Invitation moved')
        def weight(branch):
            w = Decimal(branch[0])
            for k, clause, _ in branch[1]:
                if k == 'modifier' and self.holds([row for row in clause if row[0] != 'factor']):
                    w *= Decimal(named(clause, 'factor'))
            return w
        yes = weight(offer)
        return yes / (yes + weight(wait))

    def hear(self):
        need(self.due == [75], 'Expected one 75-day hearing')
        self.day = self.due.pop()
        self.event(7901)
        return self.has('sh_ratify79_vote@from')


def test_levels():
    print('档位  无记录  已批准援助信用  明确爽约  爽约第4年后  玩家/AI记忆年限  协定复议获批')
    last_credit, last_gap = 1, 1
    for level in range(7):
        a = Pair(level)
        base = a.offer()
        a.mark('sh_aid28_proven@from')
        a.run(EFFECT['sh_ratify79'])
        need(a.hear(), 'Independent corroborated aid was rejected')
        credit = a.offer()
        b = Pair(level)
        b.mark('sh_route28_round@from')
        b.run(EFFECT['sh_gap35_note'])
        need(b.offer() == base, 'Silence was counted as a broken promise')
        b.mark('sh_route28_reply@from')
        b.run(EFFECT['sh_gap35_note'])
        gap = b.offer()
        years = b.flags['root', 'sh_gap35@from'] // 360
        need(years == b.variables['sihai_memory_years'], 'Wrong expiry')
        b.day = 4 * 360
        late = b.offer()
        need(late == (base if years <= 4 else gap), 'Wrong 4-year result')
        b.day = years * 360 - 1
        need(b.offer() == gap and not b.holds(GATE['sh_ratify89_intake']), 'Gap lost too early')
        b.day += 2
        need(b.offer() == base and b.holds(GATE['sh_ratify89_intake']) == (level > 2),
             'Expired memory still counts')
        ai = Pair(level, ai_peer=True)
        ai.mark('sh_route28_round@from')
        ai.run(EFFECT['sh_gap35_note'])
        ai_years = ai.flags['root', 'sh_gap35@from'] // 360
        need(ai_years == 12, 'Player memory length leaked into AI pair')
        need(last_credit > credit > base > gap and last_gap > gap, 'Inverted or missing effect')
        last_credit, last_gap = credit, gap
        c = Pair(level)
        if c.holds(GATE['sh_ratify89_intake']):
            c.mark(TRADE + '@from', days=360)
            c.run(EFFECT['sh_ratify89_submit'])
            c.hear()
        vote = c.has('sh_ratify79_vote@from')
        need(vote == c.has('sh_ratify97_passed@from') == (level > 2), 'Review threshold')
        print(level, *(f'{v:.2%}' for v in (base, credit, gap, late)), f'{years}/{ai_years}', int(vote))


def test_replacement():
    for source, event in ((TRADE, 9701), (TRADE, 9703), (SCIENCE, 9702), (PASSAGE, 9702)):
        for actor, peer in (('root', 'from'), ('from', 'root')):
            # Lone evidence, no pending or passed ticket. Preserve the other pact,
            # independent aid, a different peer's observation and the intake cooldown.
            case = Pair(5, source)
            case.mark(source + '@' + peer, actor)
            keep = [source + '@third', 'sh_aid28_proven@' + peer, 'sh_ratify88_rest@' + peer]
            for flag in keep:
                case.mark(flag, actor)
            case.event(event)
            need(not case.has(source + '@' + peer, actor) and all(case.has(f, actor) for f in keep),
                 'Replacement retained old evidence or lost independent history')
        for action in ('retained', 'replaced', 'other_treaty', 'gap', 'aid'):
            case = Pair(5, source)
            case.mark(source + '@from', days=360)
            case.run(EFFECT['sh_ratify79' if source == PASSAGE else 'sh_ratify89_submit'])
            case.day = 30
            if action == 'gap':
                case.mark('sh_gap35@from')
            if action == 'aid':
                case.mark('sh_aid28_proven@from')
            if action in ('aid', 'replaced'):
                case.event(event)
            if action == 'other_treaty':
                case.event(9702 if source == TRADE else 9701)
            need(case.hear() == (action in ('retained', 'other_treaty', 'aid')),
                 f'Unexpected hearing result for {event} and {action}')
            if action == 'retained':
                need(case.holds(GATE['sh_ratified79']), 'Valid approval lost')
                case.event(event)
                need(case.has('sh_ratify79_vote@from') and not case.holds(GATE['sh_ratified79']),
                     'Remove the stale justification, not the vote history')


if __name__ == '__main__':
    test_levels()
    test_replacement()
    print('原协定、重签和双方清理对照通过。')
