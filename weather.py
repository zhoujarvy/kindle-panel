#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""天气抓取:Open-Meteo(免费、无需 key、国内可直连)"""
from __future__ import annotations

import urllib.parse
import urllib.request

API = "https://api.open-meteo.com/v1/forecast"
GEO_API = "https://geocoding-api.open-meteo.com/v1/search"


def geocode(name: str) -> dict | None:
    """城市名 -> 经纬度。Open-Meteo Geocoding,免费无需 key,支持中英文。"""
    name = (name or "").strip()
    if not name:
        return None
    params = {"name": name, "count": 1, "language": "zh", "format": "json"}
    url = GEO_API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-panel/1.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        data = __import__("json").loads(r.read().decode("utf-8"))
    rows = data.get("results") or []
    if not rows:
        return None
    hit = rows[0]
    return {
        "city": hit.get("name") or name,
        "latitude": hit.get("latitude"),
        "longitude": hit.get("longitude"),
        "country": hit.get("country", ""),
        "admin1": hit.get("admin1", ""),
    }


# 常用城市预设(名称 -> 经纬度)
CITIES = {
    "北京": (39.9042, 116.4074),
    "上海": (31.2304, 121.4737),
    "广州": (23.1291, 113.2644),
    "深圳": (22.5431, 114.0579),
    "杭州": (30.2741, 120.1551),
    "成都": (30.5728, 104.0668),
    "武汉": (30.5928, 114.3055),
    "西安": (34.3416, 108.9398),
    "南京": (32.0603, 118.7969),
    "重庆": (29.5630, 106.5516),
    "香港": (22.3193, 114.1694),
    "台北": (25.0330, 121.5654),
}


def _first(seq, key, default=None):
    v = seq.get(key)
    if isinstance(v, list) and v:
        return v[0]
    return default


def fetch(lat: float, lon: float, location: str = "") -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": ("temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "precipitation,weather_code,wind_speed_10m,is_day"),
        "daily": ("temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                  "weather_code,sunrise,sunset,uv_index_max"),
        "timezone": "Asia/Shanghai",
        "forecast_days": "7",
    }
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-panel/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = __import__("json").loads(r.read().decode("utf-8"))

    cur = data.get("current", {})
    day = data.get("daily", {})
    times = day.get("time") or []
    codes = day.get("weather_code") or []
    tmaxs = day.get("temperature_2m_max") or []
    tmins = day.get("temperature_2m_min") or []
    pops = day.get("precipitation_probability_max") or []
    forecast = []
    for i in range(min(7, len(times))):
        forecast.append({
            "date": times[i],
            "code": codes[i] if i < len(codes) else 0,
            "tmax": tmaxs[i] if i < len(tmaxs) else None,
            "tmin": tmins[i] if i < len(tmins) else None,
            "pop": pops[i] if i < len(pops) else None,
        })
    return {
        "location": location,
        "temp": cur.get("temperature_2m"),
        "code": cur.get("weather_code", cur.get("code", 0)),
        "tmax": _first(day, "temperature_2m_max"),
        "tmin": _first(day, "temperature_2m_min"),
        "humidity": cur.get("relative_humidity_2m"),
        "feels": cur.get("apparent_temperature"),
        "precip": cur.get("precipitation"),
        "wind": cur.get("wind_speed_10m"),
        "is_day": cur.get("is_day"),
        "pop": _first(day, "precipitation_probability_max"),
        "daycode": _first(day, "weather_code"),
        "sunrise": _first(day, "sunrise"),
        "sunset": _first(day, "sunset"),
        "uv": _first(day, "uv_index_max"),
        "time": cur.get("time", ""),
        "forecast": forecast,
    }
