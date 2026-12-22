/* 관리규약 조문 검색 — 화면(DOM)과 무관한 순수 로직. rules.js(RULES) 다음에 불러옵니다. */
const RuleSearch = (() => {
  const N = s => (s || "").toLowerCase().replace(/[\s?!.,~·ㆍ․‧()\[\]{}"'“”‘’「」『』【】<>:;\/\-]/g, "");

  /* 입주민이 쓰는 말 → 규약에 쓰인 말 (필요하면 계속 추가) */
  const SYN = {
    "반려동물": ["애완동물"], "반려견": ["애완동물"], "강아지": ["애완동물"], "고양이": ["애완동물"], "애완견": ["애완동물"], "개짖": ["애완동물"],
    "동대표": ["동별대표자"], "입대의": ["입주자대표회의"], "입주자대표": ["입주자대표회의"], "선관위": ["선거관리위원회"],
    "담배": ["간접흡연"], "흡연": ["간접흡연"], "층간": ["층간소음", "생활규칙"], "윗집": ["층간소음"], "아랫집": ["층간소음"], "발소리": ["층간소음"],
    "장충금": ["장기수선충당금"], "장기수선": ["장기수선충당금"], "수선충당금": ["장기수선충당금"],
    "미납": ["체납", "연체료"], "연체": ["연체료"], "가산금": ["연체료"],
    "베란다": ["발코니"], "인테리어": ["리모델링"], "씨씨티비": ["cctv"],
    "회장": ["임원"], "감사": ["임원"], "임기": ["임기"], "해임": ["해임"], "선거": ["선출"],
    "회의록": ["회의록"], "방청": ["회의방청"], "관리소장": ["관리사무소장"], "경비원": ["근로자"], "갑질": ["괴롭힘"],
    "관리비": ["관리비"], "고지서": ["관리비"], "납부일": ["납부기한"], "열람": ["열람"], "공개": ["정보공개"]
  };
  const STOP = ["관리규약","추천","규약","조문","조항","규정","내용","관련","대해","대한","알려줘","알려주세요","알려","주세요","뭐야","뭔가요","무엇","어떻게",
    "되나요","되요","돼요","있나요","있어요","하나요","해요","인가요","나요","찾아줘","보여줘","궁금","우리","아파트","어디","어디서","어디에","어디서나","언제","얼마","몇","좀",
    "되나","가능","가능한가","보고","싶어요","싶어","싶은데","싶습니다","봐요","보나요","볼수","해주세요","있어요","하고","주라","하면","하는","되는","있는","방법","경우","무슨","어떤","합니까","입니까","인지","는지","건가요","있어","있나","있니","있을까","할수","할수있어","수있어","할까"];
  const JOSA = /(에서는|에서|으로는|으로|에게|까지|부터|이랑|하고|이나|라도|은|는|이|가|을|를|에|의|도|와|과|로|만|요)$/;

  const arts = RULES.articles;
  const idx = arts.map(a => ({ a, t: N(a.title), b: N(a.text) }));
  const byId = Object.fromEntries(arts.map(a => [a.id, a]));
  const df = new Map();
  function docFreq(t){ if (!df.has(t)) df.set(t, idx.reduce((n, d) => n + ((d.b.includes(t) || d.t.includes(t)) ? 1 : 0), 0)); return df.get(t); }
  const count = (s, t) => { let n = 0, i = 0; while ((i = s.indexOf(t, i)) !== -1){ n++; i += t.length; } return n; };

  /* 질문 → 검색어 목록 [{t, w}] */
  function terms(q){
    const nq = N(q), out = new Map();
    const put = (t, w) => { t = N(t); if (t.length >= 2 && !STOP.includes(t) && (out.get(t) || 0) < w) out.set(t, w); };
    for (let tok of q.split(/[\s,?!.~]+/)){
      tok = N(tok); if (!tok || STOP.includes(tok)) continue;
      for (const s of STOP) if (tok.length > s.length + 1 && tok.endsWith(s)) tok = tok.slice(0, -s.length);
      const base = tok.length > 2 ? tok.replace(JOSA, "") : tok;
      put(base, 1);
    }
    for (const k in SYN) if (nq.includes(N(k))) { put(k, 1); SYN[k].forEach(s => put(s, 0.9)); }
    // 규약에 없는 말은 끝 글자를 떼어 본다 ("세탁기" → "세탁")
    return [...out].map(([t, w]) => (!docFreq(t) && t.length >= 3 && docFreq(t.slice(0, -1))) ? { t: t.slice(0, -1), w: w * 0.8 } : { t, w });
  }

  function score(d, ts){
    let s = 0;
    for (const { t, w } of ts){
      const f = docFreq(t);
      if (!f && t.length >= 3 && docFreq(t.slice(0, -1))){       // "세탁기" → "세탁"
        const u = t.slice(0, -1), idf = Math.log(1 + arts.length / docFreq(u));
        if (d.t.includes(u)) s += 2.4 * idf * w;
        const c = count(d.b, u); if (c) s += 0.8 * idf * w * Math.sqrt(Math.min(c, 6));
        continue;
      }
      if (!f){
        if (t.length >= 3) for (let i = 0; i < t.length - 1; i++){ const g = t.slice(i, i + 2), gf = docFreq(g); if (gf) { const idf = Math.log(1 + arts.length / gf); if (d.t.includes(g)) s += 1.2 * idf * w * 0.5; else if (d.b.includes(g)) s += 0.4 * idf * w * 0.5; } }
        continue;
      }
      const idf = Math.log(1 + arts.length / f);
      if (d.t.includes(t)) s += 3 * idf * w;
      const c = count(d.b, t); if (c) s += idf * w * Math.sqrt(Math.min(c, 6));
    }
    return s;
  }

  /* 질문으로 조문 찾기 → [{a, s}] 높은 순 */
  function search(q, n = 4){
    const ts = terms(q); if (!ts.length) return [];
    return idx.map(d => ({ a: d.a, s: score(d, ts) })).filter(r => r.s > 0).sort((x, y) => y.s - x.s).slice(0, n);
  }

  /* "제90조", "90조", "제20조의2" 같은 직접 지정 */
  function direct(q){
    const m = q.replace(/\s+/g, "").match(/(?:^|[^0-9])제?(\d{1,3})조(?:의(\d+))?(?![0-9])/) || q.replace(/\s+/g, "").match(/^(\d{1,3})조/);
    if (!m) return null;
    const id = "제" + m[1] + "조" + (m[2] ? "의" + m[2] : "");
    return byId[id] || { missing: id };
  }
  function chapter(q){
    const m = q.replace(/\s+/g, "").match(/^제?(\d{1,2})장/);
    return m ? RULES.chapters.find(c => c.no === +m[1]) || null : null;
  }
  function annex(q){
    const m = q.replace(/\s+/g, "").match(/별표(\d{1,2})/);
    return m ? RULES.annexes.find(x => x.no === +m[1]) || null : null;
  }

  /* 조문 중 질문과 관련된 문단 고르기 */
  function snippet(a, ts, max = 3){
    const paras = a.text.split("\n");
    const hit = paras.map((p, i) => ({ i, s: ts.reduce((n, { t }) => n + (N(p).includes(t) ? 1 : 0), 0) })).filter(x => x.s).sort((x, y) => y.s - x.s || x.i - y.i).slice(0, max).map(x => x.i).sort((x, y) => x - y);
    // 목록 항목(1. 가.)이 걸리면 그 위의 항(①②…)도 함께 보여준다
    const ctx = new Set(hit);
    hit.forEach(i => { if (!/^[①-⑳]/.test(paras[i])) for (let j = i - 1; j >= 0; j--) if (/^[①-⑳]/.test(paras[j])) { ctx.add(j); break; } });
    const pick = ctx.size ? [...ctx].sort((x, y) => x - y) : paras.slice(0, 2).map((_, i) => i);
    return { paras: pick.map(i => paras[i]), partial: pick.length < paras.length };
  }

  /* 질문 핵심어(동의어 포함) 중 조문에 실제로 들어 있는 비율 0~1 */
  function coverage(q, art){
    const core = terms(q).filter(x => x.w >= 0.8); if (!core.length) return 1;
    const hay = N(art.title + art.text);
    const has = t => hay.includes(t) || (t.length >= 3 && hay.includes(t.slice(0, -1))) || (SYN[t] || []).some(s => hay.includes(N(s)));
    const keys = core.filter(x => x.w === 1);
    const list = keys.length ? keys : core;
    return list.filter(x => has(x.t)).length / list.length;
  }

  return { N, terms, search, direct, chapter, annex, snippet, byId, coverage,
    articlesOf: no => arts.filter(a => a.ch === no) };
})();
if (typeof module !== "undefined") module.exports = RuleSearch;
