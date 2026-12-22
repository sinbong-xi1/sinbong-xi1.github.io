#!/bin/sh
# 배포용 파일만 모아 dist/ 폴더와 dist.zip 을 만든다.
# 사용법: sh tools/make_deploy.sh   (생활안내챗봇 폴더에서 실행)
set -e
cd "$(dirname "$0")/.."
rm -rf dist dist.zip
mkdir -p dist/data
cp index.html rules.js rule-search.js bulky.js manifest.webmanifest sw.js dist/
cp data/rules-2025-13.pdf dist/data/
# 실제 사용하는 그림과 안내 페이지 (예시 SVG는 제외)
mkdir -p dist/images dist/guides
cp images/site-map.jpg images/smoking-areas.webp images/ev-chargers.webp images/happyparking-reserve.png images/happyparking-signup.webp images/bulky-howto.png images/apti-complaint.png images/kitchen-extinguisher.jpg images/trail-entrance.jpg images/book-cafe.jpg images/fitness-fee.png images/icon-32.png images/avatar.png images/icon-192.png images/icon-512.png images/apple-touch-icon.png dist/images/
cp guides/*.html dist/guides/
(cd dist && zip -qr ../dist.zip .)
echo "dist/ 와 dist.zip 을 만들었습니다:"
ls -la dist dist/data
