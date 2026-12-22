"""Private 4.6.2 collection only. Never distribute the resulting textures.

Call after assembling the selected packages. Add missing virtual paths in
memory only. The source DDS files are reused byte-for-byte without conversion.
"""
from pathlib import Path
import struct
import re

from prepare_dpe46 import need

BASE = 'mod/local_2994821528/'
EED = 'mod/local_2574175110/'
LOCAL = 'mod/sihai_local80/'
ICONS = 'gfx/interface/icons/'
RESOURCES = (
    'energy minerals food physics_research society_research engineering_research '
    'influence unity trade consumer_goods alloys volatile_motes exotic_gases '
    'rare_crystals sr_living_metal sr_zro sr_dark_matter nanites minor_artifacts '
    'astral_threads biomass menace integrity willpower advanced_logic feral_insight '
    'entropy_crystals'
).split()


def prepare(game: Path, entries: dict[str, bytes]):
    """Append aliases to the private overlay. Return their virtual paths."""
    game = game.resolve(strict=True)
    existing = {name.split('/', 2)[2].casefold() for name in entries
                if name.startswith('mod/') and name.count('/') >= 2}
    pending = {}

    def stock(name):
        file = game / ICONS / (name + '.dds')
        need(file.is_file() and not file.is_symlink() and file.resolve().is_relative_to(game),
             'Missing or linked stock icon: ' + name)
        return file.read_bytes()

    def alias(target, source, package=None):
        path = ICONS + target + '.dds'
        if path.casefold() in existing or (game/path).exists() or (game/path).is_symlink():
            return
        data = stock(source) if package is None else entries[package+ICONS+source+'.dds']
        need(len(data)>128 and data[:4]==b'DDS ' and struct.unpack_from('<I', data, 4)[0]==124,
             'Invalid DDS: '+source)
        height,width = struct.unpack_from('<II',data,12)
        need((width,height) in {(25,25),(30,30),(20,20),(98,75)}, 'Review icon size: '+source)
        need(path not in pending, 'Duplicate icon alias: '+path)
        pending[path] = data

    def script(package,path):
        key = LOCAL+path if LOCAL+path in entries else package+path
        return entries[key].decode('utf-8-sig')

    if BASE+'descriptor.mod' in entries:
        # Base generates flat ship logistics costs as well as percentages.
        # In stock, each reviewed logistics multiplier icon matches the
        # same resource's upkeep multiplier (cost for willpower). Use the
        # corresponding flat-cost artwork, never a percentage badge.
        economy = script(BASE,'common/economic_categories/00_common_categories.txt')
        # The full profile drops the unused, non-vanilla flat logistics
        # generator. Do not add textures for modifiers it no longer defines.
        ships=economy.split('\nships = {',1)[1].split('\n}',1)[0]
        need(re.search(r'generate_mult_modifiers\s*=\s*\{[^}]*\blogistics\b',ships),'Missing stock logistics')
        flat=re.search(r'generate_add_modifiers\s*=\s*\{[^}]*\blogistics\b',ships)
        for resource in RESOURCES if flat else ():
            stem = 'modifiers/mod_'+resource+'_'
            family = 'cost' if resource=='willpower' else 'upkeep'
            need(stock(stem+'logistics_mult')==stock(stem+family+'_mult'),
                 'Review stock logistics artwork: '+resource)
            alias(stem+'logistics_add',stem+family+'_add')

        # Bare job emblems distinguish the actual jobs without showing a
        # misleading +job badge for production or upkeep. Neural chips use
        # the organic battery in the game's own default job definition.
        machine = script(BASE,'common/pop_jobs/13_machine_age_jobs.txt')
        need('icon = organic_battery' in machine.split('neural_chip = {',1)[1].split('tags =',1)[0],
             'Review neural chip artwork')
        for job in ('farmer','miner','ranger','low_tech_laborer','bath_attendant',
                    'neural_chip','polytechnic_mentor'):
            stem = job if job=='low_tech_laborer' else 'job_'+job
            artwork = 'jobs/job_'+('organic_battery' if job=='neural_chip' else job)
            if job not in ('farmer','miner'):
                alias('modifiers/mod_'+stem+'_produces_mult',artwork)
            if job!='polytechnic_mentor':
                alias('modifiers/mod_'+stem+'_upkeep_mult',artwork)
        for job in ('living_metal_farmer','nanite_builder'):
            alias('modifiers/mod_job_'+job+'_add','jobs/job_'+job,BASE)
        for kind in ('amenities_add','jobs_worker_produces_mult'):
            alias('modifiers/mod_colony_'+kind,'modifiers/mod_planet_'+kind)

        # The swap uses a description key as icon. The loader then prepends
        # job_ a second time. Keep the actual worker and drone art separate.
        for leaf,description,art in [('03_worker_jobs','crystal_farmer','crystal_miner'),
                                     ('04_gestalt_jobs','crystal_farming_drone','crystal_mining_drone')]:
            jobs = script(BASE,'common/pop_jobs/'+leaf+'.txt')
            key = 'job_'+description+'_desc'
            if 'icon = '+key in jobs:
                alias('jobs/job_'+key, 'jobs/job_'+art)

    if EED+'descriptor.mod' in entries:
        # EED still points to the former unused/ directory. Reuse exactly
        # the same named stock deposit art now found one directory higher.
        deposits = script(EED,'common/deposits/diplo_deposits.txt')
        if 'icon = "unused/d_alien_wildlife"' in deposits:
            alias('deposits/unused/d_alien_wildlife','deposits/d_alien_wildlife')

    entries.update({LOCAL+path:data for path,data in pending.items()})
    return set(pending)
