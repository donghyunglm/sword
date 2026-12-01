"""맵 테마별 필드 몬스터 변종 픽셀 스프라이트 시트 생성기.

원본 wolf.png / sentinel.png / mage.png의 픽셀 외곽선과 음영 계조를 100% 유지하면서
화염(2지역)·빙결(3지역)·심연(4지역) 전용 팔레트로 정교하게 변환한다.
"""
import colorsys
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
IMG_DIR = ROOT / "assets" / "images"
MANIFEST = ROOT / "assets" / "sprites.json"


def transform_pixel(r, g, b, a, biome, kind):
    if a == 0:
        return (0, 0, 0, 0)
    rf, gf, bf = r / 255.0, g / 255.0, b / 255.0
    h, s, v = colorsys.rgb_to_hsv(rf, gf, bf)
    # 1) 보라/자홍 발광 수정·눈·룬 감지 (원본 세 시트 모두 0.72~0.94 대역의 선명한 보라/자홍)
    is_glow = (0.68 <= h <= 0.96 and s >= 0.32 and v >= 0.28)
    # 2) 아주 어두운 외곽선 보호
    is_outline = v < 0.14

    if biome == "ice":
        if is_glow:
            # 선명한 빙결 시안·아이스 블루 결정 & 눈
            nh = 0.53 + (h - 0.80) * 0.12
            ns = min(1.0, max(0.45, s * 0.95))
            nv = min(1.0, v * 1.18 + 0.12)
        elif is_outline:
            # 눈밭 위에서 또렷하게 보이도록 짙은 빙하 남색 외곽선 유지
            nh, ns, nv = 0.59, 0.45, max(0.08, v * 1.15)
        elif kind == "wolf":
            # 서리 늑대: 밝은 설백-빙하청 털 (어두운 보라 털을 선명한 서리빛으로 반전·보정)
            nh = 0.57
            ns = 0.24 if v > 0.22 else 0.34
            nv = min(0.95, 0.32 + (v - 0.14) * 1.45)
        elif kind == "sentinel":
            # 빙결 파수병: 서리빛 은청 갑옷
            nh = 0.56
            ns = 0.28 if s < 0.25 else 0.42
            nv = min(0.92, v * 1.28 + 0.10)
        else:  # mage
            # 서리 마법사: 푸른 빙하 로브 + 흰 털 테두리
            nh = 0.57 if s > 0.18 else 0.55
            ns = min(0.68, s * 1.15 + 0.15) if v < 0.65 else 0.15
            nv = min(0.95, v * 1.22 + 0.08)
    elif biome == "fire":
        if is_glow:
            # 타오르는 주황·황금 화염 가시 & 눈
            nh = 0.075 + (v - 0.4) * 0.06
            nh = max(0.02, min(0.14, nh))
            ns = min(1.0, max(0.75, s * 1.15))
            nv = min(1.0, v * 1.25 + 0.15)
        elif is_outline:
            nh, ns, nv = 0.03, 0.45, v
        elif kind == "wolf":
            # 불씨 늑대: 짙은 적흑·화산재 털
            nh = 0.03
            ns = min(0.55, s * 0.8 + 0.22)
            nv = min(0.85, v * 1.05 + 0.03)
        elif kind == "sentinel":
            # 화염 파수병: 검붉은 청동 용암 갑주
            nh = 0.05
            ns = min(0.58, s + 0.24)
            nv = min(0.88, v * 1.06 + 0.03)
        else:  # mage
            # 화염 마법사: 진홍-적갈 화염 로브
            nh = 0.02 if s > 0.18 else 0.08
            ns = min(0.82, s * 1.25 + 0.18) if v < 0.65 else 0.35
            nv = min(0.92, v * 1.15 + 0.04)
    else:  # void (4지역 용의 성)
        if is_glow:
            # 혈홍·진홍 마력 수정 & 붉은 눈
            nh = 0.96
            ns = min(1.0, max(0.78, s * 1.15))
            nv = min(1.0, v * 1.18 + 0.10)
        elif is_outline:
            nh, ns, nv = 0.80, 0.35, v
        else:
            # 칠흑 암흑 갑주·로브 + 미세한 진홍 반사광
            nh = 0.88 if s > 0.15 else 0.78
            ns = min(0.42, s * 0.75 + 0.10)
            nv = max(0.10, v * 0.86)

    nr, ng, nb = colorsys.hsv_to_rgb(nh % 1.0, max(0.0, min(1.0, ns)), max(0.0, min(1.0, nv)))
    return (int(nr * 255), int(ng * 255), int(nb * 255), a)


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for kind in ("wolf", "sentinel", "mage"):
        src = Image.open(IMG_DIR / f"{kind}.png").convert("RGBA")
        px = src.load()
        for biome in ("fire", "ice", "void"):
            dst = Image.new("RGBA", src.size)
            dpx = dst.load()
            for y in range(src.height):
                for x in range(src.width):
                    r, g, b, a = px[x, y]
                    dpx[x, y] = transform_pixel(r, g, b, a, biome, kind)
            out_name = f"{kind}_{biome}"
            out_file = IMG_DIR / f"{out_name}.png"
            dst.save(out_file)
            entry = dict(manifest[kind])
            entry["file"] = f"images/{out_name}.png"
            manifest[out_name] = entry
            print(f"Generated {out_file.name}")
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Updated sprites.json with 9 biome mob sheets.")


if __name__ == "__main__":
    main()
