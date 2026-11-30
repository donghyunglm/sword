"""제안서의 60마리 편성과 방별 동시 등장 상한."""
from geometry import Vec

GROUPS = {
    0: (['wolf'] * 2, ['wolf'] * 2),
    1: (['wolf', 'wolf', 'boar'], ['wolf', 'wolf', 'boar']),
    3: (['sentinel', 'sentinel', 'mage'], ['sentinel', 'mage']),
    4: (['sentinel', 'sentinel', 'mage'], ['sentinel', 'sentinel', 'mage']),
    5: (['sentinel', 'sentinel', 'mage', 'mage'], ['sentinel', 'sentinel', 'mage']),
    7: (['wolf', 'wolf', 'sentinel'], ['wolf', 'wolf']),
    8: (['wolf', 'wolf', 'mage'], ['wolf', 'mage', 'sentinel']),
    9: (['wolf', 'wolf', 'sentinel', 'mage'], ['wolf', 'sentinel', 'mage']),
    11: (['sentinel', 'sentinel', 'mage'], ['sentinel', 'mage', 'mage']),
    12: (['sentinel', 'sentinel', 'mage', 'mage'], ['sentinel', 'sentinel', 'mage', 'mage']),
}


def configure(stages):
    for index, groups in GROUPS.items():
        stage = stages[index]
        original = [Vec(x, y) for _, wave in stage['waves'] for _, x, y in wave]
        points = original or [Vec(300, 440), Vec(760, 440)]
        stage['waves'] = [[0, [(kind, points[(j + wave) % len(points)].x,
                               points[(j + wave) % len(points)].y)
                              for j, kind in enumerate(group)]] for wave, group in enumerate(groups)]
        stage['wave_cap'] = max(map(len, groups))
        stage['goal'] = sum(map(len, groups))
    return stages


def spawn_position(arena, desired, player, radius, occupied=()):
    # 벽 안·맵 상단 경계 밖·캐릭터 옆·다른 적과 겹치는 위치 대신 가까운 유효 지점을 찾는다.
    candidates = [desired]
    candidates += [Vec(x, y) for y in range(175, 505, 50) for x in range(135, 985, 65)]
    valid = [p for p in candidates if arena.valid(p, radius) and p.distance(player) >= 140
             and all(p.distance(other) >= radius * 2 + 8 for other in occupied)]
    return min(valid, key=lambda p: p.distance(desired)) if valid else desired
