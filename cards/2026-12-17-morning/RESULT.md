# 2026-12-17 아침 뉴스 결과

상태: **게시 실패** (카드·캡션 준비 완료, 07:30 KST에 publish.py 실행)

## 원인
graph.facebook.com이 모든 요청에 `API access blocked` (OAuthException code 200, subcode 5258005)로 응답.
게시 요청뿐 아니라 `/me`, IG 계정 조회까지 같은 오류 → 토큰이 아니라 Meta 쪽에서 앱(또는 계정) API 접근을 막은 상태로 보임.
막힌 단계: 절차 6 (publish.py, 첫 이미지 컨테이너 생성).

## 준비된 뉴스 5개
1. 북한, 서해로 근거리 탄도미사일 여러 발 (anchor) — 뉴시스
2. 연말정산 시즌 시작, 간소화 서비스 1월 15일 (postit) — 국세청, 뉴시스
3. 삼성전자 텍사스 투자 최대 180조 원 보도 (number) — 뉴시스(CNBC 인용)
4. 중국산 테슬라 FSD, 안전성 검증 뒤 결정 (qna) — 국토교통부, 뉴시스
5. 트럼프·시진핑 2시간 30분 만찬 회담 (fourcut) — 뉴시스

Meta 쪽 문제가 풀리면 `python3 generator/publish.py cards/2026-12-17-morning` 로 그대로 게시 가능.
