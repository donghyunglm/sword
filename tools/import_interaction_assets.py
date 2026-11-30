"""제공된 원본을 변경하지 않고 상호작용 시트와 프레임 규격을 등록한다."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMP = Path('C:/Users/tgc05/AppData/Local/Temp')
SHEETS = {
    'supply_opening': ('6942e131-f04a-4f27-9926-fe9ffde42997', 256, 256, 6, 10, 70, 65, 0),
    'jewel_opening': ('2d79782e-ea95-4172-b961-e3b3d8fff752', 256, 256, 6, 10, 70, 65, 0),
    'hero_pickup': ('5efc5834-d392-4ef8-83b3-d42f7085dfee', 256, 256, 6, 12.5, 84, 84, 9),
    'forge_sparks': ('c3992eb6-7aed-430a-b314-9a5bc8e9f0c1', 128, 128, 6, 20, 60, 60, 0),
    'hero_forge': ('d1b88c9d-c597-4693-9723-42fd3a4ccdfb', 200, 200, 8, 10, 88, 88, 6),
}


def main():
    target = ROOT / 'assets/campaign/interactions'
    target.mkdir(parents=True, exist_ok=True)
    path = ROOT / 'assets/sprites.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    for name, (source, fw, fh, frames, fps, width, height, offset) in SHEETS.items():
        destination = target / (name + '.png')
        shutil.copy2(TEMP / ('codex-clipboard-' + source + '.png'), destination)
        manifest[name] = dict(file=destination.relative_to(ROOT / 'assets').as_posix(),
                              frame_width=fw, frame_height=fh, frames=frames, fps=fps,
                              draw_width=width, draw_height=height, offset_y=offset,
                              loop=name == 'hero_forge')
        if name == 'hero_pickup':
            manifest[name]['direction_rows'] = dict(down=0, left=1, right=2, up=3)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
