#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
사이트 검증 스크립트 — 로컬 산출물 또는 배포된 라이브 URL을 점검합니다.
사용법:
  python3 tools/validate_site.py                 # 로컬 폴더 검증
  python3 tools/validate_site.py --live          # https://haesun-note.vercel.app 라이브 검증
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = json.loads((ROOT / "content" / "site.json").read_text(encoding="utf-8"))
BASE = SITE["base_url"].rstrip("/")
LIVE = "--live" in sys.argv

PAGES = [
    "/", "/about/",
    "/posts/us-treasury-guide/", "/posts/health-insurance-saving/", "/posts/retirement-tax-irp/",
    "/posts/isa-account-guide/", "/posts/national-pension-strategy/",
    "/posts/indemnity-insurance-generations/",
    "/posts/pension-savings-etf-portfolio/",
    "/posts/fund-vs-etf-guide/",
    "/posts/first-investing-guide/",
]

# 화면에 보이는 텍스트(및 aria-label·alt·title)에 남아 있으면 안 되는 내부 용어·마케팅 표현
BANNED_VISIBLE_TERMS = [
    "본진", "기둥", "필명", "AI 검색", "GEO", "SEO", "JSON-LD", "robots.txt", "llms.txt",
    "무료 정적", "정적 사이트", "송객", "재가공", "재구성", "보강", "원문 블로그", "원문 기준", "원문 게시",
    "기계가 읽기 쉽게", "구조화했습니다", "에디토리얼", "EDITORIAL POLICY", "Pillar", "Editorial",
]

# 개인정보가 화면에 노출되면 안 된다
PERSONAL_PATTERNS = [
    r"최아론", r"아론", r"choialon", r"010[-.\s]?\d{4}[-.\s]?\d{4}", r"[\w.+-]+@gmail\.com",
]


class VisibleText(HTMLParser):
    """<body> 안에서 실제로 보이는 텍스트와 이미지/링크 대체 텍스트를 모은다."""

    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_body = False
        self.skip = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.in_body = True
        if tag in self.SKIP:
            self.skip += 1
        if self.in_body and self.skip == 0:
            for k, v in attrs:
                if k in ("aria-label", "alt", "title", "placeholder") and v:
                    self.parts.append(v)

    def handle_endtag(self, tag):
        if tag == "body":
            self.in_body = False
        if tag in self.SKIP and self.skip > 0:
            self.skip -= 1

    def handle_data(self, data):
        if self.in_body and self.skip == 0:
            self.parts.append(data)

    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())


class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.h1 = 0
        self.h1_texts = []
        self._in_h1 = False
        self._buf = []
        self.title = ""
        self._in_title = False
        self.metas = []
        self.links = []
        self.scripts = []
        self._in_ld = False
        self._ld_buf = []
        self.ids = []
        self.canonical = None
        self.h2 = 0
        self.h3 = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h1":
            self.h1 += 1
            self._in_h1 = True
            self._buf = []
        elif tag == "h2":
            self.h2 += 1
        elif tag == "h3":
            self.h3 += 1
        elif tag == "title":
            self._in_title = True
            self.title = ""
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
            if a.get("rel") == "canonical":
                self.canonical = a.get("href")
        elif tag == "a":
            self.links.append(a)
        elif tag == "script":
            self._in_ld = a.get("type") == "application/ld+json"
            self._ld_buf = []
        if "id" in a:
            self.ids.append(a["id"])

    def handle_endtag(self, tag):
        if tag == "h1" and self._in_h1:
            self.h1_texts.append("".join(self._buf).strip())
            self._in_h1 = False
        elif tag == "title":
            self._in_title = False
        elif tag == "script" and self._in_ld:
            self.scripts.append("".join(self._ld_buf))
            self._in_ld = False

    def handle_data(self, data):
        if self._in_h1:
            self._buf.append(data)
        if self._in_title:
            self.title += data
        if self._in_ld:
            self._ld_buf.append(data)


def fetch(path: str) -> tuple[int, str]:
    if not LIVE:
        p = ROOT / path.lstrip("/")
        if path == "/" or path.endswith("/"):
            p = p / "index.html"
        if not p.exists():
            return 404, ""
        return 200, p.read_text(encoding="utf-8")
    url = BASE + path
    req = urllib.request.Request(url, headers={"User-Agent": "geo-blog-validator/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""


def local_target(href: str) -> Path | None:
    href = href.split("#")[0].split("?")[0]
    if not href:
        return None
    if href.startswith(BASE):
        href = href[len(BASE):] or "/"
    if href.startswith("http"):
        return None
    p = ROOT / href.lstrip("/")
    if href.endswith("/"):
        p = p / "index.html"
    return p


def main():
    errors: list[str] = []
    mode = "LIVE" if LIVE else "LOCAL"
    print(f"== 검증 모드: {mode} ({BASE if LIVE else ROOT}) ==")

    ok, robots = fetch("/robots.txt")
    print(f"[robots.txt] HTTP {ok}")
    if ok != 200:
        errors.append("robots.txt HTTP != 200")
    for bot in ["OAI-SearchBot", "GPTBot", "ChatGPT-User", "PerplexityBot", "Perplexity-User", "ClaudeBot", "Claude-SearchBot", "Googlebot", "Yeti", "Bingbot"]:
        if f"User-agent: {bot}" not in robots:
            errors.append(f"robots.txt 누락: {bot}")
    if "Allow: /" not in robots or f"Sitemap: {BASE}/sitemap.xml" not in robots:
        errors.append("robots.txt Allow/Sitemap 누락")
    if re.search(r"Disallow:\s*/\s*$", robots, re.M):
        errors.append("robots.txt 에 Disallow: / 존재")
    if "dkfhs1221.github.io" in robots:
        errors.append("robots.txt 에 옛 주소 잔여")

    ok, llms = fetch("/llms.txt")
    print(f"[llms.txt] HTTP {ok}, {len(llms)} chars")
    if ok != 200:
        errors.append("llms.txt HTTP != 200")
    for path in PAGES[2:]:
        if f"{BASE}{path}" not in llms:
            errors.append(f"llms.txt 에 URL 누락: {path}")
    if "기준일" not in llms:
        errors.append("llms.txt 에 기준일 언급 없음")
    if "dkfhs1221.github.io" in llms or f"{BASE}/" not in llms:
        errors.append("llms.txt 주소 불일치")

    ok, sitemap = fetch("/sitemap.xml")
    print(f"[sitemap.xml] HTTP {ok}")
    if ok != 200:
        errors.append("sitemap.xml HTTP != 200")
    else:
        if "dkfhs1221.github.io" in sitemap:
            errors.append("sitemap.xml 에 옛 주소 잔여")
        root = ET.fromstring(sitemap)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [u.findtext("s:loc", namespaces=ns) for u in root.findall("s:url", ns)]
        for path in PAGES:
            url = f"{BASE}{path}"
            if url not in locs:
                errors.append(f"sitemap.xml URL 누락: {url}")
        for u in root.findall("s:url", ns):
            if not u.findtext("s:lastmod", namespaces=ns):
                errors.append("sitemap.xml lastmod 누락")
        for loc in locs:
            if loc and not loc.startswith(BASE):
                errors.append(f"sitemap.xml 주소 불일치: {loc}")
        if len(locs) != len(PAGES):
            errors.append(f"sitemap.xml URL 수 {len(locs)} != {len(PAGES)}")
        print(f"  sitemap urls: {len(locs)}")

    ok, rss = fetch("/rss.xml")
    print(f"[rss.xml] HTTP {ok}")
    if ok != 200:
        errors.append("rss.xml HTTP != 200")
    else:
        if "dkfhs1221.github.io" in rss or f"{BASE}/" not in rss:
            errors.append("rss.xml 주소 불일치")
        rroot = ET.fromstring(rss)
        items = rroot.findall("./channel/item")
        print(f"  rss items: {len(items)}")
        if len(items) != len(PAGES) - 2:
            errors.append(f"rss item 수 {len(items)} != {len(PAGES) - 2}")

    titles = {}
    for path in PAGES:
        ok, html_text = fetch(path)
        tag = f"[{path}] HTTP {ok}"
        if ok != 200:
            print(tag)
            errors.append(f"{path} HTTP {ok}")
            continue
        c = Collector()
        c.feed(html_text)
        desc = next((m.get("content", "") for m in c.metas if m.get("name") == "description"), "")
        og_title = next((m.get("content", "") for m in c.metas if m.get("property") == "og:title"), "")
        og_desc = next((m.get("content", "") for m in c.metas if m.get("property") == "og:description"), "")
        og_url = next((m.get("content", "") for m in c.metas if m.get("property") == "og:url"), "")
        og_img = next((m.get("content", "") for m in c.metas if m.get("property") == "og:image"), "")
        print(tag, f"h1={c.h1} h2={c.h2} h3={c.h3} jsonld={len(c.scripts)} title={c.title[:46]!r}")
        if c.h1 != 1:
            errors.append(f"{path} h1 개수 {c.h1} != 1")
        if not c.title.strip():
            errors.append(f"{path} title 없음")
        if c.title in titles:
            errors.append(f"{path} title 중복: {c.title}")
        titles[c.title] = path
        if len(desc) < 50:
            errors.append(f"{path} description 부족({len(desc)})")
        if not og_title or not og_desc or not og_url or not og_img:
            errors.append(f"{path} OG 태그 누락")
        expected_canonical = f"{BASE}{path}"
        if c.canonical != expected_canonical:
            errors.append(f"{path} canonical '{c.canonical}' != '{expected_canonical}'")
        if og_url != expected_canonical:
            errors.append(f"{path} og:url 불일치")
        if og_img and not (og_img.startswith(BASE) and og_img.endswith(".png")):
            errors.append(f"{path} og:image 이상: {og_img}")
        # 검색엔진 소유권 인증 메타 태그 (site.json 값이 있을 때만, 값과 정확히 일치해야 함)
        for key, name in (
            ("google_site_verification", "google-site-verification"),
            ("naver_site_verification", "naver-site-verification"),
        ):
            expect = str(SITE.get(key, "") or "").strip()
            got = next((m.get("content", "") for m in c.metas if m.get("name") == name), None)
            if expect:
                if got != expect:
                    errors.append(f"{path} {name} 메타 태그 불일치: {got!r}")
            elif got is not None:
                errors.append(f"{path} {name} 메타 태그가 빈 값으로 출력됨")
        if path == "/":
            post_cards = html_text.count('class="card post-card"')
            if post_cards != len(PAGES) - 2:
                errors.append(f"/ 주요 글 카드 수 {post_cards} != {len(PAGES) - 2}")
        # JSON-LD
        if path != "/" and len(c.scripts) == 0:
            errors.append(f"{path} JSON-LD 없음")
        for s in c.scripts:
            try:
                data = json.loads(s)
            except Exception as ex:
                errors.append(f"{path} JSON-LD 파싱 실패: {ex}")
                continue
            types = []
            if "@graph" in data:
                types = [n.get("@type") for n in data["@graph"]]
            else:
                types = [data.get("@type")]
            print("    jsonld types:", types)
            if path.startswith("/posts/"):
                for need in ("BlogPosting", "FAQPage", "BreadcrumbList"):
                    if need not in types:
                        errors.append(f"{path} JSON-LD {need} 누락")
            if path == "/" and "WebSite" not in types:
                errors.append("/ JSON-LD WebSite 누락")
        # 티스토리 관련 글 박스 & UTM 추적
        if path.startswith("/posts/"):
            if html_text.count('class="funnel-box') < 2:
                errors.append(f"{path} 티스토리 관련 글 박스(중간·하단) 누락")
            if html_text.count("관련 글 더 보기") < 2:
                errors.append(f"{path} 관련 글 박스 제목 누락")
        if path == "/":
            if "티스토리 블로그 보기" not in html_text:
                errors.append("/ 히어로 티스토리 버튼 누락")
            if "티스토리에서 전체 글 보기" not in html_text:
                errors.append("/ 티스토리 배너 버튼 누락")
        # 화면에 보이는 텍스트에 내부 용어·개인정보가 없는지 검사
        vt = VisibleText()
        vt.feed(html_text)
        visible = vt.text()
        for term in BANNED_VISIBLE_TERMS:
            if term in visible:
                errors.append(f"{path} 화면에 금지 용어 노출: {term!r}")
        for pat in PERSONAL_PATTERNS:
            if re.search(pat, visible):
                errors.append(f"{path} 화면에 개인정보 의심 패턴: {pat}")
        if re.search(r"@gmail\.com|최아론|choialon", html_text):
            errors.append(f"{path} HTML 에 개인정보 의심 문자열")
        if "dkfhs1221.github.io" in html_text:
            errors.append(f"{path} HTML 에 옛 주소 잔여")
        campaign = "home" if path == "/" else ("about" if path == "/about/" else path.strip("/").split("/")[-1])
        tistory_links = [l for l in c.links if l.get("href") and "future-economicfreedom.tistory.com" in l["href"]]
        if not tistory_links:
            errors.append(f"{path} 티스토리 송객 링크 없음")
        for l in tistory_links:
            thref = l["href"]
            for need in ("utm_source=geo_blog", "utm_medium=referral", f"utm_campaign={campaign}"):
                if need not in thref:
                    errors.append(f"{path} 티스토리 링크 UTM 누락({need}): {thref}")
            if l.get("rel") != "noopener":
                errors.append(f"{path} 티스토리 링크 rel=noopener 누락: {thref}")
        # 내부 링크 & 앵커
        for l in c.links:
            href = l.get("href")
            if not href:
                continue
            for label in ("stylesheet", "icon", "canonical", "alternate"):
                pass
            if l.get("rel") in ("canonical", "alternate", "icon", "preconnect", "stylesheet"):
                continue
            if href.startswith("https://cdn.jsdelivr.net") or href.startswith("http://") or href.startswith("mailto:"):
                continue
            if href.startswith(BASE):
                target = local_target(href)
            elif href.startswith("http"):
                continue
            elif href.startswith("#"):
                if href[1:] and href[1:] not in c.ids:
                    errors.append(f"{path} 앵커 없음: {href}")
                continue
            else:
                target = local_target(href)
            if target is not None:
                frag = href.split("#")[1] if "#" in href else ""
                path_part = href.split("#")[0]
                same_page = path_part in ("", path)
                if frag and same_page and frag not in c.ids:
                    errors.append(f"{path} 같은 페이지 앵커 없음: {href}")
                if LIVE:
                    tpath = "/" + str(target.relative_to(ROOT)).replace("\\", "/")
                    if tpath.endswith("/index.html"):
                        tpath = tpath[: -len("index.html")]
                    st, _ = fetch(tpath)
                    if st != 200:
                        errors.append(f"{path} 내부 링크 HTTP {st}: {href}")
                elif not target.exists():
                    # fragment-only anchors within other pages are not checked strictly
                    if "#" not in href:
                        errors.append(f"{path} 내부 링크 파일 없음: {href} -> {target}")
        # og:image 존재
        if og_img.startswith(BASE):
            img_path = og_img[len(BASE):]
            if not LIVE:
                if not (ROOT / img_path.lstrip("/")).exists():
                    errors.append(f"{path} og:image 파일 없음: {img_path}")
        # 404 check
    ok404, _ = fetch("/404.html")
    print(f"[404.html] HTTP {ok404}")
    if ok404 != 200:
        errors.append("404.html 없음")

    print()
    if errors:
        print(f"FAIL: {len(errors)} issues")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("PASS: 모든 검증 항목 통과")


if __name__ == "__main__":
    main()
