# 해선최부장 재테크 노트 — 무료 GEO 정적 블로그 (Vercel)

`https://haesun-note.vercel.app/` — 순수 정적 HTML + CSS, 빌드 스크립트(`build.py`)로 생성되는 무료(0원) GEO(Generative Engine Optimization) 블로그입니다. GitHub 저장소(`dkfhs1221/dkfhs1221.github.io`)의 `main` 브랜치에 푸시하면 Vercel이 자동 재발표합니다.

## 구조

```
build.py                  # 정적 사이트 빌더 (파이썬 3.9+ 표준 라이브러리만 사용)
content/site.json         # 사이트 이름·URL·메뉴·작성자 설정
content/posts/*.json      # 글 원본 데이터 (제목, 요약, 섹션 블록, FAQ, 출처, 관련 글)
assets/style.css          # 디자인 (네이비 #0f172a + 에메랄드 #059669)
assets/favicon.svg        # 파비콘
assets/og/*.png           # Open Graph 이미지 (tools/make_og.py 로 1회 생성)
tools/make_og.py          # OG 이미지 생성 스크립트 (Pillow + 한글 폰트)
tools/validate_site.py    # 로컬/라이브 검증 스크립트
index.html, about/, posts/<slug>/index.html   # ← build.py 생성물 (직접 수정 금지)
robots.txt, llms.txt, sitemap.xml, rss.xml    # ← build.py 생성물
404.html                  # ← build.py 생성물
.nojekyll                 # GitHub Pages의 Jekyll 처리를 끄는 빈 파일
```

## 글 수정·추가 방법

1. `content/posts/<slug>.json` 을 수정하거나 새 파일을 추가합니다.
   - 새 글은 `slug`, `title`, `h1`, `description`, `category`, `published`(YYYY-MM-DD),
     `modified`, `baseline`(수치 기준일), `og_image`, `tldr`, `sections`, `faq`, `sources`, `related` 를 채웁니다.
   - `sections[].blocks` 블록 타입: `p`, `h3`, `ul`, `ol`, `table`, `callout`, `warn`, `checklist`, `quote`.
2. 새 글의 OG 이미지를 만들려면 `python3 tools/make_og.py` 실행(이미지가 바뀐 경우에만).
3. 빌드하고 검증합니다.

```bash
python3 build.py
python3 tools/validate_site.py          # 로컬 검증
```

4. 변경 사항을 커밋하고 푸시하면 10~30초 안에 Vercel(`https://haesun-note.vercel.app/`)에 반영됩니다.

```bash
git add -A
git commit -m "post: 새 글 제목"
git push origin main
```

배포 후 라이브 검증:

```bash
python3 tools/validate_site.py --live
```

## 날짜·수치 규칙

- 금리·환율·보험료율·세금처럼 변하는 수치는 반드시 **기준일**을 본문과 `baseline` 필드에 적습니다.
- 개인정보(실명·이메일·전화번호 등)는 콘텐츠에 넣지 않습니다. 작성자명은 필명 `해선최부장`만 사용합니다.
- 공식 출처(`sources`)는 글 하단 YMYL 신뢰 박스와 JSON-LD `citation` 에 함께 들어갑니다.

## GEO / SEO 산출물

- `robots.txt`: 모든 크롤러 허용 + OAI-SearchBot·GPTBot·ChatGPT-User·PerplexityBot·Perplexity-User·ClaudeBot·Claude-SearchBot·Googlebot·Yeti·Bingbot 명시 허용 + Sitemap
- `llms.txt`: 사이트 소개, 핵심 주제, 모든 글 URL·요약·수치 기준일, 공식 출처, 인용 안내
- `sitemap.xml`, `rss.xml`: 모든 페이지 URL + lastmod
- 각 HTML 페이지: `<h1>` 정확히 1개, 고유 `<title>`/`<meta name="description">`, canonical, Open Graph, JSON-LD(`WebSite` / `BlogPosting` / `FAQPage` / `BreadcrumbList`)
- 글 하단: YMYL 신뢰 박스(공식 출처·작성/업데이트 날짜·기준일·투자·세무 자문 아님 안내) + 내부 링크(함께 읽으면 좋은 글)
