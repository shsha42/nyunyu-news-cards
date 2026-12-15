# 뉴뉴의 세상 탐험 (@nyunyu.news) 카드

매일 아침 6:30, 저녁 5:00에 인스타그램 @nyunyu.news에 올리는 뉴스 만화 카드 이미지와 생성 코드입니다.

- `cards/날짜-아침|저녁/` : 업로드용 JPEG 카드와 원본 데이터(`cards.json`)
- `generator/render.py` : 뉴스 데이터(JSON) → 카드 이미지 렌더러 (6가지 스타일: fourcut, chat, meme, anchor, quiz, number)
- `samples/` : 스타일 샘플 (지어낸 예시 뉴스)

렌더링: `python3 generator/render.py <cards.json> <출력폴더>` (Google Chrome 필요)

폰트: Noto Sans KR, Jua, Gaegu (SIL Open Font License)
