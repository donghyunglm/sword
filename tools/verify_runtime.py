"""SDL 창을 열어 주입한 키 이벤트로 실제 입력 처리 경로를 확인한다.

사용자 진행 저장은 사용하지 않으며, 테스트 종료 후 창을 닫는다.
"""

from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main
import pico2d as p
import sdl2
from campaign import CampaignGame as Game


def run():
    instances, snapshots = [], {}

    class IsolatedGame(Game):
        def __init__(self, **kwargs):
            super().__init__(Path(__file__).resolve().parents[1] / ".cache/runtime-check.json")
            instances.append(self)

    schedule = {
        0: [(p.SDL_KEYDOWN, p.SDLK_RETURN)],
        1: [(p.SDL_KEYUP, p.SDLK_RETURN), (p.SDL_KEYDOWN, p.SDLK_s)],
        28: [(p.SDL_KEYUP, p.SDLK_s), (p.SDL_KEYDOWN, p.SDLK_e)],
        29: [(p.SDL_KEYUP, p.SDLK_e)],
        32: [(p.SDL_KEYDOWN, p.SDLK_RETURN)],
        33: [(p.SDL_KEYUP, p.SDLK_RETURN), (p.SDL_KEYDOWN, p.SDLK_w)],
        36: [(p.SDL_KEYDOWN, p.SDLK_SPACE)],
        37: [(p.SDL_KEYUP, p.SDLK_SPACE)],
        50: [(p.SDL_KEYUP, p.SDLK_w)],
        54: [(p.SDL_KEYDOWN, p.SDLK_f)],
        55: [(p.SDL_KEYUP, p.SDLK_f)],
        62: [(p.SDL_KEYDOWN, p.SDLK_ESCAPE)],
        63: [(p.SDL_KEYUP, p.SDLK_ESCAPE)],
        76: [(p.SDL_KEYDOWN, p.SDLK_ESCAPE)],
        77: [(p.SDL_KEYUP, p.SDLK_ESCAPE)],
        92: [(p.SDL_QUIT, None)],
    }
    frame, clock = 0, 0.0

    def events():
        nonlocal frame
        if instances:
            game = instances[0]
            snapshots[frame] = (game.combat.elapsed, game.combat.player.pos,
                                game.combat.trail is not None, len(game.combat.slashes), game.paused, game.mode)
        # 운영체제의 창 이벤트는 비우되 키 입력은 테스트 스케줄로 전달한다.
        original_events()
        result = [SimpleNamespace(type=kind, key=key) for kind, key in schedule.get(frame, [])]
        frame += 1
        return result

    def now():
        nonlocal clock
        clock += 1 / 60
        return clock

    original_events, original_game = p.get_events, main.Game
    original_clock, original_focus = main.time.perf_counter, sdl2.SDL_GetWindowFlags
    try:
        p.get_events, main.Game = events, IsolatedGame
        main.time.perf_counter = now
        sdl2.SDL_GetWindowFlags = lambda window: sdl2.SDL_WINDOW_INPUT_FOCUS
        assert main.main(["--mute"]) == 0
    finally:
        p.get_events, main.Game = original_events, original_game
        main.time.perf_counter, sdl2.SDL_GetWindowFlags = original_clock, original_focus
    assert snapshots[5][5] == "hub", "Enter 입력으로 거점에 진입하지 못했습니다."
    assert snapshots[30][5] == "map", "거점 출구 E 입력으로 월드맵이 열리지 않았습니다."
    assert snapshots[35][5] == "play", "월드맵 Enter 입력으로 1-1에 진입하지 못했습니다."
    assert snapshots[48][2], "Space 입력으로 잔영이 생성되지 않았습니다."
    assert snapshots[57][3] > 0, "F 입력으로 검격 연출이 생성되지 않았습니다."
    assert snapshots[64][4] and snapshots[74][4], "일시정지에 실패했습니다."
    assert snapshots[64][0] == snapshots[74][0], "일시정지 중 게임 시간이 진행했습니다."
    assert snapshots[85][0] > snapshots[78][0], "계속하기 후 게임 시간이 진행하지 않았습니다."
    assert snapshots[48][1].y > snapshots[35][1].y, "이동/대시로 좌표가 변하지 않았습니다."
    print("RUNTIME OK: 타이틀 / 거점 / 월드맵 / 이동 / Space 잔영 / F 검격 / 일시정지 / 계속하기 / 종료")


if __name__ == "__main__":
    run()
