#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
해선최부장 재테크 노트 — 정적 사이트 빌더
사용법: python3 build.py

- content/site.json, content/posts/*.json 을 읽어
  루트에 index.html, about/index.html, posts/<slug>/index.html, 404.html,
  robots.txt, llms.txt, sitemap.xml, rss.xml 을 생성합니다.
- 외부 패키지 없이 파이썬 3.9+ 표준 라이브러리만 사용합니다.
"""
from __future__ import annotations

import html
import hashlib
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT_DIR = ROOT / "content"
POSTS_DIR = CONTENT_DIR / "posts"
SITE = json.loads((CONTENT_DIR / "site.json").read_text(encoding="utf-8"))
BASE = SITE["base_url"].rstrip("/")
CSS_FILE = ROOT / "assets" / "style.css"
CSS_VER = hashlib.md5(CSS_FILE.read_bytes()).hexdigest()[:8] if CSS_FILE.exists() else "1"
KST = timezone(timedelta(hours=9))

TISTORY_HOST = "future-economicfreedom.tistory.com"
TISTORY_COUNT = SITE.get("tistory_post_count")
TISTORY_COUNT_LABEL = f"{TISTORY_COUNT}편+" if TISTORY_COUNT else "다수"
FUNNEL_TITLE = "📈 티스토리 본진에서 심화·최신 글 이어 보기"


def tistory_href(url: str, campaign: str) -> str:
    """티스토리 본진으로 보내는 링크에 유입 추적용 UTM 파라미터를 붙인다."""
    if not url or TISTORY_HOST not in url or "utm_source=" in url:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}utm_source=geo_blog&utm_medium=referral&utm_campaign={campaign}"


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", str(s))


def nw_hyph(s: str) -> str:
    """영문 복합어(T-Bill 등)가 줄바꿈으로 쪼개지지 않게 span 으로 감싼다."""
    return re.sub(r"([A-Za-z0-9]+(?:-[A-Za-z0-9]+)+)", r'<span class="nw">\1</span>', s)


def iso_dt(date_str: str) -> str:
    return f"{date_str}T00:10:00+09:00"


def rfc822(date_str: str) -> str:
    d = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=KST)
    return d.strftime("%a, %d %b %Y %H:%M:%S %z")


# ---------------------------------------------------------------------------
# 콘텐츠 로드
# ---------------------------------------------------------------------------

def load_posts() -> list[dict]:
    posts = []
    for p in sorted(POSTS_DIR.glob("*.json")):
        post = json.loads(p.read_text(encoding="utf-8"))
        post.setdefault("slug", p.stem)
        post["path"] = f"/posts/{post['slug']}/"
        post["url"] = f"{BASE}{post['path']}"
        posts.append(post)
    posts.sort(key=lambda x: (x.get("published", ""), x.get("order", 0)), reverse=True)
    return posts


def post_by_slug(posts: list[dict]) -> dict:
    return {p["slug"]: p for p in posts}


# ---------------------------------------------------------------------------
# 블록 렌더러
# ---------------------------------------------------------------------------

def render_table(b: dict) -> str:
    out = ['<div class="table-wrap">']
    if b.get("caption"):
        out.append(f'<p class="table-caption">{b["caption"]}</p>')
    out.append('<div class="table-scroll"><table>')
    if b.get("head"):
        out.append("<thead><tr>" + "".join(f'<th scope="col">{c}</th>' for c in b["head"]) + "</tr></thead>")
    out.append("<tbody>")
    for row in b.get("rows", []):
        cells = []
        for i, c in enumerate(row):
            tag = "th"
            attr = ' scope="row"' if i == 0 else ""
            cells.append(f"<{tag}{attr}>{c}</{tag}>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    out.append("</tbody></table></div>")
    if b.get("note"):
        out.append(f'<p class="table-note">{b["note"]}</p>')
    out.append("</div>")
    return "\n".join(out)


def render_blocks(blocks: list[dict]) -> str:
    out = []
    for b in blocks:
        t = b.get("type")
        if t == "p":
            out.append(f'<p>{b["html"]}</p>')
        elif t == "h3":
            out.append(f'<h3>{b["text"]}</h3>')
        elif t == "ul":
            out.append('<ul>' + "".join(f"<li>{i}</li>" for i in b["items"]) + "</ul>")
        elif t == "ol":
            out.append('<ol>' + "".join(f"<li>{i}</li>" for i in b["items"]) + "</ol>")
        elif t == "table":
            out.append(render_table(b))
        elif t == "callout":
            title = f'<p class="callout-title">{b["title"]}</p>' if b.get("title") else ""
            out.append(f'<div class="callout">{title}<p>{b["html"]}</p></div>')
        elif t == "warn":
            title = f'<p class="warn-title">{b["title"]}</p>' if b.get("title") else ""
            out.append(f'<div class="warn">{title}<p>{b["html"]}</p></div>')
        elif t == "checklist":
            out.append('<ul class="checklist">' + "".join(f"<li>{i}</li>" for i in b["items"]) + "</ul>")
        elif t == "quote":
            out.append(f'<blockquote><p>{b["html"]}</p></blockquote>')
        else:
            raise ValueError(f"알 수 없는 블록 타입: {t}")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 공통 레이아웃
# ---------------------------------------------------------------------------

def favicon_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="14" fill="#0f172a"/>'
        '<rect x="14" y="36" width="8" height="14" rx="2" fill="#34d399"/>'
        '<rect x="28" y="26" width="8" height="24" rx="2" fill="#10b981"/>'
        '<rect x="42" y="14" width="8" height="36" rx="2" fill="#059669"/>'
        "</svg>"
    )


def brand_mark() -> str:
    return (
        '<svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true" focusable="false">'
        '<rect width="64" height="64" rx="14" fill="#0f172a"/>'
        '<rect x="14" y="36" width="8" height="14" rx="2" fill="#34d399"/>'
        '<rect x="28" y="26" width="8" height="24" rx="2" fill="#10b981"/>'
        '<rect x="42" y="14" width="8" height="36" rx="2" fill="#059669"/>'
        "</svg>"
    )


def header_html() -> str:
    links = "".join(
        f'<a href="{esc(n["href"])}">{esc(n["label"])}</a>' for n in SITE["nav"]
    )
    return f"""
<a class="skip-link" href="#main">본문 바로가기</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/" aria-label="{esc(SITE['name'])} 홈">
      {brand_mark()}
      <span class="brand-text"><strong>{esc(SITE['short_name'])}</strong><span>재테크 노트</span></span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">{links}</nav>
  </div>
</header>
"""


def footer_html(campaign: str = "home") -> str:
    return f"""
<footer class="site-footer">
  <div class="wrap footer-inner">
    <div class="footer-brand">
      <strong>{esc(SITE['name'])}</strong>
      <p>{esc(SITE['description'])}</p>
    </div>
    <nav class="footer-nav" aria-label="푸터 링크">
      <a href="/">홈</a>
      <a href="/about/">소개</a>
      <a href="/rss.xml">RSS</a>
      <a href="/sitemap.xml">Sitemap</a>
      <a href="/llms.txt">llms.txt</a>
      <a href="/robots.txt">robots.txt</a>
      <a href="{esc(tistory_href(SITE['tistory_url'], campaign))}" target="_blank" rel="noopener">티스토리 원문 블로그</a>
    </nav>
  </div>
  <div class="wrap footer-bottom">
    <p>© 2026 {esc(SITE['author'])} · {esc(SITE['name'])}. 모든 글은 공식 출처와 기준일을 함께 표기합니다.</p>
    <p>이 사이트의 내용은 일반 정보 제공 목적이며 투자·세무 자문이 아닙니다.</p>
  </div>
</footer>
"""


def head_html(
    *,
    title: str,
    description: str,
    canonical_path: str,
    og_type: str = "website",
    og_image: str = "/assets/og/home.png",
    jsonld: dict | None = None,
    extra: str = "",
) -> str:
    canonical = f"{BASE}{canonical_path}"
    og_title = title
    img = f"{BASE}{og_image}"
    ld = ""
    if jsonld is not None:
        ld_json = json.dumps(jsonld, ensure_ascii=False, indent=2).replace("</", "<\\/")
        ld = f'\n<script type="application/ld+json">\n{ld_json}\n</script>'
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="author" content="{esc(SITE['author'])}">
<meta name="theme-color" content="#0f172a">
<link rel="canonical" href="{esc(canonical)}">
<link rel="alternate" type="application/rss+xml" title="{esc(SITE['name'])} RSS" href="{BASE}/rss.xml">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="/assets/style.css?v={CSS_VER}">
<meta property="og:type" content="{esc(og_type)}">
<meta property="og:site_name" content="{esc(SITE['name'])}">
<meta property="og:locale" content="{esc(SITE['locale'])}">
<meta property="og:title" content="{esc(og_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(img)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(title)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(og_title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(img)}">{extra}{ld}
</head>"""


def page_shell(*, head: str, body_class: str, main: str, extra_scripts: str = "", campaign: str = "home") -> str:
    return f"""{head}
<body class="{esc(body_class)}">
{header_html()}
<main id="main">
{main}
</main>
{footer_html(campaign)}{extra_scripts}
</body>
</html>
"""


# ---------------------------------------------------------------------------
# 티스토리 본진 송객 박스
# ---------------------------------------------------------------------------

def render_funnel(post: dict, variant: str = "bottom") -> str:
    """티스토리 본진 심화 글로 이어지는 송객 박스(mid: 본문 중간 / bottom: FAQ 직후)."""
    funnel = post.get("funnel")
    if not funnel or not funnel.get("items"):
        return ""
    campaign = post["slug"]
    items = []
    for it in funnel["items"]:
        href = esc(tistory_href(it["url"], campaign))
        is_source = it.get("tag") == "원문"
        tag_cls = "funnel-tag funnel-tag-source" if is_source else "funnel-tag"
        date = (
            f'<time class="funnel-date" datetime="{esc(it["date"])}">{esc(it["date"].replace("-", "."))}</time>'
            if it.get("date")
            else ""
        )
        items.append(
            f'<li class="funnel-item"><a href="{href}" target="_blank" rel="noopener">'
            f'<span class="{tag_cls}">{esc(it["tag"])}</span>'
            f'<span class="funnel-item-body"><strong class="funnel-item-title">{esc(it["title"])}</strong>'
            f'<span class="funnel-item-desc">{esc(it.get("desc", ""))}</span></span>'
            f'{date}<span class="funnel-arrow" aria-hidden="true">→</span></a></li>'
        )
    blog_href = esc(tistory_href(SITE["tistory_url"], campaign))
    lead = (
        f'<p class="funnel-lead">{esc(funnel["lead"])}</p>' if funnel.get("lead") else ""
    )
    if variant == "mid":
        foot = (
            '<div class="funnel-foot">'
            '<p class="funnel-note">더 깊은 내용은 티스토리 본진에서 이어집니다.</p>'
            f'<a class="funnel-more" href="{blog_href}" target="_blank" rel="noopener">티스토리 본진 전체 보기 '
            '<span aria-hidden="true">→</span></a></div>'
        )
    else:
        foot = (
            '<div class="funnel-foot">'
            f'<p class="funnel-note">티스토리 본진에는 미국증시·해외선물·재테크 글 {esc(TISTORY_COUNT_LABEL)}가 매일 쌓입니다.</p>'
            f'<a class="btn funnel-btn" href="{blog_href}" target="_blank" rel="noopener">'
            f'티스토리 본진 전체 보기 ({esc(TISTORY_COUNT_LABEL)}) <span aria-hidden="true">→</span></a></div>'
        )
    return (
        f'<aside class="funnel-box funnel-{variant}" aria-label="티스토리 본진 심화 글 안내">\n'
        '<div class="funnel-head">'
        '<span class="funnel-kicker">티스토리 본진 · 원문 블로그</span>'
        f'<p class="funnel-title">{FUNNEL_TITLE}</p>'
        f'{lead}</div>\n'
        '<ul class="funnel-list">' + "".join(items) + '</ul>\n'
        f'{foot}\n'
        '</aside>'
    )


# ---------------------------------------------------------------------------
# 게시글
# ---------------------------------------------------------------------------

def post_text(post: dict) -> str:
    parts = [post.get("h1", ""), post.get("description", ""), " ".join(post.get("tldr", []))]
    for s in post.get("sections", []):
        parts.append(s.get("h2", ""))
        for b in s.get("blocks", []):
            t = b.get("type")
            if t in ("p", "callout", "warn", "quote"):
                parts.append(strip_tags(b.get("html", "")))
            elif t == "h3":
                parts.append(b.get("text", ""))
            elif t in ("ul", "ol", "checklist"):
                parts.extend(strip_tags(i) for i in b.get("items", []))
            elif t == "table":
                parts.append(strip_tags(b.get("caption", "")))
                parts.extend(strip_tags(c) for c in b.get("head", []))
                for row in b.get("rows", []):
                    parts.extend(strip_tags(c) for c in row)
    for f in post.get("faq", []):
        parts.append(strip_tags(f.get("q", "")) + " " + strip_tags(f.get("a", "")))
    return "\n".join(parts)


def reading_minutes(post: dict) -> int:
    chars = len(re.sub(r"\s+", "", post_text(post)))
    return max(3, round(chars / 480))


def word_count(post: dict) -> int:
    return len(re.findall(r"\S+", post_text(post)))


def render_post(post: dict, posts: list[dict]) -> str:
    others = post_by_slug(posts)
    minutes = reading_minutes(post)
    page_title = post["title"]
    description = post["description"]
    published = post["published"]
    modified = post.get("modified", published)

    # 목차
    toc_items = [f'<li><a href="#{esc(s["id"])}">{esc(strip_tags(s["h2"]))}</a></li>' for s in post["sections"]]
    if post.get("faq"):
        toc_items.append('<li><a href="#faq">자주 묻는 질문 (FAQ)</a></li>')
    toc_items.append('<li><a href="#trust">공식 출처 및 이용 안내</a></li>')
    toc_items.append('<li><a href="#related">함께 읽으면 좋은 글</a></li>')
    toc = '<nav class="toc" aria-label="목차"><p class="toc-title">목차</p><ol>' + "".join(toc_items) + "</ol></nav>"

    # 핵심 요약
    tldr = ""
    if post.get("tldr"):
        tldr = (
            '<aside class="tldr" aria-label="핵심 요약"><p class="tldr-title">핵심 요약</p><ul>'
            + "".join(f"<li>{x}</li>" for x in post["tldr"])
            + "</ul></aside>"
        )

    # 본문 섹션 (핵심 비교표 다음 지점에 중간 송객 박스 삽입)
    campaign = post["slug"]
    funnel = post.get("funnel") or {}
    mid_after = funnel.get("mid_after")
    sections = []
    for s in post["sections"]:
        sections.append(
            f'<section class="post-section" aria-labelledby="{esc(s["id"])}">\n'
            f'<h2 id="{esc(s["id"])}">{s["h2"]}</h2>\n{render_blocks(s.get("blocks", []))}\n</section>'
        )
        if mid_after and s["id"] == mid_after:
            sections.append(render_funnel(post, "mid"))
    body = "\n".join(sections)

    # FAQ
    faq_html = ""
    if post.get("faq"):
        items = []
        for f in post["faq"]:
            items.append(
                f'<div class="faq-item"><h3 class="faq-q"><span class="faq-q-mark" aria-hidden="true">Q</span> {f["q"]}</h3>'
                f'<p class="faq-a"><span class="faq-a-mark" aria-hidden="true">A</span> {f["a"]}</p></div>'
            )
        faq_html = (
            '<section class="post-section faq" aria-labelledby="faq">\n'
            '<h2 id="faq">자주 묻는 질문 (FAQ)</h2>\n'
            '<div class="faq-list">' + "\n".join(items) + "</div>\n</section>"
        )

    # YMYL 신뢰 박스
    source_items = []
    for src in post.get("sources", []):
        source_items.append(
            f'<li><a href="{esc(tistory_href(src["url"], campaign))}" target="_blank" rel="noopener">{esc(src["label"])}</a>'
            + (f' — {src["note"]}' if src.get("note") else "")
            + "</li>"
        )
    trust_html = (
        '<aside class="trust-box" id="trust" aria-labelledby="trust-title">\n'
        '<h2 id="trust-title" class="trust-title">공식 출처 및 이용 안내</h2>\n'
        '<p class="trust-lead">이 글의 수치와 제도 설명은 아래 공식 기관 자료와 원문을 기준으로 정리했습니다. '
        "기준일 이후 달라졌을 수 있으므로 결정 전 공식 기관의 최신 기준을 확인하세요.</p>\n"
        '<ul class="trust-sources">' + "".join(source_items) + "</ul>\n"
        '<dl class="trust-dates">'
        f'<div><dt>작성</dt><dd>{esc(SITE["author"])}</dd></div>'
        f'<div><dt>최초 발행</dt><dd><time datetime="{esc(published)}">{esc(published.replace("-", "."))}</time></dd></div>'
        f'<div><dt>최종 업데이트</dt><dd><time datetime="{esc(modified)}">{esc(modified.replace("-", "."))}</time></dd></div>'
        f'<div><dt>수치 기준일</dt><dd>{post.get("baseline", "본문 표기")}</dd></div>'
        "</dl>\n"
        '<p class="trust-note"><strong>투자·세무 결정 전 공식 기관 최신 기준 확인 안내:</strong> '
        "이 글은 일반 정보 제공 목적이며 특정 상품의 매수·매도 추천이나 투자·세무 자문이 아닙니다. "
        "금리·환율·보험료율·세법은 변동될 수 있으므로, 실제 결정 전 미국 재무부·국세청·국민건강보험공단 등 "
        "공식 기관의 최신 기준을 반드시 확인하세요.</p>\n"
        "</aside>"
    )

    # 함께 읽으면 좋은 글
    related_cards = []
    for slug in post.get("related", []):
        r = others.get(slug)
        if not r:
            continue
        related_cards.append(
            f'<a class="card related-card" href="{esc(r["path"])}">'
            f'<span class="card-tag">{esc(r["category"])}</span>'
            f'<h3>{esc(strip_tags(r["h1"]))}</h3>'
            f'<p>{esc(r["description"])}</p>'
            '<span class="card-more">글 읽기 <span aria-hidden="true">→</span></span></a>'
        )
    related_html = (
        '<section class="post-section related" aria-labelledby="related">\n'
        '<h2 id="related">함께 읽으면 좋은 글</h2>\n'
        '<div class="card-grid two">' + "\n".join(related_cards) + "</div>\n"
        '<p class="origin-note">이 글은 <a href="' + esc(tistory_href(SITE["tistory_url"], campaign)) + '" target="_blank" rel="noopener">'
        + esc(SITE["name"]) + " 원문 블로그(티스토리)</a>의 공개 글"
        + (f' <a href="{esc(tistory_href(post["source_url"], campaign))}" target="_blank" rel="noopener">원문 보기</a>' if post.get("source_url") else "")
        + "을 2026년 12월 시점의 최신 기준에 맞춰 재구성·보강한 것입니다.</p>\n"
        "</section>"
    )

    # JSON-LD
    graph = [
        {
            "@type": "BlogPosting",
            "headline": strip_tags(post["h1"]),
            "description": description,
            "url": post["url"],
            "mainEntityOfPage": {"@type": "WebPage", "@id": post["url"]},
            "datePublished": iso_dt(published),
            "dateModified": iso_dt(modified),
            "inLanguage": SITE["language"],
            "author": {"@type": "Person", "name": SITE["author"], "url": f"{BASE}/about/"},
            "publisher": {
                "@type": "Organization",
                "name": SITE["name"],
                "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/favicon.svg"},
            },
            "image": [f"{BASE}{post['og_image']}"],
            "articleSection": post["category"],
            "keywords": ", ".join(post.get("keywords", [])),
            "wordCount": word_count(post),
            "timeRequired": f"PT{minutes}M",
            "isBasedOn": post["source_url"],
            "citation": [s["url"] for s in post.get("sources", []) if s["url"] != post.get("source_url")],
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{BASE}/"},
                {"@type": "ListItem", "position": 2, "name": post["category"], "item": f"{BASE}/#topics"},
                {"@type": "ListItem", "position": 3, "name": strip_tags(post["h1"]), "item": post["url"]},
            ],
        },
    ]
    if post.get("faq"):
        graph.append(
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": strip_tags(f["q"]),
                        "acceptedAnswer": {"@type": "Answer", "text": strip_tags(f["a"])},
                    }
                    for f in post["faq"]
                ],
            }
        )
    jsonld = {"@context": "https://schema.org", "@graph": graph}

    head = head_html(
        title=page_title,
        description=description,
        canonical_path=post["path"],
        og_type="article",
        og_image=post["og_image"],
        jsonld=jsonld,
        extra=(
            f'\n<meta property="article:published_time" content="{iso_dt(published)}">'
            f'\n<meta property="article:modified_time" content="{iso_dt(modified)}">'
            f'\n<meta property="article:section" content="{esc(post["category"])}">'
            f'\n<meta property="article:author" content="{esc(SITE["author"])}">'
        ),
    )

    breadcrumb = (
        '<nav class="breadcrumb" aria-label="breadcrumb"><ol>'
        f'<li><a href="/">홈</a></li>'
        f'<li><a href="/#topics">{esc(post["category"])}</a></li>'
        f'<li aria-current="page">{esc(strip_tags(post["h1"]))}</li>'
        "</ol></nav>"
    )

    bottom_funnel = render_funnel(post, "bottom")

    main = f"""
<article class="article">
  <header class="article-header">
    <div class="wrap narrow">
      {breadcrumb}
      <span class="pill pill-cat">{esc(post["category"])}</span>
      <h1>{nw_hyph(esc(post["h1"]))}</h1>
      <p class="lead">{post["description"]}</p>
      <div class="article-meta">
        <span>작성 <strong>{esc(SITE["author"])}</strong></span>
        <span>최초 발행 <time datetime="{esc(published)}">{esc(published.replace("-", "."))}</time></span>
        <span>업데이트 <time datetime="{esc(modified)}">{esc(modified.replace("-", "."))}</time></span>
        <span>읽는 시간 약 {minutes}분</span>
      </div>
    </div>
  </header>
  <div class="wrap narrow article-body">
    {tldr}
    {toc}
    {body}
    {faq_html}
    {bottom_funnel}
    {trust_html}
    {related_html}
  </div>
</article>
"""
    return page_shell(head=head, body_class="page-post", main=main, campaign=campaign)


# ---------------------------------------------------------------------------
# 홈 / 소개 / 404
# ---------------------------------------------------------------------------

def render_index(posts: list[dict]) -> str:
    cards = []
    for p in posts:
        cards.append(
            f'<a class="card post-card" href="{esc(p["path"])}">'
            f'<span class="card-tag">{esc(p["category"])}</span>'
            f'<h3>{esc(strip_tags(p["h1"]))}</h3>'
            f'<p>{esc(p["description"])}</p>'
            f'<span class="card-foot"><time datetime="{esc(p["published"])}">{esc(p["published"].replace("-", "."))}</time>'
            f' · 약 {reading_minutes(p)}분</span>'
            '<span class="card-more">글 읽기 <span aria-hidden="true">→</span></span></a>'
        )

    topics = []
    for p in posts:
        topics.append(
            f'<li><a href="{esc(p["path"])}"><span class="topic-cat">{esc(p["category"])}</span>'
            f'<span class="topic-title">{esc(strip_tags(p["h1"]))}</span></a></li>'
        )

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "@id": f"{BASE}/#website",
                "name": SITE["name"],
                "alternateName": SITE["short_name"] + " 재테크 가이드",
                "url": f"{BASE}/",
                "description": SITE["description"],
                "inLanguage": SITE["language"],
                "publisher": {"@type": "Person", "name": SITE["author"], "url": f"{BASE}/about/"},
            },
            {
                "@type": "Person",
                "name": SITE["author"],
                "url": f"{BASE}/about/",
                "description": SITE["author_bio"],
                "knowsAbout": ["미국 국채", "T-Bill", "T-Note", "T-Bond", "건강보험료", "피부양자", "임의계속가입", "퇴직소득세", "IRP", "연금 수령 절세"],
            },
            {
                "@type": "ItemList",
                "name": "기둥 글 목록",
                "itemListOrder": "https://schema.org/ItemListOrderDescending",
                "numberOfItems": len(posts),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": i + 1,
                        "url": p["url"],
                        "name": strip_tags(p["h1"]),
                    }
                    for i, p in enumerate(posts)
                ],
            },
        ],
    }

    head = head_html(
        title=f"{SITE['name']} — 미국 국채·건강보험료·퇴직소득세 가이드",
        description=SITE["description"],
        canonical_path="/",
        og_type="website",
        og_image="/assets/og/home.png",
        jsonld=jsonld,
    )

    tistory_home = esc(tistory_href(SITE["tistory_url"], "home"))
    count_label = esc(TISTORY_COUNT_LABEL)

    main = f"""
<section class="hero">
  <div class="wrap">
    <p class="hero-eyebrow"><span class="dot" aria-hidden="true"></span> 공식 출처와 기준일을 함께 정리하는 재테크 가이드</p>
    <h1>돈과 세금을 공식 기준으로 정리하는<br><span class="accent">재테크 노트</span></h1>
    <p class="hero-lead">미국 국채, 건강보험료, 퇴직소득세·IRP. 어디서 확인하고 어떻게 계산하는지 공식 자료와 기준일을 함께 정리합니다. AI 검색과 일반 검색 모두에서 근거를 확인할 수 있도록 구조화했습니다.</p>
    <div class="hero-actions">
      <a class="btn btn-primary" href="/posts/us-treasury-guide/">미국 국채 가이드 보기</a>
      <a class="btn btn-tistory" href="{tistory_home}" target="_blank" rel="noopener">📈 티스토리 본진 보기 ({count_label} 미국증시·해외선물·재테크)</a>
      <a class="btn btn-ghost" href="/about/">소개 읽기</a>
    </div>
    <ul class="hero-badges" aria-label="사이트 특징">
      <li>기준일 표기</li>
      <li>공식 출처 링크</li>
      <li>FAQ·JSON-LD 구조화</li>
      <li>100% 무료 정적 사이트</li>
    </ul>
  </div>
</section>

<section class="section" id="posts">
  <div class="wrap">
    <div class="section-head">
      <p class="kicker">Pillar Guides</p>
      <h2>기둥 글 3편</h2>
      <p>금융·세금의 큰 결정을 앞두고 꼭 확인해야 할 주제를 깊이 정리했습니다.</p>
    </div>
    <div class="card-grid">
      {"".join(cards)}
    </div>
  </div>
</section>

<section class="section tistory-cta" id="tistory-main" aria-labelledby="tistory-main-title">
  <div class="wrap">
    <div class="tistory-banner">
      <div class="tistory-banner-copy">
        <p class="kicker">Tistory Main Blog</p>
        <h2 id="tistory-main-title">티스토리 본진 — 미국증시·해외선물·재테크 {count_label}</h2>
        <p>미국증시 요약이 매일 올라오고, 해외선물·ETF·절세·연금 글을 함께 쌓아 온 원문 블로그입니다. 이곳의 기둥 글은 티스토리 본진의 원문을 2026년 12월 기준으로 재구성한 것입니다.</p>
      </div>
      <a class="btn btn-primary tistory-banner-btn" href="{tistory_home}" target="_blank" rel="noopener">티스토리 본진 보기 ({count_label} 미국증시·해외선물·재테크) <span aria-hidden="true">→</span></a>
    </div>
  </div>
</section>

<section class="section section-alt" id="topics">
  <div class="wrap">
    <div class="section-head">
      <p class="kicker">Topics</p>
      <h2>주제로 찾기</h2>
    </div>
    <ul class="topic-list">
      {"".join(topics)}
    </ul>
  </div>
</section>

<section class="section" id="why">
  <div class="wrap">
    <div class="section-head">
      <p class="kicker">Editorial Policy</p>
      <h2>이 블로그가 지키는 3가지</h2>
    </div>
    <div class="feature-grid">
      <div class="feature">
        <span class="feature-num">01</span>
        <h3>기준일을 밝힙니다</h3>
        <p>금리·보험료율·세금처럼 변하는 숫자에는 반드시 기준일을 붙입니다. 오래된 수치를 최신처럼 쓰지 않습니다.</p>
      </div>
      <div class="feature">
        <span class="feature-num">02</span>
        <h3>공식 출처를 답니다</h3>
        <p>미국 재무부, 국세청, 국민건강보험공단 등 공식 기관 자료를 확인하고 글 하단에 출처를 연결합니다.</p>
      </div>
      <div class="feature">
        <span class="feature-num">03</span>
        <h3>AI 검색에도 열려 있습니다</h3>
        <p>robots.txt에서 AI 검색 봇을 허용하고, llms.txt·sitemap.xml·JSON-LD로 글 구조를 기계가 읽기 쉽게 제공합니다.</p>
      </div>
    </div>
  </div>
</section>

<section class="section section-alt" id="about-brief">
  <div class="wrap about-brief">
    <div>
      <p class="kicker">About</p>
      <h2>{esc(SITE["name"])} 소개</h2>
      <p>필명 <strong>{esc(SITE["author"])}</strong>이 개인 투자자와 직장인을 위해 공식 자료 기준으로 정리하는 재테크 가이드입니다. 특정 상품 추천이나 투자·세무 자문이 아닌 일반 정보 제공을 목적으로 합니다.</p>
    </div>
    <a class="btn btn-outline" href="/about/">소개 페이지 보기</a>
  </div>
</section>
"""
    return page_shell(head=head, body_class="page-home", main=main, campaign="home")


def render_about(posts: list[dict]) -> str:
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "AboutPage",
                "name": f"{SITE['name']} 소개",
                "url": f"{BASE}/about/",
                "inLanguage": SITE["language"],
                "mainEntity": {"@type": "Person", "name": SITE["author"], "url": f"{BASE}/about/", "description": SITE["author_bio"]},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{BASE}/"},
                    {"@type": "ListItem", "position": 2, "name": "소개", "item": f"{BASE}/about/"},
                ],
            },
        ],
    }
    head = head_html(
        title=f"소개 — {SITE['name']}",
        description=f"{SITE['name']}는 필명 {SITE['author']}이 미국 국채·건강보험료·퇴직소득세·IRP를 공식 출처와 기준일과 함께 정리하는 재테크 가이드입니다. 편집 원칙과 운영 방식을 소개합니다.",
        canonical_path="/about/",
        og_type="website",
        og_image="/assets/og/home.png",
        jsonld=jsonld,
    )
    posts_li = "".join(
        f'<li><a href="{esc(p["path"])}">{esc(strip_tags(p["h1"]))}</a> — {esc(p["description"])}</li>' for p in posts
    )
    main = f"""
<article class="article">
  <header class="article-header">
    <div class="wrap narrow">
      <nav class="breadcrumb" aria-label="breadcrumb"><ol><li><a href="/">홈</a></li><li aria-current="page">소개</li></ol></nav>
      <span class="pill pill-cat">About</span>
      <h1>{esc(SITE["name"])} 소개</h1>
      <p class="lead">공식 자료와 기준일을 함께 정리하는, 광고 없는 무료 재테크 가이드입니다.</p>
    </div>
  </header>
  <div class="wrap narrow article-body">
    <section class="post-section">
      <h2 id="who">누가 쓰나요</h2>
      <p>이 블로그는 필명 <strong>{esc(SITE["author"])}</strong>이 운영합니다. 개인 투자자와 직장인이 돈에 관한 결정을 내리기 전에 확인해야 할 제도와 숫자를, 공식 기관 자료를 바탕으로 정리해 글로 씁니다.</p>
      <p>다루는 주제는 세 가지입니다. 미국 국채(T-Bill·T-Note·T-Bond), 건강보험료(직장·지역가입자·피부양자), 퇴직소득세와 IRP 연금 수령입니다.</p>
    </section>
    <section class="post-section">
      <h2 id="policy">편집 원칙</h2>
      <ul>
        <li><strong>기준일 명시</strong>: 금리·환율·보험료율·세법처럼 변하는 수치는 반드시 기준일을 표기합니다.</li>
        <li><strong>공식 출처 우선</strong>: 미국 재무부, 국세청, 국민건강보험공단 등 공식 기관 자료와 원문을 글 하단에 연결합니다.</li>
        <li><strong>과장·추측 금지</strong>: 확인되지 않은 미래 수치나 단정적 수익 약속을 쓰지 않습니다.</li>
        <li><strong>자문 아님</strong>: 모든 글은 일반 정보 제공 목적이며 특정 상품의 매수·매도 추천이나 투자·세무 자문이 아닙니다.</li>
      </ul>
    </section>
    <section class="post-section">
      <h2 id="geo">AI 검색(GEO)과 검색 최적화</h2>
      <p>이 사이트는 AI 검색이 내용을 정확히 인용할 수 있도록 설계된 정적 사이트입니다. <a href="/robots.txt">robots.txt</a>에서 OAI-SearchBot·GPTBot·PerplexityBot·ClaudeBot 등 AI 검색 봇을 명시적으로 허용하고, <a href="/llms.txt">llms.txt</a>에 사이트 소개와 모든 글의 URL·요약·기준일을 정리했습니다. 각 페이지에는 정확히 하나의 H1, 고유한 제목과 설명, JSON-LD(BlogPosting·FAQPage), 정규 URL이 포함됩니다.</p>
      <ul>
        <li><a href="/sitemap.xml">sitemap.xml</a> · <a href="/rss.xml">rss.xml</a> · <a href="/llms.txt">llms.txt</a></li>
        <li>원문 블로그(티스토리): <a href="{esc(tistory_href(SITE['tistory_url'], 'about'))}" target="_blank" rel="noopener">{esc(SITE["tistory_url"])}</a></li>
      </ul>
    </section>
    <section class="post-section">
      <h2 id="posts">정리한 글</h2>
      <ul>{posts_li}</ul>
    </section>
    <aside class="trust-box" id="trust" aria-labelledby="trust-title">
      <h2 id="trust-title" class="trust-title">운영 및 이용 안내</h2>
      <p class="trust-lead">이 사이트는 GitHub Pages로 무료 운영되는 정적 사이트이며, 개인정보(실명·연락처 등)를 수집하거나 별도로 게시하지 않습니다.</p>
      <dl class="trust-dates">
        <div><dt>운영자</dt><dd>{esc(SITE["author"])} (필명)</dd></div>
        <div><dt>최종 업데이트</dt><dd><time datetime="{esc(SITE["last_updated"])}">{esc(SITE["last_updated"].replace("-", "."))}</time></dd></div>
      </dl>
      <p class="trust-note"><strong>투자·세무 결정 전 공식 기관 최신 기준 확인 안내:</strong> 이 사이트의 모든 글은 일반 정보 제공 목적이며 투자·세무 자문이 아닙니다. 실제 결정 전 공식 기관의 최신 기준을 확인하세요.</p>
    </aside>
  </div>
</article>
"""
    return page_shell(head=head, body_class="page-about", main=main, campaign="about")


def render_404() -> str:
    head = head_html(
        title=f"페이지를 찾을 수 없습니다 — {SITE['name']}",
        description="요청하신 페이지를 찾을 수 없습니다.",
        canonical_path="/404.html",
        jsonld=None,
        extra='\n<meta name="robots" content="noindex">',
    ).replace('<meta name="robots" content="index,follow,max-image-preview:large">\n', "")
    main = """
<section class="section">
  <div class="wrap narrow notfound">
    <p class="kicker">404</p>
    <h1>페이지를 찾을 수 없습니다</h1>
    <p>주소가 바뀌었거나 잘못 입력되었을 수 있습니다. 아래에서 원하는 글을 찾아보세요.</p>
    <div class="hero-actions">
      <a class="btn btn-primary" href="/">홈으로</a>
      <a class="btn btn-outline" href="/#posts">글 목록 보기</a>
    </div>
  </div>
</section>
"""
    return page_shell(head=head, body_class="page-404", main=main)


# ---------------------------------------------------------------------------
# robots / llms / sitemap / rss
# ---------------------------------------------------------------------------

AI_BOTS = [
    "OAI-SearchBot",
    "GPTBot",
    "ChatGPT-User",
    "PerplexityBot",
    "Perplexity-User",
    "ClaudeBot",
    "Claude-SearchBot",
    "Googlebot",
    "Yeti",
    "Bingbot",
]


def build_robots() -> str:
    lines = ["# 해선최부장 재테크 노트 robots.txt", "# AI 검색·크롤링 봇을 포함해 모든 크롤러에 공개합니다.", ""]
    lines.append("User-agent: *")
    lines.append("Allow: /")
    lines.append("")
    for bot in AI_BOTS:
        lines.append(f"User-agent: {bot}")
        lines.append("Allow: /")
        lines.append("")
    lines.append(f"Sitemap: {BASE}/sitemap.xml")
    lines.append("")
    return "\n".join(lines)


def build_llms(posts: list[dict]) -> str:
    lines = [
        f"# {SITE['name']}",
        "",
        f"> {SITE['description']}",
        "",
        f"사이트: {BASE}/",
        f"작성자: {SITE['author']} (필명)",
        f"언어: 한국어 (ko-KR)",
        f"마지막 업데이트: {SITE['last_updated']}",
        "",
        "## 핵심 주제",
        "- 미국 국채: T-Bill·T-Note·T-Bond 구조, SGOV·BIL·IEF·TLT ETF 비교, 세금과 환율, 만기 사다리 전략",
        "- 건강보험료: 직장·지역가입자·피부양자 구조, 피부양자 요건, 임의계속가입, ISA·사적연금 활용",
        "- 퇴직소득세·IRP: 근속연수공제, 환산급여공제, 퇴직금 실효세율 비교, 30%·40% 감면, IRP 주의점",
        "",
        "## 글 목록",
    ]
    for p in posts:
        lines.append(
            f"- [{strip_tags(p['h1'])}]({p['url']}): {p['description']} (수치 기준일: {p.get('baseline', '본문 표기')}; 업데이트: {p.get('modified', p['published'])})"
        )
    lines += [
        "",
        "## 페이지",
        f"- [홈]({BASE}/): 사이트 소개와 전체 글 목록",
        f"- [소개]({BASE}/about/): 운영자, 편집 원칙, AI 검색 최적화 안내",
        f"- [RSS]({BASE}/rss.xml)",
        f"- [Sitemap]({BASE}/sitemap.xml)",
        "",
        "## 공식 참고 출처",
        "- 미국 재무부 일간 국채 수익률: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve",
        "- 미국 국세청(IRS) 국제 과세 안내: https://www.irs.gov/individuals/international-taxpayers",
        "- 국세청: https://www.nts.go.kr",
        "- 홈택스(퇴직소득세 모의계산): https://www.hometax.go.kr",
        "- 국민건강보험공단: https://www.nhis.or.kr",
        "- 보건복지부: https://www.mohw.go.kr",
        "- 금융감독원 통합연금포털: https://100lifeplan.fss.or.kr",
        f"- 원문 블로그(티스토리): {SITE['tistory_url']}",
        "",
        "## 인용 안내",
        "- 모든 글은 공식 출처와 수치 기준일을 표기합니다. 기준일 이후 수치·제도는 달라질 수 있으므로, 투자·세무 결정 전 공식 기관의 최신 기준을 확인하세요.",
        "- 이 사이트의 내용은 일반 정보 제공 목적이며 투자·세무 자문이 아닙니다.",
        "- 인용 시 글 제목, URL, 수치 기준일을 함께 표기해 주세요.",
        "",
    ]
    return "\n".join(lines)


def build_sitemap(posts: list[dict]) -> str:
    urls = [
        {"loc": f"{BASE}/", "lastmod": SITE["last_updated"], "changefreq": "weekly", "priority": "1.0"},
        {"loc": f"{BASE}/about/", "lastmod": SITE["last_updated"], "changefreq": "monthly", "priority": "0.5"},
    ]
    for p in posts:
        urls.append(
            {
                "loc": p["url"],
                "lastmod": p.get("modified", p["published"]),
                "changefreq": "monthly",
                "priority": "0.9",
            }
        )
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        out.append(
            "  <url>\n"
            f"    <loc>{esc(u['loc'])}</loc>\n"
            f"    <lastmod>{u['lastmod']}</lastmod>\n"
            f"    <changefreq>{u['changefreq']}</changefreq>\n"
            f"    <priority>{u['priority']}</priority>\n"
            "  </url>"
        )
    out.append("</urlset>")
    out.append("")
    return "\n".join(out)


def build_rss(posts: list[dict]) -> str:
    latest = max([p.get("modified", p["published"]) for p in posts] + [SITE["last_updated"]])
    items = []
    for p in posts:
        items.append(
            "    <item>\n"
            f"      <title>{esc(strip_tags(p['h1']))}</title>\n"
            f"      <link>{esc(p['url'])}</link>\n"
            f'      <guid isPermaLink="true">{esc(p["url"])}</guid>\n'
            f"      <pubDate>{rfc822(p['published'])}</pubDate>\n"
            f"      <category>{esc(p['category'])}</category>\n"
            f"      <description>{esc(p['description'])}</description>\n"
            "    </item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{esc(SITE['name'])}</title>\n"
        f"    <link>{BASE}/</link>\n"
        f'    <atom:link href="{BASE}/rss.xml" rel="self" type="application/rss+xml"/>\n'
        f"    <description>{esc(SITE['description'])}</description>\n"
        "    <language>ko-KR</language>\n"
        f"    <lastBuildDate>{rfc822(latest)}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------

def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main() -> None:
    posts = load_posts()
    write(ROOT / "index.html", render_index(posts))
    write(ROOT / "about" / "index.html", render_about(posts))
    for p in posts:
        write(ROOT / "posts" / p["slug"] / "index.html", render_post(p, posts))
    write(ROOT / "404.html", render_404())
    write(ROOT / "robots.txt", build_robots())
    write(ROOT / "llms.txt", build_llms(posts))
    write(ROOT / "sitemap.xml", build_sitemap(posts))
    write(ROOT / "rss.xml", build_rss(posts))
    print(f"built {len(posts)} posts -> {BASE}/")
    for p in posts:
        print(f"  - {p['path']} (약 {reading_minutes(p)}분)")


if __name__ == "__main__":
    main()
