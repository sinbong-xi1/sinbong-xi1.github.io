"""관리규약 PDF → 챗봇용 조문 데이터(rules.js) 변환기.

사용법 (규약이 개정되면 새 PDF로 다시 실행):
    python3 tools/build_rules.py data/rules-2025-13.pdf rules.js

필요 패키지: pypdf  (pip install pypdf)
"""
import json
import re
import sys
from collections import Counter

from pypdf import PdfReader

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
RE_PAGE = re.compile(r"^\s*-\s*\d+\s*-\s*$")
RE_CHAPTER = re.compile(r"^제\s*(\d+)\s*장\s+(.+?)\s*$")
RE_ARTICLE = re.compile(r"^제(\d+)조(의\d+)?\s*【\s*(.+?)\s*】\s*(.*)$")
RE_SUPP = re.compile(r"^<부칙\s*(.+?)>\s*$")
RE_ANNEX = re.compile(r"^\[별표\s*(\d+)\]\s*(.+?)\s*$")
RE_FORM = re.compile(r"^\[별지")
# 새 문단(항·호·목)이 시작되는 줄
RE_PARA = re.compile(r"^([" + CIRCLED + r"]|\d+\.\s|\d+\.(?=[“\"「가-힣])|[가-하]\.\s?|\d+\)\s|<비고>|\*)")
NUM_SUFFIX = tuple("조항호목일월년명세개회%차인")


def extract_lines(pdf_path):
    reader = PdfReader(pdf_path)
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    lines = [ln.rstrip() for ln in text.split("\n")]
    return [ln for ln in lines if not RE_PAGE.match(ln)]


def find_body(lines):
    """목차 다음의 실제 본문(제1장 ~ 별표 7)을 잘라낸다."""
    start = next(i for i, ln in enumerate(lines) if re.match(r"^제1조\s*【\s*목적\s*】\s*이", ln.strip()))
    if start > 0 and RE_CHAPTER.match(lines[start - 1].strip()):
        start -= 1
    end = next(i for i in range(start, len(lines)) if RE_FORM.match(lines[i].strip()))
    return lines[start:end]


def token_counts(lines):
    """줄 끝이 아닌 위치에 나온 어절 빈도 — 줄바꿈 이음 판단에 쓴다."""
    c = Counter()
    for ln in lines:
        toks = ln.split()
        for t in toks[1:-1]:
            c[t] += 1
    return c


def join_wrapped(prev, nxt, counts):
    """PDF 줄바꿈으로 끊긴 두 줄을 잇는다. 어절 중간에서 끊겼으면 공백 없이 붙인다."""
    if not prev:
        return nxt
    if not nxt:
        return prev
    a = prev.split()[-1]
    b = nxt.split()[0]
    nospace = False
    if a[-1] in ",.)」”\"']":
        nospace = False
    elif a[-1].isdigit() and b.startswith(NUM_SUFFIX):
        nospace = True
    elif a[-1] in "·ㆍ․‧-(「“":
        nospace = True
    elif counts.get(a + b, 0) > 0 and counts[a + b] >= counts.get(b, 0):
        nospace = True
    elif counts.get(a, 0) == 0 and counts.get(b, 0) == 0 and re.match(r"[가-힣]", b):
        nospace = True
    return prev + ("" if nospace else " ") + nxt


def reflow(raw_lines, counts):
    paras = []
    for ln in raw_lines:
        s = re.sub(r"\s+", " ", ln).strip()
        if not s:
            continue
        if not paras or RE_PARA.match(s):
            paras.append(s)
        else:
            paras[-1] = join_wrapped(paras[-1], s, counts)
    return "\n".join(paras)


def parse(lines):
    counts = token_counts(lines)
    chapters, articles, supps, annexes = [], [], [], []
    cur = None          # 현재 수집 중인 항목 (dict, 'raw' 리스트 보유)
    section = "body"    # body | supp | annex
    supp_date = None

    def close():
        if cur is None:
            return
        raw = cur.pop("raw")
        if cur["kind"] == "annex":
            cur["text"] = "\n".join(re.sub(r"\s+", " ", l).strip() for l in raw if l.strip())
        else:
            cur["text"] = reflow(raw, counts)

    for ln in lines:
        s = ln.strip()
        m = RE_CHAPTER.match(s)
        if m and section == "body" and "【" not in s:
            close(); cur = None
            chapters.append({"no": int(m.group(1)), "title": re.sub(r"\s+", " ", m.group(2)).replace("총 칙", "총칙").replace("보 칙", "보칙")})
            continue
        m = RE_SUPP.match(s)
        if m:
            close(); cur = None
            section, supp_date = "supp", m.group(1).strip()
            continue
        m = RE_ANNEX.match(s)
        if m and section != "body":   # 본문 속 "[별표2]에 따른다." 같은 줄은 제외
            close()
            section = "annex"
            cur = {"kind": "annex", "id": "별표" + m.group(1), "no": int(m.group(1)), "title": m.group(2), "raw": []}
            annexes.append(cur)
            continue
        m = RE_ARTICLE.match(s)
        if m and section in ("body", "supp"):
            close()
            n, sub, title, rest = int(m.group(1)), m.group(2) or "", m.group(3), m.group(4)
            if section == "body":
                cur = {"kind": "art", "id": f"제{n}조{sub}", "no": n, "sub": sub, "title": title,
                       "ch": chapters[-1]["no"] if chapters else 0, "raw": [rest]}
                articles.append(cur)
            else:
                cur = {"kind": "supp", "id": f"부칙({supp_date}) 제{n}조", "date": supp_date, "no": n,
                       "title": title, "raw": [rest]}
                supps.append(cur)
            continue
        if cur is not None:
            cur["raw"].append(ln)
    close()
    for a in articles + supps + annexes:
        a.pop("kind", None)
    return chapters, articles, supps, annexes


def main():
    pdf, out = sys.argv[1], sys.argv[2]
    all_lines = extract_lines(pdf)
    head = " ".join(all_lines[:8])
    m = re.search(r"\(\s*(\d{4})\.\s*(\d+)\.\s*(\d+)\.\s*(제\s*\d+\s*차)\s*개정\s*\)", head)
    version = f"{m.group(1)}. {m.group(2)}. {m.group(3)}. {m.group(4).replace(' ', '')} 개정" if m else ""
    chapters, articles, supps, annexes = parse(find_body(all_lines))

    nums = [a["no"] for a in articles if not a["sub"]]
    missing = sorted(set(range(1, max(nums) + 1)) - set(nums))
    print(f"장 {len(chapters)} · 조문 {len(articles)} · 부칙 {len(supps)} · 별표 {len(annexes)} · 기준 {version}")
    if missing:
        print("경고: 빠진 조문 번호", missing)

    data = {"version": version, "chapters": chapters, "articles": articles, "supplements": supps, "annexes": annexes}
    with open(out, "w", encoding="utf-8") as f:
        f.write("/* 자동 생성 파일 — 직접 고치지 말고 tools/build_rules.py 를 다시 실행하세요. */\n")
        f.write("const RULES = ")
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")


if __name__ == "__main__":
    main()
