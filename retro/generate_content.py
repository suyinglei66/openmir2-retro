"""从当前 OpenMir2 原始物品表生成雷霆三合一内容；不依赖卓曜的商业脚本。"""
import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'retro' / 'content'
SOURCE = ROOT / 'sql' / 'mir2_data.sql'
CLASSES = {
    'warrior': ('战士', 'DcMax', ['怒斩', '雷霆战甲(男)', '雷霆战甲(女)', '圣战头盔', '雷霆项链',
                              '雷霆护腕', '雷霆战戒', '雷霆腰带', '雷霆战靴']),
    'wizard': ('法师', 'McMax', ['龙牙', '烈焰魔衣(男)', '烈焰魔衣(女)', '法神头盔', '烈焰项链',
                              '烈焰护腕', '烈焰魔戒', '烈焰腰带', '烈焰魔靴']),
    'taoist': ('道士', 'ScMax', ['逍遥扇', '光芒道袍(男)', '光芒道袍(女)', '天尊头盔', '光芒项链',
                              '光芒护腕', '光芒道戒', '光芒腰带', '光芒道靴']),
}


def write(relative, text):
    path = OUTPUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    # 上游 StringList 按 GBK 读取 NPC 和掉落文件；SQL/JSON 保持 UTF-8。
    encoding = 'gbk' if path.suffix == '.txt' else 'utf-8'
    path.write_text(text, encoding=encoding, newline='\n')


def generate():
    source = SOURCE.read_text(encoding='utf-8-sig')
    table = re.search(r'CREATE TABLE `stditems`\s*\((.*?)\) ENGINE', source, re.S)[1]
    columns = re.findall(r'^\s*`([^`]+)`', table, re.M)
    rows = list(csv.reader(re.findall(r'INSERT INTO `stditems` VALUES \((.*)\);', source),
                           quotechar="'", skipinitialspace=True))
    templates = {row[1]: row for row in rows}
    next_id = max(int(row[0]) for row in rows) + 1
    extra = []
    recipes = []
    base_names = []
    menus = []
    for job, (title, power, names) in CLASSES.items():
        npc = ['; 原创三合一脚本，成品基础属性不继承材料的额外强化。', '[@main]', '#SAY',
               f'{title}装备三合一：三件同名、同等级装备合成一件高一级装备。\\',
               '成功率10%，失败消耗三件材料。不收金币或元宝。\\',
               '材料的幸运、额外强化和持久不继承，成品使用对应等级模板。\\',
               '请先打开装备列表，再选择等级并确认。\\']
        for number, name in enumerate(names):
            npc.append(f'<{name}/@item{number}>\\')
        npc.append('<关闭/@exit>')
        for number, name in enumerate(names):
            base = templates[name]
            assert len(base) == len(columns)
            base_names.append(name)
            npc.extend(['', f'[@item{number}]', '#SAY', f'请选择{name}的合成等级：\\'])
            for tier in range(10):
                before = name if tier == 0 else f'{name}+{tier}'
                after = f'{name}+{tier + 1}'
                label = f'fuse_{number}_{tier}'
                npc.append(f'<{before}×3→{after}/@{label}_confirm>\\')
            npc.append('<返回/@main>')
            for tier in range(10):
                before = name if tier == 0 else f'{name}+{tier}'
                after = f'{name}+{tier + 1}'
                label = f'fuse_{number}_{tier}'
                recipes.append({'job': job, 'material': before, 'count': 3, 'result': after,
                                'gold': 0, 'success_percent': 10, 'consume_on_failure': True})
                npc.extend(['', f'[@{label}_confirm]', '#SAY',
                            f'将消耗三件{before}，成功时获得一件{after}。\\',
                            '成功率10%，失败也消耗三件材料。额外强化不继承。\\',
                            f'<确认合成/@{label}>   <返回/@item{number}>',
                            '', f'[@{label}]', '#ACT', f'FUSE3 {before} {after} 0'])
                values = base.copy()
                values[0] = str(next_id)
                values[1] = after
                rank = tier + 1
                values[columns.index(power)] = str(int(base[columns.index(power)]) + rank)
                if int(base[columns.index('StdMode')]) in (10, 11, 15):
                    for field in ('AcMax', 'MacMax'):
                        values[columns.index(field)] = str(int(base[columns.index(field)]) + rank // 2)
                extra.append(values)
                next_id += 1
        script_name = f'retro-{job}'
        write(f'Mir200/Envir/Market_Def/{script_name}-3.txt', '\n'.join(npc) + '\n')
        menus.append(f'{script_name} 3 {330 + len(menus) * 2} 330 {title}合成师 0 0 0 0 0')

    # 新版本采用白名单 NPC，不复制上游含会员、收费传送或充值的入口。
    write('Mir200/Envir/Merchant.txt', '; 脚本 地图 X Y 名称 标记 外观 城堡 移动 时间\n' +
          '\n'.join(menus) + '\nretro-guide 3 336 330 玛法向导 0 0 0 0 0\n')
    write('Mir200/Envir/Market_Def/retro-guide-3.txt',
          '[@main]\n#SAY\n欢迎来到本地雷霆三合一。\\\n'
          '基础装备通过打怪获得，三件同名装备可升级，最高+10。\\\n'
          '没有充值、赞助或会员入口。\\\n'
          '<比奇/@bichon>   <盟重/@mongchon>\\\n<关闭/@exit>\n\n'
          '[@bichon]\n#ACT\nMAPMOVE 0 330 270\n\n'
          '[@mongchon]\n#ACT\nMAPMOVE 3 330 330\n')
    write('Mir200/Envir/Npcs.txt', '; 本地初版不加载上游附加功能 NPC\n')
    write('Mir200/Envir/MapQuest.txt', '; 不加载上游商业任务入口\n')

    def sql_value(value, column):
        if value == 'NULL':
            value = '' if column == 'Reference' else '0'
        if column in ('Name', 'Reference'):
            return "'" + value.replace("'", "''") + "'"
        return str(int(value))

    # 不用 REPLACE 或 DROP，避免重建表、覆盖已有物品编号；只允许导入一次到全新库。
    sql = ['-- 先导入原始 mir2_data.sql，再将本文件导入同一个全新数据库。',
           '-- 只用于此源码附带的基线，勿导入已有角色的其他版本数据库。',
           'SET NAMES utf8;', 'START TRANSACTION;']
    fixes = [f'`{c}`=COALESCE(`{c}`,\'\')' if c == 'Reference' else
             f'`{c}`=COALESCE(`{c}`,0)' for c in columns if c not in ('Id', 'Name')]
    sql.append('UPDATE `stditems` SET ' + ','.join(fixes) + ';')
    column_sql = ','.join(f'`{c}`' for c in columns)
    for row in extra:
        sql.append(f'INSERT INTO `stditems` ({column_sql}) VALUES (' +
                   ','.join(sql_value(v, c) for v, c in zip(row, columns)) + ');')
    sql.append('COMMIT;')
    write('sql/retro-items.sql', '\n'.join(sql) + '\n')
    write('recipes.json', json.dumps(recipes, ensure_ascii=False, indent=2) + '\n')
    write('items.json', json.dumps([dict(zip(columns, row)) for row in extra],
                                   ensure_ascii=False, indent=2) + '\n')

    # 完整替换这些 BOSS 的掉落文件，避免把上游充值券等道具带入新内容。
    for boss, divisor in [('沃玛教主', 30), ('祖玛教主', 20), ('虹魔教主', 15),
                          ('黄泉教主', 12), ('赤月恶魔', 10), ('牛魔王', 8)]:
        drops = ['; 本地初版掉落表，独立概率，未经过游戏内平衡测试。', '1/1 金币 5000',
                 '1/1 强效金创药 3', '1/1 强效魔法药 3']
        drops.extend(f'1/{divisor} {name} 1' for name in base_names)
        write(f'Mir200/Envir/MonItems/{boss}.txt', '\n'.join(drops) + '\n')
    summary = {'recipes': len(recipes), 'new_items': len(extra), 'equipment_families': len(base_names),
               'max_grade': 10, 'gold_cost': 0, 'success_percent': 10, 'consume_on_failure': True,
               'client_verified': False, 'status': 'server_mod_development'}
    write('manifest.json', json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    generate()
