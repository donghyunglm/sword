"""상자 전리품의 낙하 궤적과 안전한 착지 위치. 렌더러와 독립적이다."""
import math
from geometry import Vec

OPEN_DELAY = .24
FLIGHT_TIME = .48
PICKUP_TIME = .48
PICKUP_CONTACT = .24


def landing_position(arena, origin, index, count):
    desired = origin + Vec((index - (count - 1) / 2) * 42, -48)
    if arena.valid(desired, 10):
        return desired
    for radius in (40, 65, 90, 120):
        for i in range(16):
            angle = -math.pi / 2 + (i + index) * math.tau / 16
            point = origin + Vec(math.cos(angle), math.sin(angle)) * radius
            if arena.valid(point, 10):
                return point
    return origin


def visible(drop):
    return drop.get('age', 1) >= drop.get('delay', 0)


def landed(drop):
    return drop.get('age', 1) >= drop.get('delay', 0) + FLIGHT_TIME


def display_position(drop):
    t = max(0, min(1, (drop.get('age', 1) - drop.get('delay', 0)) / FLIGHT_TIME))
    origin = drop.get('origin', drop['pos'])
    return origin * (1 - t) + drop['pos'] * t + Vec(0, math.sin(math.pi * t) * 48)
