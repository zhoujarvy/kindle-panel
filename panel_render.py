#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日历 + 天气 面板渲染器 (Kindle KPW1 758x1024 单色)
输出适合墨水屏的高对比黑白 PNG。
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 758, 1024
WHITE, BLACK, GRAY = 255, 0, 140

# ---- 字体(优先 Windows 中文字体) ----
_FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",  # 飞牛/Debian NAS
]

# WMO 天气代码 -> 中文描述 + 简单图标类型
WEATHER_MAP = {
    0: ("晴", "sun"),
    1: ("多云", "partly"), 2: ("多云", "partly"), 3: ("阴", "cloud"),
    45: ("雾", "fog"), 48: ("雾凇", "fog"),
    51: ("毛毛雨", "rain"), 53: ("毛毛雨", "rain"), 55: ("毛毛雨", "rain"),
    56: ("冻雨", "rain"), 57: ("冻雨", "rain"),
    61: ("小雨", "rain"), 63: ("中雨", "rain"), 65: ("大雨", "rain"),
    66: ("冻雨", "rain"), 67: ("冻雨", "rain"),
    71: ("小雪", "snow"), 73: ("中雪", "snow"), 75: ("大雪", "snow"), 77: ("雪粒", "snow"),
    80: ("阵雨", "rain"), 81: ("阵雨", "rain"), 82: ("强阵雨", "rain"),
    85: ("阵雪", "snow"), 86: ("阵雪", "snow"),
    95: ("雷阵雨", "storm"), 96: ("雷暴", "storm"), 99: ("雷暴", "storm"),
}

WEEKDAY_CN = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for p in _FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size, index=1 if (bold and p.lower().endswith(".ttc")) else 0)
            except Exception:
                continue
    return ImageFont.load_default()


def center_text(d, y, text, fnt, fill=BLACK, width=WIDTH):
    bbox = d.textbbox((0, 0), text, font=fnt)
    tw = bbox[2] - bbox[0]
    d.text(((width - tw) // 2, y), text, font=fnt, fill=fill)


def draw_sun(d, cx, cy, r):
    d.ellipse([cx-r, cy-r, cx+r, cy+r], outline=BLACK, width=6)
    import math
    for i in range(8):
        a = i * math.pi / 4
        x1, y1 = cx + int(math.cos(a)*(r+10)), cy + int(math.sin(a)*(r+10))
        x2, y2 = cx + int(math.cos(a)*(r+26)), cy + int(math.sin(a)*(r+26))
        d.line([x1, y1, x2, y2], fill=BLACK, width=6)


def draw_cloud(d, cx, cy, scale=1.0):
    s = scale
    d.ellipse([cx-70*s, cy-20*s, cx+10*s, cy+45*s], outline=BLACK, width=5)
    d.ellipse([cx-20*s, cy-50*s, cx+70*s, cy+45*s], outline=BLACK, width=5)
    d.rectangle([cx-70*s, cy+5*s, cx+70*s, cy+45*s], outline=BLACK, width=5)


def draw_weather_icon(d, kind, cx, cy):
    if kind == "sun":
        draw_sun(d, cx, cy, 46)
    elif kind == "partly":
        draw_sun(d, cx-40, cy-20, 32)
        draw_cloud(d, cx+20, cy+15, 0.8)
    elif kind == "cloud":
        draw_cloud(d, cx, cy, 1.1)
    elif kind == "rain":
        draw_cloud(d, cx, cy-15, 1.0)
        for dx in (-35, 0, 35):
            d.line([cx+dx, cy+40, cx+dx-8, cy+75], fill=BLACK, width=5)
    elif kind == "snow":
        draw_cloud(d, cx, cy-15, 1.0)
        for dx in (-35, 0, 35):
            d.line([cx+dx-8, cy+55, cx+dx+8, cy+55], fill=BLACK, width=4)
            d.line([cx+dx, cy+47, cx+dx, cy+63], fill=BLACK, width=4)
    elif kind == "storm":
        draw_cloud(d, cx, cy-15, 1.0)
        d.line([cx+10, cy+35, cx-10, cy+60, cx+8, cy+60, cx-12, cy+88], fill=BLACK, width=5)
    elif kind == "fog":
        for dy in (-15, 5, 25):
            d.line([cx-60, cy+dy, cx+60, cy+dy], fill=BLACK, width=5)


def render_panel(weather: dict | None = None, now: datetime | None = None,
                 title_note: str = "") -> Image.Image:
    """渲染完整面板。weather 来自 Open-Meteo,可为 None。"""
    now = now or datetime.now()
    img = Image.new("L", (WIDTH, HEIGHT), WHITE)
    d = ImageDraw.Draw(img)

    # ===== 顶部:日期大字 =====
    f_small = _font(30)
    f_week = _font(40, bold=True)
    f_day = _font(230, bold=True)
    f_month = _font(46, bold=True)

    d.text((40, 28), f"{now.year}年{now.month:02d}月", font=f_month, fill=BLACK)
    d.text((WIDTH-40, 34), WEEKDAY_CN[now.weekday()], font=f_week, fill=BLACK, anchor="ra")

    # 巨大日期数字
    day_str = f"{now.day:02d}"
    bbox = d.textbbox((0, 0), day_str, font=f_day)
    dw = bbox[2] - bbox[0]
    d.text(((WIDTH-dw)//2, 95), day_str, font=f_day, fill=BLACK)

    # 时间(时:分)
    f_time = _font(52, bold=True)
    center_text(d, 355, now.strftime("%H:%M"), f_time)

    d.line([(40, 435), (WIDTH-40, 435)], fill=BLACK, width=4)

    # ===== 天气区 =====
    f_sec = _font(32)
    d.text((40, 465), "今日天气", font=f_sec, fill=BLACK)

    if weather:
        loc = weather.get("location", "")
        temp = weather.get("temp")
        tmax = weather.get("tmax")
        tmin = weather.get("tmin")
        code = weather.get("code", 0)
        desc, icon = WEATHER_MAP.get(code, ("未知", "cloud"))

        if loc:
            d.text((WIDTH-40, 470), loc, font=f_small, fill=GRAY, anchor="ra")

        # 天气图标(左)
        draw_weather_icon(d, icon, 150, 610)

        # 温度(右)
        f_temp = _font(150, bold=True)
        temp_str = f"{int(round(temp))}°" if temp is not None else "--°"
        d.text((300, 545), temp_str, font=f_temp, fill=BLACK)

        f_desc = _font(44, bold=True)
        d.text((310, 700), desc, font=f_desc, fill=BLACK)

        f_range = _font(38)
        if tmax is not None and tmin is not None:
            rng = f"最高 {int(round(tmax))}°   最低 {int(round(tmin))}°"
            d.text((310, 760), rng, font=f_range, fill=BLACK)
    else:
        f_na = _font(44)
        center_text(d, 600, "天气数据不可用", f_na, fill=GRAY)

    d.line([(40, 850), (WIDTH-40, 850)], fill=BLACK, width=4)

    # ===== 底部备注/状态 =====
    f_note = _font(30)
    if title_note:
        # 自动换行(简单按字符切)
        max_chars = 22
        y = 880
        for i in range(0, len(title_note), max_chars):
            d.text((40, y), title_note[i:i+max_chars], font=f_note, fill=BLACK)
            y += 42
    else:
        d.text((40, 885), "日历 · 天气", font=f_note, fill=GRAY)

    # 更新时间戳
    d.text((WIDTH-40, HEIGHT-50), now.strftime("%m-%d %H:%M"), font=f_small, fill=GRAY, anchor="ra")

    return img


if __name__ == "__main__":
    import sys
    w = None
    if len(sys.argv) > 1:
        import json
        w = json.loads(sys.argv[1])
    img = render_panel(w)
    out = Path(__file__).parent / "preview.png"
    img.save(out)
    print("saved", out, img.size)
