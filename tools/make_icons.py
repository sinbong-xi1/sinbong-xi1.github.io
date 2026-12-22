# -*- coding: utf-8 -*-
"""챗봇 아이콘 '웃는 광교산'을 만든다.
사용법: python3 tools/make_icons.py   (생활안내챗봇 폴더에서 실행)
  → images/icon-512.png, icon-192.png, apple-touch-icon.png, icon-32.png (홈 화면·탭 아이콘)
  → images/avatar.png (답변 옆 동그란 프로필 그림)
안드로이드에서 아이콘이 동그랗게 잘려도 얼굴이 남도록, 얼굴은 가운데 안전 영역 안에 둔다."""
import os
from PIL import Image, ImageDraw

S = 1024
k = S / 96  # 96칸 설계도를 1024px로 키운다

BG = (192, 221, 151)      # 연두 배경
SUN = (250, 199, 117)
MT = (59, 109, 17)        # 산
SNOW = (255, 255, 255)
EYE = (23, 52, 4)
CHEEK = (237, 147, 177)


def q(p0, p1, p2, n=40):
    """2차 베지어 곡선을 점으로 나눈다."""
    out = []
    for i in range(1, n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        out.append((x, y))
    return out


def P(pts):
    return [(x * k, y * k) for x, y in pts]


def draw_mountain(d, dy=0.0, scale=1.0, cx=48):
    """산 얼굴을 그린다. dy·scale로 프로필 그림용 위치를 맞춘다."""
    def T(pts):
        return [((cx + (x - 48) * scale) * k, (y * scale + dy) * k) for x, y in pts]

    # 산 몸체
    body = [(10, 86)]
    body += q((10, 86), (14, 70), (22, 60))
    body += q((22, 60), (36, 28), (48, 24))
    body += q((48, 24), (60, 28), (74, 60))
    body += q((74, 60), (82, 70), (86, 86))
    body += [(86, 100), (10, 100)]
    d.polygon(T(body), fill=MT)
    # 눈 덮인 봉우리
    cap = [(48, 24)]
    cap += q((48, 24), (42, 26), (37, 36))
    cap += q((37, 36), (43, 33), (48, 38))
    cap += q((48, 38), (53, 33), (59, 36))
    cap += q((59, 36), (54, 26), (48, 24))
    d.polygon(T(cap), fill=SNOW)

    def circ(x, y, r, fill):
        (px, py), = T([(x, y)])
        rr = r * k * scale
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=fill)

    # 눈, 볼
    circ(39, 56, 4.2, SNOW); circ(57, 56, 4.2, SNOW)
    circ(40, 57, 2.2, EYE); circ(58, 57, 2.2, EYE)
    circ(32, 65, 3.6, CHEEK); circ(64, 65, 3.6, CHEEK)
    # 웃는 입
    smile = q((41, 66), (48, 74), (55, 66), 30)
    d.line(T([(41, 66)] + smile), fill=SNOW, width=round(3.2 * k * scale), joint="curve")
    for x, y in [(41, 66), (55, 66)]:
        circ(x, y, 1.6, SNOW)


# 1) 앱 아이콘 (정사각형, 모서리는 기기가 알아서 둥글게 깎음)
img = Image.new("RGB", (S, S), BG)
d = ImageDraw.Draw(img)
sx, sy, sr = 76 * k, 22 * k, 9 * k
d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=SUN)
draw_mountain(d)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images")
for name, size in [("icon-512.png", 512), ("icon-192.png", 192), ("apple-touch-icon.png", 180), ("icon-32.png", 32)]:
    img.resize((size, size), Image.LANCZOS).save(os.path.join(out, name), optimize=True)

# 2) 답변 옆 프로필 그림 (동그라미 안에 얼굴이 크게 보이도록 확대)
av = Image.new("RGB", (S, S), BG)
d = ImageDraw.Draw(av)
draw_mountain(d, dy=-14, scale=1.25)
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).ellipse([0, 0, S - 1, S - 1], fill=255)
round_av = Image.new("RGBA", (S, S), (0, 0, 0, 0))
round_av.paste(av, (0, 0), mask)
round_av.resize((96, 96), Image.LANCZOS).save(os.path.join(out, "avatar.png"), optimize=True)
print("ok")
