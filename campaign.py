"""거점 → 탐험 → 재료 회수 → 합성 → 다음 지역으로 이어지는 새 모험."""
import copy
from pathlib import Path
import config as C
from game import Game as LegacyGame
from combat import Combat
from player import Player
from geometry import Arena, Rect, Vec
from campaign_data import STAGES, REGIONS, CampaignArena
from campaign_save import DEFAULT_PATH, read, write
from region_bosses import BoarLord, RegionBoss, FrozenGate
from final_dragon import FinalDragon
from enemy import Enemy
from items import ITEMS, RECIPES, GEAR, UPGRADE_COSTS, WEAPON_UPGRADES, SEALS, name
from quickbar import DEFAULT_SLOTS, LEGACY_SLOTS, ASSIGNABLE
from interactions import FORGE_WORK_POS, FORGE_DROP_POS, FORGE_HIT_POS, forge_hit_count
from loot import OPEN_DELAY, PICKUP_TIME, PICKUP_CONTACT, landed, landing_position
from encounters import spawn_position
from room_mechanics import RoomMechanics
from cutscenes import CutscenePlayer

HUB_FACILITIES = (("forge", Vec(265, 465), "대장간"), ("storage", Vec(850, 355), "보관함"),
                  ("map", Vec(560, 110), "출발"))
BOSS_RUSH_STAGES = (2, 6, 10, 13, 14)

BOSS_DIALOGUES = {
    "boar_lord": (
        ("BOSS · 마족화된 큰 멧돼지", "「크르르륵…! 숲을 침범한 작은 먹잇감, 뼈째 들이받아 주마!」"),
        ("마족화된 큰 멧돼지 · 광폭화!", "「그아아악!! 늑대들아, 저 녀석을 물어뜯어라!」"),
        ("마족화된 큰 멧돼지 격파", "「크으윽… 거대한 짐승이 요새 열쇠를 남기고 쓰러졌다.」"),
    ),
    "fire_guardian": (
        ("BOSS · 불타는 지킴이", "「잿더미 성채에 기어든 어리석은 자여, 화염에 삼켜지리라!」"),
        ("불타는 지킴이 · 2페이즈!", "「타올라라 성채의 불길이여! 한 줌 재조차 남기지 마라!」"),
        ("불타는 지킴이 격파", "「이 불꽃이… 꺼지다니… 용의 분노가 너를 기다린다…」"),
    ),
    "ice_guardian": (
        ("BOSS · 얼음 수호수", "「만년 설원의 침입자여, 영원한 빙벽 속에 얼어붙어라!」"),
        ("얼음 수호수 · 2페이즈!", "「혹한의 눈보라여! 서리 무리여, 침입자를 얼려버려라!」"),
        ("얼음 수호수 격파", "「얼음 갑주가… 산산이… 네 불꽃은 만만치 않구나…」"),
    ),
    "knight": (
        ("BOSS · 성문 수호기사", "「왕좌로 향하는 자여, 먼저 내 대검과 방패를 넘어라!」"),
        ("성문 수호기사 · 2페이즈!", "「성문을 사수하라! 기사단 파수병들이여, 진형을 펼쳐라!」"),
        ("성문 수호기사 격파", "「훌륭한 검술이다… 왕좌의 인장을 받아 마룡에게 나아가라…」"),
    ),
    "final_dragon": (
        ("FINAL BOSS · 부모를 앗아간 마룡", "「그날 밤 살아남은 어린 검사가 여기까지 기어왔구나. 가소롭군!」"),
        ("부모를 앗아간 마룡 · 2페이즈!", "「감히 내 비늘을 베다니! 하늘의 유성과 저주로 끝을 내주마!」"),
        ("부모를 앗아간 마룡 격파", "「크아아악!! 네 검에 깃든 잔영이… 마침내 나를…!」"),
    ),
}
BOSS_ESCORTS = {
    "boar_lord": ("wolf", "wolf"),
    "fire_guardian": ("mage", "sentinel"),
    "ice_guardian": ("wolf", "wolf"),
    "knight": ("sentinel", "sentinel"),
    "final_dragon": ("mage", "wolf"),
}
BOSS_GIMMICKS = {
    "fire_guardian": ("brazier", "화염 화로", "방어막·장판 강화 중 (검격 파괴)", (Vec(255, 445), Vec(865, 445))),
    "ice_guardian": ("frost_pillar", "서리 기둥", "갑주 강화 중 (불/검 파괴)", (Vec(255, 445), Vec(865, 445))),
    "knight": ("rune_pillar", "룬 석상", "방패 공급 중 (검격 파괴)", (Vec(265, 450), Vec(855, 450))),
}


class CampaignGame(LegacyGame):
    modern_combat = True
    def __init__(self, save_path=DEFAULT_PATH):
        super().__init__(save_path)
        self.stages = copy.deepcopy(STAGES)
        self.saved, self.notice = read(save_path)
        self.bag, self.equipped = {}, set()
        self.collected, self.opened = set(), set()
        self.next_stage = 0
        self.recipe_index = self.map_region = self.inventory_selected = 0
        self.forge_tab = 0
        self.forge_flash = 0.0
        self.corpses, self.drops, self.chests = [], [], []
        self.frozen_gate = None
        self.storage_open = False
        self.in_hub = False
        self._boss = None
        self.quickslots = list(DEFAULT_SLOTS)
        self.drag = None
        self.pointer_pos = Vec()
        self.forge_job = None
        self.forge_drop = None
        self.forge_inputs = {}
        self.forge_last_click = None
        self.pickup = None
        self.chest_ages = {}
        self.stats = {"play_time": 0.0, "kills": 0, "max_chain": 0, "parries": 0, "deaths": 0}
        self.stage_ranks = {}
        self.weapon_levels = {"1": 0, "2": 0, "3": 0}
        self.unlocked_seals = []
        self.active_seal = None
        self.boss_rush = {"clears": 0, "best_time": None, "best_damage": None}
        self.replaying_region = None
        self.last_clear_rank = None
        self.rush_active = False
        self.rush_step = 0
        self.rush_time = 0.0
        self.rush_damage = 0
        self.rush_bonus_hp = 0
        self._rush_saved_state = None
        self._rush_result = None
        self.boss_callout = None
        self._boss_escorts_spawned = False
        self._boss_gimmicks = []
        self._dragon_crystals_seen = set()
        self.tutorial_step = 0
        self._stage_kills = 0
        self._stage_parries = 0
        self.cutscene = None
        self._pending_stage = None
        self.title_selected = 0

    def snapshot(self, phase=None):
        phase = phase or self.mode
        if phase not in ("play", "transit", "victory"):
            phase = "hub"
        saved_bag = dict(self.bag)
        # 제작 전 등록 재료는 재실행 시 인벤토리로 돌아가도록 저장한다.
        for key, count in self.forge_inputs.items():
            saved_bag[key] = saved_bag.get(key, 0) + count
        return {"version": 2, "hp_scale": C.MAX_HP, "stage": self.index, "next_stage": self.next_stage, "phase": phase,
                "hp": max(1, self.combat.player.hp), "weapon": self.combat.player.weapon,
                "element": self.combat.element, "bag": saved_bag, "equipped": sorted(self.equipped),
                "cleared": list(self.cleared), "collected": sorted(self.collected), "opened": sorted(self.opened),
                "quickslots": list(self.quickslots), "forge_job": copy.deepcopy(self.forge_job),
                "forge_drop": self.forge_drop, "stats": dict(self.stats),
                "stage_ranks": dict(self.stage_ranks), "weapon_levels": dict(self.weapon_levels),
                "unlocked_seals": list(self.unlocked_seals), "active_seal": self.active_seal,
                "boss_rush": dict(self.boss_rush)}

    def persist(self, phase=None):
        if self.training or self.trial or self.rush_active:
            return
        try:
            data = self.snapshot(phase)
            write(data, self.save_path)
            self.saved = copy.deepcopy(data)
        except OSError:
            self.notice = "진행을 저장하지 못했습니다. 현재 모험은 계속할 수 있습니다."

    def _restore_bag(self, data):
        self.forge_inputs, self.forge_last_click = {}, None
        self.bag = dict(data["bag"])
        self.bag.pop("arrow_bundle", None)
        self.equipped = set(data["equipped"])
        self.collected, self.opened = set(data["collected"]), set(data["opened"])
        self.cleared = list(data["cleared"])
        self.owned_elements = [e for e in ("ice", "fire") if self.bag.get(e + "_stone")]
        self.combat.element = data.get("element")
        self.next_stage = data["next_stage"]
        self.quickslots = list(data.get("quickslots", LEGACY_SLOTS))
        self.forge_job = copy.deepcopy(data.get('forge_job'))
        self.forge_drop = data.get('forge_drop')
        base = {"play_time": 0.0, "kills": 0, "max_chain": 0, "parries": 0, "deaths": 0}
        base.update(data.get("stats") or {})
        self.stats = base
        self.stage_ranks = dict(data.get("stage_ranks") or {})
        wl = {"1": 0, "2": 0, "3": 0}
        wl.update(data.get("weapon_levels") or {})
        self.weapon_levels = wl
        self.unlocked_seals = list(data.get("unlocked_seals") or [])
        self.active_seal = data.get("active_seal")
        br = {"clears": 0, "best_time": None, "best_damage": None}
        br.update(data.get("boss_rush") or {})
        self.boss_rush = br
        self.replaying_region = None

    def new_game(self, show_opening=False):
        self.forge_inputs, self.forge_last_click = {}, None
        self.forge_job = self.forge_drop = None
        self.quickslots = ['weapon:1', 'item:healing_potion', None, None, None]
        self.stats = {"play_time": 0.0, "kills": 0, "max_chain": 0, "parries": 0, "deaths": 0}
        self.stage_ranks = {}
        self.weapon_levels = {"1": 0, "2": 0, "3": 0}
        self.unlocked_seals = []
        self.active_seal = None
        self.boss_rush = {"clears": 0, "best_time": None, "best_damage": None}
        self.replaying_region = None
        self.last_clear_rank = None
        self.rush_active = False
        self.rush_step = 0
        self.rush_time = 0.0
        self.rush_damage = 0
        self.rush_bonus_hp = 0
        self._rush_saved_state = None
        self._rush_result = None
        self.boss_callout = None
        self._boss_escorts_spawned = False
        self._boss_gimmicks = []
        self._dragon_crystals_seen = set()
        self.tutorial_step = 0
        self.training = self.trial = False
        self.bag = {"healing_potion": 2}
        self.equipped, self.collected, self.opened = set(), set(), set()
        self.cleared, self.owned_elements = [], []
        self.next_stage, self.index = 0, 0
        self.combat = Combat()
        self.load_stage(0, persist=False)
        self.enter_hub()
        if show_opening:
            self.start_cutscene("opening")
        else:
            self.tell("부모를 죽인 용은 자신의 성으로 돌아갔다. 숲을 지나 놈을 찾아가자.", 7)

    def start_cutscene(self, kind, next_stage=None):
        self.cutscene = CutscenePlayer(kind)
        self.mode = "chapter" if kind.startswith("chapter_") else kind
        self._pending_stage = next_stage
        self.paused = False
        self.inventory_open = False
        if kind.startswith("chapter_"):
            self.combat.events.append(("burst", self.combat.player.pos))

    def advance_cutscene(self):
        if not self.cutscene:
            return False
        prev_index = self.cutscene.index
        if self.cutscene.advance():
            self._finish_cutscene()
        elif self.cutscene.index != prev_index and self.cutscene.kind.startswith("chapter_"):
            self.combat.events.append(("chain_hit", self.combat.player.pos))
        return True

    def skip_cutscene(self):
        if not self.cutscene:
            return False
        self.cutscene.skip()
        self._finish_cutscene()
        return True

    def _finish_cutscene(self):
        kind = self.cutscene.kind if self.cutscene else self.mode
        pending = self._pending_stage
        self.cutscene = None
        self._pending_stage = None
        if kind == "opening":
            self.enter_hub()
            self.tell("거점에서 장비를 정비하고 아래쪽 출구로 숲에 출발하세요.", 6)
        elif kind.startswith("chapter_"):
            self.load_stage(0 if pending is None else pending, weapon=self.combat.player.weapon)
        else:
            self.mode = "victory"
            self.persist("victory")

    def continue_game(self):
        data, self.notice = read(self.save_path)
        if not data:
            return False
        self.saved = copy.deepcopy(data)
        self.training = self.trial = False
        self._restore_bag(data)
        self.load_stage(data["stage"], hp=data["hp"], weapon=data["weapon"], persist=False)
        self.next_stage = data["next_stage"]
        if data["phase"] == "hub":
            self.enter_hub()
        elif data["phase"] == "victory":
            self.mode = "victory"
        elif data["phase"] == "transit":
            self.begin_transit()
        return True

    def load_stage(self, index, upgrades=None, hp=None, persist=True, weapon=1):
        previous_element = self.combat.element
        self.index = self.next_stage = index
        data = self.stage
        total_wl = sum(self.weapon_levels.values())
        max_hp = C.MAX_HP + total_wl * 10 + (self.rush_bonus_hp if self.rush_active else 0)
        start_hp = max_hp if hp is None else min(max_hp, hp)
        p = Player(pos=Vec(*data["start"]), hp=start_hp, max_hp=max_hp)
        p.weapon = weapon if weapon in self.available_weapons(index) else 1
        self.combat = Combat(CampaignArena(data), p, purification=True, seal_break=True)
        self.combat.movement_facing = True
        self.combat.element = previous_element if previous_element in self.owned_elements else None
        self.combat.biome_theme = data.get("theme", "forest")
        self.combat.magic_damage = 20
        self.room = RoomMechanics(self)
        self.hazard_period = 4.5
        if index == 5:
            self.stage['hazards'] = None
        if index == 6:
            self.stage['hazards'] = 'fire'
            self.hazard_period += sum(f'2-3:vent:{i}' in self.collected for i in range(2)) * 1.5
        self._apply_gear()
        self.mode, self.paused, self.inventory_open, self.storage_open, self.in_hub = "play", False, False, False, False
        self.wave_index, self.gate_open = 0, False
        self._stage_kills, self._stage_parries = 0, 0
        self.pending_wave, self.wave_wait = [], 0.0
        self.goal, self.banner_left = data["goal"], 5
        self.toast, self.toast_left = data.get("story", ""), 5
        self.hazard_timer, self.hazard_active, self.hazard_marker = self.hazard_period, 0, None
        self.transit_progress, self.transit_x = 0, 560
        self.chests = [dict(c, id=f"{data['id']}:chest:{i}") for i, c in enumerate(data["chests"])]
        self.drops, self.corpses, self.element_drops = [], [], []
        self.pickup = None
        self.chest_ages = {box['id']: .6 for box in self.chests if box['id'] in self.opened}
        for box in self.chests:
            if box['id'] in self.opened:
                self.spawn_loot(box['loot'], box['id'], Vec(*box['pos']), restored=True)
        self._boss = None
        self.boss_callout = None
        self._boss_escorts_spawned = False
        self._boss_gimmicks = []
        self._dragon_crystals_seen = set()
        boss = data.get("boss")
        replaying_here = self.replaying_region == data["region"] or self.rush_active
        if boss and (replaying_here or (data['id'] + ':defeated' not in self.collected and data['id'] + ':boss' not in self.collected)):
            pos = Vec(*data.get("boss_pos", [560, 460]))
            if boss == "final_dragon":
                enemy = FinalDragon(1, pos)
                enemy.name = "부모를 앗아간 마룡"
            elif boss == "boar_lord":
                enemy = BoarLord(1, pos)
            else:
                enemy = RegionBoss(1, pos, boss)
            self.combat.uid = 1
            self.combat.enemies.append(enemy)
            self._boss = enemy
            if boss in BOSS_GIMMICKS:
                tag, label, sub_label, positions = BOSS_GIMMICKS[boss]
                for gpos in positions:
                    dev = self.combat.spawn_device("crystal", gpos)
                    dev.radius = 30
                    dev.max_hp = dev.hp = 2
                    dev.tag = tag
                    dev.label = label
                    dev.sub_label = sub_label
                    self._boss_gimmicks.append(dev)
            self._gimmick_pulse_timer = 4.5
            if boss in BOSS_DIALOGUES:
                title, line = BOSS_DIALOGUES[boss][0]
                self.boss_callout = {"title": title, "line": line, "left": 4.8, "urgent": False}
        elif boss:
            self.spawn_loot(data.get('boss_loot', {}), data['id'] + ':boss',
                            Vec(*data.get('boss_pos', [560, 460])), restored=True)
        self.frozen_gate = None
        if data.get("frozen_gate"):
            self.frozen_gate = FrozenGate(Vec(*data["frozen_gate"]), self.combat.arena,
                                          f"{data['id']}:gate" in self.collected)
            self.combat.shot_targets = [self.frozen_gate]
        self.round_start = copy.deepcopy(self.snapshot("play"))
        if persist:
            self.persist("play")

    def _apply_gear(self):
        p = self.combat.player
        total_wl = sum(self.weapon_levels.values())
        new_max = C.MAX_HP + total_wl * 10 + (self.rush_bonus_hp if self.rush_active else 0)
        if new_max > p.max_hp and p.hp >= p.max_hp:
            p.hp = new_max
            p.display_hp = float(new_max)
        p.max_hp = new_max
        p.hp = min(p.hp, p.max_hp)
        p.environment_speed = 0.72 if self.stage["region"] == 2 and "fur_leather_coat" not in self.equipped else 1.0
        p.fire_resistant = "heatproof_gloves" in self.equipped
        p.cold_resistant = "fur_leather_coat" in self.equipped
        p.magic_resistant = "magic_resist_amulet" in self.equipped
        p.gear_speed_mult = 1.10 if "fur_leather_coat" in self.equipped else 1.0
        p.gear_range_bonus = 6.0 if "heatproof_gloves" in self.equipped else 0.0
        p.weapon_range_bonus = (self.weapon_levels.get("1", 0) * 3.0 if p.weapon == 1
                                else self.weapon_levels.get("2", 0) * 4.0 if p.weapon == 2 else 0.0)
        self.combat.weapon_levels = dict(self.weapon_levels)
        self.combat.active_seal = self.active_seal
        self.combat.fire_cd_bonus = 0.4 if "heatproof_gloves" in self.equipped else 0.0
        self.combat.burst_gain_mult = 1.25 if "magic_resist_amulet" in self.equipped else 1.0

    def available_weapons(self, index):
        if self.rush_active:
            return (1, 2, 3)
        return (1,) + ((2,) if "ice" in self.owned_elements else ()) + ((3,) if 13 in self.cleared else ())

    def select_weapon(self, number):
        if self.mode not in ("play", "hub", "forge", "map") or (self.paused and not self.inventory_open):
            return False
        if number not in self.available_weapons(self.index):
            return False
        self.combat.element, self.combat.player.weapon = None, number
        self._apply_gear()
        self.persist()
        return True

    def select_item(self, slot):
        if not 0 <= slot < 5 or not self.quickslots[slot]:
            return False
        token = self.quickslots[slot]
        if not self.can_use_shortcut(token):
            self.tell("소지하지 않은 아이템입니다.")
            return False
        if token.startswith('weapon:'):
            return self.select_weapon(int(token.split(':')[1]))
        key = token.split(':')[1]
        if key == 'healing_potion':
            return self.use_potion()
        if key == 'echo_shard':
            return self.use_echo_shard()
        return self.equip_element(key.removesuffix('_stone'))

    def equip_element(self, element):
        if self.mode not in ("play", "hub", "forge", "map") or (self.paused and not self.inventory_open):
            return False
        if element not in self.owned_elements:
            self.tell("대장간에서 원소석을 먼저 제작하세요.")
            return False
        self.combat.element = element
        self.persist()
        return True

    def can_use_shortcut(self, token):
        if not token:
            return False
        kind, key = token.split(':')
        return int(key) in self.available_weapons(self.index) if kind == 'weapon' else self.bag.get(key, 0) > 0

    def active_shortcut(self):
        return 'item:' + self.combat.element + '_stone' if self.combat.element else 'weapon:' + str(self.combat.player.weapon)

    def cycle_item(self, step):
        consumables = ('item:healing_potion', 'item:echo_shard')
        slots = [i for i, token in enumerate(self.quickslots)
                 if self.can_use_shortcut(token) and token not in consumables]
        if not slots:
            return False
        current = next((i for i in slots if self.quickslots[i] == self.active_shortcut()), None)
        return self.select_item(slots[(slots.index(current) + step) % len(slots)] if current is not None else slots[0])

    def begin_drag(self, token, source=None):
        if not self.inventory_open or token not in ASSIGNABLE or not self.can_use_shortcut(token):
            self.tell("검·원소석·회복약·잔영 결정을 숫자 슬롯에 등록할 수 있습니다.")
            return False
        self.drag = {'token': token, 'source': source}
        return True

    def drop_shortcut(self, target):
        drag, self.drag = self.drag, None
        if not drag or target is None or not 0 <= target < 5 or not self.inventory_open:
            return False
        token, source = drag['token'], drag['source']
        if not self.can_use_shortcut(token):
            return False
        if source is None:
            source = next((i for i, value in enumerate(self.quickslots) if value == token), None)
        if source is not None:
            self.quickslots[source], self.quickslots[target] = self.quickslots[target], token
        else:
            self.quickslots[target] = token
        self.persist()
        return True

    def use_potion(self):
        p = self.combat.player
        if p.hp >= p.max_hp or not self.bag.get('healing_potion'):
            return False
        self.bag['healing_potion'] -= 1
        p.heal(C.POTION_HEAL)
        self.tell(f"회복약 사용 · HP +{C.POTION_HEAL}")
        self.persist()
        return True

    def use_echo_shard(self):
        if not self.bag.get('echo_shard'):
            return False
        if self.combat.burst_gauge >= 100 and self.combat.prism:
            self.tell("잔영 게이지와 강화 잔영이 이미 최대입니다.")
            return False
        self.bag['echo_shard'] -= 1
        self.combat.gain_burst(50)
        self.combat.prism = True
        self.combat.events.append(("recharge", self.combat.player.pos))
        self.tell("잔영 결정 사용 · Q 게이지 충전 · 강화 잔영 발동!")
        self.persist()
        return True

    def toggle_inventory(self):
        if self.pickup:
            return
        if self.mode not in ("play", "hub") or (self.paused and not self.inventory_open):
            return
        self.inventory_open = not self.inventory_open
        self.drag = None
        self.paused = self.inventory_open
        if not self.inventory_open:
            self.storage_open = False

    def inventory_entries(self):
        return [("weapon", str(n)) for n in self.available_weapons(self.index)] + [("item", k) for k in ITEMS if self.bag.get(k, 0)]

    def toggle_gear(self, key):
        if key not in GEAR or not self.bag.get(key):
            self.tell("아직 획득하지 않은 장비입니다.")
            return False
        if key in self.equipped:
            self.equipped.remove(key)
        else:
            self.equipped.add(key)
        self._apply_gear()
        self.tell(name(key) + (" 착용" if key in self.equipped else " 해제"))
        self.persist()
        return True

    def use_inventory(self, entry_index):
        entries = self.inventory_entries()
        if not 0 <= entry_index < len(entries):
            return
        self.inventory_selected = entry_index
        kind, key = entries[entry_index]
        if kind == "weapon":
            return self.select_weapon(int(key))
        if key.endswith("_stone"):
            return self.equip_element(key.removesuffix('_stone'))
        if key in GEAR:
            return self.toggle_gear(key)
        elif key == "healing_potion":
            return self.use_potion()
        elif key == "echo_shard":
            return self.use_echo_shard()
        self.persist()

    def enter_hub(self):
        if self.rush_active:
            self._end_boss_rush(victory=False)
        self.replaying_region = None
        self.refund_forge_inputs()
        self.mode, self.paused, self.inventory_open, self.in_hub = "hub", False, False, True
        c = self.combat
        self.pickup = None
        c.action_lock = 0
        c.aim_target = None
        c.player.facing = Vec(0, -1)
        c.player.environment_speed = 1
        c.player.pos, c.player.hp = Vec(560, 285), c.player.max_hp
        c.player.display_hp = float(c.player.hp)
        if self.forge_job:
            c.player.pos, c.player.facing = FORGE_WORK_POS, Vec(-1, 0)
        c.enemies, c.devices, c.projectiles, c.slashes = [], [], [], []
        c.trail = None
        c.element_skill.pending.clear()
        c.element_skill.bolts.clear()
        c.counter_left, c.counter_charges = 0, 0
        c.arena = Arena([Rect(170, 415, 175, 70), Rect(785, 310, 130, 55), Rect(80, 105, 230, 130),
                         Rect(460, 565, 145, 70), Rect(995, 300, 70, 210), Rect(805, 575, 245, 75)])
        c.arena.bounds = Rect(75, 90, 980, 565)
        self.corpses = []
        if self.trial and 'presentation:forge_materials' not in self.collected:
            self.give({'ember_fragment': 3, 'flame_core': 1}, 'presentation:forge_materials')
        self.persist("hub")

    def open_facility(self, facility, require_near=True):
        if self.pickup:
            return False
        if self.forge_job:
            self.tell("제작이 끝날 때까지 잠시 기다려 주세요.")
            return False
        if self.mode != "hub" or self.inventory_open:
            return False
        entry = next((f for f in HUB_FACILITIES if f[0] == facility), None)
        if not entry or (require_near and self.combat.player.pos.distance(entry[1]) > 145):
            self.tell("시설 가까이 이동한 뒤 E 또는 클릭하세요.")
            return False
        if facility == "storage":
            self.toggle_inventory()
            self.storage_open = True
        else:
            if facility == 'forge':
                self.refund_forge_inputs()
            self.mode = facility
            self.map_region = self.stages[min(14, self.next_stage)]["region"]
        return True

    def interact(self):
        if self.paused or self.pickup or self.forge_job or self.combat.player.dash_left:
            return False
        if self.mode == "hub":
            if self.forge_drop and self.combat.player.pos.distance(FORGE_DROP_POS) < 85:
                return self.begin_pickup({'id': 'forge:' + self.forge_drop, 'pos': FORGE_DROP_POS,
                                          'loot': {self.forge_drop: 1}, 'forge': True})
            facility = min(HUB_FACILITIES, key=lambda f: self.combat.player.pos.distance(f[1]))
            return self.open_facility(facility[0])
        if self.mode != "play":
            return False
        if self.room.interact(self):
            return True
        pos = self.combat.player.pos
        nearby_drop = next((d for d in sorted(self.drops, key=lambda d: pos.distance(d['pos']))
                            if landed(d) and pos.distance(d['pos']) < 70), None)
        if nearby_drop:
            return self.begin_pickup(nearby_drop)
        box = next((c for c in self.chests if c["id"] not in self.opened and pos.distance(Vec(*c["pos"])) < 90), None)
        if box:
            self.opened.add(box["id"])
            self.chest_ages[box['id']] = 0
            self.spawn_loot(box['loot'], box['id'], Vec(*box['pos']), delay=OPEN_DELAY)
            self.gate_open = False
            if hasattr(self.combat.arena, 'exit_open'):
                self.combat.arena.exit_open = False
            self.combat.events.append(('chest_open', Vec(*box['pos'])))
            self.tell('상자가 열렸습니다. 떨어진 아이템 가까이에서 E로 주우세요.', 4)
            self.persist("play")
            return True
        if self.gate_open and pos.distance(Vec(*self.stage["exit"])) < 80:
            return self.enter_gate()
        self.tell("가까운 상자와 보스 전리품을 E로 획득할 수 있습니다.")
        return False

    def spawn_loot(self, loot, group, origin, delay=0, restored=False):
        if group in self.collected:
            return
        for index, (key, count) in enumerate(loot.items()):
            uid = group + ':' + key
            if uid in self.collected or any(d['id'] == uid for d in self.drops):
                continue
            self.drops.append(dict(id=uid, group=group, keys=list(loot), loot={key: count},
                                   origin=origin, pos=landing_position(self.combat.arena, origin, index, len(loot)),
                                   age=1.0 if restored else 0.0, delay=delay))

    def begin_pickup(self, drop):
        if self.pickup:
            return False
        direction = drop['pos'] - self.combat.player.pos
        if direction.length():
            self.combat.player.facing = direction.normalized()
        self.combat.player.moving = False
        self.combat.action_lock = PICKUP_TIME
        self.pickup = dict(drop=drop, age=0, awarded=False)
        return True

    def update_pickup(self, dt):
        if not self.pickup:
            return
        action = self.pickup
        action['age'] += dt
        if not action['awarded'] and action['age'] >= PICKUP_CONTACT:
            drop = action['drop']
            self.give(drop['loot'], drop['id'])
            action['awarded'] = True
            if drop.get('forge'):
                result = self.forge_drop
                self.forge_drop = None
                element = result.removesuffix('_stone')
                if element not in self.owned_elements:
                    self.owned_elements.append(element)
                self.auto_register_shortcut('item:' + result)
                if element == 'ice':
                    self.auto_register_shortcut('weapon:2')
                self.combat.element = element
            else:
                self.drops.remove(drop)
                if all(drop['group'] + ':' + key in self.collected for key in drop['keys']):
                    self.collected.add(drop['group'])
            self.combat.events.append(('pickup', drop['pos']))
            self.persist()
        if action['age'] >= PICKUP_TIME:
            self.pickup = None

    def pickup_element(self):
        return self.interact()

    def auto_register_shortcut(self, token):
        if token in ASSIGNABLE and token not in self.quickslots and None in self.quickslots:
            self.quickslots[self.quickslots.index(None)] = token
            return True
        return False

    def can_craft_any(self):
        if self.forge_job or self.forge_drop:
            return False
        craftable = any(
            not self.bag.get(r['result']) and all(self.bag.get(k, 0) >= c for k, c in r['cost'].items())
            for r in RECIPES
        )
        dust = self.bag.get("echo_dust", 0)
        upgradable = any(
            self.weapon_levels.get(str(w), 0) < len(UPGRADE_COSTS)
            and dust >= UPGRADE_COSTS[self.weapon_levels.get(str(w), 0)]
            for w in self.available_weapons(self.index)
        )
        sealable = any(key not in self.unlocked_seals and dust >= cost for key, _, cost, _ in SEALS)
        return craftable or upgradable or sealable

    def upgrade_weapon(self, wkey):
        wkey = str(wkey)
        if wkey not in WEAPON_UPGRADES or int(wkey) not in self.available_weapons(self.index):
            self.tell("아직 해금되지 않은 무기입니다.")
            return False
        lv = self.weapon_levels.get(wkey, 0)
        if lv >= len(UPGRADE_COSTS):
            self.tell("이미 최고 단계(+3)까지 강화된 검입니다.")
            return False
        cost = UPGRADE_COSTS[lv]
        if self.bag.get("echo_dust", 0) < cost:
            self.tell(f"잔영 파편이 부족합니다. (필요: {cost} / 보유: {self.bag.get('echo_dust', 0)})")
            return False
        self.bag["echo_dust"] -= cost
        self.weapon_levels[wkey] = lv + 1
        self._apply_gear()
        self.combat.player.hp = self.combat.player.max_hp
        self.combat.player.display_hp = float(self.combat.player.max_hp)
        self.combat.events.append(("forge_hit", FORGE_HIT_POS))
        self.combat.events.append(("open", FORGE_DROP_POS))
        self.tell(f"{WEAPON_UPGRADES[wkey][0]} +{lv + 1} 강화 완료! (최대 HP {self.combat.player.max_hp})", 4)
        self.persist("hub")
        return True

    def toggle_or_unlock_seal(self, seal_key):
        entry = next((s for s in SEALS if s[0] == seal_key), None)
        if not entry:
            return False
        key, title, cost, _ = entry
        if key in self.unlocked_seals:
            self.active_seal = None if self.active_seal == key else key
            self._apply_gear()
            self.tell(f"{title} " + ("활성화!" if self.active_seal == key else "해제"))
            self.persist("hub")
            return True
        if self.bag.get("echo_dust", 0) < cost:
            self.tell(f"잔영 파편이 부족합니다. (필요: {cost} / 보유: {self.bag.get('echo_dust', 0)})")
            return False
        self.bag["echo_dust"] -= cost
        self.unlocked_seals.append(key)
        self.active_seal = key
        self._apply_gear()
        self.combat.events.append(("open", FORGE_DROP_POS))
        self.tell(f"{title} 해금 및 활성화!", 4)
        self.persist("hub")
        return True

    def room_objective(self):
        if self.gate_open:
            return "출구 개방 · 문으로 이동"
        if self.combat.enemies or self.pending_wave or self.wave_index < len(self.stage["waves"]):
            return "적 처치 · 전리품 회수"
        if self.drops:
            return "바닥 전리품 E로 줍기"
        if any(box["required"] and box["id"] not in self.collected for box in self.chests):
            return "필수 상자 E로 열기"
        if self.frozen_gate and not self.frozen_gate.opened:
            return "불 잔상으로 문 녹이기"
        return "출구 개방"

    def give(self, loot, reward_id):
        if reward_id in self.collected:
            return False
        self.collected.add(reward_id)
        auto_equipped = []
        for key, count in loot.items():
            self.bag[key] = min(9999, self.bag.get(key, 0) + count)
            if key in GEAR and key not in self.equipped:
                self.equipped.add(key)
                auto_equipped.append(name(key))
            if 'item:' + key in ASSIGNABLE:
                self.auto_register_shortcut('item:' + key)
        if auto_equipped:
            self._apply_gear()
        suffix = f" ({', '.join(auto_equipped)} 자동 착용)" if auto_equipped else ""
        self.tell("획득: " + " · ".join(f"{name(k)} {v}" for k, v in loot.items()) + suffix, 4)
        self.combat.events.append(("open", self.combat.player.pos))
        return True

    def refund_forge_inputs(self):
        for key, count in self.forge_inputs.items():
            self.bag[key] = self.bag.get(key, 0) + count
        self.forge_inputs, self.forge_last_click = {}, None

    def close_forge(self):
        self.refund_forge_inputs()
        self.mode = 'hub'
        self.persist('hub')

    def choose_recipe(self, index):
        if index not in range(len(RECIPES)):
            return False
        if index != self.recipe_index:
            self.refund_forge_inputs()
            self.recipe_index = index
            self.persist()
        return True

    def insert_forge_material(self, key):
        if self.mode != 'forge' or self.forge_job or self.forge_drop:
            return False
        required = RECIPES[self.recipe_index]['cost'].get(key, 0)
        count = min(max(0, required - self.forge_inputs.get(key, 0)), self.bag.get(key, 0))
        if not count:
            self.tell("필요한 재료가 아니거나 이미 필요한 수량을 채웠습니다.")
            return False
        self.bag[key] -= count
        self.forge_inputs[key] = self.forge_inputs.get(key, 0) + count
        self.tell(name(key) + f" {count}개를 제작 칸에 넣었습니다.")
        self.persist()
        return True

    def forge_material_click(self, key, now):
        previous = self.forge_last_click
        self.forge_last_click = (key, now)
        if previous and previous[0] == key and 0 <= now - previous[1] <= .35:
            self.forge_last_click = None
            return self.insert_forge_material(key)
        return False

    def forge_ready(self):
        return not self.forge_job and not self.forge_drop and not self.bag.get(RECIPES[self.recipe_index]['result']) and all(
            self.forge_inputs.get(key, 0) == count for key, count in RECIPES[self.recipe_index]['cost'].items())

    def craft(self):
        if self.forge_job or self.forge_drop:
            self.tell("제작 중이거나 바닥에 남은 원소석이 있습니다.")
            return False
        recipe = RECIPES[self.recipe_index]
        result = recipe["result"]
        if self.bag.get(result):
            self.tell("이미 완성한 원소석입니다.")
            return False
        if not self.forge_ready():
            self.tell("오른쪽 인벤토리의 재료를 더블클릭해 제작 칸을 채우세요.")
            return False
        self.forge_inputs, self.forge_last_click = {}, None
        self.forge_job = {'result': result, 'remaining': 5.0}
        self.mode, self.paused, self.inventory_open = 'hub', False, False
        self.combat.player.pos, self.combat.player.facing = FORGE_WORK_POS, Vec(-1, 0)
        self.combat.player.moving = False
        self.tell("제작 중 · 5초 뒤 원소석이 완성됩니다.", 5)
        self.persist("hub")
        return True

    def region_reason(self, region):
        if not 0 <= region < 4:
            return "지역을 선택하세요."
        if region and REGIONS[region - 1]["end"] not in self.cleared:
            return "이전 지역의 보스를 먼저 쓰러뜨리세요."
        if region >= 2 and not self.bag.get("fire_stone"):
            return "대장간에서 불의 돌을 먼저 제작하세요."
        if region >= 3 and not self.bag.get("ice_stone"):
            return "대장간에서 얼음의 돌을 먼저 제작하세요."
        return ""

    def is_region_cleared(self, region):
        return all(i in self.cleared for i in range(REGIONS[region]["start"], REGIONS[region]["end"] + 1))

    def launch_region(self):
        reason = self.region_reason(self.map_region)
        if reason:
            self.tell(reason)
            return False
        region = REGIONS[self.map_region]
        if self.is_region_cleared(self.map_region):
            self.replaying_region = self.map_region
            self.load_stage(region["start"], weapon=self.combat.player.weapon)
            self.tell(f"[{region['name']}] 재도전 출발 · 잔영 파편과 S랭크를 노리세요!", 5)
            return True
        self.replaying_region = None
        index = next(i for i in range(region["start"], region["end"] + 1) if i not in self.cleared)
        if self.map_region in (1, 2, 3):
            chapter_key = f"chapter_seen:{self.map_region + 1}"
            if chapter_key not in self.collected:
                self.collected.add(chapter_key)
                self.persist("hub")
                self.start_cutscene(f"chapter_{self.map_region + 1}", next_stage=index)
                return True
        self.load_stage(index, weapon=self.combat.player.weapon)
        return True

    def evaluate_stage_rank(self):
        c = self.combat
        dmg = getattr(c.player, "damage_taken", 0)
        elapsed = c.elapsed
        chain = c.max_hits
        if dmg <= 20 and (elapsed <= 50 or chain >= 3):
            return "S"
        if dmg <= 55 and elapsed <= 95:
            return "A"
        return "B"

    def _award_clear_rank(self):
        rank = self.evaluate_stage_rank()
        order = {"S": 3, "A": 2, "B": 1}
        key = str(self.index)
        prev = self.stage_ranks.get(key)
        first_s = rank == "S" and prev != "S"
        if prev is None or order[rank] > order[prev]:
            self.stage_ranks[key] = rank
        is_boss = bool(self.stage.get("boss"))
        dust = (25 if is_boss else 12) + {"S": 12, "A": 6, "B": 2}[rank]
        self.bag["echo_dust"] = min(9999, self.bag.get("echo_dust", 0) + dust)
        bonus_txt = ""
        if first_s:
            self.bag["echo_shard"] = min(9999, self.bag.get("echo_shard", 0) + 1)
            self.auto_register_shortcut("item:echo_shard")
            bonus_txt = " · 첫 S랭크 보너스 잔영 결정 +1!"
        self.last_clear_rank = (self.stage["id"], rank, dust)
        return rank, dust, bonus_txt

    def start_boss_rush(self):
        self._rush_saved_state = {
            "bag": dict(self.bag),
            "owned_elements": list(self.owned_elements),
            "quickslots": list(self.quickslots),
            "index": self.index,
            "next_stage": self.next_stage,
        }
        self.rush_active = True
        self.rush_step = 0
        self.rush_time = 0.0
        self.rush_damage = 0
        self.rush_bonus_hp = 0
        self._rush_result = None
        self.replaying_region = None
        self.bag = dict(self.bag)
        self.bag["healing_potion"] = max(3, self.bag.get("healing_potion", 0))
        self.bag["echo_shard"] = max(2, self.bag.get("echo_shard", 0))
        self.bag["fire_stone"] = 1
        self.bag["ice_stone"] = 1
        self.owned_elements = ["ice", "fire"]
        for tok in ("weapon:1", "item:healing_potion", "item:echo_shard", "item:fire_stone", "item:ice_stone"):
            self.auto_register_shortcut(tok)
        self.load_stage(BOSS_RUSH_STAGES[0], hp=None, persist=False, weapon=self.combat.player.weapon)
        self.tell("시련의 회랑 1/5 · 5대 보스 연속 격파에 도전하세요!", 5)
        return True

    def choose_rush_boon(self, choice):
        if not self.rush_active or self.mode != "rush_rest" or choice not in (0, 1, 2):
            return False
        p = self.combat.player
        carry_gauge = self.combat.burst_gauge
        if choice == 0:
            p.heal(55)
            self.bag["healing_potion"] = self.bag.get("healing_potion", 0) + 1
            msg = "체력 정비 · HP +55 & 회복약 +1"
        elif choice == 1:
            carry_gauge = 100.0
            self.bag["echo_shard"] = self.bag.get("echo_shard", 0) + 1
            msg = "잔영 충전 · Q 게이지 100% & 잔영 결정 +1"
        else:
            self.rush_bonus_hp += 25
            p.max_hp += 25
            p.heal(25)
            msg = "강인한 육체 · 시련 최대 HP +25 & HP +25"
        carry_hp = p.hp
        self.rush_step += 1
        self.load_stage(BOSS_RUSH_STAGES[self.rush_step], hp=carry_hp, persist=False, weapon=p.weapon)
        self.combat.burst_gauge = carry_gauge
        self.tell(f"시련의 회랑 {self.rush_step + 1}/5 · {msg}", 4)
        return True

    def _end_boss_rush(self, victory=False):
        saved = self._rush_saved_state
        self._rush_saved_state = None
        self.rush_active = False
        self.rush_bonus_hp = 0
        if saved:
            self.bag = dict(saved["bag"])
            self.owned_elements = list(saved["owned_elements"])
            self.quickslots = list(saved["quickslots"])
            self.index = saved["index"]
            self.next_stage = saved["next_stage"]
        if victory:
            self.boss_rush["clears"] = self.boss_rush.get("clears", 0) + 1
            t = round(self.rush_time, 1)
            bt = self.boss_rush.get("best_time")
            if bt is None or t < bt:
                self.boss_rush["best_time"] = t
            bd = self.boss_rush.get("best_damage")
            if bd is None or self.rush_damage < bd:
                self.boss_rush["best_damage"] = self.rush_damage
            self.bag["echo_dust"] = min(9999, self.bag.get("echo_dust", 0) + 60)
            self.bag["echo_shard"] = min(9999, self.bag.get("echo_shard", 0) + 2)
            self.auto_register_shortcut("item:echo_shard")
            self._rush_result = {"time": t, "damage": self.rush_damage, "clears": self.boss_rush["clears"],
                                 "best_time": self.boss_rush["best_time"], "best_damage": self.boss_rush["best_damage"]}
            self.mode = "rush_victory"
            self.persist("hub")

    def enter_gate(self):
        if self.mode != "play" or not self.gate_open or self.training or self.pickup:
            return False
        if self.rush_active:
            self.rush_time += self.combat.elapsed
            self.rush_damage += self.combat.player.damage_taken
            if self.rush_step + 1 >= len(BOSS_RUSH_STAGES):
                self._end_boss_rush(victory=True)
            else:
                self.mode = "rush_rest"
            return True
        rank, dust, bonus_txt = self._award_clear_rank()
        if self.replaying_region is not None:
            region = REGIONS[self.replaying_region]
            if self.index >= region["end"]:
                self.replaying_region = None
                self.enter_hub()
                self.tell(f"{self.stage['id']} 재도전 완료! 랭크 {rank} · 잔영 파편 +{dust}{bonus_txt}", 6)
            else:
                self.next_stage = self.index + 1
                self.begin_transit()
                self.tell(f"{self.stage['id']} 랭크 {rank} · 잔영 파편 +{dust}{bonus_txt}", 4)
            return True
        if self.index not in self.cleared:
            self.cleared.append(self.index)
        self.next_stage = self.index + 1
        if self.index == 14:
            self.persist("victory")
            self.start_cutscene("ending")
        elif self.index in (2, 6, 10):
            cleared_index = self.index
            self.enter_hub()
            if cleared_index == 2:
                self.tell(f"랭크 {rank} · 파편 +{dust}{bonus_txt} | 요새 열쇠 획득! [2. 불타는 요새]로 출발하세요.", 6)
            elif cleared_index == 6:
                self.tell(f"랭크 {rank} · 파편 +{dust}{bonus_txt} | 대장간에서 [불의 돌]을 제작하세요.", 6)
            else:
                self.tell(f"랭크 {rank} · 파편 +{dust}{bonus_txt} | 대장간에서 [얼음의 돌]을 제작하세요.", 6)
        else:
            self.begin_transit()
            self.tell(f"{self.stage['id']} 랭크 {rank} · 잔영 파편 +{dust}{bonus_txt}", 4)
        return True

    def begin_transit(self):
        self.mode, self.transit_progress, self.transit_x = "transit", 0.0, 560
        self.persist("transit")

    def retry(self):
        if self.training:
            return self.start_training()
        if self.rush_active:
            self._end_boss_rush(victory=False)
            return self.start_boss_rush()
        if self.round_start:
            data = copy.deepcopy(self.round_start)
            self._restore_bag(data)
            self.load_stage(data["stage"], weapon=data["weapon"])

    def return_hub(self):
        self.next_stage = self.index
        self.enter_hub()

    def start_trial(self, index):
        if not 0 <= index < len(self.stages):
            return False
        self.forge_inputs, self.forge_last_click = {}, None
        self.forge_job = self.forge_drop = None
        self.quickslots = list(LEGACY_SLOTS)
        self.trial, self.training = True, False
        self.bag, self.equipped, self.collected, self.opened = {"healing_potion": 3, "echo_shard": 2}, set(), set(), set()
        self.cleared = list(range(index))
        self.owned_elements = []
        for element, threshold in (("fire", 7), ("ice", 11)):
            if index >= threshold:
                self.bag[element + "_stone"] = 1
                self.owned_elements.append(element)
        self.combat.element = "fire" if index >= 7 else None
        self.load_stage(index, persist=False)
        self.tell("라운드 체험 · 기존 진행 저장은 유지됩니다.", 4)
        return True

    def exit_to_title(self):
        if self.rush_active:
            self._end_boss_rush(victory=False)
        self.mode, self.paused, self.inventory_open = "title", False, False
        self.trial = self.training = False
        self.saved, self.notice = read(self.save_path)
        self.title_selected = 0

    def activate_title_option(self, index=None):
        idx = self.title_selected if index is None else index
        if idx == 0:
            self.new_game(show_opening=True)
        elif idx == 1:
            if not self.continue_game():
                self.notice = "저장된 모험 기록이 없습니다."
        elif idx == 2:
            self.start_training()
        elif idx == 3:
            self.open_trial_select()

    def update(self, dt, movement=Vec()):
        if self.paused:
            return
        for box_id in self.chest_ages:
            self.chest_ages[box_id] += dt
        for drop in self.drops:
            drop['age'] = drop.get('age', 1) + dt
        was_picking = self.pickup is not None
        self.update_pickup(dt)
        self.toast_left = max(0, self.toast_left - dt)
        if self.boss_callout:
            self.boss_callout["left"] -= dt
            if self.boss_callout["left"] <= 0:
                self.boss_callout = None
        self.forge_flash = max(0, self.forge_flash - dt)
        if self.mode in ("opening", "ending", "chapter") and self.cutscene:
            prev_idx = self.cutscene.index
            if self.cutscene.update(dt):
                self._finish_cutscene()
            elif self.cutscene and self.cutscene.index != prev_idx and self.cutscene.kind.startswith("chapter_"):
                self.combat.events.append(("chain_hit", self.combat.player.pos))
            return
        if self.mode == "transit":
            self.transit_progress = min(1, self.transit_progress + dt / .35)
            if self.transit_progress >= 1:
                self.load_stage(self.next_stage, hp=None, weapon=self.combat.player.weapon)
            return
        if self.mode == "hub":
            p = self.combat.player
            if was_picking:
                self.combat.action_lock = max(0, self.combat.action_lock - dt)
                p.moving = False
                return
            if self.forge_job:
                before = 5 - self.forge_job['remaining']
                self.forge_job['remaining'] = max(0, self.forge_job['remaining'] - dt)
                after = 5 - self.forge_job['remaining']
                for _ in range(forge_hit_count(after) - forge_hit_count(before)):
                    self.combat.events.append(('forge_hit', FORGE_HIT_POS))
                p.moving = False
                if self.forge_job['remaining'] <= 0:
                    self.forge_drop = self.forge_job['result']
                    self.forge_job = None
                    # 이전 버전에서 대장간 충돌 영역 안에 저장된 캐릭터도 복구한다.
                    if not self.combat.arena.valid(p.pos, p.radius):
                        p.pos = FORGE_WORK_POS
                    self.combat.events.append(('open', FORGE_DROP_POS))
                    self.tell("제작 완료! 바닥의 " + name(self.forge_drop) + "을 E로 획득하세요.", 6)
                    self.persist('hub')
                return
            if movement.length():
                p.pos, _ = self.combat.arena.move(p.pos, movement.normalized() * (p.speed * dt), p.radius)
                p.facing = movement.normalized()
            p.moving = movement.length() > 0
            return
        if self.mode != "play":
            return
        self.banner_left = max(0, self.banner_left - dt)
        c = self.combat
        if self._boss and type(self._boss) is FinalDragon:
            self._boss.elements = ["soul"] + self.owned_elements
        self.room.prepare(self)
        c.update(dt, movement)
        self.room.update(self, dt)
        self.stats["play_time"] = round(self.stats["play_time"] + dt, 3)
        if c.kills > self._stage_kills:
            gained = c.kills - self._stage_kills
            self.stats["kills"] += gained
            if not self.training:
                self.bag["echo_dust"] = min(9999, self.bag.get("echo_dust", 0) + gained * 2)
            self._stage_kills = c.kills
        if c.parry_count > self._stage_parries:
            self.stats["parries"] += c.parry_count - self._stage_parries
            self._stage_parries = c.parry_count
        if c.max_hits > self.stats["max_chain"]:
            self.stats["max_chain"] = c.max_hits
        if self.index == 0 and self.tutorial_step < 3:
            if self.tutorial_step == 0 and c.trail is not None:
                self.tutorial_step = 1
            if self.tutorial_step == 1 and any(s.style == "chain" for s in c.slashes):
                self.tutorial_step = 2
            if c.max_hits >= 2:
                self.tutorial_step = 3
        for corpse in self.corpses:
            corpse[1] += dt
        self.corpses = [corpse for corpse in self.corpses if corpse[1] < 1.6]
        self._update_boss_room(c, dt)
        if self._boss and self._boss.hp <= 0:
            self.corpses.append([self._boss, 0])
            boss_key = self.stage.get("boss")
            if boss_key in BOSS_DIALOGUES and len(BOSS_DIALOGUES[boss_key]) >= 3:
                title, line = BOSS_DIALOGUES[boss_key][2]
                self.boss_callout = {"title": title, "line": line, "left": 3.4, "urgent": False}
            c.devices = [d for d in c.devices if d.kind != "crystal"]
            self._boss_gimmicks.clear()
            for escort in [e for e in c.enemies if getattr(e, "summoned", False) and e.hp > 0]:
                escort.hp = 0
                c.events.append(("kill", escort.pos))
            c.enemies = [e for e in c.enemies if e.hp > 0]
            reward_id = self.stage["id"] + ":boss"
            if self.rush_active:
                self.tell(f"보스 {self.rush_step + 1}/5 격파! 출구로 이동해 다음 시련을 준비하세요.", 4)
            elif self.replaying_region == self.stage["region"]:
                self.bag["echo_dust"] = min(9999, self.bag.get("echo_dust", 0) + 15)
                self.tell("보스 재격파! 잔영 파편 +15 획득 · 출구로 이동하세요.", 4)
            elif reward_id not in self.collected:
                self.collected.add(self.stage['id'] + ':defeated')
                self.spawn_loot(self.stage.get('boss_loot', {}), reward_id, self._boss.pos)
                self.tell("보스 전리품을 E로 회수하세요.", 5)
            self._boss = None
            self.persist('play')
        if self.frozen_gate and self.frozen_gate.opened and self.stage["id"] + ":gate" not in self.collected:
            self.collected.add(self.stage["id"] + ":gate")
            self.tell("불화살로 얼음문이 녹았습니다!", 4)
            self.persist("play")
        self.update_waves(dt)
        if self.training and len(c.enemies) < 3:
            c.spawn("wolf", Vec(300, 480))
        self._hazards(dt)
        if c.player.hp <= 0:
            self.pickup = None
            c.action_lock = 0
            self.stats["deaths"] += 1
            self.mode = "defeat"
            return
        required = all(not box["required"] or box["id"] in self.collected for box in self.chests)
        melted = not self.frozen_gate or self.frozen_gate.opened
        if not self.training and not c.enemies and not self.pending_wave and self.wave_index == len(self.stage["waves"]) and required and melted and not self.drops:
            if not self.gate_open:
                self.gate_open = True
                if hasattr(c.arena, 'exit_open'):
                    c.arena.exit_open = True
                self.tell("길이 열렸습니다. 출구로 이동하세요.", 4)
            if c.player.pos.distance(Vec(*self.stage["exit"])) < 42:
                self.enter_gate()

    def _update_boss_room(self, c, dt=0.0):
        boss = self._boss
        if not boss or boss.hp <= 0:
            return
        boss_key = self.stage.get("boss")
        # 1) 보스방 환경 기믹 오브젝트 파괴 보상 및 생존 시 보스 방어막 강화 펄스
        remaining = []
        for dev in self._boss_gimmicks:
            if dev.hp > 0 and dev in c.devices:
                remaining.append(dev)
                continue
            tag = getattr(dev, "tag", "")
            if tag == "brazier":
                if hasattr(boss, "shield_hp") and boss.shield_hp > 0:
                    boss.shield_hp = max(0, boss.shield_hp - 2)
                    if boss.shield_hp == 0:
                        boss.break_shield()
                self.hazard_period += 1.5
                c.gain_burst(20)
                c.events.append(("fire_blast", dev.pos))
                self.tell("화염 화로 파괴! 보스 방어막 약화 · 화염 장판 지연!", 3.5)
            elif tag == "frost_pillar":
                if hasattr(boss, "shield_hp") and boss.shield_hp > 0:
                    boss.shield_hp = max(0, boss.shield_hp - 3)
                    if boss.shield_hp == 0:
                        boss.break_shield()
                c.gain_burst(20)
                c.events.append(("hazard_detonate_ice", dev.pos))
                self.tell("서리 기둥 파괴! 수호수 얼음 갑주 대폭 균열!", 3.5)
            elif tag == "rune_pillar":
                if hasattr(boss, "shield_hp") and boss.shield_hp > 0:
                    boss.shield_hp = max(0, boss.shield_hp - 3)
                    if boss.shield_hp == 0:
                        boss.break_shield()
                c.gain_burst(25)
                c.events.append(("shield_hit", boss.pos))
                self.tell("룬 석상 파괴! 수호기사 방어막 약화 · Q +25%!", 3.5)
        self._boss_gimmicks = remaining
        if self._boss_gimmicks and hasattr(boss, "shield_hp"):
            self._gimmick_pulse_timer = getattr(self, "_gimmick_pulse_timer", 4.5) - dt
            if self._gimmick_pulse_timer <= 0:
                self._gimmick_pulse_timer = 4.5
                if 0 < boss.shield_hp < 8:
                    boss.shield_hp = min(8, boss.shield_hp + 1)
                    c.events.append(("shield_hit", boss.pos))
                    lbl = getattr(self._boss_gimmicks[0], "label", "수호석")
                    self.tell(f"{lbl}이(가) 보스 방어막을 +1 강화했습니다! 먼저 파괴하세요!", 3.0)

        # 최종 마룡 2페이즈 주술 결정 파괴 시 역류 피해(-3) + Q +30%
        if boss_key == "final_dragon":
            live_crystals = {d.uid: d for d in c.devices if d.kind == "crystal"}
            for uid, d in live_crystals.items():
                if not getattr(d, "label", ""):
                    d.radius = 30
                    d.max_hp = getattr(d, "max_hp", 2)
                    d.tag, d.label = "dragon_crystal", "주술 결정"
                    d.sub_label = "파괴 시 마룡 역류 -3 · Q +30%"
                self._dragon_crystals_seen.add(uid)
            broken = [uid for uid in list(self._dragon_crystals_seen) if uid not in live_crystals]
            for uid in broken:
                self._dragon_crystals_seen.discard(uid)
                if boss.hp > 1:
                    boss.hp = max(1, boss.hp - 3)
                    boss.flash = 0.2
                c.gain_burst(30)
                c.events.append(("boss_hit", boss.pos))
                self.tell("주술 결정 파괴 · 마룡 역류 피해 -3 & Q +30%!", 3.5)

        # 2) 보스 2페이즈 돌입 시 호위 2기 소환(연쇄 재대시 발판) + 분노 대사 배너
        if getattr(boss, "phase", 1) >= 2 and not self._boss_escorts_spawned:
            self._boss_escorts_spawned = True
            if boss_key in BOSS_DIALOGUES:
                title, line = BOSS_DIALOGUES[boss_key][1]
                self.boss_callout = {"title": title, "line": line, "left": 4.2, "urgent": True}
            occupied = [e.pos for e in c.enemies]
            for kind, desired in zip(BOSS_ESCORTS.get(boss_key, ()), (Vec(245, 315), Vec(875, 315))):
                pos = spawn_position(c.arena, desired, c.player.pos, 18, occupied)
                escort = c.spawn(kind, pos)
                escort.hp = 2
                escort.summoned = True
                occupied.append(pos)

    def update_waves(self, dt):
        c = self.combat
        if self.pending_wave:
            self.wave_wait -= dt
            if self.wave_wait <= 0:
                for kind, pos in self.pending_wave:
                    c.spawn(kind, pos)
                self.pending_wave = []
                self.wave_index += 1
            return
        if self.wave_index >= len(self.stage['waves']):
            return
        # 첫 무리는 즉시 진입하고, 다음 무리는 남은 적이 1마리 이하일 때 이어서 진입해 전투 템포를 유지한다.
        if self.wave_index == 0 and c.enemies:
            return
        if self.wave_index > 0 and len(c.enemies) > 1:
            return
        occupied = [e.pos for e in c.enemies]
        for kind, x, y in self.stage['waves'][self.wave_index][1]:
            pos = spawn_position(c.arena, Vec(x, y), c.player.pos, 22 if kind == "bulwark" else 20, occupied)
            self.pending_wave.append((kind, pos)); occupied.append(pos)
        self.wave_wait = .55 if self.wave_index == 0 else .65
        self.tell(f"적 접근 {self.wave_index + 1}/{len(self.stage['waves'])} · 진입 지점을 확인하세요.", 1.2)

    def _hazards(self, dt):
        hazard = self.stage.get("hazards")
        if not hazard or any(getattr(e, "state", "") == "stunned" for e in self.combat.enemies):
            self.hazard_marker, self.hazard_active = None, 0
            return
        self.hazard_timer -= dt
        if self.hazard_marker is None and self.hazard_timer <= 0:
            self.hazard_marker, self.hazard_timer = self.combat.player.pos, 0.9
        elif self.hazard_marker is not None and self.hazard_timer <= 0:
            self.hazard_active, self.hazard_timer = 0.3, self.hazard_period
            self.combat.events.append(("hazard_detonate_" + ("fire" if hazard == "fire" else "violet"), self.hazard_marker))
        if self.hazard_active > 0:
            self.hazard_active = max(0, self.hazard_active - dt)
            resistant = "heatproof_gloves" in self.equipped if hazard == "fire" else "magic_resist_amulet" in self.equipped
            if self.combat.player.pos.distance(self.hazard_marker) < 65 and self.combat.player.hurt(12 if resistant else 24):
                self.combat.events.append(("hurt", self.combat.player.pos))
            if self.hazard_active == 0:
                self.hazard_marker = None
