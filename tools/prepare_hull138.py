"""Patch only the local, flattened collection's postwar AI hull fractions.

The engine normalizes eligible fractions over naval capacity. This neither
creates a ship nor requests a particular fleet, yard or order.
"""
from pathlib import Path

from check_espionage_stack import top
from prepare_dpe46 import block, compact, masked, need, read

FOLDER = Path('common/ship_sizes')
# Normalized file lengths and compact fraction lengths for 4.6.2 (9281).
# The three titans use absolute limits. Later growth stages aren't new orders.
SOURCES = {
    '00_ship_sizes.txt': (49972, {
        'corvette': 393, 'frigate': 434, 'destroyer': 322,
        'cruiser': 362, 'battleship': 366,
    }),
    '00_biogenesis.txt': (37820, {
        'mauler_stage_1': 321, 'weaver_stage_1': 309,
        'harbinger_stage_1': 372, 'stinger_stage_1': 311,
    }),
    '25_cosmogenesis.txt': (20232, {
        'cosmo_crisis_destroyer': 413, 'cosmo_crisis_battlecruiser': 428,
        'cosmo_crisis_mauler': 370, 'cosmo_crisis_weaver': 360,
        'cosmo_crisis_harbinger': 375, 'cosmo_crisis_stinger': 363,
    }),
}
BIO = ('mauler', 'weaver', 'harbinger', 'stinger')


def _modifier(size):
    family = size.removesuffix('_stage_1')
    material = 'food' if family.removeprefix('cosmo_crisis_') in BIO else 'alloys'
    # Cheap local checks first. The existing bid rechecks affordability,
    # the operational yard and a matching design, and excludes mineral navies.
    return f'''			modifier = {{
				factor = 1.20
				has_country_flag = sh_refit28_build
				has_country_flag = sh_refit64_typed
				has_country_flag = sh_refit64_lost_{family}
				NOT = {{ has_country_flag = sh_refit28_launch }}
				is_ai = yes
				sh135_build_{material} = yes
			}}
'''


def _patch(original, targets):
    text = original
    for name, length in targets.items():
        hull = block(text, name)
        ai = block(hull, 'ai_ship_data')
        share = block(ai, 'fraction')
        need(len(compact(share)) == length and share.endswith('\n\t\t}')
             and share.count('"ai/doctrine_composition_weight"') == 1
             and 'sh135_' not in masked(hull) and text.count(hull) == 1
             and hull.count(ai) == ai.count(share) == 1,
             'Review stock hull composition '+name)
        # Append at the end so zero after any doctrine/tech adjustment stays zero.
        changed = share[:-3] + _modifier(name) + '\t\t}'
        text = text.replace(hull, hull.replace(ai, ai.replace(share, changed)))
    return text


def _providers(root, generated):
    """Check final providers by filename AND top-level ship-size key."""
    folder = root/FOLDER
    need(not (root/'common').is_symlink() and not folder.is_symlink()
         and folder.is_dir(), 'Review collection ship size directory')
    providers = {}
    for path in sorted(folder.iterdir()):
        if path.suffix.casefold() != '.txt':
            continue
        if generated and path.name in SOURCES:
            continue  # checked byte-for-byte separately
        key = path.name.casefold()
        if generated:
            need(key not in SOURCES, 'Case-conflicting hull override '+path.name)
        source = masked(read(root, path.relative_to(root)))
        for size, _ in top(source):
            need(size != 'inline_script', 'Review indirect ship definitions '+path.name)
            providers.setdefault(size.casefold(), []).append(path.name)
    return providers


def _expected(game, base):
    need(not base.is_symlink() and not base.resolve().is_relative_to(game.resolve()),
         'Do not write into the game')
    providers = _providers(game, False)
    extra = _providers(base, True)
    route = read(base, 'common/scripted_triggers/sihai_mask80_route.txt')
    need('stellarai_mineral_navy=no' in compact(block(route, 'sh135_refit_clear')),
         'Review mineral fleet eligibility')
    for material in ('alloys', 'food'):
        guard = compact(block(route, 'sh135_build_'+material))
        need('sh135_refit_clear=yes' in guard
             and 'sh_bid33_sh_refit28_build_'+material+'=yes' in guard,
             'Missing postwar budget condition '+material)
    result = {}
    for leaf, (length, targets) in SOURCES.items():
        source = read(game, FOLDER/leaf, length)
        # The entire file overlays stock. Check even the unchanged hulls in it.
        for name, _ in top(masked(source)):
            need(providers[name.casefold()] == [leaf] and name.casefold() not in extra,
                 'Conflicting ship size '+name)
        result[leaf] = _patch(source, targets).encode('utf-8')
    return result


def apply_hulls(game: Path, base: Path) -> None:
    """Only create the three new files after every input has been checked."""
    folder = base/FOLDER
    need(not any((folder/name).exists() or (folder/name).is_symlink() for name in SOURCES),
         'A ship size file already overrides stock')
    for name, data in _expected(game, base).items():
        with (folder/name).open('xb') as stream:
            stream.write(data)


def verify_hulls(game: Path, base: Path) -> None:
    """Re-derive from the installed originals and verify each target and guard."""
    for leaf, data in _expected(game, base).items():
        path = base/FOLDER/leaf
        need(not path.is_symlink() and path.is_file() and path.read_bytes() == data,
             'Unexpected final ship size file '+leaf)
        script = data.decode('utf-8')
        targets = SOURCES[leaf][1]
        need(script.count('sh135_build_') == len(targets), 'Extra hull bias in '+leaf)
        for name in targets:
            share = block(block(block(script, name), 'ai_ship_data'), 'fraction')
            need(share.count(_modifier(name)) == 1, 'Missing hull condition '+name)
    print('Verified 15 postwar hull fractions, no change to titans or growth stages.')
