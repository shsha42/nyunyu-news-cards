# 뉴뉴의 세상 탐험 (@nyunyu.news) 자동 업로드 절차

매일 아침 6:00, 저녁 5:00 (KST)에 한국에서 가장 화제인 뉴스 5개를 만화 카드 5장(캐러셀)으로 인스타그램에 올린다.
목표: 사람들이 잠깐 보고 오늘 세상에 무슨 일이 있었는지 쉽게 아는 것. 팔로워·수익화가 목적이 아님.

## 규칙
- "출근", "퇴근", "출퇴근" 단어 금지. 표시는 "아침 뉴스" / "저녁 뉴스".
- 뉴스 5개, 카드 5장. 한 장에 뉴스 하나. 하루 안에서 스타일(fourcut, chat, meme, anchor, quiz, number)을 최대한 겹치지 않게, 뉴스 성격에 맞게 고른다
  (숫자가 핵심→number, 생활정보→quiz, 화제성/가벼운 것→meme, 대화로 풀기 좋은 것→chat, 큰 속보→anchor, 흐름이 있는 것→fourcut).
- 국내/국외 비율 고정: 매 회차 국내 뉴스 3~4개 + 국외 뉴스 1~2개. 국외 뉴스는 한국 생활(물가, 환율, 주식, 기술, 안보 등)에 영향이 큰 것으로 고른다.
- 분야 제한 없음. 여러 언론사가 많이 다룬 이슈 위주. 직전 회차(cards/ 최신 폴더)와 같은 뉴스는 새 진전이 없으면 피한다.
- 숫자·날짜·고유명사는 반드시 원문 기사(2곳 이상이면 더 좋음)에서 확인. 확인 안 된 내용은 쓰지 않는다. 추측·과장 금지.
- 사건·사고 피해자나 정치적으로 민감한 이슈는 조롱하지 말고 중립적으로. 마스코트 표정도 상황에 맞게.
- 언론사 사진·기사 문장을 그대로 쓰지 않는다. 쉬운 말로 다시 쓰고 출처(언론사 이름)를 카드와 캡션에 표시.
- 카드 문장은 짧게. 말풍선 한 줄 12자 안팎, `<br>`로 줄바꿈. 렌더 후 이미지를 직접 열어 글자 넘침·겹침을 확인하고 고친다.
- 비밀 토큰은 절대 출력·저장하지 않는다(환경의 Network secret이 graph.facebook.com 요청에 자동으로 붙음).

## 절차
1. 뉴스 수집: WebSearch로 "오늘 주요뉴스", "많이 본 뉴스" 등 검색 → WebFetch로 원문 확인. (news.naver.com 등은 이 환경에서 막혀 있음)
2. 폴더 `cards/YYYY-MM-DD-morning` 또는 `-evening` 생성, `cards.json` 작성. 스키마는 `generator/samples.json` 과 `cards/2026-12-15-evening/cards.json` 참고.
   page는 "1/5"…"5/5", slot은 "아침 뉴스 01" 식(chat 스타일은 "☀️ 12월 16일 아침" 식, anchor는 "아침"/"저녁").
3. 렌더: `python3 generator/render.py cards/<폴더>/cards.json /tmp/out` → 각 PNG 확인 → JPEG(quality 92)로 `cards/<폴더>/`에 저장 (파일명 1-xxx.jpg … 5-xxx.jpg).
4. `caption.txt` 작성 (`cards/2026-12-15-evening/caption.txt` 형식: 인사 한 줄, 5개 요약, 출처, "기사 내용을 바탕으로 뉴뉴가 쉽게 다시 정리했어요", 해시태그).
5. commit & push (author: shsha42 <99547300+shsha42@users.noreply.github.com>).
6. 게시 시각(06:00 / 17:00 KST)이 안 됐으면 기다렸다가 `python3 generator/publish.py cards/<폴더>` 실행. 먼저 `--dry-run`으로 확인.
7. 결과(게시 링크, 뉴스 5개 제목과 출처)를 `cards/<폴더>/RESULT.md`에 적고 push. 실패하면 원인을 적는다.
