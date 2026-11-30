"""오프닝·엔딩 컷신 대본과 진행 상태 관리 (pico2d 독립)."""

OPENING_SCENES = (
    {
        "id": "opening_1",
        "bg": "fortress_burned_outer",
        "mood": "fire",
        "title": "프롤로그 I · 잿더미가 된 밤",
        "lines": (
            "그날 밤, 하늘을 가른 검은 마룡이 마을을 불태웠다.",
            "부모를 앗아간 짐승은 불타는 성채 너머, 자신의 왕좌로 날아갔다.",
        ),
    },
    {
        "id": "opening_2",
        "bg": "forest",
        "mood": "afterimage",
        "title": "프롤로그 II · 깨어난 잔영의 검",
        "lines": (
            "폐허 속에 홀로 남은 검사는 스러진 이들의 의지를 검에 새겼다.",
            "지나온 발자취마다 검격의 잔상이 머무는 힘 — 「잔영의 검」이 깨어났다.",
        ),
    },
    {
        "id": "opening_3",
        "bg": "world_map",
        "mood": "map",
        "title": "프롤로그 III · 네 개의 시련",
        "lines": (
            "마룡의 성으로 향하는 길은 숲과 불타는 요새, 혹한의 땅으로 막혀 있다.",
            "각지의 핵과 원소석을 벼려내야만 닫힌 길과 마룡의 방어막을 뚫을 수 있다.",
        ),
    },
    {
        "id": "opening_4",
        "bg": "hub_room",
        "mood": "dawn",
        "title": "프롤로그 IV · 여정의 시작",
        "lines": (
            "거점에서 장비를 정비하고, 마족화된 숲으로 첫걸음을 내디뎌라.",
            "잔상이 사라지기 전에 — 복수의 검을 휘둘러라.",
        ),
    },
)

ENDING_SCENES = (
    {
        "id": "ending_1",
        "bg": "sanctuary",
        "mood": "burst",
        "title": "에필로그 I · 마룡의 최후",
        "lines": (
            "마지막 잔영 일섬이 왕좌를 가르며, 부모를 앗아간 마룡이 마침내 무너졌다.",
            "검은 저주의 안개가 흩어지고, 부서진 왕좌 위에 드래곤의 핵이 조용히 빛난다.",
        ),
    },
    {
        "id": "ending_2",
        "bg": "forest",
        "mood": "dawn",
        "title": "에필로그 II · 되찾은 평온",
        "lines": (
            "마족화의 기운이 걷힌 숲과 얼어붙은 계곡에 다시 바람이 흐르기 시작했다.",
            "긴 복수의 끝에 남은 것은 증오가 아닌, 지켜낸 대지의 고요함이었다.",
        ),
    },
    {
        "id": "ending_3",
        "bg": "hub_room",
        "mood": "dawn",
        "title": "에필로그 III · 잔영을 거두며",
        "lines": (
            "검사는 오래도록 쥐었던 잔영의 검을 천천히 칼집에 거두어 넣었다.",
            "스쳐 간 모든 발자취와 기억은 이제 검끝이 아닌 마음속에 남았다.",
        ),
    },
    {
        "id": "ending_4",
        "bg": "world_map",
        "mood": "epilogue",
        "title": "FIN · 잔영의 검",
        "lines": (
            "부모의 이름을 부르며 시작된 여정이 여기서 막을 내린다.",
            "플레이해 주셔서 감사합니다.",
        ),
    },
)

CHARS_PER_SEC = 28.0
AUTO_HOLD = 4.2


class CutscenePlayer:
    def __init__(self, kind):
        self.kind = kind
        self.scenes = OPENING_SCENES if kind == "opening" else ENDING_SCENES
        self.index = 0
        self.elapsed = 0.0
        self.done = False

    @property
    def scene(self):
        return self.scenes[self.index]

    @property
    def total_chars(self):
        return sum(len(line) for line in self.scene["lines"])

    @property
    def reveal_time(self):
        return self.total_chars / CHARS_PER_SEC

    @property
    def revealed_chars(self):
        return min(self.total_chars, int(self.elapsed * CHARS_PER_SEC))

    @property
    def fully_revealed(self):
        return self.revealed_chars >= self.total_chars

    def visible_lines(self):
        budget = self.revealed_chars
        out = []
        for line in self.scene["lines"]:
            take = max(0, min(len(line), budget))
            out.append(line[:take])
            budget -= take
        return out

    def update(self, dt):
        if self.done:
            return True
        self.elapsed += dt
        if self.elapsed >= self.reveal_time + AUTO_HOLD:
            return self.next_scene()
        return False

    def advance(self):
        """타이핑 중이면 현재 대사를 즉시 완성하고, 이미 완성됐으면 다음 장면으로 이동."""
        if self.done:
            return True
        if not self.fully_revealed:
            self.elapsed = self.reveal_time
            return False
        return self.next_scene()

    def next_scene(self):
        self.index += 1
        self.elapsed = 0.0
        if self.index >= len(self.scenes):
            self.index = len(self.scenes) - 1
            self.done = True
            return True
        return False

    def skip(self):
        self.done = True
        return True
