"""Mutate copies of the public load event in memory. Never read a save."""
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_save_surface import (ROOT, PREFIX, EVENT, bind_outpost_owner, check_load_activation,
                                code, event_bodies, surface)


class LoadActivation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = ROOT / PREFIX
        scripts = {'events/sihai_start.txt':(root / 'events/sihai_start.txt').read_bytes()}
        cls.body = ' '.join(event_bodies(scripts)['sihaiwater.550'].split())
        cls.actions = code((root / 'common/on_actions/sihai.txt').read_bytes())

    def validate(self, body=None, hooks=None, kind='event', extra=''):
        body = self.body if body is None else body
        hooks = self.actions if hooks is None else hooks
        check_load_activation({'sihaiwater.550':body},{'sihaiwater.550':kind},hooks,
                              '\n'.join((hooks,body,extra)))

    def test_current_load(self):
        self.validate(extra='sh234_charted = yes save_event_target_as = sh234_first_post')

    def test_unique_global_hook(self):
        for args in [dict(kind='country_event'),dict(hooks=''),dict(hooks=self.actions*2),
                     dict(extra='event = { id = sihaiwater.550 }')]:
            with self.subTest(args=list(args)),self.assertRaises(ValueError):
                self.validate(**args)

    def test_migration_guards_and_scope(self):
        for old,new in [
            ('has_country_flag = sh_start ',''),
            ('has_country_flag = sh_campaign_028 ',''),
            ('OR = { exists = event_target:sh234_fleet@this exists = event_target:sh234_site@this }',''),
            ('is_owned_by = prev ',''),('is_controlled_by = prev ',''),
            ('event_target:sh234_site@this','event_target:sh234_site@root'),
            ('remove_star_flag = sh234_scout@prev','remove_star_flag = sh234_scout@root'),
            ('clear_global_event_target = sh234_fleet@this',''),
            ('clear_global_event_target = sh234_site@this',''),
            ('remove_country_flag = sh234_hold','remove_country_flag = sh232_live'),
            ('remove_country_flag = sh234_notice','sh_mode30_tick = yes'),
            ('sh_runtime71_begin = yes',''),('is_multiplayer = no','is_multiplayer = yes'),
            ('country_event = { id = sihaiwater.389 }',''),
            ('sh_bridge39_clear = yes',''),('sihaiwater.553','sihaiwater.307'),
        ]:
            with self.subTest(old=old):
                self.assertIn(old,self.body)
                with self.assertRaises(ValueError):
                    self.validate(body=self.body.replace(old,new,1))

    def test_all_retired_state_is_cleared_only_once(self):
        removals = re.findall(r'remove_\w+_flag = sh(?:234|242)_\w+(?:@prev)?',self.body)
        self.assertEqual(len(removals),9)
        for operation in removals:
            with self.subTest(op=operation),self.assertRaises(ValueError):
                self.validate(body=self.body.replace(operation,''))
        for operation in ['save_global_event_target_as = sh234_fleet@root',
                          'has_star_flag = sh242_idle@root','set_country_flag = sh234_search',
                          'set_variable = { which = sh234_best value = 0 }']:
            with self.subTest(op=operation),self.assertRaises(ValueError):
                self.validate(extra=operation)


class OutpostOwner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = ROOT / PREFIX
        cls.event = (root / 'events/sihai_settlement.txt').read_bytes()
        cls.hook = (root / 'common/on_actions/sihai_settlement.txt').read_bytes()

    def validate(self, old='', new='', hook=None):
        if old:
            self.assertIn(old.encode(),self.event)
        raw = self.event.replace(old.encode(),new.encode()) if old else self.event
        actions = code(self.hook if hook is None else hook)
        scripts = {'events/sihai_settlement.txt':raw}
        ids = {eid:kind for kind,eid in EVENT.findall(code(raw))}
        writes,reads,*_ = surface(scripts)
        previous = writes.copy(),reads.copy()
        bind_outpost_owner(ids,event_bodies(scripts),actions,code(raw)+'\n'+actions,writes,reads)
        self.assertEqual(writes-previous[0],{('ship','sh_settle_post@owner')})
        self.assertEqual(reads-previous[1],{(op,'star','sh_chart28_mine@root.owner') for op in ('has','remove')})

    def test_three_historical_uses_only(self):
        self.validate()

    def test_must_prove_country_and_system(self):
        with self.assertRaises(ValueError):
            self.validate(hook=self.hook*2)
        for old,new in [
            ('id = sihaiwater.244 days = 1','id = sihaiwater.244 days = 2'),
            ('from = root.solar_system','from = root.owner'),
            ('NOT = { exists = from }','NOT = { exists = root }'),
            ('NOT = { is_owned_by = root }','NOT = { is_owned_by = prev }'),
            ('NOT = { is_controlled_by = root }','NOT = { is_controlled_by = prev }'),
            ('solar_system = { is_same_value = from }','solar_system = { is_same_value = prev }'),
            ('has_star_flag = sh_chart28_mine@root','has_star_flag = sh_chart28_mine@prev'),
            ('from = { remove_star_flag = sh_chart28_mine@root }',''),
            ('sh_settle_post@root days = 1080','sh_settle_post@root days = 1081'),
        ]:
            with self.subTest(old=old),self.assertRaises(ValueError):
                self.validate(old,new)


if __name__ == '__main__':
    unittest.main()
