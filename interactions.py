"""제작·획득 연출에서 함께 사용하는 타이밍과 위치."""
from geometry import Vec

FORGE_WORK_POS = Vec(360, 505)
FORGE_DROP_POS = Vec(385, 465)
FORGE_HIT_POS = Vec(334, 498)
FORGE_CYCLE = .8
FORGE_IMPACT = .4


def forge_hit_count(elapsed):
    return 0 if elapsed < FORGE_IMPACT else int((elapsed - FORGE_IMPACT + 1e-8) / FORGE_CYCLE) + 1


def forge_spark_age(elapsed):
    count = forge_hit_count(elapsed)
    return None if not count else elapsed - (FORGE_IMPACT + (count - 1) * FORGE_CYCLE)
