#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从和风天气 QWeather Icons(开源,SVG 单色 currentColor)生成墨水屏用黑白 PNG。

图标许可:代码 MIT,图标 CC BY 4.0(https://github.com/qwd/Icons)
数据源仍是 Open-Meteo 的 WMO weather_code,此处只借用图标造型,不需要和风 API key。
运行: python make_icons.py   -> 生成 icons/<编号>.png
"""
import math
import re
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "icons"
CDN = "https://cdn.jsdelivr.net/npm/qweather-icons@latest/icons/{}.svg"

# WMO 天气码 -> 和风图标编号(白天/夜间)会用到的全部图标
CODES = [100, 150, 101, 151, 103, 153, 104,
         501, 309, 313,
         305, 306, 307, 300, 301, 302, 304,
         400, 401, 402, 407, 404,
         999]


# 界面通用图标(同样渲染为黑白 PNG)
EXTRA_ICONS = {
    "settings": "https://api.iconify.design/mdi/cog.svg?color=%23000000",
}


def make_rotate_icon() -> None:
    """本地绘制大时钟页的旋转按钮图标(不依赖网络),白底 + 黑色顺时针箭头。"""
    im = Image.new("RGB", (64, 64), "white")
    d = ImageDraw.Draw(im)
    black = (0, 0, 0)
    d.arc((8, 8, 56, 56), 25, 300, fill=black, width=6)
    a = math.radians(300)
    x, y = 32 + 24 * math.cos(a), 32 + 24 * math.sin(a)
    tx, ty = -math.sin(a), math.cos(a)      # 顺时针切线
    nx, ny = -ty, tx
    d.polygon([(x + tx * 12, y + ty * 12),
               (x - tx * 4 + nx * 9, y - ty * 4 + ny * 9),
               (x - tx * 4 - nx * 9, y - ty * 4 - ny * 9)], fill=black)
    im.save(OUT / "rotate.png")


def fetch_url(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-panel/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8")


def fetch_svg(code: int) -> str:
    return fetch_url(CDN.format(code))


def main():
    OUT.mkdir(exist_ok=True)
    make_rotate_icon()
    ok, fail = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 160, "height": 160},
                                device_scale_factor=1)
        for code in CODES:
            try:
                svg = fetch_svg(code)
            except Exception as e:
                fail.append((code, str(e)))
                continue
            svg = svg.replace("currentColor", "#000000")
            svg = re.sub(r'width="[^"]*"', 'width="144"', svg, count=1)
            svg = re.sub(r'height="[^"]*"', 'height="144"', svg, count=1)
            html = (
                '<html><head><meta charset="utf-8"><style>'
                'html,body{margin:0;padding:0;background:#fff;}'
                '#i{width:160px;height:160px;display:flex;'
                'align-items:center;justify-content:center;}'
                '</style></head><body><div id="i">' + svg +
                '</div></body></html>'
            )
            page.set_content(html)
            page.locator("#i").screenshot(path=str(OUT / f"{code}.png"))
            ok.append(code)
        for name, url in EXTRA_ICONS.items():
            try:
                svg = fetch_url(url)
                svg = re.sub(r'width="[^"]*"', 'width="40"', svg, count=1)
                svg = re.sub(r'height="[^"]*"', 'height="40"', svg, count=1)
                html = (
                    '<html><head><meta charset="utf-8"><style>'
                    'html,body{margin:0;padding:0;background:#fff;}'
                    '#i{width:48px;height:48px;display:flex;'
                    'align-items:center;justify-content:center;}'
                    '</style></head><body><div id="i">' + svg +
                    '</div></body></html>'
                )
                page.set_content(html)
                page.locator("#i").screenshot(path=str(OUT / (name + ".png")))
                ok.append(name)
            except Exception as e:
                fail.append((name, str(e)))
        browser.close()
    print("OK   (%d):" % len(ok), " ".join(map(str, ok)))
    if fail:
        print("FAIL (%d):" % len(fail), fail)
    print("output:", OUT)


if __name__ == "__main__":
    main()
