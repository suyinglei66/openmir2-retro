"""导入公开PNG镜像，保留原帧号、偏移和动作，不把未取得的帧冒充完整素材。"""
from pathlib import Path
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web-client'
REPOSITORY = ROOT / 'downloads/asset-mirror-git'
SOURCE = REPOSITORY / 'mir2-web3/apps/web'
OUTPUT = WEB / 'assets/web'
sys.path.insert(0, str(WEB / 'tools'))
from map_tool import export as export_map


def link(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        return
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def library(meta_path, source_dir, target, source_commit, map_frames=False):
    raw = meta_path.read_bytes()
    meta = json.loads(gzip.decompress(raw) if meta_path.suffix == '.gz' else raw)
    target.mkdir(parents=True, exist_ok=True)
    frames, empty, missing = {}, [], []
    if map_frames:
        entries = [(index, None if frame is None else
                    {'width': frame[0], 'height': frame[1], 'x': frame[2], 'y': frame[3]})
                   for index, frame in enumerate(meta['frames'])]
    else:
        by_index = ({int(index): frame for index, frame in meta['frames'].items()}
                    if isinstance(meta['frames'], dict) else
                    {frame['index']: frame for frame in meta['frames']})
        entries = [(index, by_index.get(index)) for index in range(meta['count'])]
    for index, frame in entries:
        if not frame or not frame['width'] or not frame['height']:
            empty.append(index)
            continue
        image = source_dir / f'{index}.png'
        if not image.is_file():
            missing.append(index)
            continue
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        filename = f'{index}.{digest[:16]}.png'
        link(image, target / filename)
        result = {'width': frame['width'], 'height': frame['height'],
                  'offsetX': frame['x'], 'offsetY': frame['y'], 'file': filename, 'sha256': digest}
        mask_path = frame.get('maskPath')
        if mask_path:
            mask_image = SOURCE / 'public' / mask_path.lstrip('/')
            if mask_image.is_file():
                mask_hash = hashlib.sha256(mask_image.read_bytes()).hexdigest()
                mask_name = f'{index}-mask.{mask_hash[:16]}.png'
                link(mask_image, target / mask_name)
                result['mask'] = {'file': mask_name, 'sha256': mask_hash,
                                  'width': frame['maskWidth'], 'height': frame['maskHeight'],
                                  'offsetX': frame['x'], 'offsetY': frame['y']}
        frames[str(index)] = result
    actions = {}
    for action in meta.get('frameSet', {}).get('actions', []):
        actions[str(action['actionId'])] = {key: int(value) if isinstance(value, bool) else value
                                           for key, value in action.items()
                                           if key not in ('actionId', 'actionName')}
    manifest = {'schemaVersion': 1, 'format': 'crystal-png-mirror',
                'sourceRepository': 'https://github.com/Zombieliu/mir2', 'sourceCommit': source_commit,
                'sourceSha256': hashlib.sha256(raw).hexdigest(), 'sourceFrameCount': meta['count'],
                'frames': frames, 'empty': empty, 'missing': missing, 'actions': actions}
    (target / 'library.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'frames': len(frames), 'empty': len(empty), 'missing': len(missing)}


def main():
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPOSITORY, text=True).strip()
    report = {'source_commit': commit, 'libraries': {}, 'missing_libraries': [], 'maps': 0}
    ui = SOURCE / 'public/original-ui'
    for group in ['CArmour', 'CHair', 'CWeapon', 'Monster', 'NPC']:
        for meta in (ui / group).glob('*/meta.json'):
            name = group + meta.parent.name
            report['libraries'][name] = library(meta, meta.parent, OUTPUT / 'actors' / name, commit)
    # 镜像把NPC按外观编号拆库，OpenMir2客户端按NPC00内的静态帧编号读取。
    npc_target = OUTPUT / 'actors/NPC00'
    npc_frames = {}
    for meta_path in (ui / 'NPC').glob('*/meta.json'):
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        candidates = meta['frames']
        if not candidates:
            continue
        frame = candidates[0]
        source = meta_path.parent / f"{frame['index']}.png"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        name = f"appearance-{meta_path.parent.name}.{digest[:16]}.png"
        link(source, npc_target / name)
        npc_frames[str(int(meta_path.parent.name))] = {'file': name, 'width': frame['width'],
            'height': frame['height'], 'offsetX': frame['x'], 'offsetY': frame['y']}
    (npc_target / 'library.json').write_text(json.dumps({'frames': npc_frames,
        'empty': [], 'actions': {}, 'sourceCommit': commit}), encoding='utf-8')
    for name in ['Prguse', 'Prguse2', 'Title', 'ChrSel', 'MagIcon']:
        meta = ui / name / 'meta.json'
        if meta.exists():
            report['libraries'][name] = library(meta, meta.parent, OUTPUT / 'ui' / name, commit)
        else:
            report['missing_libraries'].append(name)
    mini = ui / 'MMap/meta.json'
    if mini.exists():
        report['libraries']['mmap'] = library(mini, mini.parent, OUTPUT / 'ui-national/mmap', commit)
    for name in ['Items', 'DnItems']:
        meta = ui / name / 'meta.json'
        if not meta.exists() and name == 'DnItems':
            # 原镜像未提供地面图标时明确使用同一物品图标，保留真实物品编号。
            meta = ui / 'Items/meta.json'
            report['ground_icons_fallback'] = 'Items'
        if meta.exists():
            report['libraries'][name] = library(meta, meta.parent, OUTPUT / 'items' / name, commit)
    for name in ['Magic', 'Magic2']:
        meta = SOURCE / 'public/original-effects' / name / 'meta.json'
        if meta.exists():
            report['libraries'][name] = library(meta, meta.parent, OUTPUT / 'effects' / name, commit)
    for name in ['Tiles', 'SmTiles', 'Objects']:
        # 盛大全量图库下载受阻；此公开镜像的WemadeMir2目录保留经典地图的大部分同编号帧。
        # 采用候选图库并在报告中记录缺帧，不声称与2003国服像素一致。
        meta = SOURCE / 'lib/generated/crystal-map-library-meta/WemadeMir2' / f'{name}.json.gz'
        source_dir = SOURCE / 'public/original-map/WemadeMir2' / name
        report['libraries'][name] = library(meta, source_dir, OUTPUT / 'libraries' / name, commit, True)
    report['map_visual_source'] = 'WemadeMir2 candidate; partial exported frame coverage'

    profile = json.loads((WEB / 'content/classic-176/version-profile.json').read_text(encoding='utf-8'))
    wanted = set(profile['p0Baseline']['maps']) | {'0122'}
    maps = WEB / 'vendor/mirserver-data/Mir200/Map'
    available = {file.stem.casefold(): file for file in maps.glob('*.map')}
    for map_id in sorted(wanted):
        source = available.get(map_id.casefold())
        if not source:
            continue
        destination = OUTPUT / 'maps' / map_id
        manifest = export_map(source, destination)
        manifest['id'] = map_id
        (destination / 'map.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        report['maps'] += 1
        if report['maps'] % 20 == 0:
            print('Exported maps', report['maps'], flush=True)
    target = WEB / '.runtime/reports/mirror-assets.json'
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Imported', len(report['libraries']), 'libraries and', report['maps'], 'maps.', flush=True)
    print('Missing optional libraries:', report['missing_libraries'], flush=True)


if __name__ == '__main__':
    main()
