// 홈 화면 설치(안드로이드 크롬)를 위한 최소 서비스 워커.
// 아무것도 저장(캐시)하지 않고 항상 최신 파일을 받아 오므로, 챗봇을 다시 올리면 바로 반영된다.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;          // 질문 기록(POST)은 건드리지 않음
  e.respondWith(fetch(e.request));
});
