# 뉴뉴의 세상 탐험 (@nyunyu.news)

매일 한국에서 가장 화제인 뉴스 5개를 만화 카드 5장(인스타그램 캐러셀)으로 쉽게 풀어 올리는 프로젝트입니다.
잠깐 보고 "오늘 세상에 무슨 일이 있었는지" 알 수 있게 하는 것이 목표예요.

- 인스타그램: [@nyunyu.news](https://www.instagram.com/nyunyu.news/)
- 게시 시각: 매일 **아침 7:30**, **저녁 6:00** (한국 시간)
- 한 회차 = 뉴스 5개 = 카드 5장 (한 장에 뉴스 하나)
- 국내 뉴스 4~5개 + 반응이 큰 국외 뉴스 0~1개
- 직전 회차 이후 사람들이 가장 많이 읽고 댓글을 단 이슈를 고름 (`generator/hot_news.py`: 네이버 언론사별 많이 본·댓글 많은 뉴스 순위 합산)

## 폴더 구조

```
cards/YYYY-MM-DD-morning|evening/   회차별 카드
  cards.json                        카드 데이터 (렌더러 입력)
  1-xxx.jpg … 5-xxx.jpg             업로드용 카드 이미지
  caption.txt                       인스타그램 캡션
  story.jpg                         스토리용 세로 이미지 (story.py가 만듦)
  RESULT.md                         게시 결과 (링크, 뉴스 제목과 출처)
generator/
  render.py                         cards.json → 카드 PNG 렌더러
  story.py                          caption.txt → 스토리 이미지(1080x1920)
  publish.py                        카드 폴더 → 인스타그램 캐러셀 + 스토리 게시
  common.js, fonts/                 렌더용 스크립트와 폰트
  samples.json                      스타일별 예시 데이터
samples/new/samples.json            새 스타일 예시 데이터
brand/                              프로필 이미지 등
CLAUDE.md                           자동 제작·게시 절차와 규칙
```

## 카드 스타일 (14종)

회차마다 뉴스 성격에 맞게 골라 쓰고, 한 회차 안에서는 겹치지 않게 합니다.

| 스타일 | 설명 | 어울리는 뉴스 |
|---|---|---|
| `fourcut` | 4컷 만화 | 흐름이 있는 사건 |
| `chat` | 단톡방 대화 | 대화로 풀기 좋은 이슈 |
| `meme` | 한 컷 짤 | 가볍고 화제성 있는 소식 |
| `anchor` | 뉴스 앵커 | 큰 속보 |
| `quiz` | O/X 퀴즈 | 생활 정보 |
| `number` | 숫자로 보는 뉴스 | 숫자 하나가 핵심 |
| `timeline` | 날짜순 흐름 | 오래 이어진 이슈 |
| `diary` | 뉴뉴 일기장 | 생활에 와닿는 일 |
| `push` | 휴대폰 알림 3개 | 속보 → 자세히 → 나랑 상관 |
| `forecast` | 누가 웃고 우나 | 환율·정책 영향 |
| `receipt` | 영수증 | 가격·숫자가 여러 개 |
| `search` | 지금 다들 검색 중 | 화제어 설명 |
| `postit` | 딱 3가지만 기억해 | 생활 정보 |
| `qna` | 뉴뉴에게 물어봐 | 어려운 경제·기술 뉴스 |

스타일별 `cards.json` 필드는 `generator/samples.json`, `samples/new/samples.json`의 예시를 참고하세요.
카드마다 `mood`(`bright` / `serious` / `sad`) 필드가 꼭 있어야 하며, 마스코트 뉴뉴의 표정은 이 분위기에 맞춰 정해집니다
(슬픈 뉴스에는 웃는 얼굴이 나오지 않아요).

## 사용법

### 1. 카드 렌더링

Google Chrome(헤드리스)이 필요합니다.

```bash
python3 generator/render.py cards/<폴더>/cards.json /tmp/out
```

렌더된 PNG를 직접 열어 글자 넘침·겹침과 표정을 확인한 뒤, JPEG(quality 92)로 `cards/<폴더>/`에 저장합니다.

### 2. 인스타그램 게시

먼저 `python3 generator/story.py cards/<폴더>`로 스토리 이미지(오늘의 뉴스 5개 제목 요약)를 만듭니다.
카드, `caption.txt`, `story.jpg`를 커밋하고 push한 다음 실행합니다.
이미지는 이 저장소의 커밋 주소(raw.githubusercontent.com)에서 가져가므로 **push가 먼저**여야 합니다.

```bash
python3 generator/publish.py cards/<폴더> --dry-run   # 이미지 주소와 캡션만 확인
python3 generator/publish.py cards/<폴더>             # 피드 캐러셀 게시 후 스토리도 게시
python3 generator/publish.py cards/<폴더> --story-only  # 스토리만 다시 올리기
python3 generator/publish.py cards/<폴더> --no-story    # 스토리 없이 피드만
```

스토리는 API 제약으로 '게시물 공유'·링크 스티커를 붙일 수 없어, 이미지 안에 게시물로 안내하는 문구를 넣습니다.

Instagram Graph API 토큰은 코드나 저장소에 넣지 않습니다. 실행 환경이 `graph.facebook.com` 요청에 인증 헤더를 붙여 줍니다.

## 콘텐츠 원칙

- 숫자·날짜·고유명사는 원문 기사로 확인한 것만 씁니다. 추측·과장은 하지 않습니다.
- 언론사 사진이나 기사 문장을 그대로 쓰지 않고 쉬운 말로 다시 정리하며, 출처(언론사 이름)를 카드와 캡션에 밝힙니다.
- 사건·사고 피해자나 정치적으로 민감한 이슈는 중립적으로 다룹니다.

## 라이선스

폰트: Noto Sans KR, Jua, Gaegu (SIL Open Font License)
