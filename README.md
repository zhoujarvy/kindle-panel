# Kindle Panel

把吃灰的旧 Kindle 变成一块常驻的墨水屏信息屏：日期、时钟、农历、天气、7 日预报、网格月历。

专为 **Kindle Paperwhite 第一代（KPW1，固件 5.3.9）** 设计，但任何能打开局域网网页的老设备都能用。服务端是一台普通电脑或 NAS，Kindle 只负责显示网页 —— 不需要在 Kindle 上跑任何程序，也不需要越狱。

![效果预览](docs/screenshot.png)

> 上图为 758 × 900 实际可视区域的渲染结果（Playwright 截图）：上半区日期 / 大时钟 / 当天天气，下半区月历。

点主界面时间区域还能进入**大时钟页**，只留日期和时间，方便远距离观看：

![大时钟页](docs/clock-big.png)

---

## 为什么做这个

KPW1 自带的「实验性浏览器」是很老的 WebKit：不支持 ES6、Flex/Grid 布局不可靠、`fetch` 没有、证书链过期、很多现代网页直接白屏。常见的「把旧 Kindle 做成日历」方案要靠越狱 + KUAL + KOReader + 定时 `eips` 刷图片，折腾且无法交互。

本项目的做法是**把复杂度全部放在服务端**：

- 服务端算好农历、月历、天气，输出**纯静态 HTML + 表格布局**，老 WebKit 能直接渲染；
- 交互只用最原始的手段：`<a>` 链接、GET 表单、302 跳转、`meta refresh`；
- 时钟用一段 ES3 风格的 JS 走秒，跨天才整页重载；
- 天气是独立 `iframe`，只刷新天气，不影响时钟和月历。

于是 Kindle 上得到的是一个**可以点击设置、改城市、换字体**的信息屏，而不是一张死图。

## 功能

| | |
|---|---|
| 日期时间 | 公历日期 + 星期 + 农历，大字号时钟走秒，跨天自动更新月历和农历 |
| 大时钟页 | 点主界面时间区域进入，只显示日期与时间；日期放大并上移、与时间拉开间距，时间字号按屏幕宽度放大到约 286 px；右上角旋转图标可切换 90° 横屏（约 342 px），点时间返回 |
| 时钟字体 | 5 种样式（粗黑 / 科技 / 数码管 / 衬线经典 / 细体宽距），设置页点击即时预览并应用 |
| 当天天气 | 黑白天气图标 + 大号温度 + 城市 / 天气描述两行文字，右侧 4 项参数由短竖线分隔 |
| 7 日预报 | 星期 + 黑白图标 + 最高 / 最低气温，一行 7 列 |
| 月历 | 带网格的整月日历，周一起始，今日黑底白字，含前后月补位 |
| 城市 | 输入任意中英文城市名，自动地理编码获取经纬度（无需 API key） |
| 刷新 | 只有天气模块按设定间隔刷新（关闭 / 1 / 5 / 15 / 30 / 60 分钟）；时钟与月历不整页重载 |
| 时间基准 | 用服务器（NTP 同步）的墙钟时间注入页面，Kindle 本机时间或时区设错也不影响显示 |
| 无滚动条 | 全部尺寸按 758 px 宽计算并按高度封顶，758 × 900 视口零溢出 |
| 多设备独立 | 城市、时钟字体、天气刷新间隔存在各自浏览器本地，一个服务可给不同城市的人同时用 |
| 图片屏模式 | 另附 `eips` 刷 PNG 的兜底方案（可选，需要设备具备 root 能力） |

## 快速开始

### 方式一：本机 Python（最快试一下）

需要 Python 3.10+。

```bash
git clone https://github.com/zhoujarvy/kindle-panel.git
cd kindle-panel
pip install -r requirements.txt
cp config.example.json config.json
python app.py
```

浏览器打开 <http://localhost:9878/> 是电脑端控制台；Kindle 访问的是：

```
http://<电脑的局域网IP>:9878/kindle/ui
```

Windows 也可以双击 `scripts/start_windows.bat`，它会打印本机 IP。

### 方式二：Docker / NAS（推荐长期挂机）

```bash
git clone https://github.com/zhoujarvy/kindle-panel.git
cd kindle-panel
cp config.example.json config.json
docker compose up -d --build
```

端口 `9878`，`restart: unless-stopped`，代码目录以卷挂载方式映射进容器，改完文件 `docker restart` 即可生效。容器需设置 `TZ=Asia/Shanghai`，并把宿主机中文字体挂进去（compose 已包含 `/usr/share/fonts:/usr/share/fonts:ro`），否则图片屏模式的中文会变成方块。

> 建议给 NAS 配静态 IP 或在路由器做 DHCP 保留。Kindle 里的地址是一次性写入的，IP 变了就要改一次。

### 在 Kindle 上打开

1. Kindle 连上和服务器同一个 WiFi；
2. 打开「实验性浏览器」，输入 `http://<服务器IP>:9878/kindle/ui`；
3. 存为书签，以后一键打开；
4. 右上角齿轮进入设置页，可改城市、天气刷新间隔、时钟字体；
5. **点一下时间区域**进入大时钟页（只显示日期与时间）；再点时间即可返回。右上角的旋转图标可在竖版 / 顺时针 90° / 逆时针 90° 之间切换，选一个你看着顺的方向。

**这一步不需要越狱、不需要装任何东西。** 浏览器自带顶部工具栏属于 Kindle 系统 UI，网页无法用代码隐藏；`kindle/fullscreen.sh` 提供了系统级方案（需 root），走 5.3.9 上实测可用的 `lipc-set-prop` 属性，放一个 `fullscreen.enable` 空文件并重启后由开机 hook 自动运行，删掉标记即自动恢复。它还会把设备支持的 LIPC 属性导出到 `/mnt/us/lipc-probe.log` 便于适配，详见 [部署与设备端文档](docs/deployment.md)。

## 多台设备 / 不同城市

城市不再写在服务器的 `config.json` 里，而是**存在每台设备自己的浏览器本地**，所以一个服务可以同时给不同城市的多台 Kindle（或多个人）使用，互不干扰。

| | 存在哪 | 谁改它 |
|---|---|---|
| 全局默认值 | 服务器 `config.json` | 电脑端控制台 / `/api/config` |
| 每台设备的设置 | 浏览器 **cookie**（`kp_*`，有效期 1 年） | Kindle 上的设置页 |
| 持久备份 | 浏览器 **localStorage**（`kp_cfg`） | `/kindle/cfg.js` 自动同步 |

- 没设置过的设备自动用服务器默认城市；设置过之后只影响这一台设备。
- 天气仍由服务端抓取（老浏览器无法直连天气 API），但按请求携带的经纬度取数，**缓存也按经纬度分桶**，A 设备的天气不会串到 B。
- 除了城市，时钟字体和天气刷新间隔也是设备级的。
- cookie 被清也没关系：`/kindle/cfg.js` 会从 localStorage 备份自动恢复并重载一次；不支持 localStorage 的老设备只靠 cookie 同样能正常工作。
- 设置页底部的「恢复默认城市」清除本机设置，回到服务器默认城市。
- 图片屏模式 `/kindle/frame.png` 是全局单张图，仍使用默认城市；要多城市请用浏览器模式。

> 服务默认无鉴权，只适合局域网。若要给局域网外的人使用，请自行加反向代理 + HTTPS + 认证。

## 架构

```
┌──────────────────────────── 服务端（电脑 / NAS） ────────────────────────────┐
│  FastAPI + Uvicorn :9878                                                  │
│   ├─ /                 电脑端控制台（现代浏览器，可选）                       │
│   ├─ /kindle/ui        Kindle 主界面：日期 / 时钟 / iframe 天气 / 月历        │
│   ├─ /kindle/weather   天气模块（独立刷新，被主界面 iframe 嵌入）              │
│   ├─ /kindle/settings  设置页（纯链接 + GET 表单）                           │
│   ├─ /kindle/act/*     动作端点，执行后 302 回跳                             │
│   ├─ weather.py        Open-Meteo 天气 / 地理编码                            │
│   ├─ panel_render.py   Pillow 渲染 758×1024 单色 PNG（图片屏模式用）          │
│   └─ icons/ fonts/     本地黑白图标与字体，不依赖外网                          │
└──────────────────────────────────┬───────────────────────────────────────┘
                                   │ 局域网 HTTP
                    ┌──────────────┴──────────────┐
                    ▼                             ▼
        浏览器模式（推荐）                图片屏模式（可选）
        直接渲染 HTML                    sidecard_local.sh 定时
        可交互、走秒、局部刷新             wget → eips -g 刷 PNG
        无需越狱                         需 root / 越狱开机钩子
```

天气数据来自 [Open-Meteo](https://open-meteo.com/)（免费、无需 API key），图标造型来自 [QWeather Icons](https://github.com/qwd/Icons)（离线预渲染为黑白 PNG，运行时不访问和风服务）。农历由 [lunar-python](https://pypi.org/project/lunar-python/) 在服务端计算。

## 配置

`config.json` 是**全局默认值**：首次启动自动创建，可在电脑端控制台 / `/api/config` 修改。每台 Kindle 在设置页里选的城市不会写回这里，而是存在自己的浏览器本地（见上一节）。

| 字段 | 说明 | 默认 |
|---|---|---|
| `city` | 城市显示名 | `北京` |
| `latitude` / `longitude` | 经纬度，由城市名地理编码得到 | 北京 |
| `interval` | 图片屏模式的刷屏间隔（秒） | `900` |
| `ui_refresh` | 天气模块自动刷新间隔（秒），`0` 为关闭 | `3600` |
| `clock_style` | `bold` / `tech` / `digital` / `serif` / `thin` | `bold` |
| `note` | 图片屏底部备注 | `日历 · 天气` |
| `auto_refresh_weather` | 生成图片时是否抓天气 | `true` |
| `visible` / `run` | 图片屏的显隐 / 运行开关 | `1` |
| `seq` | 配置版本号，供设备端判断是否需要重新拉取 | `1` |
| `last_push` | 上次生成时间（程序写入） | — |

`config.json` 含个人城市和运行状态，已加入 `.gitignore`；仓库里只提供 `config.example.json`。

## 老浏览器兼容：几个关键决定

这一节是本项目踩坑最多的地方，改动界面时建议先看 [设计说明](docs/design.md)。

- **不用 Flex / Grid**：KPW1 的 WebKit 对百分比 `inline-block` 会错排成两列，天气区和 7 日预报一律用 `<table>` + `table-layout:fixed`。
- **不用 `fetch` / ES6**：交互只有 `<a href>`、GET 表单、`onclick` 跳转；动作走 `/kindle/act/*` 执行后 302 回跳，否则带参数的 URL 会被 `meta refresh` 反复提交。
- **时间不读设备时钟**：服务端把本地墙钟按 UTC 数值注入 `BASE`，浏览器全部用 `getUTC*` 读取；设备时钟只用来算「经过了多少毫秒」。这样 Kindle 设成 UTC 或时间不准也显示北京时间。
- **只有天气整页刷新**：主界面不设 `meta refresh`，天气 `iframe` 自己按 `ui_refresh` 刷新，时钟靠 `setInterval(tick,1000)` 局部更新。
- **字号按宽度算**：`k = innerWidth / 758`，时钟再按可视高度封顶；不同字体宽度差异大，额外用 `offsetWidth` 限幅。
- **大时钟页的宽度守卫**：`@font-face` 字体是异步加载的，首屏测量用的是回退字体，字体到位后文字可能变宽；所以每秒复核一次宽度并收缩，前两秒再补量两次，保证任何字体都不溢出。
- **零滚动条**：`box-sizing:border-box`、`overflow:hidden`、月历行高按剩余高度精确分配。
- **离线资源**：图标和字体全部本地化，不依赖 CDN，也不需要 Kindle 信任任何新证书。

## API

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/kindle/ui` | Kindle 主界面 |
| GET | `/kindle/clock` | 大时钟页，`?rot=1` / `?rot=-1` 旋转 90° |
| GET | `/kindle/weather` | 天气模块（iframe，独立刷新） |
| GET | `/kindle/settings` | 设置页，`?msg=` 可带一条提示 |
| GET | `/kindle/act/setcity?q=城市` | 地理编码并应用城市 |
| GET | `/kindle/act/style_{name}` | 切换时钟字体 |
| GET | `/kindle/act/auto_{seconds}` | 设置天气刷新间隔 |
| GET | `/kindle/act/refresh` | 立即重新生成图片屏帧（用默认城市） |
| GET | `/kindle/act/reset` | 清除本机设置，恢复服务器默认城市 |
| GET | `/kindle/cfg.js` | 设备配置同步脚本（cookie ↔ localStorage） |
| GET | `/api/config` / POST | 读取 / 更新配置 |
| POST | `/api/generate` | 抓天气 → 渲染 PNG |
| POST | `/api/control/{hide\|show\|quit\|resume}` | 控制图片屏 |
| GET | `/api/status`、`/api/url` | 状态、当前访问地址 |
| GET | `/kindle/frame.png`、`/kindle/state.txt` | 图片屏资源 |
| GET | `/heartbeat`、`/ping`、`/status` | 设备心跳与探活 |
| GET | `/kindle/icons/*`、`/kindle/fonts/*` | 静态资源 |
| GET | `/weather/preview` | 原始天气 JSON（调试） |

完整部署、设备端脚本、全屏方案与故障排查见 [docs/deployment.md](docs/deployment.md)。

## 已知限制

- 服务是**纯局域网 HTTP、无鉴权**，不要直接暴露到公网；需要外网访问请自行加反向代理与认证。
- 浏览器顶部工具栏是系统 UI，网页无法隐藏，只能靠设备端系统命令。
- 大时钟页的旋转横屏依赖 WebKit 的 `-webkit-transform`；检测不到时会自动退回竖版（仍不溢出），此时旋转图标无效。
- 浏览器模式**无法阻止系统自动休眠**：网页管不到电源，需要搜索框 `~ds` 或 root 的 `preventScreenSaver`（`kindle/awake.sh`），见[部署文档](docs/deployment.md)的「防止自动休眠」一节。
- Kindle 休眠后 JS 会暂停，但时钟基准来自服务器，唤醒或刷新后会立刻校准。
- 天气依赖 Open-Meteo 可访问；网络断开时会复用 `weather_cache.json` 里的上次结果。
- 本项目**不包含任何越狱工具、签名密钥或 Kindle 固件文件**，也不提供越狱教程；图片屏模式仅适用于你已自行取得 root 能力的设备。

## 目录

```
├── app.py                  FastAPI 服务：页面 / API / 月历 / 农历 / 时钟基准
├── weather.py              Open-Meteo 天气与地理编码
├── panel_render.py         Pillow 单色 PNG 渲染（图片屏模式）
├── make_icons.py           QWeather Icons → 本地黑白 PNG + 自绘旋转图标（离线生成，可选）
├── config.example.json     配置样例
├── requirements.txt
├── Dockerfile / docker-compose.yml / .dockerignore
├── icons/                  24 个黑白天气图标 + 设置齿轮 + 旋转图标
├── fonts/                  Orbitron / DSEG7 时钟字体
├── kindle/                 设备端脚本（图片屏、开机钩子、全屏、防休眠 awake.sh）
├── scripts/start_windows.bat
└── docs/                   截图、部署文档、设计说明
```

## 第三方资源与许可

项目自身代码采用 [MIT](LICENSE)。第三方资源的许可与署名要求见 [NOTICE.md](NOTICE.md)，主要包括：

- Open-Meteo（数据，CC BY 4.0）
- QWeather Icons（图标，CC BY 4.0，本仓库的是转换为黑白 PNG 的改编版本）
- Orbitron（SIL OFL 1.1）、DSEG7（作者自有免费许可）

如果你重新分发本项目的图标或字体，请保留 `NOTICE.md`。

欢迎提 Issue / PR：适配其它 Kindle 型号、增加新的天气字段、改进老浏览器排版都很有价值。
