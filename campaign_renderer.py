"""새 모험의 거점·대장간·지도·인벤토리 화면과 입력 영역."""
import math
from pathlib import Path
import time
import pico2d as p
from renderer import Renderer, rect, circle, line, polygon, WHITE, INK, GOLD, CYAN, MUTED, FIRE, VIOLET, RED
from geometry import Vec
from campaign import HUB_FACILITIES, BOSS_RUSH_STAGES
from campaign_data import REGIONS
from items import RECIPES, ITEMS, GEAR, GEAR_SLOTS, UPGRADE_COSTS, WEAPON_UPGRADES, SEALS, name, describe
from quickbar import slot_at, gear_slot_at, GEAR_SLOT_POSITIONS as GEAR_SLOT_POS, entry_position
from interactions import FORGE_DROP_POS, FORGE_HIT_POS, forge_spark_age
from loot import visible, landed, display_position


class CampaignRenderer(Renderer):
    def __init__(self):
        super().__init__()
        self.title_bg = None
        self.cutscene_images = {}
        root = Path(__file__).resolve().parent / 'assets' / 'images'
        for ext in ('.png', '.jpg'):
            candidate = root / ('title_bg' + ext)
            if candidate.exists():
                self.title_bg = p.load_image(str(candidate))
                break
        for prefix, count in (('opening', 4), ('ending', 4), ('chapter_2', 2), ('chapter_3', 2), ('chapter_4', 2)):
            for i in range(1, count + 1):
                key = f'{prefix}_{i}'
                for ext in ('.png', '.jpg'):
                    candidate = root / (key + ext)
                    if candidate.exists():
                        self.cutscene_images[key] = p.load_image(str(candidate))
                        break

    def hero_sprite_key(self, game):
        equipped = getattr(game, 'equipped', ())
        coat = 'fur_leather_coat' in equipped
        gloves = 'heatproof_gloves' in equipped
        if coat and gloves:
            return 'player_coat_gloves'
        if coat:
            return 'player_coat'
        if gloves:
            return 'player_gloves'
        return 'player'

    def draw_amulet_orbit(self, game, pos, scale=1.0):
        if 'magic_resist_amulet' not in getattr(game, 'equipped', ()):
            return
        t = self.visual_time
        s = scale
        ang = t * 2.4
        orb = pos + Vec(math.cos(ang) * 28 * s, math.sin(ang) * 10 * s + 6 * s)
        circle(orb, 10 * s, VIOLET, 80, True)
        self.image('magic_resist_amulet', orb.x, orb.y, 18 * s, 18 * s)

    def actor(self, kind, pos, direction, state='idle', ghost=False, alpha=255, flash=False, animation_time=None, render_scale=None):
        game = getattr(self, '_active_game', None)
        is_hero = bool(game and kind == 'player' and not ghost and pos == game.combat.player.pos)
        if is_hero and game.pickup:
            if self.bank.draw('hero_pickup', pos, game.pickup['age'], direction):
                self.draw_amulet_orbit(game, pos)
                return
        if is_hero and game.forge_job:
            if self.bank.draw('hero_forge', pos, 5 - game.forge_job['remaining']):
                self.draw_amulet_orbit(game, pos)
                return
        if game and kind == 'player':
            sprite_key = self.hero_sprite_key(game)
            if not ghost:
                circle(pos + Vec(0, -9), 19, INK, 110, True)
            elif getattr(self, "soul_ghosts", False):
                alpha = min(235, max(170, alpha + 70))
                for offset in (Vec(-2, 0), Vec(2, 0), Vec(0, 2)):
                    self.bank.draw(sprite_key, pos + offset, self.visual_time, direction, state,
                                   alpha=0.45, glow=True)
            if self.bank.draw(sprite_key, pos,
                              self.visual_time if animation_time is None else animation_time,
                              direction, state, alpha / 255, 1):
                if is_hero:
                    self.draw_amulet_orbit(game, pos)
                return
        result = super().actor(kind, pos, direction, state, ghost, alpha, flash, animation_time, render_scale=render_scale)
        if is_hero:
            self.draw_amulet_orbit(game, pos)
        return result

    def image(self, key, x, y, w, h):
        return self.bank.draw_cell(key, 0, 0, Vec(x, y), w, h)

    def pill(self, message, cx, cy, size=16, color=WHITE, border=None, bg=(18, 20, 26), alpha=175, pad_x=12, pad_y=6):
        from ctypes import byref, c_int
        w, h = c_int(), c_int()
        p.TTF_SizeUTF8(self.fonts[size].font, str(message).encode("utf-8"), byref(w), byref(h))
        bw, bh = w.value + pad_x * 2, h.value + pad_y * 2
        bx, by = int(cx - bw / 2), int(cy - bh / 2)
        rect(bx, by, bw, bh, bg, alpha)
        if border:
            rect(bx, by, bw, bh, border, min(230, alpha + 45), filled=False)
        self.text(message, int(cx - w.value / 2), int(cy), size, color)

    def title_button_rects(self):
        bw, bh, gap = 384, 54, 14
        x0 = 560 - bw // 2
        top_y = 374
        return [(x0, top_y - idx * (bh + gap), bw, bh) for idx in range(4)]

    def title_button_at(self, pos):
        if pos is None:
            return None
        for idx, (x0, y0, bw, bh) in enumerate(self.title_button_rects()):
            if x0 <= pos.x <= x0 + bw and y0 <= pos.y <= y0 + bh:
                return idx
        return None

    def _title_save_summary(self, game):
        saved = getattr(game, 'saved', None)
        if not saved:
            return None
        phase = saved.get('phase')
        if phase == 'hub':
            return '여정의 거점 · 저장 기록'
        if phase == 'victory':
            return '최종 클리어 · 저장 기록'
        st_idx = saved.get('stage', 0)
        if 0 <= st_idx < len(game.stages):
            st = game.stages[st_idx]
            return f"{st['id']} {st['title']} · 저장 기록"
        return '저장 기록 이어서 진행'

    def title(self, game):
        # 안 A: 시네마틱 중앙 대칭형 타이틀 UI (배경 용의 문·마법진 중앙 구도 + 세리프 로고 + 글래스 버튼 스택)
        if self.title_bg:
            self.title_bg.draw(560, 380, 1120, 760)
        else:
            self.image('sanctuary', 560, 380, 1120, 760)
        self.image('title_vignette', 560, 380, 1120, 760)

        # 우측 중앙 청록 잔영 궤적 + 질주하는 주인공 분신 4체 (부드러운 호흡 애니메이션)
        t = self.visual_time
        trail_pts = [
            Vec(798 + i * 68, 306 + i * 16 + math.sin(t * 2.1 + i * 0.55) * 3.0)
            for i in range(4)
        ]
        for a, b in zip(trail_pts, trail_pts[1:]):
            for dy in (-4, -2, 0, 2, 4):
                line(a + Vec(0, dy - 6), b + Vec(0, dy - 6), (55, 224, 245), 42 if abs(dy) == 4 else 85)
            line(a + Vec(0, -6), b + Vec(0, -6), (210, 252, 255), 185)
        for i, pt in enumerate(trail_pts):
            is_ghost = i < 3
            if is_ghost:
                circle(pt + Vec(0, -4), 26, (50, 215, 240), 34 + i * 10, True)
            self.actor('player', pt, Vec(1, 0), ghost=is_ghost, alpha=85 + i * 52)

        # 상단 중앙 세리프 로고 엠블럼 + 검 장식선 + 캐치프레이즈
        self.image('title_logo', 560, 565, 680, 260)

        # 중앙 세로 다크 글래스 버튼 스택 (호버 시 마우스 우선 포커스, 아니면 키보드 선택 유지)
        hovered = self.title_button_at(getattr(game, 'pointer_pos', None))
        active_idx = hovered if hovered is not None else getattr(game, 'title_selected', 0)
        save_sub = self._title_save_summary(game)
        entries = (
            ('새 모험', 'Enter', '기존 진행을 초기화하고 새로 시작' if (game.saved and active_idx == 0) else None, True),
            ('이어하기', 'C', save_sub if save_sub else '저장 기록 없음', bool(game.saved)),
            ('잔영 검술 연습장', 'T', None, True),
            ('라운드 체험', 'F2', None, True),
        )
        from ctypes import byref, c_int
        for idx, ((x0, y0, bw, bh), (label, key_txt, sub, enabled)) in enumerate(zip(self.title_button_rects(), entries)):
            active = (idx == active_idx)
            cy = y0 + bh // 2
            if active:
                rect(x0 - 3, y0 - 3, bw + 6, bh + 6, (72, 226, 248), 75, filled=False)
                rect(x0, y0, bw, bh, (18, 44, 58), 232)
                rect(x0, y0, bw, bh, (112, 238, 252) if enabled else MUTED, 245, filled=False)
                polygon([Vec(x0 + 18, cy + 5), Vec(x0 + 23, cy), Vec(x0 + 18, cy - 5), Vec(x0 + 13, cy)],
                        (135, 246, 255) if enabled else MUTED)
                lx = x0 + 34
            else:
                rect(x0, y0, bw, bh, (13, 20, 31), 192)
                rect(x0, y0, bw, bh, (74, 98, 124), 135, filled=False)
                lx = x0 + 26

            title_col = (WHITE if enabled else MUTED) if active else ((214, 224, 236) if enabled else (112, 132, 146))
            if sub:
                self.text(label, lx, cy + 9, 20 if active else 18, title_col)
                sub_col = (146, 220, 234) if (enabled and idx == 1) else (238, 152, 142) if idx == 0 else (120, 138, 152)
                self.text(sub, lx, cy - 12, 14, sub_col)
            else:
                self.text(label, lx, cy, 20 if active else 18, title_col)

            # 우측 단축키 키캡 뱃지
            tw, th = c_int(), c_int()
            p.TTF_SizeUTF8(self.fonts[14].font, key_txt.encode('utf-8'), byref(tw), byref(th))
            kw = max(32, tw.value + 16)
            kh = 24
            kx0 = x0 + bw - 16 - kw
            ky0 = cy - kh // 2
            rect(kx0, ky0, kw, kh, (28, 78, 96) if active else (24, 34, 48), 220 if active else 195)
            rect(kx0, ky0, kw, kh, (112, 234, 248) if active else (95, 118, 145), 220 if active else 135, filled=False)
            self.text(key_txt, int(kx0 + (kw - tw.value) / 2), cy, 14, (226, 252, 255) if active else (172, 190, 208))

        if game.notice:
            self.pill(game.notice, 560, 108, 14, RED, RED, (16, 18, 26), 210, pad_x=16, pad_y=6)

        # 하단 미니멀 푸터 바
        rect(0, 0, 1120, 44, (8, 12, 20), 190)
        line(Vec(0, 44), Vec(1120, 44), (75, 110, 138), 100)
        self.text('↑ ↓ 이동  ·  Enter 선택  ·  마우스 클릭 지원', 32, 22, 14, (162, 182, 202))
        self.text('4개 지역 · 16라운드 · 거점 단조 · 마룡 보스전', 792, 22, 14, (208, 184, 132))

    def _select_regions(self):
        return (
            ('1지역 · 마족화된 숲', (96, 214, 148), (0, 1, 2)),
            ('2지역 · 불타는 요새', (248, 138, 76), (3, 4, 5, 6)),
            ('3지역 · 혹한의 땅', (124, 214, 252), (7, 8, 9, 10)),
            ('4지역 · 용의 성', (246, 194, 98), (11, 12, 13, 14)),
        )

    def select_stage_rects(self):
        rects = {}
        panel_w, panel_h, gap_x, gap_y = 298, 252, 16, 18
        for r_idx, (_, _, stage_indices) in enumerate(self._select_regions()):
            col = r_idx % 2
            row = r_idx // 2
            px0 = 44 + col * (panel_w + gap_x)
            py0 = 346 if row == 0 else 76
            py1 = py0 + panel_h
            for k, st_idx in enumerate(stage_indices):
                ry0 = py1 - 48 - (k + 1) * 42 - k * 7
                rects[st_idx] = (px0 + 12, ry0, panel_w - 24, 42)
        return rects

    def select_start_button_rect(self):
        return (698, 100, 358, 54)

    def select_stage_at(self, pos):
        if pos is None:
            return None
        for st_idx, (x0, y0, w, h) in self.select_stage_rects().items():
            if x0 <= pos.x <= x0 + w and y0 <= pos.y <= y0 + h:
                return st_idx
        return None

    def _in_rect(self, pos, box):
        if pos is None:
            return False
        x0, y0, w, h = box
        return x0 <= pos.x <= x0 + w and y0 <= pos.y <= y0 + h

    def _wrap_korean(self, text, size, max_w):
        from ctypes import byref, c_int
        font = self.fonts[size].font
        lines, cur = [], ''
        for ch in str(text):
            cand = cur + ch
            w, h = c_int(), c_int()
            p.TTF_SizeUTF8(font, cand.encode('utf-8'), byref(w), byref(h))
            if w.value > max_w and cur:
                lines.append(cur.strip())
                cur = ch.lstrip()
            else:
                cur = cand
        if cur.strip():
            lines.append(cur.strip())
        return lines

    def select_screen(self, game):
        from ctypes import byref, c_int
        if self.title_bg:
            self.title_bg.draw(560, 380, 1120, 760)
        else:
            self.image('sanctuary', 560, 380, 1120, 760)
        self.image('title_vignette', 560, 380, 1120, 760)
        self.image('select_header', 560, 682, 620, 130)

        pos = getattr(game, 'pointer_pos', None)
        hovered_st = self.select_stage_at(pos)
        if hovered_st is not None:
            game.selected_stage = hovered_st
        sel = max(0, min(len(game.stages) - 1, getattr(game, 'selected_stage', 0)))
        stage_rects = self.select_stage_rects()
        regions = self._select_regions()
        panel_w, panel_h, gap_x, gap_y = 298, 252, 16, 18

        # 좌측 2×2 지역별 스테이지 카드 그리드
        sel_region_info = regions[0]
        for r_idx, (r_name, r_col, stage_indices) in enumerate(regions):
            col = r_idx % 2
            row = r_idx // 2
            px0 = 44 + col * (panel_w + gap_x)
            py0 = 346 if row == 0 else 76
            py1 = py0 + panel_h
            is_sel_region = sel in stage_indices
            if is_sel_region:
                sel_region_info = (r_name, r_col, stage_indices)
            rect(px0, py0, panel_w, panel_h, (12, 19, 30), 210)
            rect(px0, py0, panel_w, panel_h, r_col if is_sel_region else (68, 92, 118), 190 if is_sel_region else 120, filled=False)
            # 지역 헤더 바 + 좌측 악센트 바 + 세리프 지역명
            rect(px0 + 1, py1 - 38, panel_w - 2, 37, (18, 28, 42), 215)
            rect(px0 + 1, py1 - 38, 4, 37, r_col, 240)
            line(Vec(px0, py1 - 38), Vec(px0 + panel_w, py1 - 38), r_col if is_sel_region else (68, 92, 118), 115)
            self.serif_text(r_name, px0 + 16, py1 - 19, 16, r_col if is_sel_region else WHITE)

            for st_idx in stage_indices:
                st = game.stages[st_idx]
                rx0, ry0, rw, rh = stage_rects[st_idx]
                active = (st_idx == sel)
                cy = ry0 + rh // 2
                if active:
                    rect(rx0 - 2, ry0 - 2, rw + 4, rh + 4, (72, 226, 248), 75, filled=False)
                    rect(rx0, ry0, rw, rh, (18, 46, 62), 235)
                    rect(rx0, ry0, rw, rh, (112, 238, 252), 245, filled=False)
                    polygon([Vec(rx0 + 12, cy + 4), Vec(rx0 + 16, cy), Vec(rx0 + 12, cy - 4), Vec(rx0 + 8, cy)],
                            (135, 246, 255))
                    id_x = rx0 + 24
                else:
                    rect(rx0, ry0, rw, rh, (16, 24, 36), 180)
                    rect(rx0, ry0, rw, rh, (58, 78, 102), 115, filled=False)
                    id_x = rx0 + 14

                # 스테이지 번호 뱃지
                rect(id_x, cy - 11, 36, 22, (28, 74, 92) if active else (24, 35, 50), 220)
                rect(id_x, cy - 11, 36, 22, r_col if active else (84, 108, 134), 195 if active else 120, filled=False)
                self.text(st['id'], id_x + 6, cy, 14, (232, 252, 255) if active else (182, 198, 214))
                self.text(st['title'], id_x + 44, cy, 16, WHITE if active else (206, 218, 230))

                boss_kind = st.get('boss')
                if boss_kind:
                    is_final = (boss_kind == 'final_dragon')
                    tag = 'FINAL' if is_final else 'BOSS'
                    t_col = GOLD if is_final else (255, 142, 134)
                    bg_col = (72, 42, 18) if is_final else (68, 24, 30)
                    bw_tag = 48 if is_final else 44
                    tx0 = rx0 + rw - bw_tag - 8
                    rect(tx0, cy - 10, bw_tag, 20, bg_col, 225)
                    rect(tx0, cy - 10, bw_tag, 20, t_col, 215, filled=False)
                    tw, th = c_int(), c_int()
                    p.TTF_SizeUTF8(self.fonts[14].font, tag.encode('utf-8'), byref(tw), byref(th))
                    self.text(tag, int(tx0 + (bw_tag - tw.value) / 2), cy, 14, t_col)

        # 우측 실시간 스테이지 프리뷰 카드
        st = game.stages[sel]
        r_name, r_col, _ = sel_region_info
        px0, py0, pw, ph = 678, 76, 398, 522
        rect(px0, py0, pw, ph, (12, 19, 30), 220)
        rect(px0, py0, pw, ph, (92, 152, 180), 175, filled=False)

        # 실제 스테이지 배경 썸네일 뷰포트
        vx, vy, vw, vh = 696, 396, 362, 184
        rect(vx - 2, vy - 2, vw + 4, vh + 4, r_col, 165, filled=False)
        self.image(st['background'], vx + vw // 2, vy + vh // 2, vw, vh)
        rect(vx, vy, vw, 42, (8, 12, 20), 160)
        self.pill(st['id'], vx + 34, vy + vh - 22, 14, (232, 252, 255), r_col, (12, 24, 36), 225, pad_x=12, pad_y=4)
        boss_names = {
            'boar_lord': '지역 보스 · 숲의 멧돼지 군주',
            'fire_guardian': '지역 보스 · 불타는 지킴이',
            'ice_guardian': '지역 보스 · 얼음 수호수',
            'knight': '지역 보스 · 성문 수호기사',
            'final_dragon': '최종 보스 · 붉은 마룡',
        }
        boss_kind = st.get('boss')
        if boss_kind:
            is_final = (boss_kind == 'final_dragon')
            b_col = GOLD if is_final else (255, 142, 134)
            self.pill('★ 최종 보스전' if is_final else '★ 지역 보스전',
                      vx + vw - 68, vy + vh - 22, 14, b_col, b_col, (32, 16, 20), 225, pad_x=10, pad_y=4)
        self.text(r_name, vx + 12, vy + 20, 14, r_col)

        # 세리프 스테이지 제목 + 공략 설명 + 목표 뱃지
        self.serif_text(st['title'], 698, 358, 26, WHITE)
        line(Vec(698, 332), Vec(1056, 332), (72, 108, 134), 120)

        story_lines = self._wrap_korean(st.get('story', ''), 16, 354)[:3]
        for li, ln in enumerate(story_lines):
            self.text(ln, 698, 304 - li * 24, 16, (204, 218, 232))

        # 목표 · 전투 유형 카드
        rect(698, 180, 358, 44, (17, 27, 40), 210)
        rect(698, 180, 358, 44, (68, 96, 122), 135, filled=False)
        obj_txt = boss_names[boss_kind] if boss_kind else f"목표: 적 {st['goal']}처치 · 필드 돌파"
        self.text(obj_txt, 714, 202, 14, GOLD if boss_kind else CYAN)

        # 하단 체험 시작하기 버튼
        sbx, sby, sbw, sbh = self.select_start_button_rect()
        start_hover = self._in_rect(pos, (sbx, sby, sbw, sbh))
        rect(sbx - 2, sby - 2, sbw + 4, sbh + 4, (72, 226, 248), 115 if start_hover else 70, filled=False)
        rect(sbx, sby, sbw, sbh, (24, 62, 82) if start_hover else (18, 46, 62), 240)
        rect(sbx, sby, sbw, sbh, (132, 246, 255) if start_hover else (104, 228, 244), 245, filled=False)
        scy = sby + sbh // 2
        polygon([Vec(sbx + 22, scy + 5), Vec(sbx + 28, scy), Vec(sbx + 22, scy - 5), Vec(sbx + 16, scy)],
                (140, 248, 255))
        self.serif_text('체험 시작하기', sbx + 42, scy, 20, WHITE)
        tw, th = c_int(), c_int()
        p.TTF_SizeUTF8(self.fonts[14].font, b'Enter', byref(tw), byref(th))
        kw = max(54, tw.value + 16)
        kx0 = sbx + sbw - 16 - kw
        rect(kx0, scy - 12, kw, 24, (28, 82, 102), 230)
        rect(kx0, scy - 12, kw, 24, (124, 240, 255), 230, filled=False)
        self.text('Enter', int(kx0 + (kw - tw.value) / 2), scy, 14, (232, 252, 255))

        # 하단 미니멀 푸터 바 (타이틀과 동일 톤)
        rect(0, 0, 1120, 44, (8, 12, 20), 190)
        line(Vec(0, 44), Vec(1120, 44), (75, 110, 138), 100)
        self.text('↑ ↓ ← → 이동  ·  Enter / 클릭 시작  ·  Esc 돌아가기', 32, 22, 14, (162, 182, 202))
        self.text('라운드 체험은 기존 진행 저장을 변경하지 않습니다', 756, 22, 14, (138, 218, 232))

    def floor(self, game):
        rect(0, 0, 1120, 760, INK)
        self.image(game.stage['background'], 560, 366, 1040, 516)
        ex = Vec(*game.stage['exit'])
        if ex.x > 900:
            # 우측 수평 출구(3-2·3-3) 석조 아치 프레임으로 눈밭에 떠 보이지 않게 보강
            rect(int(ex.x - 46), int(ex.y - 46), 92, 92, (24, 34, 48), 215)
            rect(int(ex.x - 46), int(ex.y - 46), 92, 92, (130, 165, 195) if game.gate_open else (86, 104, 128), 210, filled=False)
            rect(int(ex.x - 42), int(ex.y - 42), 84, 84, (195, 224, 244), 95, filled=False)
        self.bank.draw_cell('door', 2 if game.gate_open else 0, 0, ex, 76, 88)

    def _draw_flame_vents_floor(self, game):
        """2-3 잿빛 안뜰 바닥 현무암 용암 분화구와 제어 석주 연결 화맥."""
        vents = getattr(game.room, 'vent_states', ())
        if not vents:
            return
        t = self.visual_time
        for vs in vents:
            pos = vs['pos']
            state = vs['state']
            prog = vs['progress']
            ctrl = vs['control']
            # 석주 ↔ 화구 바닥 화맥(은은한 암적색 균열선)
            if ctrl is not None and ctrl.hp > 0:
                pulse = 0.5 + 0.5 * math.sin(t * 4.2 + vs['index'] * 2.0)
                c_alpha = 135 if state == 'active' else 90 if state == 'warn' else int(46 + 22 * pulse)
                line(ctrl.pos + Vec(0, -12), pos, (170, 56, 22), c_alpha)
                frac = (t * (0.65 if state != 'idle' else 0.32) + vs['index'] * 0.4) % 1.0
                orb = ctrl.pos + Vec(0, -12) + (pos - (ctrl.pos + Vec(0, -12))) * frac
                circle(orb, 2.5, GOLD if state == 'active' else FIRE, min(195, c_alpha + 40), True)
                circle(ctrl.pos + Vec(0, -14), 22 + 2 * pulse, (175, 88, 38), 105)
            # 현무암 용암 분화구 스프라이트(해제/대기/예고 공통 지면 베이스)
            vent_draw = pos + Vec(0, 6)
            if state == 'disabled':
                self.bank.draw_cell('magma_vent_disabled', 0, 0, vent_draw, 146, 146, 0.94)
            else:
                self.bank.draw_cell('magma_vent_idle', 0, 0, vent_draw, 146, 146, 0.98)
                # 점화 예고 시 균열 내부 압력이 서서히 붉게 차오름(튀지 않는 부드러운 글로우)
                if state == 'warn':
                    circle(pos + Vec(0, -2), 26 + 10 * prog, FIRE, int(45 + 55 * prog), True)
                    circle(pos + Vec(0, -2), 14 + 6 * prog, GOLD, int(35 + 65 * prog), True)

    def _draw_flame_vents_fx(self, game):
        """2-3 현무암 분화구 점화 텔레그래프 및 중후한 단일 화염·연기 분출 연출."""
        vents = getattr(game.room, 'vent_states', ())
        if not vents:
            return
        t = self.visual_time
        ppos = game.combat.player.pos
        for vs in vents:
            pos = vs['pos']
            state = vs['state']
            prog = vs['progress']
            vent_draw = pos + Vec(0, 6)
            if state == 'warn':
                # 얇고 단정한 수축 경고선(판정 범위 62px 안내)
                circle(pos, 60, (215, 76, 32), 155)
                circle(pos, max(16, 60 * (1.0 - prog)), GOLD, int(125 + 90 * prog))
            elif state == 'active':
                # 부드럽게 솟아올랐다 가라앉는 중후한 단일 화염 분출(파바박 반복 스프라이트 제거)
                if prog < 0.16:
                    intensity = prog / 0.16
                elif prog > 0.80:
                    intensity = max(0.0, 1.0 - (prog - 0.80) / 0.20)
                else:
                    intensity = 1.0
                breathe = 1.0 + 0.025 * math.sin(t * 7.5 + vs['index'])
                sz = 146 * breathe
                circle(pos, 60, (195, 56, 22), int(115 * intensity))
                self.bank.draw_cell('magma_vent_active', 0, 0, vent_draw, sz, sz, min(1.0, intensity * 1.05))
                # 천천히 흩날리는 잔불 불티 3개만 절제해서 배치
                for i in range(3):
                    rise = (t * 0.65 + i * 0.33 + vs['index'] * 0.25) % 1.0
                    sway = math.sin(t * 3.2 + i * 2.1) * (12 + 10 * rise)
                    spark = pos + Vec(sway, 16 + rise * 68)
                    circle(spark, 2.0, GOLD if i % 2 else FIRE, int(185 * (1.0 - rise) * intensity), True)
            elif state == 'disabled':
                # 해제된 화구: 아주 옅은 식은 연기 한 줄기
                rise = (t * 0.35 + vs['index'] * 0.5) % 1.0
                smoke = pos + Vec(math.sin(t * 1.6 + vs['index']) * 6, 8 + rise * 26)
                circle(smoke, 5 + rise * 4, (86, 88, 94), int(55 * (1.0 - rise)), True)
        for _, device, _ in game.room.controls:
            if device.hp > 0:
                near = device.pos.distance(ppos) < 120
                self.pill(
                    'E · 화염 제어 해제' if near else 'E · 제어 석주',
                    device.pos.x, device.pos.y + 44, 14,
                    GOLD if near else (208, 196, 174),
                    GOLD if near else (112, 92, 72),
                    (20, 16, 14), 215 if near else 165, 9, 3,
                )

    def hud(self, game):
        # 기존 하트·아이템 슬롯·쿨타임·패링·반격 HUD를 그대로 사용한다.
        super().hud(game)
        rect(780, 652, 340, 108, INK, 255)
        self.text(game.room_objective(), 790, 722, 16, CYAN if game.gate_open else GOLD)
        self.text(f"{min(game.combat.kills, game.goal)} / {game.goal}", 965, 711, 26, GOLD)
        ratio = min(1, game.combat.kills / max(1, game.goal))
        self.ui('progress_frame', 925, 681, 290, 42)
        self.ui_fill('progress_fill', ratio, 925, 681, 290, 42, 24, 372)
        if game.combat.trail:
            self.text(f"잔영 {game.combat.trail.remaining:.1f}초", 790, 660, 16, CYAN)

    def draw_cursor(self, game):
        """안 D 하이브리드 커서: 전투 중엔 기존 조준점 유지, 메뉴·인벤토리에선 잔영 단검, 드래그 시 집는 철제 건틀릿."""
        pos = getattr(game, 'pointer_pos', None)
        if pos is None:
            return
        in_live_combat = (game.mode == 'play' and not game.paused
                          and not game.inventory_open and not getattr(game, 'drag', None))
        if in_live_combat:
            return
        if getattr(game, 'drag', None):
            # 드래그 중: 아이템을 꽉 집어 드는 철제 건틀릿 손 + 은은한 청록 잔상
            self.bank.draw_cell('ui_cursor', 2, 0, pos + Vec(10, -8), 38, 38, 0.98)
            return
        hovering = (bool(self.hovered_token(game))
                    or (game.mode == 'title' and self.title_button_at(pos) is not None)
                    or (game.mode == 'select' and (self.select_stage_at(pos) is not None
                                                   or self._in_rect(pos, self.select_start_button_rect()))))
        col = 1 if hovering else 0
        # 단검 끝(좌상단 픽셀)이 실제 포인터 좌표 pos에 정확히 맞도록 오프셋 배치
        self.bank.draw_cell('ui_cursor', col, 0, pos + Vec(14, -14), 34, 34, 0.98)

    def draw(self, game):
        self._active_game = game
        if game.mode in ('opening', 'ending', 'chapter') and getattr(game, 'cutscene', None):
            p.clear_canvas()
            self.cutscene(game)
            self.draw_cursor(game)
            return
        if game.mode in ('title', 'select'):
            super().draw(game)
            self.draw_cursor(game)
            return
        if game.mode in ('hub', 'forge', 'map'):
            p.clear_canvas()
            self.image('hub_room', 560, 380, 1120, 760)
            self.image('hub_forge', 265, 465, 170, 160)
            self.image('hub_storage_open' if game.storage_open else 'hub_storage_closed', 850, 355, 120, 105)
            self.image('hub_exit', 560, 104, 120, 92)
            nearest_key = None
            if game.mode == 'hub' and not game.forge_job and not game.pickup:
                closest = min(HUB_FACILITIES, key=lambda f: game.combat.player.pos.distance(f[1]))
                if game.combat.player.pos.distance(closest[1]) <= 145:
                    nearest_key = closest[0]
                    circle(closest[1], 56 + 4 * math.sin(self.visual_time * 5), GOLD, 130)
            self.actor('player', game.combat.player.pos, game.combat.player.facing,
                       'walk' if game.combat.player.moving else 'idle')
            if game.forge_job: self.forging(game)
            if game.forge_drop:
                pos = FORGE_DROP_POS
                circle(pos, 24, GOLD, 70, True)
                self.image(game.forge_drop, pos.x, pos.y + 5 + math.sin(self.visual_time * 3) * 3, 48, 48)
                self.pill('E · ' + name(game.forge_drop), pos.x, pos.y - 36, 14, GOLD, GOLD, alpha=190)
            rect(0, 670, 1120, 90, INK, 225)
            self.center('여정의 거점', 720, 32, GOLD)
            if game.mode == 'hub':
                label_y = {'forge': 556, 'storage': 420, 'map': 168}
                craftable = game.can_craft_any()
                action_text = {
                    'forge': 'E · 대장간 열기 (제작 가능!)' if craftable else 'E · 대장간 열기',
                    'storage': 'E · 보관함 열기',
                    'map': 'E · 월드맵 출발',
                }
                for key, pos, label in HUB_FACILITIES:
                    active = key == nearest_key
                    highlight_forge = key == 'forge' and craftable and not active
                    bob = math.sin(self.visual_time * 5) * 2.5 if (active or highlight_forge) else 0
                    text = action_text[key] if active else ('대장간 · 제작 가능!' if highlight_forge else label)
                    self.pill(text,
                              pos.x, label_y[key] + bob,
                              size=16 if active else 14,
                              color=GOLD if (active or highlight_forge) else WHITE,
                              border=GOLD if (active or highlight_forge) else (110, 96, 74),
                              bg=(26, 20, 16),
                              alpha=215 if active else 175 if highlight_forge else 150,
                              pad_x=13 if active else 10,
                              pad_y=5 if active else 4)
                rect(0, 14, 1120, 44, INK, 185)
                self.center('WASD 이동 · 시설 가까이에서 E 또는 클릭 · I 인벤토리', 36, 18)
                if game.toast_left > 0:
                    self.pill(game.toast, 560, 636, 16, GOLD, (130, 110, 75), INK, 215, pad_x=22, pad_y=8)
            if game.mode == 'forge': self.forge(game)
            if game.mode == 'map': self.world_map(game)
        elif game.mode == 'transit':
            progress = game.transit_progress
            if progress < .5:
                self.floor(game)
                self.actor('player', game.combat.player.pos, game.combat.player.facing)
            else:
                rect(0, 0, 1120, 760, INK)
                destination = game.stages[game.next_stage]
                self.image(destination['background'], 560, 366, 1040, 516)
                self.actor('player', Vec(*destination['start']), Vec(0, 1))
            rect(0, 0, 1120, 760, INK, int(255 * (1 - abs(progress * 2 - 1))))
        else:
            self.floor(game)
            for box in game.chests:
                key = ('jewel' if box.get('jewel') else 'supply') + '_opening'
                pos = Vec(*box['pos'])
                self.bank.draw(key, pos, game.chest_ages.get(box['id'], 0))
                if (box.get('required') and box['id'] not in game.opened
                        and not game.combat.enemies and not game.pending_wave):
                    pulse = 4 * math.sin(self.visual_time * 6)
                    circle(pos, 34 + pulse, GOLD, 200)
                    self.pill('E · 필수 상자', pos.x, pos.y + 48 + pulse * 0.5, 14, GOLD, GOLD, INK, 205, 8, 3)
            for drop in game.drops:
                if not visible(drop):
                    continue
                pos = display_position(drop)
                circle(drop['pos'] + Vec(0, -8), 11, INK, 110, True)
                self.image(next(iter(drop['loot']), 'dragon_core'), pos.x, pos.y, 42, 42)
                key, count = next(iter(drop['loot'].items()))
                if count > 1: self.text('×' + str(count), pos.x + 12, pos.y - 14, 14, GOLD)
                if not game.pickup and landed(drop) and drop['pos'].distance(game.combat.player.pos) < 70:
                    self.text('E ' + name(key), pos.x - 35, pos.y + 33, 14, GOLD)
            if game.frozen_gate:
                self.image('thawed_gate' if game.frozen_gate.opened else 'frozen_gate', game.frozen_gate.pos.x, game.frozen_gate.pos.y, 140, 100)
            self._draw_flame_vents_floor(game)
            self.scene(game)
            self._draw_flame_vents_fx(game)
            if game.room.ice_wall and not game.room.ice_wall.opened:
                iw = game.room.ice_wall.pos
                self.image('obstacle_ice_wall', iw.x, iw.y, 92, 185)
                self.pill('불로 녹이기 · 아래로 우회', iw.x, iw.y + 98, 14, GOLD, GOLD, (14, 22, 34), 220, 10, 4)
            for shelter in game.room.shelters:
                near_sh = shelter.distance(game.combat.player.pos) < 80
                pulse = 0.5 + 0.5 * math.sin(self.visual_time * 5.2 + shelter.x)
                # 따뜻한 온기 오라 + 눈 덮인 모닥불 쉼터 프롭
                circle(shelter, 75, (255, 165, 86), 55 if near_sh else 34, True)
                circle(shelter, 75, (255, 192, 118), 165 if near_sh else 110)
                if not self.bank.draw_cell('shelter_campfire', 0, 0, shelter + Vec(0, 6), 88, 88, 0.98):
                    circle(shelter, 24, FIRE, 180, True)
                for k in range(3):
                    rise = (self.visual_time * 0.65 + k * 0.33 + shelter.x * 0.01) % 1.0
                    sp = shelter + Vec(math.sin(self.visual_time * 3.5 + k * 2) * 10, 10 + rise * 36)
                    circle(sp, 2.0, GOLD if k % 2 else FIRE, int(190 * (1.0 - rise)), True)
                self.pill('온기 쉼터 (한기 회복)' if near_sh else '모닥불 쉼터',
                          shelter.x, shelter.y + 52, 14,
                          GOLD if near_sh else (245, 226, 196),
                          GOLD if near_sh else (180, 128, 82),
                          (22, 18, 16), 215 if near_sh else 175, 9, 3)
            if game.room.blizzard:
                self.pill('눈보라 진행 중 · 모닥불 쉼터에서 이동 회복', 855, 594, 14, (205, 240, 255), CYAN, (12, 22, 34), 220, 12, 4)
                for i in range(30):
                    sx = 60 + (i * 47 + self.visual_time * 210) % 1000
                    sy = 120 + (i * 83 - self.visual_time * 65) % 490
                    line(Vec(sx, sy), Vec(sx - 12, sy - 5), (215, 238, 255), 115)
            for kind, pos in getattr(game, 'pending_wave', []):
                # 웨이브 진입 예고: 단순 노란 원 대신 회전하는 암자색·금빛 소환진
                t_w = self.visual_time
                r_pulse = 26 + 4 * math.sin(t_w * 9)
                circle(pos, r_pulse, (42, 18, 56), 115, True)
                circle(pos, r_pulse, VIOLET, 210)
                circle(pos, r_pulse * 0.62, GOLD, 200)
                for i in range(4):
                    ang = t_w * 3.2 + i * (math.pi * 0.5)
                    p1 = pos + Vec(math.cos(ang) * r_pulse, math.sin(ang) * r_pulse)
                    p2 = pos + Vec(math.cos(ang + math.pi * 0.5) * r_pulse, math.sin(ang + math.pi * 0.5) * r_pulse)
                    line(p1, p2, GOLD if i % 2 else VIOLET, 165)
                circle(pos, 6 + 2 * math.sin(t_w * 12), WHITE, 200, True)
            if self.hurt_flash > 0:
                hf = min(1.0, self.hurt_flash / 0.34)
                # 부드러운 2단계 붉은 피격 비네트(외곽 진하게 + 안쪽 옅게 페더링)
                rect(40, 108, 1040, 516, (210, 30, 42), int(46 * hf))
                for pad, band, alpha_mul in ((0, 14, 150), (14, 20, 68)):
                    a = int(alpha_mul * hf)
                    rect(40 + pad, 108 + pad, 1040 - pad * 2, band, (235, 38, 52), a)
                    rect(40 + pad, 624 - pad - band, 1040 - pad * 2, band, (235, 38, 52), a)
                    rect(40 + pad, 108 + pad + band, band, 516 - (pad + band) * 2, (235, 38, 52), a)
                    rect(1080 - pad - band, 108 + pad + band, band, 516 - (pad + band) * 2, (235, 38, 52), a)
            elif self.impact_flash > 0:
                rect(40, 108, 1040, 516, WHITE if self.impact_flash < 0.08 else (235, 70, 75),
                     int(65 * self.impact_flash / 0.14))
            self.hud(game)
            callout = getattr(game, 'boss_callout', None)
            if game.mode == 'play' and callout and callout.get('left', 0) > 0:
                fade = min(1.0, callout['left'] / 0.6)
                urgent = bool(callout.get('urgent'))
                bg_c = (42, 12, 18) if urgent else (12, 20, 32)
                bd_c = (248, 86, 92) if urgent else GOLD
                pulse = int(20 * math.sin(self.visual_time * 8))
                # 보스 본체를 가리지 않도록 하단 스토리창 위치(y=116..180)에 배치
                rect(180, 116, 760, 64, bg_c, int(236 * fade))
                rect(180, 116, 760, 64, bd_c, min(255, max(0, int((235 + pulse) * fade))), filled=False)
                rect(183, 119, 754, 58, bd_c, int(90 * fade), filled=False)
                self.center(callout['title'], 160, 18, (255, 130, 120) if urgent else GOLD)
                self.center(callout['line'], 133, 16, WHITE)
            if game.mode == 'play' and game.index == 0 and getattr(game, 'tutorial_step', 3) < 3 and game.toast_left <= 0:
                hints = (
                    '1/3  적 가까이에서 Space로 대시해 잔상 경로를 남기세요',
                    '2/3  적이 경로에 걸릴 때 좌클릭으로 잔상을 발동하세요',
                    '3/3  2마리 이상을 한 경로에 모아 베면 즉시 재대시됩니다!',
                )
                rect(250, 580, 620, 34, INK, 222)
                rect(250, 580, 620, 34, CYAN, 195, filled=False)
                self.center(hints[game.tutorial_step], 597, 16, GOLD)
            if game.mode == 'victory':
                self.shade()
                rect(240, 165, 640, 420, INK, 242)
                rect(240, 165, 640, 420, GOLD, 220, filled=False)
                self.center('마룡 격파 · 복수의 여정 완료', 530, 32, GOLD)
                stats = getattr(game, 'stats', {})
                seconds = int(stats.get('play_time', 0))
                mins, secs = divmod(seconds, 60)
                rows = (
                    ('플레이 시간', f"{mins}분 {secs:02d}초"),
                    ('총 처치 수', f"{stats.get('kills', 0)}마리"),
                    ('최대 잔상 연쇄', f"{stats.get('max_chain', 0)}연쇄"),
                    ('패링 성공', f"{stats.get('parries', 0)}회"),
                    ('재도전 횟수', f"{stats.get('deaths', 0)}회"),
                )
                for idx, (label, value) in enumerate(rows):
                    y = 455 - idx * 46
                    self.text(label, 315, y, 20, MUTED)
                    self.text(value, 650, y, 23, CYAN if idx == 2 else WHITE)
                self.center('Enter / Q  타이틀로', 205, 20, GOLD)
            elif game.mode == 'rush_rest':
                self.shade()
                rect(155, 165, 810, 445, INK, 244)
                rect(155, 165, 810, 445, GOLD, 225, filled=False)
                self.center(f'시련의 회랑  {game.rush_step + 1} / {len(BOSS_RUSH_STAGES)} 격파!', 562, 32, GOLD)
                nxt = game.stages[BOSS_RUSH_STAGES[game.rush_step + 1]]['title']
                mins, secs = divmod(int(game.rush_time), 60)
                self.center(f'누적 시간 {mins}분 {secs:02d}초 · 누적 피해 {game.rush_damage} · 다음 보스: {nxt}', 514, 18, CYAN)
                boons = (
                    ('1. 체력 정비', 'HP +55 회복', '회복약 +1 추가'),
                    ('2. 잔영 충전', 'Q 잔영 게이지 100%', '잔영 결정 +1 추가'),
                    ('3. 강인한 육체', '시련 최대 HP +25', 'HP +25 즉시 회복'),
                )
                for idx, (title, l1, l2) in enumerate(boons):
                    bx = 195 + idx * 252
                    rect(bx, 255, 228, 200, (18, 30, 42), 235)
                    rect(bx, 255, 228, 200, CYAN, 220, filled=False)
                    self.text(title, bx + 28, 412, 20, GOLD)
                    self.text(l1, bx + 26, 355, 16, WHITE)
                    self.text(l2, bx + 26, 322, 16, CYAN)
                    self.text('클릭 또는 ' + str(idx + 1), bx + 54, 278, 16, GOLD)
                self.center('1 / 2 / 3 또는 카드 클릭으로 선택 후 다음 보스전 시작', 202, 18, MUTED)
            elif game.mode == 'rush_victory':
                self.shade()
                rect(225, 165, 670, 435, INK, 245)
                rect(225, 165, 670, 435, GOLD, 230, filled=False)
                self.center('시련의 회랑 제패! (5대 보스 연파)', 542, 32, GOLD)
                res = game._rush_result or {}
                mins, secs = divmod(int(res.get('time', 0)), 60)
                bmins, bsecs = divmod(int(res.get('best_time', 0) or 0), 60)
                rows = (
                    ('이번 클리어 타임', f"{mins}분 {secs:02d}초"),
                    ('이번 누적 피해', f"{res.get('damage', 0)} HP"),
                    ('최고 클리어 타임', f"{bmins}분 {bsecs:02d}초"),
                    ('보상 획득', '잔영 파편 +60 · 잔영 결정 +2'),
                )
                for idx, (label, val) in enumerate(rows):
                    y = 466 - idx * 48
                    self.text(label, 290, y, 20, MUTED)
                    self.text(val, 585, y, 20, GOLD if idx == 3 else CYAN if idx == 2 else WHITE)
                self.center('Enter / H 거점으로  ·  R 보스 러시 재도전', 210, 20, GOLD)
            elif game.mode == 'defeat':
                self.shade()
                rect(260, 250, 600, 260, INK, 240)
                rect(260, 250, 600, 260, GOLD, 180, filled=False)
                self.center('전투에서 쓰러졌습니다', 445, 32, GOLD)
                self.center('R / Enter  현재 방 재도전', 375, 20, WHITE)
                self.center('H  거점으로 귀환 (정비 후 재출발)', 335, 20, CYAN)
                self.center('Q  타이틀로', 295, 18, MUTED)
            elif game.paused and not game.inventory_open:
                self.pause_menu(game)
        if game.inventory_open:
            self.inventory(game)
        if not game.drag:
            token = self.hovered_token(game)
            if token:
                self.draw_tooltip(game, token)
        self.draw_cursor(game)

    def cutscene(self, game):
        cs = game.cutscene
        scene = cs.scene
        t = self.visual_time
        custom = self.cutscene_images.get(scene['id'])
        if custom:
            zoom = 1.0 + min(0.055, cs.elapsed * 0.01)
            custom.draw(560, 440, int(1120 * zoom), int(560 * zoom))
        else:
            self.image(scene['bg'], 560, 440, 1120, 560)
            veil = 135 if scene['mood'] in ('fire', 'afterimage', 'burst') else 110
            rect(0, 200, 1120, 470, INK, veil)
            mood = scene['mood']
            if mood == 'fire':
                self.actor('dragon', Vec(560, 495 + math.sin(t * 2) * 8), Vec(0, -1), 'approach')
                for i in range(26):
                    ex = 60 + (i * 43 + t * 28) % 1000
                    ey = 215 + (i * 59 + t * 65) % 420
                    circle(Vec(ex, ey), 3 + (i % 3), FIRE if i % 2 else GOLD, 195, True)
            elif mood == 'afterimage':
                for i in range(5):
                    px = 340 + i * 95
                    py = 425 + math.sin(t * 2.5 + i * 0.4) * 5
                    circle(Vec(px, py), 24, CYAN, 50 + i * 25)
                    self.actor('player', Vec(px, py), Vec(1, 0), 'dash' if i < 4 else 'slash',
                               ghost=(i < 4), alpha=85 + i * 42)
                line(Vec(320, 425), Vec(740, 425), CYAN, 190)
            elif mood == 'map':
                for i in range(4):
                    rx = 195 + i * 245
                    pulse = 28 + 6 * math.sin(t * 4 + i)
                    circle(Vec(rx, 435), pulse, GOLD if i == 3 else CYAN, 185)
            elif mood == 'burst':
                for offset in (-6, -2, 0, 2, 6):
                    col = WHITE if abs(offset) <= 2 else GOLD if abs(offset) <= 4 else CYAN
                    line(Vec(220, 310 + offset), Vec(900, 570 + offset), col, 210)
                    line(Vec(240, 560 + offset), Vec(880, 320 + offset), col, 160)
                circle(Vec(560, 445), 34 + 6 * math.sin(t * 4), GOLD, 120, True)
                self.image('dragon_core', 560, 445 + math.sin(t * 3) * 5, 64, 64)
            elif mood in ('dawn', 'epilogue'):
                if mood == 'dawn':
                    self.actor('player', Vec(560, 415), Vec(0, -1), 'idle')
                for i in range(20):
                    gx = 80 + (i * 53 + t * 18) % 960
                    gy = 230 + (i * 71 + t * 24) % 390
                    circle(Vec(gx, gy), 3, GOLD, 155, True)
        # 계절 전환 실시간 파티클 + 전투 검격 섬광 연출
        season_fx = scene.get('season_fx')
        if season_fx == 'forest_to_fire':
            for i in range(36):
                px = (i * 37 + t * (85 + (i % 4) * 20)) % 1120
                py = 230 + ((i * 67 + (-1 if px < 560 else 1) * t * (48 + (i % 3) * 18)) % 420)
                if px < 560:
                    col = (118, 205, 110) if i % 2 else (218, 165, 76)
                    circle(Vec(px, py), 3 + (i % 2), col, 200, True)
                else:
                    col = FIRE if i % 2 else GOLD
                    circle(Vec(px, py), 3 + (i % 3), col, 220, True)
        elif season_fx == 'fire_to_snow':
            for i in range(40):
                px = (i * 31 + t * (120 if i % 2 else 70)) % 1120
                if px < 520:
                    py = 230 + ((i * 59 + t * 68) % 420)
                    circle(Vec(px, py), 3 + (i % 2), FIRE if i % 2 else GOLD, 215, True)
                else:
                    py = 650 - ((i * 53 + t * 95) % 420)
                    circle(Vec(px, py), 2 + (i % 3), (220, 244, 255), 220, True)
        elif season_fx == 'snow_to_arcane':
            for i in range(40):
                px = (i * 29 + t * 110) % 1120
                if px < 520:
                    py = 650 - ((i * 57 + t * 88) % 420)
                    circle(Vec(px, py), 2 + (i % 2), (210, 238, 255), 205, True)
                else:
                    py = 230 + ((i * 61 + t * 55) % 420)
                    col = VIOLET if i % 2 else GOLD
                    circle(Vec(px, py), 3 + (i % 2), col, 225, True)
        if scene.get('battle_flash') and cs.elapsed < 0.65:
            ratio = 1.0 - cs.elapsed / 0.65
            s_key = scene.get('slash_color', 'cyan')
            scol = FIRE if s_key == 'fire' else (160, 225, 255) if s_key == 'ice' else GOLD if s_key == 'burst' else CYAN
            alpha = int(235 * ratio)
            for off in (-7, -3, 0, 3, 7):
                c_line = WHITE if abs(off) <= 3 else scol
                line(Vec(110, 275 + off), Vec(1010, 595 + off), c_line, alpha)
            if cs.elapsed < 0.16:
                rect(0, 215, 1120, 450, WHITE, int(110 * (1.0 - cs.elapsed / 0.16)))
        # 시네마틱 상·하단 레터박스
        rect(0, 665, 1120, 95, INK, 255)
        rect(0, 664, 1120, 2, GOLD, 175)
        rect(0, 0, 1120, 215, INK, 255)
        rect(0, 215, 1120, 2, GOLD, 175)
        self.text(scene['title'], 78, 712, 23, GOLD)
        self.text(f"{cs.index + 1} / {len(cs.scenes)}", 995, 712, 18, MUTED)
        for i in range(len(cs.scenes)):
            circle(Vec(930 + i * 16, 714), 4, GOLD if i == cs.index else MUTED, 230, filled=(i <= cs.index))
        for idx, line_text in enumerate(cs.visible_lines()):
            if line_text:
                self.center(line_text, 156 - idx * 42, 20, WHITE if idx == 0 else CYAN if cs.kind == 'ending' and cs.index == len(cs.scenes) - 1 else WHITE)
        prompt = 'Enter / Space / 클릭 다음  ·  Esc 건너뛰기' if cs.fully_revealed else 'Enter / Space / 클릭 대사 완성  ·  Esc 건너뛰기'
        self.center(prompt, 44, 16, GOLD if cs.fully_revealed else MUTED)
        if cs.elapsed < 0.35:
            rect(0, 0, 1120, 760, INK, int(255 * (1.0 - cs.elapsed / 0.35)))

    def forging(self, game):
        elapsed = 5 - game.forge_job['remaining']
        age = forge_spark_age(elapsed)
        if age is not None and 0 <= age < .3:
            # 원본의 불꽃 발생점은 셀 중앙보다 아래에 있으므로 모루에 맞춰 올린다.
            self.bank.draw('forge_sparks', FORGE_HIT_POS + Vec(0, 10), age)
        rect(330, 566, 140, 9, INK)
        rect(332, 568, 136 * elapsed / 5, 5, GOLD)
        self.text(f"제작 중 {game.forge_job['remaining']:.1f}초", 330, 590, 18, GOLD)

    def forge(self, game):
        self.shade()
        # 상단 탭: [1] 원소석 제작 / [2] 검 강화 · 잔영 각인
        tab0 = game.forge_tab == 0
        rect(50, 654, 240, 38, CYAN if tab0 else (28, 38, 48), 210 if tab0 else 220)
        rect(50, 654, 240, 38, GOLD if tab0 else MUTED, 220, filled=False)
        self.text('1. 원소석 제작', 96, 673, 18, INK if tab0 else WHITE)
        rect(302, 654, 290, 38, CYAN if not tab0 else (28, 38, 48), 210 if not tab0 else 220)
        rect(302, 654, 290, 38, GOLD if not tab0 else MUTED, 220, filled=False)
        self.text('2. 검 강화 · 잔영 각인 (Tab)', 322, 673, 18, INK if not tab0 else WHITE)
        dust = game.bag.get('echo_dust', 0)
        rect(825, 654, 245, 38, (18, 28, 38), 235)
        rect(825, 654, 245, 38, GOLD, 200, filled=False)
        self.image('echo_dust', 852, 673, 30, 30)
        self.text(f"잔영 파편  {dust}", 876, 673, 18, GOLD)
        if not tab0:
            self.forge_upgrades(game)
            return
        rect(50, 125, 635, 525, INK)
        rect(700, 125, 370, 525, INK)
        self.text('대장간 · 원소석 제작', 90, 605, 26, GOLD)
        self.text('인벤토리', 800, 605, 26, GOLD)
        for i, recipe in enumerate(RECIPES):
            y = 475 - i * 150
            rect(80, y - 55, 175, 120, CYAN if i == game.recipe_index else MUTED, 85)
            self.image(recipe['result'], 122, y + 10, 60, 60)
            self.text(f"{i+1}. {name(recipe['result'])}", 95, y - 35, 18)
        recipe = RECIPES[game.recipe_index]
        for i, (key, count) in enumerate(recipe['cost'].items()):
            x = 350 + i * 195
            loaded = game.forge_inputs.get(key, 0)
            rect(x - 38, 432, 76, 76, CYAN if loaded else MUTED, filled=False)
            if loaded:
                self.image(key, x, 470, 70, 70)
            else:
                self.text('+', x - 12, 470, 32, MUTED)
            self.text(name(key), x - 55, 410, 18, WHITE)
            self.text(f"{loaded} / {count}", x - 20, 380, 20, GOLD if loaded == count else MUTED)
        self.text('재료를 더블클릭해 넣기', 290, 325, 20)
        self.text('완성된 원소석은 E로 획득', 290, 290, 18, MUTED)
        ready = game.forge_ready()
        if ready:
            self.image('forge_glow', 465, 242, 430, 102)
        if not self.image('forge_button_normal' if ready else 'forge_button_disabled', 465, 242, 420, 88):
            rect(290, 210, 350, 65, CYAN if ready else MUTED, 80 if ready else 35)
        self.text('제작하기 · Enter', 376, 243, 23, GOLD if ready else MUTED)
        for i, (kind, key) in enumerate(game.inventory_entries()):
            x, y = 747 + i % 4 * 86, 515 - i // 4 * 80
            self.shortcut_image(kind + ':' + key, x, y, 42)
            label = name(key) if kind == 'item' else {'1': '기본 검', '2': '냉기 검', '3': '파쇄 검'}[key]
            self.text(label, x - 36, y - 30, 14, GOLD)
            if kind == 'item': self.text(str(game.bag[key]), x + 20, y - 8, 14)
        self.center('1 / 2 제작 선택 · Tab 강화·각인 탭 · Esc 거점으로', 165, 18)
        if game.toast_left > 0: self.center(game.toast, 90, 16, GOLD)

    def forge_upgrades(self, game):
        rect(50, 125, 495, 525, INK, 245)
        rect(50, 125, 495, 525, (78, 102, 118), 200, filled=False)
        rect(565, 125, 505, 525, INK, 245)
        rect(565, 125, 505, 525, (78, 102, 118), 200, filled=False)
        self.text('검 강화 (+1 ~ +3)', 78, 610, 23, GOLD)
        self.text('잔영 각인 (1종 활성)', 592, 610, 23, CYAN)
        dust = game.bag.get('echo_dust', 0)
        avail = game.available_weapons(game.index)
        for i, wkey in enumerate(('1', '2', '3')):
            y = 492 - i * 130
            title, desc = WEAPON_UPGRADES[wkey]
            unlocked = int(wkey) in avail
            lv = game.weapon_levels.get(wkey, 0)
            maxed = lv >= len(UPGRADE_COSTS)
            cost = 0 if maxed else UPGRADE_COSTS[lv]
            affordable = unlocked and not maxed and dust >= cost
            rect(70, y - 42, 455, 116, (20, 32, 44) if unlocked else (14, 18, 24), 235)
            rect(70, y - 42, 455, 116, GOLD if affordable else (70, 90, 105), 210, filled=False)
            self.shortcut_image('weapon:' + wkey, 112, y + 16, 48)
            self.text(f"{title}  +{lv}" if lv else title, 152, y + 42, 20, GOLD if unlocked else MUTED)
            self.text(desc, 152, y + 12, 14, WHITE if unlocked else MUTED)
            btn_x, btn_y, btn_w, btn_h = 378, y - 32, 134, 34
            btn_col = CYAN if affordable else (45, 58, 70)
            rect(btn_x, btn_y, btn_w, btn_h, btn_col, 220)
            btn_txt = 'MAX (+3)' if maxed else ('잠김' if not unlocked else f'강화 ({cost})')
            self.text(btn_txt, btn_x + 22, btn_y + 17, 16, INK if affordable else WHITE)
        for i, (skey, title, cost, desc) in enumerate(SEALS):
            y = 492 - i * 130
            unlocked = skey in game.unlocked_seals
            active = game.active_seal == skey
            affordable = not unlocked and dust >= cost
            rect(585, y - 42, 465, 116, (24, 40, 52) if active else (18, 28, 38), 235)
            rect(585, y - 42, 465, 116, GOLD if active else CYAN if unlocked else (70, 90, 105), 220, filled=False)
            self.text(title + ('  [활성]' if active else ''), 605, y + 42, 20, GOLD if active else WHITE)
            self.text(desc, 605, y + 12, 14, CYAN if active else WHITE)
            btn_x, btn_y, btn_w, btn_h = 902, y - 32, 136, 34
            btn_col = GOLD if active else (CYAN if (unlocked or affordable) else (45, 58, 70))
            rect(btn_x, btn_y, btn_w, btn_h, btn_col, 225)
            btn_txt = '해제' if active else ('활성화' if unlocked else f'해금 ({cost})')
            self.text(btn_txt, btn_x + 28, btn_y + 17, 16, INK if (active or unlocked or affordable) else WHITE)
        self.center('버튼 클릭으로 강화·각인 적용 · Tab 원소석 탭 · Esc 거점으로', 142, 16, MUTED)
        if game.toast_left > 0:
            self.pill(game.toast, 560, 88, 16, GOLD, GOLD, INK, 220, pad_x=18, pad_y=6)

    def world_map(self, game):
        self.shade()
        self.image('world_map', 560, 400, 1040, 610)
        for i, region in enumerate(REGIONS):
            x = 180 + i * 250
            cleared = all(s in game.cleared for s in range(region['start'], region['end'] + 1))
            selected = i == game.map_region
            if selected:
                circle(Vec(x, 420), 82, CYAN, 150)
            self.image(region['icon'], x, 420, 150, 150)
            if cleared:
                self.image('map_cleared', x + 52, 472, 50, 50)
            elif not game.region_reason(i):
                self.image('map_current', x + 52, 472, 48, 48)
            rect(x - 105, 288, 210, 34, INK, 220)
            if selected:
                rect(x - 105, 288, 210, 34, CYAN, 220, filled=False)
            self.text(f"{i+1}. {region['name']}", x - 90, 305, 20, CYAN if selected else WHITE)
            stage_ids = range(region['start'], region['end'] + 1)
            s_count = sum(1 for sid in stage_ids if game.stage_ranks.get(str(sid)) == 'S')
            total_rooms = region['end'] - region['start'] + 1
            if s_count > 0 or cleared:
                tag = f"S랭크 {s_count}/{total_rooms}" + (" · 재도전 가능" if cleared else "")
                self.pill(tag, x, 266, 14, GOLD if s_count == total_rooms else CYAN,
                          GOLD if s_count == total_rooms else (80, 110, 125), INK, 200, 8, 3)
        rect(80, 110, 620, 125, INK, 240)
        rect(80, 110, 620, 125, (85, 112, 128), 200, filled=False)
        reason = game.region_reason(game.map_region)
        is_replay = not reason and game.is_region_cleared(game.map_region)
        prompt = reason or ('재도전 출발 · 파편 & S랭크 도전 (Enter / 클릭)' if is_replay else '출발 가능 · Enter / 아래 버튼 클릭')
        self.text(prompt, 112, 202, 20, GOLD)
        self.text('재도전 출발' if is_replay else '출발하기', 325, 152, 26, CYAN)
        # 오른쪽 하단: 보스 러시 [시련의 회랑] 진입 카드
        rect(720, 110, 320, 125, (28, 18, 42), 240)
        rect(720, 110, 320, 125, VIOLET, 225, filled=False)
        self.text('B · 시련의 회랑 (보스 러시)', 744, 204, 18, GOLD)
        br = game.boss_rush
        if br.get('best_time') is not None:
            bm, bs = divmod(int(br['best_time']), 60)
            self.text(f"최고 {bm}분 {bs:02d}초 · 제패 {br.get('clears', 0)}회", 744, 170, 16, CYAN)
        else:
            self.text('5대 보스 연속 격파 도전!', 744, 170, 16, CYAN)
        self.text('클릭 / B 키로 즉시 도전', 744, 136, 16, WHITE)
        rect(0, 46, 1120, 36, INK, 205)
        self.center('1~4 지역 선택 · B 보스 러시 · Esc 거점으로', 64, 18)

    def shortcut_image(self, token, x, y, size=40, skill_icon=False):
        if not token: return
        kind, key = token.split(':')
        if kind == 'weapon':
            self.ui({'1': 'weapon_basic', '2': 'weapon_frost', '3': 'weapon_shatter'}[key], x, y, size, size)
        elif skill_icon and key in ('ice_stone', 'fire_stone'):
            entry = self.bank.entries.get(key.removesuffix('_stone') + '_relic_test')
            if entry:
                image = entry[0]
                # 원본의 넓은 투명 여백만 제외해 기존 스킬 그림을 또렷하게 표시한다.
                image.clip_draw(int(image.w * .31), int(image.h * .08),
                                int(image.w * .38), int(image.h * .88),
                                x, y, size, size * 1.3)
        else:
            self.image(key, x, y, size, size)

    def item_bar(self, game):
        rect(32, 575, 294, 66, INK, 235)
        target = slot_at(game.pointer_pos) if game.drag else None
        for slot, token in enumerate(game.quickslots):
            x = 64 + slot * 58
            owned = game.can_use_shortcut(token)
            selected = token is not None and token == game.active_shortcut()
            self.ui('slot_selected' if selected or slot == target else 'slot_normal', x, 608, 54, 54)
            if token:
                if owned: self.shortcut_image(token, x + 6, 605, 28, skill_icon=True)
                else: self.ui('slot_locked', x + 6, 605, 28, 28)
            # 왼쪽 위 숫자 영역과 오른쪽 아이콘 영역을 분리한다.
            rect(x - 19, 612, 10, 13, INK, 255)
            self.text(str(slot + 1), x - 18, 618, 14, GOLD if selected else WHITE)
            if token in ('item:healing_potion', 'item:echo_shard'):
                key = token.split(':')[1]
                self.text(str(game.bag.get(key, 0)), x + 9, 592, 14, GOLD)

    def hovered_token(self, game):
        pos = getattr(game, 'pointer_pos', None)
        if pos is None:
            return None
        if game.inventory_open:
            slot = slot_at(pos)
            if slot is not None and game.quickslots[slot]:
                return game.quickslots[slot]
            gslot = gear_slot_at(pos)
            if gslot is not None:
                return 'item:' + GEAR_SLOTS[gslot][0]
            for i, (kind, key) in enumerate(game.inventory_entries()):
                point = entry_position(i)
                if abs(pos.x - point.x) < 52 and abs(pos.y - point.y) < 48:
                    return kind + ':' + key
            return None
        if game.mode == 'forge' and game.forge_tab == 0:
            for i, recipe in enumerate(RECIPES):
                y = 475 - i * 150
                if 80 <= pos.x <= 255 and y - 55 <= pos.y <= y + 65:
                    return 'item:' + recipe['result']
            recipe = RECIPES[game.recipe_index]
            for i, key in enumerate(recipe['cost']):
                x = 350 + i * 195
                if x - 40 <= pos.x <= x + 40 and 425 <= pos.y <= 512:
                    return 'item:' + key
            for i, (kind, key) in enumerate(game.inventory_entries()):
                x, y = 747 + i % 4 * 86, 515 - i // 4 * 80
                if abs(pos.x - x) <= 36 and abs(pos.y - y) <= 35:
                    return kind + ':' + key
            return None
        if game.mode == 'play' and not game.paused:
            slot = slot_at(pos)
            if slot is not None and game.quickslots[slot]:
                return game.quickslots[slot]
        return None

    def draw_tooltip(self, game, token):
        key = token.split(':', 1)[1] if ':' in token else ''
        info = describe(token, equipped=(key in getattr(game, 'equipped', ())))
        if not info:
            return
        from ctypes import byref, c_int
        lines = [(info['title'] + f"  [{info['category']}]", 16, GOLD), (info['desc'], 14, WHITE)]
        for stat in info['stats']:
            lines.append(('· ' + stat, 14, CYAN))
        lines.append((info['hint'], 14, MUTED))
        max_w = 240
        for text, size, _ in lines:
            w, h = c_int(), c_int()
            p.TTF_SizeUTF8(self.fonts[size].font, text.encode('utf-8'), byref(w), byref(h))
            max_w = max(max_w, w.value + 28)
        box_w = min(460, max_w)
        box_h = 22 + len(lines) * 24
        pos = game.pointer_pos
        bx = pos.x + 18 if pos.x + 18 + box_w <= 1104 else max(16, pos.x - box_w - 14)
        by = pos.y - box_h - 12 if pos.y - box_h - 12 >= 18 else min(742 - box_h, pos.y + 18)
        rect(bx, by, box_w, box_h, (11, 17, 26), 245)
        rect(bx, by, box_w, box_h, GOLD if info['equipped'] else CYAN, 225, filled=False)
        cursor_y = by + box_h - 22
        for text, size, color in lines:
            self.text(text, bx + 14, cursor_y, size, color)
            cursor_y -= 24

    def pause_menu(self, game):
        """다크 판타지 일시 정지 카드: 행동 버튼 · 오디오(음소거/볼륨) · 장비/강화 요약 · 조작법."""
        self.shade()
        rect(145, 138, 830, 476, (10, 16, 24), 246)
        rect(145, 138, 830, 476, GOLD, 225, filled=False)
        rect(149, 142, 822, 468, (110, 96, 72), 95, filled=False)
        self.center('일시 정지', 576, 32, GOLD)
        st = game.stage
        self.center(f"{st['id']}  {st['title']}", 540, 18, CYAN)
        # 왼쪽 패널: 행동 버튼 4종 + 오디오 설정
        rect(172, 168, 360, 344, (16, 24, 34), 230)
        rect(172, 168, 360, 344, (78, 96, 114), 170, filled=False)
        actions = (
            ('Enter  계속하기', GOLD, (28, 38, 52)),
            ('R  현재 방 재도전', WHITE, (20, 30, 42)),
            ('H  거점으로 귀환', CYAN, (20, 30, 42)),
            ('Q  타이틀로 돌아가기', MUTED, (18, 26, 36)),
        )
        for idx, (label, col, bg) in enumerate(actions):
            by = 452 - idx * 50
            rect(194, by, 316, 40, bg, 235)
            rect(194, by, 316, 40, col if idx == 0 else (86, 102, 118), 205, filled=False)
            self.text(label, 214, by + 20, 18, col)
        # 오디오 설정 영역
        audio = getattr(self, 'audio', None)
        enabled = audio.enabled if audio else self.audio_enabled
        vol = audio.volume if audio else 0.75
        self.text(f"오디오 설정  ({int(round((vol if enabled else 0.0) * 100))}%)", 196, 274, 16, GOLD)
        rect(194, 224, 316, 34, (22, 34, 46) if enabled else (38, 18, 22), 235)
        rect(194, 224, 316, 34, CYAN if enabled else (220, 86, 86), 200, filled=False)
        self.text(f"M · 사운드  {'켜짐' if enabled else '음소거'}", 214, 241, 16, WHITE if enabled else (255, 140, 140))
        # 볼륨 슬라이더 + [-]/[+] 버튼
        rect(194, 180, 44, 34, (24, 34, 46), 235)
        rect(194, 180, 44, 34, GOLD, 180, filled=False)
        self.text('-', 211, 197, 20, GOLD)
        rect(246, 188, 212, 18, (14, 22, 30), 235)
        fill_w = int(208 * (vol if enabled else 0.0))
        if fill_w > 0:
            rect(248, 190, fill_w, 14, CYAN if enabled else MUTED, 225)
        rect(246, 188, 212, 18, (96, 114, 130), 190, filled=False)
        rect(466, 180, 44, 34, (24, 34, 46), 235)
        rect(466, 180, 44, 34, GOLD, 180, filled=False)
        self.text('+', 482, 197, 20, GOLD)
        # 오른쪽 상단: 현재 장비 · 강화 · 각인 요약
        rect(552, 356, 396, 156, (16, 24, 34), 230)
        rect(552, 356, 396, 156, (78, 96, 114), 170, filled=False)
        self.text('현재 장비 · 강화 상태', 572, 488, 18, GOLD)
        wl = getattr(game, 'weapon_levels', {})
        up_str = f"기본 +{wl.get('1', 0)} · 냉기 +{wl.get('2', 0)} · 파쇄 +{wl.get('3', 0)}"
        eq_names = [name(g) for g in GEAR if g in getattr(game, 'equipped', ())]
        seal_name = next((t for k, t, _, _ in SEALS if k == getattr(game, 'active_seal', None)), '없음')
        summary_rows = (
            ('검 강화', up_str, CYAN),
            ('장착 장비', ', '.join(eq_names) if eq_names else '미착용', GOLD if eq_names else MUTED),
            ('잔영 각인', seal_name, CYAN if seal_name != '없음' else MUTED),
            ('잔영 파편', f"{game.bag.get('echo_dust', 0)}개", WHITE),
        )
        for idx, (k, v, c) in enumerate(summary_rows):
            ry = 454 - idx * 27
            self.text(k, 572, ry, 14, MUTED)
            self.text(v, 658, ry, 14, c)
        # 오른쪽 하단: 조작법 요약
        rect(552, 168, 396, 174, (16, 24, 34), 230)
        rect(552, 168, 396, 174, (78, 96, 114), 170, filled=False)
        self.text('조작법 안내', 572, 318, 18, GOLD)
        controls = (
            ('WASD / 방향키', '이동'),
            ('Space', '대시 & 잔상 경로 생성'),
            ('좌클릭 / F', '검격 · 잔상 발동 · 원소 시전'),
            ('우클릭', '보스 돌진 패링 (0.25초)'),
            ('Q / E / I', '잔영 일섬 · 상호작용 · 인벤토리'),
            ('1~5 / 휠 / - +', '퀵슬롯 전환 · 볼륨 조절'),
        )
        for idx, (k, desc) in enumerate(controls):
            cy = 290 - idx * 22
            self.text(k, 572, cy, 14, CYAN)
            self.text(desc, 698, cy, 14, WHITE)

    def inventory(self, game):
        self.shade()
        rect(70, 106, 980, 456, INK, 245)
        rect(70, 106, 980, 456, (78, 96, 112), 200, filled=False)
        self.item_bar(game)
        self.text('아이템을 1~5 슬롯에 드래그 · 마우스를 올리면 상세 능력치 표시', 345, 608, 18, GOLD)
        # 왼쪽: 캐릭터 외형 프리뷰 + 전용 장비 장착 칸 3슬롯 + 스탯 요약
        rect(84, 152, 280, 392, (16, 24, 34), 240)
        rect(84, 152, 280, 392, (88, 104, 118), 180, filled=False)
        self.text('장비 장착 · 캐릭터', 142, 524, 20, GOLD)
        rect(144, 384, 160, 120, (10, 16, 24), 240)
        rect(144, 384, 160, 120, (70, 92, 108), 180, filled=False)
        preview_pos = Vec(224, 434)
        self.bank.draw(self.hero_sprite_key(game), preview_pos, self.visual_time, Vec(0, -1), 'idle', scale=1.55)
        self.draw_amulet_orbit(game, preview_pos, scale=1.45)
        for i, (gear_key, slot_label) in enumerate(GEAR_SLOTS):
            pt = GEAR_SLOT_POS[i]
            owned = game.bag.get(gear_key, 0) > 0
            wearing = gear_key in game.equipped
            border = GOLD if wearing else CYAN if owned else (72, 86, 98)
            rect(pt.x - 33, pt.y - 33, 66, 66, (22, 34, 46) if wearing else (12, 20, 28), 240)
            rect(pt.x - 33, pt.y - 33, 66, 66, border, 230, filled=False)
            if owned:
                self.image(gear_key, pt.x, pt.y + 3, 46, 46)
                self.text('착용' if wearing else '장착', pt.x - 14, pt.y - 25, 14, GOLD if wearing else MUTED)
            else:
                self.text(slot_label, pt.x - 14, pt.y, 14, MUTED)
            self.text(slot_label, pt.x - 14, pt.y + 42, 14, GOLD if wearing else MUTED)
        # 현재 적용 능력치 요약
        p_actor = game.combat.player
        gloves = 'heatproof_gloves' in game.equipped
        coat = 'fur_leather_coat' in game.equipped
        amulet = 'magic_resist_amulet' in game.equipped
        seal_name = next((t for k, t, _, _ in SEALS if k == getattr(game, 'active_seal', None)), '없음')
        stat_rows = (
            ('최대 체력', f"{p_actor.max_hp}" + (f" (+{p_actor.max_hp - 100})" if p_actor.max_hp > 100 else ''), p_actor.max_hp > 100),
            ('이동·범위', f"{int(round(p_actor.speed))} / {int(round(p_actor.slash_radius))}px", coat or gloves),
            ('화염·마법 저항', f"{'50%' if gloves else '0%'} / {'50%' if amulet else '0%'}", gloves or amulet),
            ('잔영 각인', seal_name, bool(getattr(game, 'active_seal', None))),
        )
        for idx, (label, val, active) in enumerate(stat_rows):
            sy = 262 - idx * 27
            self.text(label, 98, sy, 14, MUTED)
            self.text(val, 224, sy, 14, CYAN if active else WHITE)
        # 오른쪽: 보관함 / 소지품 그리드
        self.text('보관함 / 소지품', 635, 524, 23, GOLD)
        for i, (kind, key) in enumerate(game.inventory_entries()):
            pos = entry_position(i)
            x, y = pos.x, pos.y
            wearing = kind == 'item' and key in game.equipped
            bg_col = GOLD if wearing else CYAN if i == game.inventory_selected else MUTED
            rect(x - 50, y - 38, 100, 86, bg_col, 75 if wearing else 55)
            rect(x - 50, y - 38, 100, 86, GOLD if wearing else (90, 110, 122), 200, filled=False)
            self.shortcut_image(kind + ':' + key, x, y + 6, 56)
            if wearing:
                rect(x + 4, y + 26, 44, 18, INK, 225)
                self.text('착용', x + 12, y + 35, 14, GOLD)
            label = name(key) + (' ' + str(game.bag[key]) if game.bag[key] > 1 else '') if kind == 'item' else {'1': '기본 검', '2': '냉기 검', '3': '파쇄 검'}[key]
            self.text(label, x - 48, y - 54, 14, GOLD if wearing else WHITE)
        self.center('I / Esc 닫기 · 장비 칸/장비 클릭으로 착용·해제 · 슬롯 드래그로 단축키 등록', 124, 16, MUTED)
        if game.drag:
            pos = game.pointer_pos
            self.ui('slot_selected', pos.x, pos.y, 60, 60)
            self.shortcut_image(game.drag['token'], pos.x, pos.y, 45, skill_icon=True)
        if game.toast_left > 0:
            self.pill(game.toast, 560, 84, 16, GOLD, GOLD, INK, 220, pad_x=18, pad_y=6)

    def release(self, game, pos, button):
        if not game.inventory_open or button != 1: return False
        if game.drag:
            source = game.drag.get('entry')
            start = game.drag.get('start', pos)
            if source is not None and start.distance(pos) < 5 and slot_at(pos) is None:
                game.drag = None
                entry = game.inventory_entries()[source]
                if entry[0] == 'item' and entry[1] not in ('ice_stone', 'fire_stone'):
                    game.use_inventory(source)
            else:
                game.drop_shortcut(slot_at(pos))
        return True

    def click(self, game, pos, button):
        if game.inventory_open:
            slot = slot_at(pos)
            if button == 3 and slot is not None:
                game.quickslots[slot] = None
                game.persist()
                return True
            if button != 1: return True
            if slot is not None:
                if game.begin_drag(game.quickslots[slot], slot): game.drag['start'] = pos
                return True
            gslot = gear_slot_at(pos)
            if gslot is not None:
                game.toggle_gear(GEAR_SLOTS[gslot][0])
                return True
            for i, entry in enumerate(game.inventory_entries()):
                point = entry_position(i)
                if abs(pos.x - point.x) < 52 and abs(pos.y - point.y) < 48:
                    game.inventory_selected = i
                    token = entry[0] + ':' + entry[1]
                    if entry[0] == 'item' and entry[1] in GEAR:
                        game.toggle_gear(entry[1])
                    elif game.begin_drag(token):
                        game.drag.update(entry=i, start=pos)
                    return True
            return True
        if button != 1: return False
        if game.mode == 'title':
            idx = self.title_button_at(pos)
            if idx is not None:
                game.title_selected = idx
                game.activate_title_option(idx)
                return True
            return False
        if game.mode == 'select':
            st_idx = self.select_stage_at(pos)
            if st_idx is not None:
                game.selected_stage = st_idx
                game.start_trial(st_idx)
                return True
            if self._in_rect(pos, self.select_start_button_rect()):
                game.start_trial(game.selected_stage)
                return True
            return False
        if game.mode == 'play' and game.paused and not game.inventory_open:
            # 일시정지 메뉴 버튼 클릭 처리
            if 194 <= pos.x <= 510:
                if 452 <= pos.y <= 492:
                    game.paused = False
                    return True
                if 402 <= pos.y <= 442:
                    game.restart_round()
                    return True
                if 352 <= pos.y <= 392:
                    game.enter_hub()
                    return True
                if 302 <= pos.y <= 342:
                    game.exit_to_title()
                    return True
                if 224 <= pos.y <= 258:
                    audio = getattr(self, 'audio', None)
                    if audio:
                        self.audio_enabled = audio.toggle()
                    return True
                if 180 <= pos.y <= 214:
                    audio = getattr(self, 'audio', None)
                    if audio:
                        if pos.x <= 238:
                            audio.adjust_volume(-0.1)
                        elif pos.x >= 466:
                            audio.adjust_volume(0.1)
                        elif 246 <= pos.x <= 458:
                            audio.volume = round(max(0.0, min(1.0, (pos.x - 246) / 212.0)), 2)
                            audio.enabled = audio.volume > 0
                            audio._apply_volume()
                        self.audio_enabled = audio.enabled
                    return True
            return True
        if game.mode == 'hub':
            for key, point, _ in HUB_FACILITIES:
                if pos.distance(point) < 95: game.open_facility(key)
            return True
        if game.mode == 'forge':
            if 654 <= pos.y <= 692:
                if 50 <= pos.x <= 290:
                    game.forge_tab = 0
                elif 302 <= pos.x <= 592:
                    game.refund_forge_inputs()
                    game.forge_tab = 1
                return True
            if game.forge_tab == 1:
                for i, wkey in enumerate(('1', '2', '3')):
                    y = 492 - i * 130
                    if 70 <= pos.x <= 525 and y - 42 <= pos.y <= y + 74:
                        game.upgrade_weapon(wkey)
                        return True
                for i, (skey, _, _, _) in enumerate(SEALS):
                    y = 492 - i * 130
                    if 585 <= pos.x <= 1050 and y - 42 <= pos.y <= y + 74:
                        game.toggle_or_unlock_seal(skey)
                        return True
                return True
            if 80 < pos.x < 255 and 270 < pos.y < 540: game.choose_recipe(0 if pos.y > 400 else 1)
            elif 290 < pos.x < 640 and 210 < pos.y < 275: game.craft()
            else:
                for i, (kind, key) in enumerate(game.inventory_entries()):
                    x, y = 747 + i % 4 * 86, 515 - i // 4 * 80
                    if kind == 'item' and abs(pos.x - x) <= 36 and abs(pos.y - y) <= 35:
                        game.forge_material_click(key, time.monotonic())
                        break
            return True
        if game.mode == 'map':
            if 300 < pos.y < 520: game.map_region = max(0, min(3, round((pos.x - 180) / 250)))
            elif 110 < pos.y < 235 and 720 <= pos.x <= 1040: game.start_boss_rush()
            elif 110 < pos.y < 235 and 80 <= pos.x <= 700: game.launch_region()
            return True
        if game.mode == 'rush_rest':
            for idx in range(3):
                bx = 195 + idx * 252
                if bx <= pos.x <= bx + 228 and 255 <= pos.y <= 455:
                    game.choose_rush_boon(idx)
                    return True
            return True
        if game.mode == 'rush_victory':
            game.enter_hub()
            return True
        return False
