"""hero.png 원본의 픽셀 음영과 외곽선을 그대로 보존해 장비 착용 스프라이트 시트 3종을 생성한다."""
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "images" / "hero.png"


def decode_png_rgba(path):
    raw = Path(path).read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    idat = bytearray()
    while pos < len(raw):
        n = struct.unpack(">I", raw[pos:pos + 4])[0]
        ctype = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + n]
        pos += 12 + n
        if ctype == b"IHDR":
            w, h, bd, ct = struct.unpack(">IIBB", data[:10])
            assert bd == 8 and ct == 6
        elif ctype == b"IDAT":
            idat.extend(data)
    buf = zlib.decompress(bytes(idat))
    stride = w * 4
    rows = []
    prev = bytearray(stride)
    idx = 0
    for _ in range(h):
        ftype = buf[idx]
        idx += 1
        row = bytearray(buf[idx:idx + stride])
        idx += stride
        if ftype == 1:
            for i in range(4, stride):
                row[i] = (row[i] + row[i - 4]) & 255
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 255
        elif ftype == 3:
            for i in range(stride):
                a = row[i - 4] if i >= 4 else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 255
        elif ftype == 4:
            for i in range(stride):
                a = row[i - 4] if i >= 4 else 0
                b = prev[i]
                c = prev[i - 4] if i >= 4 else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 255
        rows.append(row)
        prev = row
    return w, h, rows


def encode_png_rgba(path, w, h, rows):
    def chunk(ctype, data):
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    raw = bytearray()
    for row in rows:
        raw.append(0)
        raw.extend(row)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    Path(path).write_bytes(out)


def clamp(v):
    return max(0, min(255, int(round(v))))


def transform(w, h, src_rows, coat=False, gloves=False):
    out_rows = [bytearray(r) for r in src_rows]
    for y in range(h):
        cy = y % 64
        if cy < 10 or cy > 55:
            continue
        row = out_rows[y]
        for x in range(w):
            off = x * 4
            r, g, b, a = row[off], row[off + 1], row[off + 2], row[off + 3]
            if a < 120:
                continue
            # 검광·청록 검날(밝은 시안)과 검은 외곽선은 그대로 보존한다.
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 30 or (g >= 188 and b >= 195 and r < 235):
                continue
            is_teal = g > r + 14 and b > r + 6 and g < 205
            is_navy = cy >= 27 and b > r + 6 and max(r, g, b) < 142 and not is_teal
            is_steel = (cy >= 28 and not is_teal and not is_navy and abs(r - g) < 22
                        and b >= r - 6 and 78 <= max(r, g, b) <= 215)

            if coat:
                if is_teal:
                    # 청록 스카프를 포근한 크림 화이트 모피 옷깃/털 목도리로 변환
                    row[off] = clamp(lum * 1.42 + 68)
                    row[off + 1] = clamp(lum * 1.34 + 60)
                    row[off + 2] = clamp(lum * 1.18 + 46)
                elif is_navy and cy <= 53:
                    # 남색 튜닉을 따뜻한 밤색 가죽 외투로 변환 (기존 명암·주름 유지)
                    row[off] = clamp(lum * 1.52 + 18)
                    row[off + 1] = clamp(lum * 0.98 + 8)
                    row[off + 2] = clamp(lum * 0.58 + 2)
                elif is_steel and not gloves and 28 <= cy <= 39:
                    # 어깨 갑주 테두리를 밝은 모피 털 장식으로 변환
                    row[off] = clamp(lum * 1.16 + 26)
                    row[off + 1] = clamp(lum * 1.08 + 20)
                    row[off + 2] = clamp(lum * 0.94 + 12)

            if gloves and is_steel and 30 <= cy <= 48:
                # 건틀릿·팔 보호대를 붉은 구리/금빛 내열 장갑으로 변환
                row[off] = clamp(lum * 1.28 + 34)
                row[off + 1] = clamp(lum * 0.68 + 10)
                row[off + 2] = clamp(lum * 0.36 + 2)
    return out_rows


def main():
    w, h, rows = decode_png_rgba(SRC)
    targets = (
        ("hero_coat.png", True, False),
        ("hero_gloves.png", False, True),
        ("hero_coat_gloves.png", True, True),
    )
    for filename, coat, gloves in targets:
        dest = ROOT / "assets" / "images" / filename
        encode_png_rgba(dest, w, h, transform(w, h, rows, coat=coat, gloves=gloves))
        print("GENERATED:", dest)


if __name__ == "__main__":
    main()
