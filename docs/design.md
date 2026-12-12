# 界面设计与老浏览器兼容说明

改动 `app.py` 里的页面 HTML 常量前，建议先读这份文档。KPW1 的 WebKit 大致是 2012 年的水平，很多在现代浏览器里理所当然的写法在这里会静默失效。

---

## 1. 画布

| | |
|---|---|
| 物理分辨率 | 758 × 1024（KPW1，6 英寸 212 ppi） |
| 浏览器实际可视 | 约 758 × 900（顶部工具栏占去约 124 px） |
| 设计基准 | 宽 758 px，`k = innerWidth / 758` 作为统一缩放系数 |
| 分区 | 上半区 52%（日期 / 时钟 / 天气），下半区 48%（月历） |

所有字号都先按宽度算，再用可视高度封顶。`box-sizing:border-box` + `overflow:hidden` 保证不出现滚动条。

```
┌──────────────────────────── 758 ────────────────────────────┐
│ 2026年12月10日 星期四 · 农历冬月初二                    ⚙   │  34px
│ 20:40:03                                                   │  130px 上限，按文字宽度限幅
│ ┌── 天气 iframe（独立刷新）──────────────────────────────┐ │
│ │ ☁ 18°  黄埔    │ 最高/最低  22°/15°                  │ │
│ │         阴      │ 湿度       71%      ← 短竖线分隔     │ │
│ ├───────────────────────────────────────────────────────┤ │
│ │ 今天  周五  周六  周日  周一  周二  周三   ← 7 日预报  │ │
│ └───────────────────────────────────────────────────────┘ │
├────────────────────────────────────────────────────────────┤
│ 2026年12月                                                 │
│  一   二   三   四   五   六   日                          │
│ ┌──┬──┬──┬──┬──┬──┬──┐                                  │
│ │… │  │  │  │10│  │  │   ← 6 行 × 7 列，今日黑底白字     │
│ └──┴──┴──┴──┴──┴──┴──┘                                  │
└────────────────────────────────────────────────────────────┘
```

## 2. 上半区

- 日期行：`#cdate`，34 px，含公历、星期、农历（服务端用 `lunar_python` 算好，页面不做任何历法计算）。
- 时钟：`#clock` 初始 130 px，但 `topH*0.30` 封顶；随后用 `#clktxt` 的 `offsetWidth` 限幅，避免数码管 / Orbitron 这类宽字体撑破屏宽。
- 天气 iframe 高度 = `topH - (日期高 + 时钟高) - 12`，最小 150 px；`#top` 的 `paddingTop` 负责把整组内容垂直居中。

## 3. 天气区

结构上是**三列固定表格**，不是 Flex：

```html
<table id="cur">
  <td id="left"  width 60%> 图标 + 温度 + 城市/天气文字块（同一行）  </td>
  <td id="sep"   width  4%> 1 × 78 px 短竖线                        </td>
  <td id="right" width 36%> 4 项参数的 <table id="stats">           </td>
</table>
<table id="fc"> 7 列预报 </table>
```

- `#wmain` 用 `white-space:nowrap` 把图标（104 px）、温度（76 px）、文字块锁在同一行；
- 文字块 `#wtop` 是 `inline-block`，内部城市 24 px / 天气描述 18 px **分两行**，既避免与主数字拥挤，也让「城市右移」后宽度只取决于最长的一行；
- 短竖线 `#vline` 把当天信息与右侧参数分隔；
- `#stats` 与 `#fc` 均为 `table-layout:fixed`，标签和数值都右对齐，避免老 WebKit 把三列错排成两列。

**自适应收缩**：`layout()` 用「图标宽 + 温度宽 + 文字块宽 + 两个 margin」累加求内容宽度，超出左列时按比例缩小三者，最多迭代 3 次。

> 这里有个坑：不能用 `wm.scrollWidth` 判断溢出。`#wmain` 是块级 div，`scrollWidth` 恒等于父列宽（内容没溢出时也一样），会误触发收缩，把好不容易放大的字号又缩回去。必须测子元素的 `offsetWidth`。

7 日预报由服务端 `_forecast_html()` 生成，WMO code 映射为本地黑白图标编号，缺失时回落到 `999.png`。

## 4. 下半区月历

`_calendar_html()` 生成固定 **6 行 × 7 列**、周一起始的表格：

- 前面补上月的日期（灰色 `other`），后面补下月，保证网格始终是矩形；
- 周末用 `wknd` 灰阶，今日 `today` 用黑底白字圆角块；
- 行高 = `(botH - 标题高 - 表头高 - 10) / 6`，由 JS 精确分配，所以无论可视高度多少都不会溢出。

## 5. 时间与刷新策略

```
服务端 datetime.now()  ── _server_wall_ms() ──▶ BASE（把墙钟字段当 UTC 数值）
                                                │
浏览器 d = new Date(BASE + (本地now - T0))  ─────┤ 全部用 getUTC* 读取
                                                │
                       设备时钟只用来算「经过多少毫秒」，不参与绝对时间换算
```

这样 Kindle 被设成 UTC、或本机时间错乱，显示的仍是服务器（Asia/Shanghai，NTP 同步）的墙上时间。设置页的字体预览用同一套 `PVBASE` 逻辑。

刷新分工：

| 内容 | 方式 |
|---|---|
| 时钟 | `setInterval(tick,1000)` 局部 DOM 更新 |
| 日期 / 农历 / 月历 | 检测到跨天才 `location.reload()` |
| 天气 | 独立 iframe，`meta refresh` 按 `ui_refresh` 刷新 |
| 整页 | **不设** `meta refresh`，否则动作 URL 会被反复提交 |

天气接口有 30 秒缓存（`_refresh_weather_if_stale`），避免多个 iframe 加载把 API 打爆。

## 6. 交互（设置页）

- 只有 `<a href>`、GET 表单和 `onclick` 跳转，没有 `fetch`、没有 ES6；
- 动作统一到 `/kindle/act/{a}`，执行完 **302 回跳**到干净 URL —— 否则 `meta refresh` 或用户刷新页面会重复执行 `setcity`；
- 字体切换在链接上挂 `onclick="return pv(...)"`：先改预览区 class / 高亮，再让链接跳转保存，于是「点一下立刻看到效果」且无需返回主界面；
- 提示文字刻意保持极简，老设备上每多一行说明就多占一行可视高度。

### 6.1 每台设备独立的配置

原来城市写在 `config.json`，一台设备改了，所有设备跟着变。现在分三层：

| 层 | 内容 | 位置 |
|---|---|---|
| 全局默认 | 城市 / 经纬度 / 字体 / 刷新间隔 | 服务器 `config.json` |
| 设备设置 | 同上五项的覆盖值 | 浏览器 cookie：`kp_city` / `kp_lat` / `kp_lon` / `kp_style` / `kp_refresh` |
| 持久备份 | 五项拼成 `城市\|lat\|lon\|style\|refresh` | localStorage `kp_cfg` |

**为什么主用 cookie 而不是纯 localStorage**：天气必须由服务端抓（老浏览器不能跨域直连 Open-Meteo），而 cookie 会随每个请求自动发送 —— 包括主界面里的天气 `iframe` —— 服务端 `Request.cookies` 直接就能读到经纬度，不需要任何 JS 去拼 `iframe.src`。localStorage 的数据要传到服务端就得靠 JS 改 URL，在 KPW1 上更脆弱。cookie 同时写了 `Expires` 与 `Max-Age`，兼容只认其中一种的老 WebKit。

`_device_cfg(request)` 把 cookie 覆盖到默认值上：cookie 缺失或非法（非数字经纬度、未知字体名）一律回落默认，不会被脏数据打挂。`/kindle/cfg.js` 是一段 ES3 脚本做双向同步：cookie 在就写 localStorage 备份；cookie 丢了就从备份重建并 `location.reload()` 一次（cookie 恢复后不再触发，不会循环）。整段包在 `try/catch` 里，不支持 localStorage 的设备静默跳过。

**天气缓存按经纬度分桶**：`weather_cache.json` 从单个 dict 改成 `{"39.9042,116.4074": {"data": {...}, "fetched_at": ts}}`，最多留 24 个城市。`build_frame()`（图片屏）也改为写同一个分桶缓存，否则它会用旧格式把整个缓存覆盖掉；抓取失败时不写缓存，保留上一次的正常天气。

**「恢复默认」的坑**：不能简单删 cookie —— `cfg.js` 看到 cookie 没了会立刻用 localStorage 里的旧备份恢复回来。所以 `/kindle/act/reset` 是把 cookie 写成「默认值」，`cfg.js` 随后用默认值覆盖 localStorage 备份，两边一起回到默认。

设置页所有动作（城市 / 字体 / 刷新间隔 / 恢复默认）都只设置当前浏览器的 cookie 并 302 回跳，不再调用 `save_config()` 或 `bump_seq()` —— 后者是给图片屏设备同步用的，不该被浏览器操作触发。

### 6.2 大时钟页（`/kindle/clock`）

点主界面 `#clock` 进入，页面只留日期、星期 / 农历与 `HH:MM`，没有秒、没有返回提示；点 `#big` 返回主界面。字体样式仍读设备 cookie，时间基准仍是服务器注入 + `getUTC*`，跨天重载。

**可点击元素一律用 `<div>` + `onclick`（另加 `ondblclick` 兜底），不用 `<a>`**：KPW1 浏览器会给链接画一条下划线，连 `text-decoration:none` 也压不掉，放大后时间字符底下那条线格外明显。改成普通 div 后彻底消失，老 WebKit 对有 `onclick` 的元素仍会派发 click 事件。右上角 44 px 的旋转图标（`icons/rotate.png`，`make_icons.py` 本地绘制）也走同样的 `onclick` 跳转。

| | 竖版 `rot=0` | 旋转 `rot=±1` |
|---|---|---|
| 内容坐标系 | 758 × 900 | 900 × 758（屏幕长边当内容宽） |
| 主时间基准字号 | 300px（粗黑实测 286px） | 356px（粗黑实测 342px） |
| 日期 / 星期农历 | 62px / 34px | 74px / 40px |
| 日期与时间的间距 `GAP` | 34px | 40px |
| 整体上移 `LIFT` | 26px | 31px |

日期区要「更大、更靠上、离时间更远」：`#big` 加 `margin-top=GAP`，`fit()` 的居中基准改成 `used = ds*1.25 + ws*1.5 + GAP + cs*1.05`，再减 `LIFT`。`layout()` 与 `fit()` 必须用同一组 `ds/ws/GAP/LIFT/cs`，否则每秒的 `fit()` 会把日期推回原位。高度封顶的余量常数从 60 降到 30，抵消日期变大占用的空间，所以时间字号一点没缩（竖版 286px / 旋转 342px），实测日期顶部从约 248px 抬到 193px，时间顶部基本不动，中间多出 34px 空隙。

字号三段限幅：先按 `k=CW/758` 算基准，再用可视高度封顶，最后用 `#bigtxt.offsetWidth` 与 `CW-28` 迭代收缩（最多 4 次）。不同字体宽度差异极大（实测粗黑 286px、数码管 205px），必须量真实文字宽度，不能按字体名估算。

**旋转几何**：舞台宽 `CW=vh`、高 `CH=vw`，定位 `left=(vw-CW)/2`、`top=(vh-CH)/2`，绕默认中心旋转 90° 后外接矩形正好是 758 × 900，铺满视口。`ANG` 由 `?rot=1/-1` 注入 90 / -90；检测不到 `WebKitCSSMatrix` 时 `location.replace` 退回竖版，避免旋转失败导致溢出。旋转后工具命中测试在老 WebKit 上不一定可靠，所以浏览器返回键始终可用。

**字体异步加载守卫**：`@font-face` 首次测量用的是回退字体，字体到位后文字会变宽（实测科技字体一度到 878px > 730px 上限）。所以 `tick()` 每秒调一次 `fit()` 复核宽度并收缩，`window.onload` 与 `setTimeout(layout,400/1500)` 在前两秒补量；`fit()` 只在值变化时才写样式，稳定后不会引起抖动。

## 7. 老 WebKit 约束清单

| 不要 | 改用 |
|---|---|
| Flexbox / CSS Grid | `<table>` + `table-layout:fixed` |
| 百分比宽 `inline-block` | 定宽单元格 |
| `fetch` / `Promise` / `let` / 箭头函数 | `<a>`、GET 表单、`var`、ES3 函数 |
| `addEventListener` | `onclick` / `window.onresize` |
| 依赖 `@font-face` 一定生效 | 写清 fallback 字体栈 |
| `vh` / `calc()` / `rem` 布局 | JS 计算像素后写 `style` |
| 外部 CDN / HTTPS 证书 | 图标、字体全部本地化 |
| 把设备本地时间当真 | 服务器时间注入 + `getUTC*` |
| 把 localStorage 当唯一存储 | cookie 为主（自动随请求发送），localStorage 只做备份 |
| 用 JS 阻止系统休眠 | 做不到，需设备侧 `~ds` / `preventScreenSaver` |
| 把大块文字做成 `<a>` 让 Kindle 画链接下划线 | 普通 `<div>` + `onclick` 跳转 |

## 8. 踩坑记录

| 问题 | 结论 |
|---|---|
| 天气三列变两列、右边空白 | 老 WebKit 百分比 inline-block 错排，换 table 解决 |
| 设置动作重复执行 | 动作 URL 带参 + 页面自动刷新，改 302 回跳 |
| 时间字号过大撑破屏 | 字号改按 758 宽算，再按文字实际宽度限幅 |
| `scrollHeight > screenHeight` | 漏了 `box-sizing:border-box` |
| 负温度左边缘被裁 | 天气区加 16px 左右 padding |
| 设置页 938px 溢出 | 压缩控件尺寸与提示文字到 747px 内 |
| 时间差 8 小时 | 服务器墙钟注入 + `getUTC*`，与设备时区解耦 |
| 放大字号被意外缩回 | 误用块级 div 的 `scrollWidth`，改子元素宽度累加 |
| 天气文字与温度挤在一起 | 城市 / 描述拆成两行文字块，宽度只取决于最长一行 |
| 一台设备改城市，所有设备都变 | 配置移到 cookie，`config.json` 降级为默认值；天气缓存按经纬度分桶 |
| 删了 cookie 城市又「复活」 | `cfg.js` 从 localStorage 恢复；`reset` 改成写默认值而不是删 cookie |
| 图片屏生成一次后天气缓存全丢 | `build_frame` 仍按旧格式覆盖缓存，改为走 `_cache_put` 分桶写入 |
| 大时钟换科技字体后溢出 | `@font-face` 异步加载，首屏量的是回退字体；加每秒 `fit()` 宽度守卫 + 前两秒补量 |
| 旋转横屏后外接矩形不对 | 舞台尺寸取 `vh × vw` 并居中定位，旋转 90° 后正好铺满 `758 × 900` |
| 时间字符底下多一条线 | KPW1 浏览器给链接画下划线且 CSS 压不掉，时间区域从 `<a>` 改回 `div` + `onclick` |

## 9. 改完怎么验

1. `python -m py_compile app.py`；
2. 部署后 `curl` 确认 `/kindle/ui`、`/kindle/clock`、`/kindle/weather`、`/kindle/settings` 都是 200；
3. Playwright 758 × 900 截图，确认 `scrollHeight - clientHeight == 0`；大时钟页另测 `?rot=1` / `?rot=-1` 与 5 种字体都零溢出；
4. 把城市换成「乌鲁木齐 / Guangzhou」、温度换成 `-12°`，确认仍在同一行且不溢出；
5. 用不同时区的浏览器环境（如 `TZ=UTC` / `TZ=America/New_York`）打开，确认时间仍是北京时间。

具体命令见 [部署文档第 6 节](deployment.md#6-验证排版)。
