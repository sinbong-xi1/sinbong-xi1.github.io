/**
 * 생활안내 챗봇 — 질문 기록 · 키워드 집계 · 개선항목 자동 정리 (구글 Apps Script)
 *
 * 설치
 *  1) 구글 스프레드시트 새로 만들기 → 확장 프로그램 → Apps Script → 이 내용 전체 붙여넣기 → 저장
 *  2) 위쪽 함수 목록에서 'setup' 선택 → 실행 (권한 허용)  … 시트와 매일 아침 자동 집계가 만들어집니다
 *  3) 배포 → 새 배포 → 유형 '웹 앱' → 실행: 나, 액세스: 모든 사용자 → 배포 → 웹 앱 URL 복사
 *  4) 챗봇 index.html 의 CONFIG.logEndpoint 에 그 URL 을 넣고 다시 배포
 *
 * 시트
 *  - 질문기록 : 질문 1건 = 1줄 (원본)
 *  - 피드백   : 👍/👎 1건 = 1줄 (원본)
 *  - 키워드순위 : 최근 N일 자주 나온 키워드 (매일 갱신)
 *  - 개선항목 : 손봐야 할 항목을 우선순위대로 (매일 갱신, '처리상태' 칸은 갱신해도 유지)
 *  스프레드시트 메뉴 '챗봇 리포트 → 지금 집계' 로 언제든 바로 갱신할 수 있습니다.
 */

var REPORT_DAYS = 30;   // 최근 며칠치를 집계할지
var MIN_COUNT = 2;      // 같은 미응답 키워드가 몇 번 이상이면 개선항목에 올릴지
var KEEP_DAYS = 365;    // 이보다 오래된 원본 기록은 집계 때 지움 (개인정보 최소 보관)

var LOG_HEAD = ['시각', '질문ID', '질문', '키워드', '답변유형', '답변ID', '답변제목', '점수', '키워드일치', '답변에없는키워드', '답변여부', '브라우저'];
var FB_HEAD = ['시각', '질문ID', '답변ID', '도움됨'];

/* ===== 기록 받기 ===== */
function doPost(e) {
  var lock = LockService.getScriptLock();
  lock.tryLock(5000);
  try {
    var d = JSON.parse(e.postData.contents);
    if (d.event === 'feedback') {
      sheet_('피드백', FB_HEAD).appendRow([new Date(), str_(d.qid, 20), str_(d.matchedId, 40), d.helpful ? '👍' : '👎']);
    } else {
      sheet_('질문기록', LOG_HEAD).appendRow([
        new Date(), str_(d.qid, 20), str_(d.q, 200), (d.keywords || []).slice(0, 8).join(','),
        str_(d.type, 20), str_(d.matchedId, 40), str_(d.matchedQ, 80), Number(d.score || 0),
        d.coverage === '' || d.coverage == null ? '' : Number(d.coverage), (d.missing || []).slice(0, 8).join(','),
        d.answered ? '답변' : '미응답', str_(d.ua, 120)
      ]);
    }
  } catch (err) {
    // 형식이 잘못된 요청은 무시
  } finally {
    lock.releaseLock();
  }
  return ContentService.createTextOutput('ok');
}

/* ===== 설치 · 메뉴 ===== */
function setup() {
  sheet_('질문기록', LOG_HEAD);
  sheet_('피드백', FB_HEAD);
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'buildReport') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('buildReport').timeBased().everyDays(1).atHour(6).create();
  buildReport();
}
function onOpen() {
  SpreadsheetApp.getUi().createMenu('챗봇 리포트').addItem('지금 집계', 'buildReport').addToUi();
}

/* ===== 집계 ===== */
function buildReport() {
  var ss = SpreadsheetApp.getActive();
  pruneOld_(sheet_('질문기록', LOG_HEAD));
  pruneOld_(sheet_('피드백', FB_HEAD));
  var since = new Date(Date.now() - REPORT_DAYS * 86400000);
  var logs = readRows_(sheet_('질문기록', LOG_HEAD)).filter(function (r) { return r['시각'] >= since; }).map(function (r) {
    return { qid: r['질문ID'], q: r['질문'], keywords: String(r['키워드'] || '').split(',').filter(String),
             type: r['답변유형'], matchedId: r['답변ID'], matchedQ: r['답변제목'], score: Number(r['점수'] || 0),
             coverage: r['키워드일치'] === '' ? null : Number(r['키워드일치']),
             missing: String(r['답변에없는키워드'] || '').split(',').filter(String),
             answered: r['답변여부'] === '답변' };
  });
  var fbs = readRows_(sheet_('피드백', FB_HEAD)).filter(function (r) { return r['시각'] >= since; }).map(function (r) {
    return { qid: r['질문ID'], matchedId: r['답변ID'], helpful: r['도움됨'] === '👍' };
  });
  var rep = aggregate(logs, fbs, { minCount: MIN_COUNT });
  var stamp = '최근 ' + REPORT_DAYS + '일 · 질문 ' + logs.length + '건 · 집계 ' + Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy-MM-dd HH:mm');

  var kw = resetSheet_(ss, '키워드순위');
  kw.getRange(1, 1).setValue(stamp).setFontColor('#64748b');
  var kwRows = [['순위', '키워드', '질문 수', '미응답', '미응답 비율', '예시 질문']].concat(rep.keywords.map(function (k, i) {
    return [i + 1, k.keyword, k.count, k.unanswered, k.count ? Math.round(k.unanswered / k.count * 100) + '%' : '', k.examples.join(' / ')];
  }));
  kw.getRange(2, 1, kwRows.length, 6).setValues(kwRows);
  kw.getRange(2, 1, 1, 6).setFontWeight('bold').setBackground('#e8eefb');
  kw.setFrozenRows(2); kw.autoResizeColumns(1, 5); kw.setColumnWidth(6, 420);

  // 개선항목: 사람이 적은 '처리상태'는 키 기준으로 보존
  var imp = ss.getSheetByName('개선항목');
  var keep = {};
  if (imp && imp.getLastRow() > 2) {
    imp.getRange(3, 1, imp.getLastRow() - 2, 9).getValues().forEach(function (r) { if (r[8]) keep[r[7]] = r[8]; });
  }
  imp = resetSheet_(ss, '개선항목');
  imp.getRange(1, 1).setValue(stamp).setFontColor('#64748b');
  var impRows = [['순위', '유형', '대상', '건수', '예시 질문', '제안 조치', '우선점수', '키', '처리상태']].concat(rep.items.map(function (it, i) {
    return [i + 1, it.kind, it.target, it.count, it.examples.join(' / '), it.action, it.priority, it.key, keep[it.key] || ''];
  }));
  imp.getRange(2, 1, impRows.length, 9).setValues(impRows);
  imp.getRange(2, 1, 1, 9).setFontWeight('bold').setBackground('#fef3e2');
  imp.setFrozenRows(2); imp.hideColumns(8);
  imp.setColumnWidth(5, 360); imp.setColumnWidth(6, 380);
  if (impRows.length > 1) imp.getRange(3, 9, impRows.length - 1, 1)
    .setDataValidation(SpreadsheetApp.newDataValidation().requireValueInList(['처리중', '완료', '보류'], true).build());
}

/* ===== 집계 계산 (순수 함수 — 시트 밖에서도 시험 가능) =====
   logs: [{qid,q,keywords[],type,matchedId,matchedQ,score,coverage,missing[],answered}]
   fbs : [{qid,matchedId,helpful}] */
function aggregate(logs, fbs, opt) {
  opt = opt || {};
  var minCount = opt.minCount || 2;
  var normQ = function (s) { return String(s || '').toLowerCase().replace(/[\s?!.,~·]/g, ''); };
  var addEx = function (arr, q) { if (q && arr.indexOf(q) < 0 && arr.length < 3) arr.push(q); };

  // 1) 키워드 순위
  var kw = {};
  logs.forEach(function (l) {
    var seen = {};
    (l.keywords || []).forEach(function (k) {
      if (!k || seen[k]) return; seen[k] = 1;
      var o = kw[k] || (kw[k] = { keyword: k, count: 0, unanswered: 0, examples: [] });
      o.count++; if (!l.answered) o.unanswered++; addEx(o.examples, l.q);
    });
  });
  var keywords = Object.keys(kw).map(function (k) { return kw[k]; })
    .sort(function (a, b) { return b.count - a.count || b.unanswered - a.unanswered; }).slice(0, 100);

  var items = [];
  // 2) 답하지 못했거나 엉뚱하게 연결된 질문 → Q&A 추가 필요 (첫 키워드, 없으면 질문 자체로 묶음)
  // 키워드 절반 이상이 답변에 없거나, 핵심어(첫 키워드)가 답변에 없으면 엉뚱한 연결로 본다
  var offTarget = function (l) {
    return l.answered && l.coverage != null &&
      (l.coverage < 0.5 || (l.keywords && l.keywords.length && (l.missing || []).indexOf(l.keywords[0]) >= 0));
  };
  var miss = {};
  logs.filter(function (l) { return !l.answered || offTarget(l); }).forEach(function (l) {
    var key = (l.keywords && l.keywords[0]) || normQ(l.q);
    if (!key) return;
    var o = miss[key] || (miss[key] = { count: 0, off: 0, ids: [], examples: [] });
    o.count++; addEx(o.examples, l.q);
    if (l.answered) { o.off++; if (o.ids.indexOf(l.matchedId) < 0) o.ids.push(l.matchedId); }
  });
  Object.keys(miss).forEach(function (k) {
    var o = miss[k]; if (o.count < minCount) return;
    var note = o.off ? ' (그중 ' + o.off + '건은 관련 없어 보이는 답변 ' + o.ids.join(', ') + '으로 연결됨)' : '';
    items.push({ kind: 'Q&A 추가 필요', target: k, count: o.count, examples: o.examples, key: 'miss:' + k, priority: o.count * 3,
      action: "'" + k + "' 질문에 제대로 답하지 못했습니다" + note + ". Q&A를 새로 만들거나, 맞는 Q&A의 키워드(k)에 '" + k + "'를 추가하세요." });
  });

  // 3) 👎가 많은 답변 → 답변 수정 필요
  var byQid = {}; logs.forEach(function (l) { byQid[l.qid] = l; });
  var fb = {};
  fbs.forEach(function (f) {
    var id = f.matchedId || (byQid[f.qid] && byQid[f.qid].matchedId); if (!id) return;
    var o = fb[id] || (fb[id] = { up: 0, down: 0, examples: [], title: '' });
    if (f.helpful) o.up++; else { o.down++; if (byQid[f.qid]) addEx(o.examples, byQid[f.qid].q); }
    if (byQid[f.qid] && byQid[f.qid].matchedQ) o.title = byQid[f.qid].matchedQ;
  });
  Object.keys(fb).forEach(function (id) {
    var o = fb[id], total = o.up + o.down;
    if (o.down < minCount || o.down / total < 0.4) return;
    items.push({ kind: '답변 수정 필요', target: id + (o.title ? ' ' + o.title : ''), count: o.down, examples: o.examples, key: 'down:' + id,
      priority: o.down * 4, action: '👎 ' + o.down + '건 / 👍 ' + o.up + '건. 예시 질문에 맞게 답변 내용을 고치거나, 엉뚱한 질문이 연결됐다면 키워드를 조정하세요.' });
  });

  // 4) 겨우 연결된 답변(점수 낮음) → 키워드 보완 확인
  var weak = {};
  logs.filter(function (l) {
    return l.answered && !offTarget(l) && ((l.type === 'Q&A' && l.score < 3) || (l.type === '규약' && l.score < 6));
  }).forEach(function (l) {
    var o = weak[l.matchedId] || (weak[l.matchedId] = { count: 0, examples: [], title: l.matchedQ });
    o.count++; addEx(o.examples, l.q);
  });
  Object.keys(weak).forEach(function (id) {
    var o = weak[id]; if (o.count < minCount + 1) return;
    items.push({ kind: '키워드 보완 확인', target: id + (o.title ? ' ' + o.title : ''), count: o.count, examples: o.examples, key: 'weak:' + id,
      priority: o.count, action: '약하게 연결된 질문입니다. 예시 질문이 이 답변과 맞는지 보고, 맞으면 키워드를 추가하고 아니면 새 Q&A를 만드세요.' });
  });

  items.sort(function (a, b) { return b.priority - a.priority || b.count - a.count; });
  return { keywords: keywords, items: items };
}

/* ===== 도우미 ===== */
function sheet_(name, head) {
  var ss = SpreadsheetApp.getActive();
  var sh = ss.getSheetByName(name) || ss.insertSheet(name);
  if (sh.getLastRow() === 0) { sh.appendRow(head); sh.setFrozenRows(1); sh.getRange(1, 1, 1, head.length).setFontWeight('bold'); }
  return sh;
}
function resetSheet_(ss, name) {
  var sh = ss.getSheetByName(name);
  if (sh) { sh.clear(); sh.getDataRange().clearDataValidations(); sh.showColumns(1, sh.getMaxColumns()); }
  else sh = ss.insertSheet(name);
  return sh;
}
function readRows_(sh) {
  var v = sh.getDataRange().getValues(); var head = v.shift() || [];
  return v.map(function (r) { var o = {}; head.forEach(function (h, i) { o[h] = r[i]; }); return o; });
}
function pruneOld_(sh) {
  var cut = new Date(Date.now() - KEEP_DAYS * 86400000);
  var v = sh.getDataRange().getValues(); var n = 0;
  for (var i = 1; i < v.length && v[i][0] instanceof Date && v[i][0] < cut; i++) n++;
  if (n) sh.deleteRows(2, n);
}
function str_(v, max) { return String(v == null ? '' : v).slice(0, max); }
