"""방별 다중 웨이브 편성과 분산 진입 지점 계산."""
from geometry import Vec

# 잔상 연쇄 참격(2체 재대시 · 3체 범위 확대)의 쾌감을 살리기 위해
# 방당 8~12마리(총 102마리), 동시 전투 4~5마리 규모로 2~3웨이브 편성한다.
GROUPS = {
    0: (['wolf'] * 4, ['wolf'] * 4),
    1: (['wolf', 'wolf', 'wolf', 'wolf', 'boar'], ['wolf', 'wolf', 'wolf', 'boar', 'boar']),
    3: (['wolf', 'wolf', 'sentinel', 'sentinel', 'mage'], ['sentinel', 'sentinel', 'mage', 'mage']),
    4: (['wolf', 'wolf', 'sentinel', 'sentinel', 'mage'], ['wolf', 'wolf', 'sentinel', 'mage', 'mage']),
    5: (['wolf', 'wolf', 'sentinel', 'mage'], ['sentinel', 'sentinel', 'mage', 'mage'], ['wolf', 'wolf', 'sentinel', 'mage']),
    7: (['wolf', 'wolf', 'wolf', 'wolf', 'sentinel'], ['wolf', 'wolf', 'wolf', 'sentinel']),
    8: (['wolf', 'wolf', 'bulwark', 'mage', 'sentinel'], ['wolf', 'wolf', 'mage', 'bulwark', 'sentinel']),
    9: (['wolf', 'wolf', 'bulwark', 'sentinel'], ['wolf', 'wolf', 'mage', 'mage'], ['wolf', 'bulwark', 'sentinel', 'mage']),
    11: (['wolf', 'wolf', 'bulwark', 'sentinel', 'mage'], ['bulwark', 'sentinel', 'sentinel', 'mage', 'mage']),
    12: (['wolf', 'bulwark', 'sentinel', 'mage'], ['bulwark', 'sentinel', 'mage', 'mage'], ['wolf', 'bulwark', 'sentinel', 'mage']),
}

FORMATION_POINTS = (
    Vec(240, 465), Vec(880, 465), Vec(560, 485),
    Vec(220, 290), Vec(900, 290), Vec(560, 355),
)


def configure(stages):
    for index, groups in GROUPS.items():
        stage = stages[index]
        original = [Vec(x, y) for _, wave in stage['waves'] for _, x, y in wave]
        points = original + [p for p in FORMATION_POINTS if all(p.distance(o) > 75 for o in original)]
        stage['waves'] = [[0, [(kind, points[(j + wave * 2) % len(points)].x,
                               points[(j + wave * 2) % len(points)].y)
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
