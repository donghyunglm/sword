"""숫자 슬롯·장비 장착 칸·인벤토리 그리드 좌표. 아이템 실물은 인벤토리에 유지된다."""
from geometry import Vec

DEFAULT_SLOTS = ['weapon:1', None, None, None, None]
LEGACY_SLOTS = ['weapon:1', 'weapon:2', 'weapon:3', 'item:ice_stone', 'item:fire_stone']
ASSIGNABLE = {'weapon:1', 'weapon:2', 'weapon:3', 'item:ice_stone', 'item:fire_stone',
              'item:healing_potion', 'item:echo_shard'}

GEAR_SLOT_POSITIONS = (Vec(138, 326), Vec(224, 326), Vec(310, 326))


def slot_at(pos):
    for i in range(5):
        if abs(pos.x - (64 + i * 58)) <= 27 and abs(pos.y - 608) <= 27:
            return i
    return None


def gear_slot_at(pos):
    for i, point in enumerate(GEAR_SLOT_POSITIONS):
        if abs(pos.x - point.x) <= 34 and abs(pos.y - point.y) <= 34:
            return i
    return None


def entry_position(i):
    return Vec(446 + i % 5 * 126, 458 - i // 5 * 112)
