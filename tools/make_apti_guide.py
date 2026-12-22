"""아파트아이 '아파트 민원' 진입 안내 그림 (입주민 개인정보가 보이는 부분은 잘라냄)
사용: python3 tools/make_apti_guide.py <홈.webp> <햄버거메뉴.webp> <공용민원.webp> <세대민원팝업.webp> <관리사무소탭.webp> [출력.png]"""
import sys
from PIL import Image, ImageDraw, ImageFont
home, menu, form, popup, office = [Image.open(p).convert("RGB") for p in sys.argv[1:6]]
F = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
fb = ImageFont.truetype(F, 34, index=6); fs = ImageFont.truetype(F, 26, index=0)
BLUE = (36, 87, 197); RED = (230, 57, 70)
W = 760

def panel(img, box, hl, title, sub, scale=0.62):
    c = img.crop(box); d = ImageDraw.Draw(c)
    if hl:
        x0, y0, x1, y1 = hl
        d.rounded_rectangle((x0 - box[0], y0 - box[1], x1 - box[0], y1 - box[1]), radius=18, outline=RED, width=7)
    c = c.resize((int(c.width * scale), int(c.height * scale)))
    head = 96
    p = Image.new("RGB", (W, c.height + head + 24), "white"); dp = ImageDraw.Draw(p)
    dp.text((28, 14), title, font=fb, fill=BLUE); dp.text((28, 58), sub, font=fs, fill=(90, 90, 90))
    x = (W - c.width) // 2
    dp.rounded_rectangle((x - 2, head - 2, x + c.width + 1, head + c.height + 1), radius=14, outline=(220, 224, 230), width=2)
    p.paste(c, (x, head)); return p

ps = [
  panel(home, (0, 1780, 924, 1930), (30, 1790, 205, 1915), "방법 ① 맨 아래 [관리사무소]", "앱 하단 메뉴의 첫 번째", 0.78),
  panel(office, (0, 280, 924, 670), (612, 296, 752, 460), "→ 위쪽 아이콘 [민원접수]", "관리사무소 화면 윗줄 다섯 번째", 0.7),
  panel(home, (440, 200, 924, 300), (800, 212, 890, 288), "방법 ② 오른쪽 위 메뉴 버튼 (줄 3개)", "홈 화면 맨 위 오른쪽", 1.0),
  panel(menu, (0, 960, 924, 1720), (30, 1330, 330, 1425), "→ [아파트 민원]", "메뉴 목록의 '관리사무소' 아래", 0.62),
  panel(form, (0, 140, 924, 1660), None, "공용민원·세대민원 골라 작성 → [접수하기]", "카테고리·제목·내용, 사진 최대 5장 · 기본은 비공개", 0.5),
  panel(popup, (0, 200, 924, 1890), None, "※ 세대 수리는 '아파트케어' 안내가 떠요", "분쟁 민원(소음·담배 등)은 [계속 신청하기]", 0.5),
]
H = sum(p.height for p in ps) + 70
out = Image.new("RGB", (W, H), (244, 245, 247)); y = 0
for p in ps: out.paste(p, (0, y)); y += p.height + 8
ImageDraw.Draw(out).text((28, y + 12), "출처: 아파트아이 앱 화면 (2026. 12.)", font=fs, fill=(120, 120, 120))
out.save(sys.argv[6] if len(sys.argv) > 6 else "images/apti-complaint.png", optimize=True)
print(out.size)
