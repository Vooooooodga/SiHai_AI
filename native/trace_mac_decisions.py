"""Read-only verification of selected vanilla 4.6.2 AI branches, on disk.

Run against the installed Mac client. No process, symbol dump or game files
are needed in the repository. Reject changed control flow instead of carrying
a conclusion across builds. A matching branch is not a live order.
"""
import argparse
import mmap
import struct
from pathlib import Path

from trace_mac_frontier import contract
from trace_mac_orders import FleetImage, need


def verify(g):
    contract(g)

    def path(entry, *steps):
        calls = iter(g.edges(entry))
        for target in steps:
            need(target in calls, f'Missing or reordered call in {entry:x}')

    def command(entry, name):
        need(g.has_type(entry, str(len(name)) + name), name)

    def setting(key, registration, slot, consumer):
        # Match the key and destination in the SAME registration function.
        # A nearby reference to the shared page is insufficient.
        need(g.mentions(registration, key) and slot in g.scan(registration)[1]
             and slot in g.scan(consumer)[1], key)

    def shape(entry, words):
        need(all(g.word(entry+4*i) == w for i, w in enumerate(words)),
             f'Changed arithmetic or ordering at {entry:x}')

    def direct(pc, target):
        need(target in g.entries, 'Unrecognized call destination')
        shape(pc, (0x94000000 | (((target - pc) // 4) & 0x3ffffff),))

    inbox = 0xf32f40
    survey = 0xfbebd8
    path(0xfb97f0, 0xfbe258, 0xfbdef4, 0xfbe70c, survey)
    for work, ctor, name, branch in (
        (0xfbe258, 0x1d6ef4, 'CLockBypassCommand', 0xfb99cc),
        (0xfbdef4, 0x1c9d7c, 'CFleetResearchAnomalyCommand', 0xfb99e4),
        (0xfbe70c, 0x1d6870, 'CExploreBypassCommand', 0xfb99fc),
        (survey, 0x1c919c, 'CFleetSurveyDepositHolderCommand', 0xfb9a14),
    ):
        command(ctor, name)
        path(work, ctor, inbox)
        # Each successful branch returns via the same instruction.
        shape(branch, (0x37000000 | (((0xfb9a30 - branch) // 4) << 5),))
    setting('SURVEY_COLONIZABLE_SYSTEM_MULTIPLIER', 0x39e3a8, 0x35ec758, survey)
    path(survey, 0x5bc110, 0xfd2ff0, 0x1c919c, 0x1c97a0, inbox)
    # Distance discount and two-entry descending comparator.
    shape(0xfbee7c, (0x5290d40c, 0x72a0002c, 0x52986a08, 0x9ba83008))
    shape(0xfd303c, (0xb85f82a8, 0xb9400a69, 0x6b09011f, 0x54fffe6d))
    print('Survey branch: known colony factor, distance, ranking, survey command and AI inbox.')

    # Distinguish the default planner from the scripted planet action. The
    # former returns a bool. A clear low bit takes the scripted-action path,
    # while success goes directly to the next fleet.
    scripted = 0xfb9a64
    direct(0xfa635c, 0xfb97f0)
    shape(0xfa6360, (0x1400004f,))
    shape(0xfa649c, (0x3607dec0, 0x17fffefa))
    direct(0xfa6084, scripted)
    need(g.has_type(scripted, '9CPdxArrayIN19NScriptedActionUtil15ActionCandidateEiE'),
         'scripted action candidate list')
    # Bind the actual survey key to the token used by the dispatch test.
    bounds = g.sections[b'__TEXT', b'__cstring']
    need(0x30d504d in g.locations(b'scripted_survey_order\0', bounds), 'survey behavior key')
    shape(0xf116f8, (0x90010e22, 0x91013442))
    token = 0x4643
    shape(0xf11704, (0x52800001 | token << 5,))
    shape(0xfb9da8, (0x52800019 | token << 5,))
    shape(0xfb9ddc, (0x6b19011f, 0x54000241))
    shape(0xfb9de8, (0x7100051f, 0x54000421))
    command(0x1c90b4, 'CFleetSurveyDepositHolderCommand')
    direct(0xfb9e10, 0x1c90b4)
    direct(0xfb9e1c, 0x1c97a0)
    shape(0xfb9e20, (0x34000280, 0x14000033))
    command(scripted, 'CFleetSurveyDepositHolderCommand')
    direct(0xfb9f74, inbox)
    print('Scripted planet survey: fallback branch, behavior token, standard validator and inbox.')

    path(0xfbc2b0, 0xfbaac0)
    command(0xfbc2b0, 'CFleetBuildOrbitalStationCommand')
    print('Outpost: shared priority, ship-side selection and orbital construction command.')

    setting('AI_MIN_HABITABILITY_TO_COLONIZE', 0x39e208, 0x35ec688, 0x104de2c)
    setting('AI_FEW_PLANETS_COLONIZATION_THRESHOLD', 0x39ba94, 0x35eb458, 0xfbd34c)
    setting('AI_FEW_PLANETS_COLONIZATION_BOOST', 0x39bab4, 0x35eb468, 0xfbd34c)
    shape(0xfbd4d0, (0x6b080128,))
    shape(0xfbd550, (0x8b140114,))
    command(0x1c757c, 'CFleetColonizePlanetCommand')
    for caller in (0xfbd34c, 0x103aa90):
        path(caller, 0x1c757c, 0x1c7954, inbox)
    print('Colony: habitability and early expansion inputs, two colony command paths.')

    for subject, registration, slot in (
        ('CLAIM', 0x39b2d4, 0x35eb078), ('PLANET', 0x39b354, 0x35eb0b8),
        ('STARBASE', 0x39b394, 0x35eb0d8), ('MILITARY_FLEET', 0x39b3d4, 0x35eb0f8)
    ):
        setting('WAR_ATTACK_' + subject + '_PRIO', registration, slot, 0xff50c8)
    setting('ENEMY_FLEET_POWER_MULT', 0x39d6d4, 0x35ec278, 0xffe5ec)
    command(0x1d549c, 'CFollowFleetCommand')
    path(0x100f184, 0x1d549c, inbox)
    # In the second routine the direct inbox calls precede construction.
    # Treat this as a type reference only, not a proven submission.
    path(0x1042f90, 0x1d549c)
    print('Military: wartime targeting inputs and separate fleet-follow command references.')
    print('File evidence only. No complete planner, runtime dispatch, debit or delivery inferred.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable', type=Path)
    args = parser.parse_args()
    try:
        with args.executable.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            verify(FleetImage(data))
    except (ValueError, OSError, IndexError, KeyError, struct.error) as exc:
        parser.exit(1, f'Unconfirmed: {exc}\n')
