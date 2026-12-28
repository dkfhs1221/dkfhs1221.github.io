#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Open Graph 이미지(1200x630) 생성 스크립트 — 한 번만 실행해 assets/og/*.png 를 만듭니다.
사용법: python3 tools/make_og.py
필요: Pillow, 한글 폰트(Noto Sans CJK KR 권장). 폰트가 없으면 실행하지 않아도 됩니다.
결과물(assets/og/*.png)은 저장소에 커밋되어 있으므로 build.py 는 이미지를 다시 만들지 않습니다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build as site_build  # noqa: E402
SITE = json.loads((ROOT / "content" / "site.json").read_text(encoding="utf-8"))
OUT = ROOT / "assets" / "og"

FONT_CANDIDATES = [
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "C:/Windows/Fonts/malgun.ttf",
]

W, H = 1200, 630


def find_font() -> str:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return p
    raise SystemExit("한글 폰트를 찾지 못했습니다. FONT_CANDIDATES에 경로를 추가하세요.")


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if draw.textlength(cur + ch, font=font) <= max_width:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def make(kind: str, output_name: str, title: str, category: str, footer: str, font_path: str) -> None:
    img = Image.new("RGB", (W, H), (15, 23, 42))
    d = ImageDraw.Draw(img)
    # 네이비 그라데이션
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=lerp((15, 23, 42), (26, 38, 62), t))
    # 에메랄드 글로우 (오른쪽 위)
    glow = Image.new("RGB", (W, H), (15, 23, 42))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W - 420, -260, W + 160, 320], fill=(8, 74, 58))
    img = Image.blend(img, glow, 0.55)
    d = ImageDraw.Draw(img)
    # 은은한 격자
    for x in range(0, W, 56):
        d.line([(x, 0), (x, H)], fill=(20, 30, 50), width=1)
    for y in range(0, H, 56):
        d.line([(0, y), (W, y)], fill=(20, 30, 50), width=1)

    # 왼쪽 에메랄드 바
    d.rectangle([0, 0, 14, H], fill=(5, 150, 105))
    # 브랜드 마크 + 이름
    d.rounded_rectangle([64, 54, 112, 102], radius=11, fill=(15, 23, 42), outline=(52, 211, 153), width=2)
    d.rectangle([74, 82, 79, 92], fill=(52, 211, 153))
    d.rectangle([83, 74, 88, 92], fill=(16, 185, 129))
    d.rectangle([92, 64, 97, 92], fill=(5, 150, 105))
    brand = ImageFont.truetype(font_path, 26)
    d.text((126, 62), f"{SITE['short_name']} 재테크 노트", font=brand, fill=(241, 245, 249))
    domain = SITE["base_url"].split("://", 1)[-1].rstrip("/")
    d.text((W - 64 - d.textlength(domain, font=ImageFont.truetype(font_path, 20)), 66), domain, font=ImageFont.truetype(font_path, 20), fill=(100, 116, 139))

    # 카테고리 칩
    chip_font = ImageFont.truetype(font_path, 24)
    chip = category
    cw = d.textlength(chip, font=chip_font) + 36
    d.rounded_rectangle([64, 150, 64 + cw, 196], radius=23, fill=(6, 78, 59), outline=(52, 211, 153), width=1)
    d.text((82, 158), chip, font=chip_font, fill=(110, 231, 183))

    # 제목
    title_font_size = 62 if kind == "post" else 66
    tf = ImageFont.truetype(font_path, title_font_size)
    lines = wrap(d, title, tf, W - 128)
    y = 236
    for line in lines[:3]:
        d.text((64, y), line, font=tf, fill=(255, 255, 255), stroke_width=1, stroke_fill=(255, 255, 255))
        y += int(title_font_size * 1.38)

    # 하단 구분선 + 푸터
    d.line([(64, H - 104), (W - 64, H - 104)], fill=(51, 65, 85), width=2)
    ff = ImageFont.truetype(font_path, 24)
    d.text((64, H - 78), footer, font=ff, fill=(148, 163, 184))
    d.text((W - 64 - d.textlength("공식 출처 · 기준일 표기", font=ff), H - 78), "공식 출처 · 기준일 표기", font=ff, fill=(110, 231, 183))

    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / output_name, optimize=True)
    print("saved", OUT / output_name)


def main() -> None:
    font_path = find_font()
    # 인자를 주면 해당 slug(또는 "home")만 생성한다. 인자가 없으면 전체 생성.
    wanted = set(sys.argv[1:])
    if not wanted or "home" in wanted:
        # 홈
        make(
            "home",
            "home.png",
            "돈과 세금을 공식 기준으로 정리하는 재테크 노트",
            "재테크 가이드",
            "미국 국채 · 건강보험료 · 실손보험 · ISA · 연금저축 ETF · 국민연금 · 퇴직소득세·IRP",
            font_path,
        )
    for p in sorted((ROOT / "content" / "posts").glob("*.json")):
        post = json.loads(p.read_text(encoding="utf-8"))
        if wanted and post["slug"] not in wanted and Path(post["og_image"]).stem not in wanted:
            continue
        title = post["h1"].replace("&", "&")
        make(
            "post",
            Path(post["og_image"]).name,
            title,
            post["category"],
            f"{post['published'].replace('-', '.')} · 약 {site_build.reading_minutes(post)}분 읽기",
            font_path,
        )


if __name__ == "__main__":
    main()
