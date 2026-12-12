# 部署与设备端文档

本文覆盖三种运行方式：本机试跑、NAS 长期部署、Kindle 端配置（浏览器模式 / 图片屏模式）。

---

## 1. 服务端

### 1.1 本机（Windows / macOS / Linux）

```bash
git clone https://github.com/zhoujarvy/kindle-panel.git
cd kindle-panel
python -m pip install -r requirements.txt
cp config.example.json config.json      # Windows: copy config.example.json config.json
python app.py
```

服务监听 `0.0.0.0:9878`。启动时会自动抓一次天气并生成首帧 `frame.png`；抓不到天气不影响启动，界面会显示 `--°`。

- 电脑控制台：<http://localhost:9878/>
- Kindle 界面：`http://<局域网IP>:9878/kindle/ui`
- Windows 可双击 `scripts/start_windows.bat`

确认本机局域网 IP：`ipconfig`（Windows）/ `ip addr`（Linux）。Kindle 必须和服务器在同一个网段、能互相访问。

### 1.2 Docker Compose（NAS，推荐）

```bash
ssh <用户>@<NAS-IP>
git clone https://github.com/zhoujarvy/kindle-panel.git ~/kindle-panel
cd ~/kindle-panel
cp config.example.json config.json
docker compose up -d --build
docker logs -f kindle-panel
curl http://127.0.0.1:9878/ping        # 应返回 pong
```

compose 做了三件事：

| 配置 | 作用 |
|---|---|
| `ports: 9878:9878` | 对外端口 |
| `.:/app` | 代码目录挂进容器，改完 `docker restart` 即生效，不用重新 build |
| `/usr/share/fonts:/usr/share/fonts:ro` | 给 `panel_render.py` 提供中文字体 |
| `restart: unless-stopped` | NAS 重启后自动拉起 |

**镜像拉取失败（401 / 加速源不可用）**：部分 NAS 的 Docker 镜像源会对 `python:3.11-slim` 等 tag 返回 401。可先在 NAS 上手动 `docker pull python:3.12-alpine`，再把 `Dockerfile` 的 `FROM` 改成已缓存的镜像；或改用可用的 registry mirror。本项目依赖很少，任何 Python 3.10+ 基础镜像都可以。

**中文字体**：`panel_render.py` 会按顺序尝试微软雅黑、苹方、Noto CJK、DroidSansFallback。若你的系统字体不在候选列表里，中文会变成方块 —— 把实际路径加进 `_FONT_CANDIDATES` 即可，或在 compose 里把字体所在目录挂到容器内相同路径。浏览器模式不受影响（字体由 Kindle 系统提供）。

**固定地址**：给 NAS 设静态 IP 或在路由器做 DHCP 保留。Kindle 端保存的是 URL，IP 变了就得改一次。

**更新**：

```bash
cd ~/kindle-panel && git pull
docker restart kindle-panel       # 依赖没变时不需要重新 build
# 若 requirements.txt 变了：docker compose up -d --build
```

`config.json` 被 `.gitignore` 排除，`git pull` 不会覆盖你的城市设置。

> 服务是局域网 HTTP、无鉴权。不要直接端口映射到公网；确实需要外网访问时，请自行加反向代理 + HTTPS + 认证。

---

## 2. Kindle 浏览器模式（推荐，无需越狱）

1. Kindle「设置 → WiFi」连上和服务器同一个网络；
2. 打开「实验性浏览器」，先到 **Menu → 浏览器设置（Browser Settings）** 确认图片已启用：菜单项显示「禁用图片 / Disable Images」表示当前是启用的（不用点）；若显示「启用图片 / Enable Images」，说明图片被禁，点它启用。**每台新接入的 Kindle 都要检查一次**——旧机常为省流量关过图片，关掉后文字/CSS 全部正常、只有图标空白，很容易误判成服务端问题；
3. 在地址栏输入 `http://<服务器IP>:9878/kindle/ui`；
4. 存成书签，以后直接点书签打开；
5. 点右上角齿轮进入设置页，可以：
   - 输入任意中英文城市名 →「查找并应用」（自动地理编码）
   - 选择天气刷新间隔（关闭 / 1 / 5 / 15 / 30 / 60 分钟）
   - 点击时钟字体，页面内的预览区立即显示效果并应用，不用返回主界面
   - 「恢复默认城市」清除本机设置，回到服务器默认城市

**大时钟页**：点主界面的时间区域（单击即可，也支持双击）进入 `/kindle/clock`，页面只保留日期、星期/农历与超大时间，没有秒、没有提示文字；日期放大（62px）、整体抬高约 55px，与时间之间留 34px 间距，时间字号不受影响；点时间区域返回主界面。字号按可视宽度自动放大到不溢出的极限（粗黑约 286 px），沿用设置页选的时钟字体。右上角 44 px 的旋转图标在竖版 → 顺时针 90° → 逆时针 90° 之间循环：旋转后把屏幕长边 900 px 当作内容宽度，时间可再放大到约 342 px，按握持方向选一个即可。旋转依赖 `-webkit-transform`，老 WebKit 不支持时会自动退回竖版；浏览器返回键任何时候都能回到主界面。

时间区域和旋转按钮都用普通 `div` + `onclick` 跳转，**不是 `<a>` 链接** —— KPW1 浏览器会给链接画下划线，CSS 压不掉，那样时间字符底下会多一条线。

**多台设备**：城市设置存在各自浏览器本地（cookie + localStorage），不是写在服务器上。所以同一个地址可以同时给多台 Kindle、不同城市的人打开，各改各的互不影响；没设置过的设备用服务器默认城市。服务端天气缓存按经纬度分桶，也不会串数据。图片屏模式是全局单张图，多城市请用浏览器模式，详见 README「多台设备 / 不同城市」。

**时间不准怎么办**：不需要在 Kindle 上改时区。页面显示的时间基准由服务器在每次加载时注入，Kindle 本机时间或时区设置不参与换算。如果显示的时间不对，请检查**服务器**的时区和 NTP 同步状态（容器内 `TZ=Asia/Shanghai`，宿主机 `date` 应为北京时间）。

**返回系统**：按 Kindle 的返回键，或 Menu → 返回主页。

**关于顶部工具栏**：那是 Kindle 系统绘制的浏览器 chrome，网页里的 CSS/JS 无法隐藏。第 4 节给出了系统级的处理思路。

---

## 3. 图片屏模式（可选，需要设备具备 root 能力）

浏览器模式无法满足「息屏常驻、完全无 UI」时才需要这一套。原理是服务端渲染 758×1024 单色 PNG，Kindle 端定时 `wget` 拉取后用 `eips` 刷帧缓冲。

> 本项目**不提供越狱工具、签名密钥或固件文件**。以下仅适用于你已自行取得 root / `eips` 能力的设备。老固件的 KUAL / MRPI 路线常因开发者证书过期而失败，本项目已改用开机 hook 直接启动脚本，不依赖 KUAL。

把以下文件放到 Kindle USB 盘的**根目录**（`/mnt/us/`）：

| 文件 | 来源 | 作用 |
|---|---|---|
| `sidecard_local.sh` | `kindle/sidecard_local.sh` | 主循环：拉状态、拉图片、`eips` 刷屏、上报心跳 |
| `emergency.sh` | `kindle/emergency.sh` | 越狱开机 hook，后台拉起主循环 / `fullscreen.sh` / `awake.sh` |
| `sidecard.host` | 由 `kindle/sidecard.host.example` 改名 | 一行服务器地址，如 `http://192.168.1.100:9878` |
| `sidecard.png` | 服务生成的 `frame.png` | 断网时的本地兜底图 |

行为：

- 每轮从 `/kindle/state.txt` 读取 `interval` / `visible` / `run` / `seq`，实现远程改间隔、隐藏、退出；
- 网络失败时改刷 `$CACHE`（上次成功下载的图），再不行刷本地 `sidecard.png`，不会黑屏；
- 每约 10 秒向 `/heartbeat` 上报一次，电脑端控制台的「Kindle 状态」卡片会显示在线心跳、刷屏次数、IP、模式；
- USB 插入时也可往 `/mnt/us/sidecard.ctl` 写 `hide` / `show` / `quit` / `interval=N` 作为兜底控制；
- 日志在 `/mnt/us/sidecard.log`、`/mnt/us/emergency.log`。

固件 5.3.9 的 busybox **没有 `nohup` / `setsid`**，脚本用普通 `&` 后台启动并屏蔽 HUP/TERM/INT；不要改回 `nohup`。

退出显示：在电脑端控制台点「退出」（写入 `run=0`），或 `echo quit > /mnt/us/sidecard.ctl`。

---

## 4. 隐藏浏览器工具栏 / 状态栏（系统级，谨慎）

网页做不到，只能改 Kindle 系统行为。不同固件可用工具不同，`kindle/fullscreen.sh` 会先探测再执行，并把结果写到 `/mnt/us/fullscreen.log`，插 USB 后可查看。把它放在 USB 盘根目录后，开机 hook `emergency.sh` 会自动后台运行它；该脚本默认只启用 `altChrome` 模式 1（工具栏平时隐藏、双指呼出），只有额外放置 `fullscreen.enable` 才会去禁用系统状态栏。

| 手段 | 说明 | 风险 |
|---|---|---|
| `/usr/local/bin/altChrome.sh 1` | 部分 PW 固件自带的「替代工具栏」，平时隐藏、双指呼出 | 低，只影响浏览器 |
| `lipc-set-prop com.lab126.pillow disableEnablePillow disable` | 隐藏顶部系统状态栏（WiFi / 电量 / 时钟） | **中**：会连带禁用搜索框和 Menu，脚本默认跳过，需在 USB 盘放空文件 `fullscreen.enable` 才执行；删掉该文件并重启即恢复 |
| `;twoFingerChromeOn` / `;homeKeyChromeOn` / `;normalChrome` | 在 Kindle 搜索框输入的系统命令，切换工具栏呼出方式 | 低，但各固件支持不一致 |
| `wmctrl` | 窗口层级调整 | 视固件而定 |

建议只启用 `altChrome` 模式；禁用 pillow 前先确认你能通过 USB 改文件，否则可能不方便恢复。

> **KPW1 / 5.3.9 实测结论**：`/usr/local/bin/altChrome.sh` 与 `/usr/bin/wmctrl` 都不存在，只有 `/usr/bin/lipc-set-prop` 可用。也就是说上表前两条路在这台设备上都走不通；而 `disableEnablePillow disable` 会禁用搜索框和 Menu，开机即隐藏会导致**无法再打开浏览器、输入网址**，因此本项目默认不启用全屏，保持地址栏可用。

### 4.0 为什么不做「无地址栏」全屏

调研过的候选方案与排除理由（资料多来自较新固件，5.3.9 上未获验证）：

| 候选 | 结论 |
|---|---|
| `com.lab126.pillow displayChrome` / `dismissChrome`、`com.lab126.winmgr chromeState` | 文档记载于 5.15.x 的属性表，理论上是「显示/隐藏 chrome」的成对开关，比 `disableEnablePillow` 更适合做可切换全屏；**5.3.9 是否注册这些属性未知**，需 `lipc-probe -a` 才能确认，而该探测要重启设备，属高成本猜测 |
| `lipc-set-prop com.lab126.appmgrd start app://com.lab126.browser` | 可以直接拉起浏览器，但「带指定 URL 启动」没有公开可靠用法（Launchpad 时代就指出 URI 需在 `appreg.db` 里预先定义）；改系统数据库风险过高 |
| 搜索框调试命令 `;twoFingerChromeOn` / `;normalChrome` | 各固件支持不一致，且禁用 pillow 后搜索框本身就没了，形成死锁 |
| `kindle-dash`（Home Assistant 浏览器 kiosk，PW1 5.3.x 测过） | 需要 KUAL + MRPI + SSH + HA + Docker，本项目此前在 5.3.9 上装 KUAL/MRPI 已失败 |
| Python + Pillow + FBInk 直接画屏（如 `avelouk/kindle-dashboard`） | 彻底绕过浏览器、没有地址栏，但等于放弃网页交互与多设备独立配置；且需装 Python 3.9 / FBInk，与本项目目标冲突 |

结论：没有低风险、可随时退出、又不牺牲交互的方案，**保持浏览器工具栏**。若以后拿到这台设备的 `lipc-probe -a` 输出，可重新评估前两行。

### 4.1 防止自动休眠（常驻显示）

Kindle 闲置约 10 分钟会进屏保、随后深度休眠，时钟和天气就停在被唤醒前的画面。**网页完全无法阻止这件事** —— KPW1 的 WebKit 没有 Wake Lock 之类的 API，JS 也管不到系统电源，只能从设备侧处理：

| 方案 | 需要越狱 | 做法 | 恢复 | 稳定性 |
|---|---|---|---|---|
| **搜索框 `~ds`（先试这个）** | 否 | 主页搜索框输入 `~ds` 回车（Disable Screensaver），临时禁用锁屏休眠 | 长按电源键**重启**；再输一次 `~ds` 不会恢复 | 中，不同固件支持不一致，KPW1 / 5.3.9 可试 |
| **`preventScreenSaver`（长期推荐）** | 是（需 root） | `lipc-set-prop com.lab126.powerd preventScreenSaver 1` | 设回 `0` 或重启设备 | 高，但重启后失效，需要开机自动补设 |
| 图片屏模式 | 是 | `kindle/sidecard_local.sh` 启动时已设置该属性 | 控制台点「退出」/ `run=0` | 高 |

`~ds` 是不改动设备的最快验证方式：开启后连按电源键也不会锁屏。如果无效（部分固件取消了这条命令），走 root 方案。

root 方案可用仓库里的 `kindle/awake.sh`。`emergency.sh` 开机 hook 已经默认拉起它，只要文件存在即可，无需再改脚本：

```bash
# 1. 把 emergency.sh 与 awake.sh 放到 Kindle 盘根目录 /mnt/us/
# 2. 放一个空的标记文件（删掉它即恢复休眠）
touch /mnt/us/awake.enable
# 3. 重启 Kindle,emergency.sh 会自动后台拉起 awake.sh
```

脚本每 60 秒补设一次属性（`preventScreenSaver` 是运行时值，状态切换或重启会被清零），日志在 `/mnt/us/awake.log`。删掉 `awake.enable` 就会把属性设回 `0` 并自动退出。注意图片屏模式 `sidecard_local.sh` 退出时会把该属性设回 `0`，`awake.sh` 会在下一个 60 秒周期内补设回来，不影响常亮（休眠阈值约 10 分钟）。查看当前电源状态：

```bash
lipc-get-prop com.lab126.powerd status
```

> **耗电提醒**：墨水屏显示静态画面几乎不耗电，但「不进 suspend」会让 CPU 和 WiFi 一直醒着，耗电明显增加。长期挂墙建议插着电源，或接受定时休眠、需要时手动唤醒。该属性的另一个副作用是 WiFi 会一直保持连接。

---

## 5. 故障排查

| 现象 | 原因 | 处理 |
|---|---|---|
| 中文显示方块 | 图片屏模式缺中文字体 | 挂 `/usr/share/fonts` 或补 `_FONT_CANDIDATES`；微软雅黑 / Noto CJK / DroidSansFallback 均可 |
| 时间差 8 小时 | 早期方案读了设备本地时间 | 已改为服务器墙钟注入；检查 NAS 的 `date` 与 `TZ=Asia/Shanghai` |
| 天气参数挤成两列、右边大片空白 | 老 WebKit 百分比 `inline-block` 错排 | 已统一改为 `<table>` + `table-layout:fixed`，不要改回 inline-block |
| 设置页点一次却执行多次 | 带参数的 URL 被 `meta refresh` 反复提交 | 动作统一走 `/kindle/act/*` 并 302 回跳 |
| 出现滚动条 / 底部被裁 | 盒模型或字号按高度算 | 使用 `box-sizing:border-box`、`overflow:hidden`，字号以 758 宽为基准、按高度封顶 |
| 负数温度左侧被切 | 负号贴边 | 天气区左右各留 16px padding |
| Kindle 连不上 | 服务器 IP 变了 / 不同网段 | 设静态 IP；更新 `sidecard.host`；`curl http://<NAS-IP>:9878/ping` 验证 |
| 天气不刷新 | `ui_refresh=0` 或网络不通 | 设置页选一个间隔；服务端有 30 秒缓存防抖；断网会复用 `weather_cache.json` |
| 所有图标（天气/齿轮/旋转）空白，文字和排版正常 | 浏览器设置里禁用了图片（新接入设备最常见），或开了 Article Mode | Menu → 浏览器设置，看到「启用图片 / Enable Images」就点它启用；关掉 Article Mode；刷新页面 |
| 只有天气图标空白 | `icons/` 未随代码部署，或某个图标编号缺失 | 确认目录存在且可访问 `/kindle/icons/100.png` |
| 城市设置丢了 / 想清掉 | cookie 与 localStorage 两份 | 清 cookie 后 `cfg.js` 会自动从 localStorage 恢复；要彻底清掉用设置页「恢复默认城市」 |
| 一台设备改城市，别的设备跟着变 | 旧版把城市写进 `config.json` | 升级到设备级配置版本；`config.json` 现在只是默认值 |
| 数码管 / 科技字体不生效 | 老 WebKit `@font-face` 支持不完整 | 会自动回退到等宽 / 黑体，属预期行为 |
| 大时钟旋转后方向不对 / 点旋转图标无变化 | 旋转方向或 `-webkit-transform` 支持问题 | 再点旋转图标换另一个 90° 方向；检测不到 transform 时会自动退回竖版 |
| 大时钟首屏瞬间字被挤宽 | `@font-face` 异步加载，首次测量用的是回退字体 | 每秒宽度守卫 + 前两秒补量会自动收缩，无需干预 |
| 容器起不来，镜像 401 | NAS 加速源问题 | 见 1.2，换已缓存的基础镜像 |
| 首帧生成慢 / 天气超时 | Open-Meteo 访问慢 | 不影响启动；界面显示 `--°`，下次刷新会恢复 |

---

## 6. 验证排版

改动界面后建议在 758 × 900 视口下检查零溢出：

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 758, "height": 900})
    pg.goto("http://<服务器IP>:9878/kindle/ui", wait_until="networkidle")
    pg.screenshot(path="ui.png")
    print(pg.evaluate("document.documentElement.scrollHeight - document.documentElement.clientHeight"))
    b.close()
```

输出应为 `0`。另外把城市临时改成较长名称（如「乌鲁木齐」「Guangzhou」）、温度改成两位数负值，确认天气行不会被挤出或换行。
