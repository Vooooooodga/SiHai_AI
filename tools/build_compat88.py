"""从本机已订阅内容生成个人使用的独立修订。仅支持 Stellaris 4.6.2 (9281)。

python3 -B tools/build_compat88.py GAME WORKSHOP --preset dpe --check
python3 -B tools/build_compat88.py GAME WORKSHOP --preset covert --out NEW_FOLDER
python3 -B tools/build_compat88.py GAME WORKSHOP --preset combined --check

GAME 是游戏根目录，WORKSHOP 为 steamapps/workshop/content/281990。
上传源码时只上传工具。生成物含第三方脚本，不得分发或放入公开仓库。
"""
import sys
sys.dont_write_bytecode = True

import argparse
import re
from pathlib import Path

from prepare_stellar90 import standalone_readiness
from prepare_war94 import GOALS, STOCK
from prepare_subject91 import subject_files
from prepare_covert46 import prepare as covert
from prepare_dpefix80 import prepare as political
from prepare_dpe46 import BASE, masked, need, read

ROOT = Path(__file__).resolve().parents[1]
BASE_ID = ('2994821528',)
SPY = ('2574175110', '3496262792', '3571310683')
DPE = ('1227620643', '3804350662')
SETS = {'subjects': (), 'stellar': ('3610149307',), 'dpe': BASE_ID + DPE, 'covert': BASE_ID + SPY, 'combined': BASE_ID + SPY + DPE}


def field(text, key):
    values = re.findall(r'(?m)^\s*'+key+r'\s*=\s*"([^"\r\n]+)"\s*$', text)
    need(len(values) == 1, '无法识别描述文件中的 '+key)
    return values[0]


def build(game, ws, preset):
    ids = SETS[preset]
    names = []
    roots = [ws / ident for ident in ids]
    print('所需订阅及顺序（从上到下）')
    for root in roots:
        need(not root.is_symlink() and root.resolve().parent == ws, '订阅目录异常')
        desc = read(root, 'descriptor.mod')
        name = field(desc, 'name')
        need(name not in names and '\\' not in name, '订阅名称重复或无效')
        names.append(name)
        print(root.name, name, field(desc, 'version'))
    if preset == 'subjects':
        names.extend(['四海 AI • Sihai (单机)', '四海 AI • 附庸与宗主'])
        print('四海本体 → 四海附庸与宗主 → 生成项。仅限此组合，无需工坊订阅。包含附庸提案和四类协定评分，请同步更新本体。')
        return package_files(preset,roots,names,subject_files(game))
    if preset == 'stellar':
        names.extend(['四海 AI • Sihai (单机)', '四海 AI • Stellar AI 协作'])
        print('接着启用同版四海本体和 Stellar 协作包，最后放生成项。不要叠加其他生成配置。')
        files = standalone_readiness(game,ws)
        need(set(files)=={GOALS,STOCK,'common/scripted_effects/111_stellarai_aid_effects.txt',
                          'common/ai_budget/01_alloys_budget.txt',
                          'common/ai_budget/00_minerals_budget.txt',
                          'common/ai_budget/stellarai_strategy_budgets.txt',
                          'common/ai_budget/~stellarai_food_budget.txt',
                          'common/scripted_variables/stellarai_vars_diplomacy.txt',
                          'common/scripted_variables/stellarai_vars_fleet.txt',
                          'common/scripted_triggers/stellarai_strategy_triggers.txt',
                          'common/scripted_triggers/stellarai_reactive_triggers.txt',
                          'common/scripted_triggers/sihai_mask80_route.txt'},'Stellar 补丁范围变化')
        print('停用按他国库存自动补足的援助，收紧军情判断，统一舰队成本估算，减弱军力对外交评价的影响。仅为已批准的同一征服目标加权。')
        return package_files(preset,roots,names,files)
    if preset != 'covert':
        fix = read(roots[-1], 'descriptor.mod')
        need(re.search(r'dependencies\s*=\s*\{\s*"Dynamic Political Events"\s*\}', fix)
             and names[-2] == 'Dynamic Political Events', 'DPE Bug Fix 依赖变化')
    # Both recipes patch BASE. The combined recipe merges CCO into the
    # DPE-adjusted action table before validating its definition inventory.
    if preset == 'dpe':
        files = political(game, ws)
    else:
        both = preset == 'combined'
        files = covert(game, ws, with_dpe=both, dpe_fix=both, stellar=False)
    need(BASE in files, '缺少合并后的基础外交表')
    need(('dpe_hw_duel.1' in masked(files[BASE])) == (preset != 'covert'), '侮辱事件合并不符')
    need(len(files) == {'dpe': 11, 'covert': 18, 'combined': 28}[preset], '请复查补丁范围')
    if preset != 'dpe':
        print('包含 11 对 CCO 行动的影响力及谍力基础费用对齐。保留兼容补丁对重复行动的取舍。')
    print('仅在上述版本及顺序使用，生成项放最后。无需四海主体。两个独立补丁均覆盖基础外交表，'
          '不可叠加，需要两组时只用 combined。不可与四海隔离合集补丁、Stellar、其他改同一文件的补丁混用。')
    print('没有引入完整合集的其他适配。仅核验生成范围，不保证所有扩展引用、游戏加载或行动完成。')
    return package_files(preset,roots,names,files)


def package_files(preset,roots,names,files):
    slug = 'sihai_local_462_'+preset
    title = 'Local 4.6.2 ('+preset+', private)'
    deps = ''.join('    "'+name+'"\n' for name in names)
    descriptor = ('name="'+title+'"\nversion="1.0-local"\nsupported_version="v4.6.2"\n'
                  'dependencies={\n'+deps+'}\n')
    package = {}
    for rel, text in files.items():
        need((preset=='stellar' and rel in (GOALS,'common/ai_budget/~stellarai_food_budget.txt'))
             or re.fullmatch(r'(?:events|common)(?:/[A-Za-z0-9_]+)+\.txt',rel), '未审核路径 '+rel)
        # The DPE recipe also supplies a VER input. If a provider already
        # supplies that exact script, keep it in its original location only.
        source = next((r for r in reversed(roots) if (r / rel).is_file()),None)
        if source and read(source,rel) == text:
            continue
        need(preset in ('stellar','subjects') or not re.search(r'\b(?:sh\d*_|sihai(?!dpe80\b))\w*',masked(text),re.I),
             '检测到四海依赖，请复核 '+rel)
        package['mod/'+slug+'/'+rel] = text
    print('个人补丁', title, '脚本数', len(package))
    package['mod/'+slug+'/descriptor.mod'] = descriptor
    package['mod/'+slug+'.mod'] = descriptor + 'path="mod/'+slug+'"\n'
    return package


def write_new(out, game, ws, files):
    parent = out.parent.resolve(strict=True)
    need(parent.is_dir() and out.name not in ('', '.', '..'), '请选择新文件夹')
    dest = parent/out.name
    protected = [game, ws, ROOT]
    for path in (game, ws):
        protected.extend(p for p in path.parents if p.name.casefold() == 'steamapps')
    need(not dest.is_symlink() and not dest.exists() and
         not any(dest.is_relative_to(p) or p.samefile(ancestor)
                 for p in protected for ancestor in (parent, *parent.parents)),
         '不能写入现有目录、仓库、游戏或订阅目录')
    dest.mkdir()
    # Both descriptors last. Interrupted builds cannot overwrite an earlier package.
    for rel, text in files.items():
        path = dest / rel
        path.parent.mkdir(parents=True,exist_ok=True)
        need(path.parent.resolve().is_relative_to(dest.resolve()), '输出路径异常')
        with path.open('x',encoding='utf-8',newline='\n') as stream:
            stream.write(text)
        need(read(dest,rel) == text, '生成文件读回不一致 '+rel)
    print('本地生成完成，未安装。将新目录内 mod 的内容复制至游戏用户目录的 mod 文件夹。'
          '不要上传或转发生成目录。',dest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path)
    parser.add_argument('--preset',choices=SETS,required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--out',type=Path,help='不存在的新目录，父目录须已存在')
    mode.add_argument('--check',action='store_true',help='仅在内存中检查（默认）')
    args = parser.parse_args()
    try:
        game, ws = (p.resolve(strict=True) for p in (args.game, args.workshop))
        files = build(game,ws,args.preset)
        if args.out is not None:
            write_new(args.out,game,ws,files)
        else:
            print('仅内存检查完成，没有写文件或启动游戏。')
    except (ValueError,OSError,KeyError,RuntimeError) as error:
        parser.error(str(error))
