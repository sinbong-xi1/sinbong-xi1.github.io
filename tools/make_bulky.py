# -*- coding: utf-8 -*-
"""용인시 '대형폐기물 수수료 기준표' 페이지(HTML)를 읽어 bulky.js 를 만든다.
사용법: python3 tools/make_bulky.py <저장한 수수료기준표.html>
  (페이지: https://www.yongin.go.kr/home/www/www12/www12_08/www12_03/www12_03_02/www12_03_02_03.jsp)
수수료가 바뀌면 페이지를 다시 저장해 이 도구를 돌리면 된다."""
import json, re, sys, os
from html.parser import HTMLParser

class T(HTMLParser):
    """첫 번째 표를 rowspan 을 풀어 [품목, 사진, 규격, 수수료] 줄로 만든다 (주석 처리된 줄은 무시)."""
    def __init__(self):
        super().__init__(); self.tables = []; self.depth = 0; self.cell = None; self.row = None
    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "table": self.depth += 1; self.tables.append([]) if self.depth == 1 else None
        elif tag == "tr" and self.depth == 1: self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = {"t": "", "img": "", "rs": int(a.get("rowspan", 1)), "cs": int(a.get("colspan", 1))}
        elif tag == "img" and self.cell is not None: self.cell["img"] = a.get("src", "").split("/")[-1]
        elif tag == "br" and self.cell is not None: self.cell["t"] += " "
    def handle_endtag(self, tag):
        if tag == "table": self.depth -= 1
        elif tag in ("td", "th") and self.cell is not None: self.row.append(self.cell); self.cell = None
        elif tag == "tr" and self.row is not None: self.tables[-1].append(self.row); self.row = None
    def handle_data(self, d):
        if self.cell is not None: self.cell["t"] += d

def grid(rows):
    g = {}
    for r, cells in enumerate(rows):
        c = 0
        for cell in cells:
            while (r, c) in g: c += 1
            for i in range(cell["rs"]):
                for j in range(cell["cs"]): g[(r + i, c + j)] = cell
            c += cell["cs"]
    n = max(r for r, _ in g) + 1
    return [[g.get((r, c)) for c in range(4)] for r in range(n)]

clean = lambda s: re.sub(r"\s+", " ", s).strip()

p = T(); p.feed(open(sys.argv[1], encoding="utf-8", errors="ignore").read())
rows = []
for r in grid(p.tables[0])[1:]:
    if not all(r) or r[0] is r[2]: continue
    item, spec, fee = clean(r[0]["t"]), clean(r[2]["t"]), clean(r[3]["t"]).replace(",", "")
    spec = spec.replace("이 상", "이상").replace("~ ", "~")
    if not fee.isdigit(): continue
    rows.append([item, spec, int(fee), r[1]["img"]])

def split(item):
    item = item.replace("[유]", "").replace("(유)", "").strip()
    m = re.match(r"^([^(]+?)\s*(\(.*)?$", item)
    name, note = m.group(1).strip(), (m.group(2) or "")
    if re.fullmatch(r"(\S ){1,3}\S", name): name = name.replace(" ", "")   # '장 롱' → '장롱'
    name = {"쇼파": "소파"}.get(name, name)
    note = clean(re.sub(r"^\(|\)$", "", note)).replace(") (", " · ") if note else ""
    return name, note

# 같은 품목끼리 묶기
items, order = {}, []
for item, spec, fee, img in rows:
    name, note = split(item)
    if name == "기타" and "의료기기" in spec or name == "기타" and "마사지" in spec: name, note = "침대(의료기기·접이식·마사지)", ""
    if name == "기타":
        # '건조대 유모차 …' 처럼 여러 품목이 한 줄에 있는 경우: 품목마다 따로 만든다
        words = re.findall(r"[가-힣A-Za-z]+(?:\([^)]*\))?", re.sub(r"\s+\(", "(", spec).replace(" 등", ""))
        for w in words:
            if w in ("등",): continue
            key = w
            if key not in items: items[key] = {"n": w, "note": "기타 품목", "r": []}; order.append(key)
            items[key]["r"].append(["모든 규격", fee, img])
        continue
    key = name
    if key not in items: items[key] = {"n": name, "note": note, "r": []}; order.append(key)
    elif note and len(note) > len(items[key]["note"]): items[key]["note"] = note
    items[key]["r"].append([spec, fee, img])

# 입주민이 실제로 쓰는 말 (별칭)
ALIAS = {
  "돌매트": ["돌침대", "흙침대", "돌매트"], "매트리스": ["매트리스", "침대매트", "스프링매트"],
  "라텍스": ["라텍스", "접이식매트"], "침대틀": ["침대", "침대틀", "침대프레임", "프레임", "2층침대", "벙커침대"],
  "헤드": ["헤드보드", "머리틀", "침대헤드"], "침대(의료기기·접이식·마사지)": ["의료용침대", "환자침대", "접이식침대", "마사지침대", "안마침대"],
  "장롱": ["장롱", "장농", "옷장", "붙박이장", "시스템장", "드레스룸장"], "옷걸이": ["옷걸이", "스탠드옷걸이"], "행거": ["행거"],
  "소파": ["소파", "쇼파", "카우치", "스툴", "쇼퍄"], "협탁": ["협탁", "사이드테이블", "침대옆탁자"],
  "탁자, 식탁": ["식탁", "탁자", "테이블", "다이닝테이블", "거실테이블", "소파테이블"], "대리석 식탁": ["대리석식탁", "대리석테이블"],
  "일반의자": ["의자", "식탁의자", "사무용의자", "학생의자", "컴퓨터의자"], "좌식의자": ["좌식의자"], "안마의자": ["안마의자"],
  "화장대": ["화장대"], "장식장": ["장식장", "진열장식장"], "쌀통": ["쌀통"], "서랍장": ["서랍장", "수납장", "플라스틱서랍"],
  "재봉틀": ["재봉틀", "미싱"], "신발장": ["신발장"], "책상": ["책상", "컴퓨터책상"], "책장": ["책장", "책꽂이"],
  "선반장": ["선반", "선반장", "철제선반", "앵글"], "거실장": ["거실장", "tv장", "티비장", "tv받침", "티비받침", "문갑", "와이드서랍장"],
  "박스형 책장": ["공간박스", "박스형책장"], "대리석 거실장": ["대리석거실장"], "방문짝": ["방문짝", "문짝", "방문"], "창문": ["창문", "창틀"],
  "캐비넷": ["캐비넷", "캐비닛"], "파티션": ["파티션", "칸막이"], "아일랜드식탁": ["아일랜드식탁"], "장롱 문짝": ["장롱문짝", "옷장문"],
  "싱크대": ["싱크대", "싱크대찬장", "후드", "레인지후드"], "싱크대 대리석상판": ["싱크대상판", "대리석상판"], "아이스박스": ["아이스박스"],
  "교자상": ["교자상", "밥상", "상다리"], "욕조": ["욕조"], "양변기": ["양변기", "변기"], "유아용 변기": ["유아변기", "아기변기"],
  "욕실 장식장": ["욕실장", "욕실장식장"], "세면기": ["세면기", "세면대"], "가스오븐레인지": ["가스오븐레인지", "가스오븐"],
  "가스레인지": ["가스레인지", "가스렌지"], "피아노": ["피아노", "전자피아노", "디지털피아노", "풍금", "오르간", "전자키보드"],
  "석유난로": ["석유난로", "난로"], "보일러 유류통": ["유류통", "기름통"], "간판": ["간판"], "거울": ["거울", "전신거울"],
  "평상": ["평상"], "돗자리": ["돗자리", "대자리"], "장판": ["장판"], "전기담요, 옥장판, 온수매트, 놀이매트": ["전기담요", "옥장판", "온수매트", "놀이매트", "온열매트"],
  "카페트": ["카페트", "카펫", "러그"], "자전거": ["자전거"], "전동킥보드": ["전동킥보드", "킥보드"], "헬스기구": ["헬스기구", "운동기구", "실내자전거", "벤치프레스", "덤벨"],
  "탁구대 및 당구대": ["탁구대", "당구대"], "샌드백": ["샌드백"], "휠체어": ["휠체어"], "전동휠체어": ["전동휠체어"], "시계": ["벽시계", "괘종시계"],
  "여행용 가방": ["여행가방", "캐리어", "여행용가방"], "골프가방": ["골프가방"], "골프채": ["골프채"], "수족관": ["수족관", "어항"],
  "물탱크": ["물탱크"], "버티칼/블라인드": ["블라인드", "버티칼"], "병풍": ["병풍"], "플라스틱장난감": ["장난감", "플라스틱장난감"],
  "도기 항아리 화분": ["화분", "항아리", "도기"], "유리": ["유리", "유리판"], "액자": ["액자"], "금고": ["금고"],
  "폐목재": ["폐목재", "목재", "방부목", "강화마루"], "소화기": ["소화기"], "고무통": ["고무통", "김장통"], "파라솔": ["파라솔"],
  "에어풍선": ["에어풍선"], "가정용저울": ["체중계", "저울"], "리클라이너소파": ["리클라이너", "리클라이너소파", "철소파"],
  "리클라이너침대": ["리클라이너침대"], "유아용 식탁의자": ["아기의자", "유아식탁의자", "하이체어"], "음식물쓰레기통": ["음식물쓰레기통"],
  "체육관 매트리스": ["체육관매트"], "죽부인": ["죽부인"], "유리문": ["샤워부스", "유리문"], "쇼케이스": ["쇼케이스", "진열장"],
  "쓰레기수거함": ["쓰레기수거함"], "파라솔테이블": ["파라솔테이블"], "방화문": ["방화문"], "서랍행거": ["서랍행거"], "피아노의자": ["피아노의자"],
  "미용실 샴푸의자": ["샴푸의자"], "독서실책상": ["독서실책상"], "마네킹": ["마네킹"], "미끄럼틀 트램플린 트리": ["미끄럼틀", "트램펄린", "트램플린", "크리스마스트리", "트리"],
  "제기함": ["제기", "제기함"], "숯불그릴": ["그릴", "바베큐그릴", "숯불그릴"], "아크릴": ["아크릴"], "예초기": ["예초기"], "주니어장": ["주니어장"], "교회 · 로비 의자": ["교회의자", "로비의자", "장의자"], "유아용카시트": ["카시트", "유아용카시트"], "인라인스케이트": ["인라인", "인라인스케이트"], "화환받침대": ["화환받침대"], "유아전동자동차": ["유아전동차", "아기전동차", "유아전동자동차"], "건조대": ["건조대", "빨래건조대"], "스키세트": ["스키", "스키세트"],
  "이불(동절기)": ["이불", "겨울이불", "솜이불"], "이불(하절기)": ["여름이불"], "형광등케이스(LED등)": ["형광등케이스", "등기구", "전등갓"],
  "기타(악기)": ["통기타", "기타악기", "어쿠스틱기타"], "함지박": ["함지박", "고무대야", "대야"],
}
out = []
for key in order:
    it = items[key]
    base = re.sub(r"\(.*", "", it["n"]).replace(" ", "")
    k = ALIAS.get(it["n"]) or ALIAS.get(base) or [base]
    out.append({"n": it["n"], "note": it["note"], "k": sorted(set(x.lower() for x in k), key=len, reverse=True), "r": it["r"]})

missing = [it["n"] for it in out if it["n"] not in ALIAS and re.sub(r"\(.*", "", it["n"]) not in ALIAS]
js = ("/* 용인시 대형폐기물 수수료 기준표 (tools/make_bulky.py 로 만든 파일 — 직접 고치지 말 것)\n"
      "   출처: 용인시청 > 생활폐기물 > 대형폐기물 > 수수료 기준표 */\n"
      "const BULKY_SRC = \"https://www.yongin.go.kr/home/www/www12/www12_08/www12_03/www12_03_02/www12_03_02_03.jsp\";\n"
      "const BULKY_GUIDE = \"https://www.yongin.go.kr/home/www/www12/www12_08/www12_03/www12_03_02/www12_03_02_01.jsp\";\n"
      "const BULKY_IMG = \"https://www.yongin.go.kr/resources/user/web/images/sub/environment/fee/\";\n"
      "const BULKY = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("},{", "},\n{") + ";\n")
dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bulky.js")
open(dst, "w", encoding="utf-8").write(js)
print("품목", len(out), "· 줄", sum(len(i["r"]) for i in out), "· 별칭 없는 품목:", missing)
