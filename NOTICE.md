# 第三方资源与署名

本项目自身代码为 MIT（见 [LICENSE](LICENSE)）。以下第三方资源有各自的许可条款，重新分发时请一并保留本文件。

## 天气数据

**Open-Meteo** — <https://open-meteo.com/> · <https://open-meteo.com/en/terms>
数据按 **CC BY 4.0** 提供。本项目通过 `forecast` 与 `geocoding` 两个免费接口获取天气与经纬度，不需要 API key。若在公开页面展示数据，请保留对 Open-Meteo 的署名。

## 天气图标

**QWeather Icons（和风天气图标）** — <https://github.com/qwd/Icons>
仓库代码为 MIT，**图标资源为 CC BY 4.0**。

`icons/*.png` 是由该项目 SVG 图标经 `make_icons.py` **改编**而成：把 `currentColor` 替换为纯黑、栅格化为黑白 PNG，并加入了昼夜两套编号。数据源仍是 Open-Meteo 的 WMO `weather_code`，此处只借用图标造型，**不调用和风的天气 API，也不需要它的 key**。

`icons/settings.png` 来自 **Material Design Icons** `mdi/cog`（<https://iconify.design/>，Apache-2.0），同样转换为黑白 PNG。

## 字体

| 字体 | 用途 | 许可 | 来源 |
|---|---|---|---|
| Orbitron Bold | 「科技」时钟样式 | SIL Open Font License 1.1 | <https://fonts.google.com/specimen/Orbitron> |
| DSEG7 Classic Bold | 「数码管」时钟样式 | 作者自有免费许可（个人 / 商业可用，禁止单独出售字体文件，再分发请遵循原条款） | <https://github.com/keshikan/DSEG> |

`fonts/` 中只包含运行时需要的两个 TTF。若权利人对再分发有其它要求，请提 Issue，我们会改为按需下载。

图片屏模式（`panel_render.py`）渲染中文时会使用宿主机系统字体（Windows 微软雅黑 / macOS 苹方 / Linux Noto CJK / DroidSansFallback），**这些字体不随本仓库分发**。

## Python 依赖

`fastapi`（MIT）、`uvicorn`（BSD-3-Clause）、`Pillow`（HPND）、`lunar-python`（MIT）。
`make_icons.py` 额外需要 `playwright`（Apache-2.0），仅离线生成图标时使用，服务运行不依赖它。

---

如果你在项目中使用了这些资源，请按其原始许可保留署名与许可文本。
