#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kindle 日历+天气信息屏 —— 一体化 Web 上位机

一个程序同时提供:
  1. Web UI (http://<电脑IP>:9878/)  配置城市/刷新间隔/预览/推送
  2. Kindle 服务端 (/kindle/frame.png, /kindle/state.txt, /heartbeat)
  3. 渲染引擎 (日历+天气 -> 758x1024 单色 PNG)

启动: python app.py
"""
from __future__ import annotations

import json
import calendar
import socket
import time
import sys
import urllib.parse
import threading
from datetime import datetime, date
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse, Response, RedirectResponse
from fastapi.staticfiles import StaticFiles

HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "config.json"
FRAME_FILE = HERE / "frame.png"
STATUS_FILE = HERE / "status.json"
WEATHER_CACHE = HERE / "weather_cache.json"
CTL_FILE = Path("E:/sidecard.ctl")   # USB 兜底(NAS/Linux 上自动跳过)

import weather as wx
from panel_render import render_panel, WEATHER_MAP

try:
    from lunar_python import Lunar as _Lunar
except Exception:                    # 缺库时农历降级为空,不影响主界面
    _Lunar = None

app = FastAPI(title="Kindle Panel")

# ---------- 天气图标 ----------
# 和风 QWeather Icons(开源,CC BY 4.0)预渲染为黑白 PNG 放在 icons/。
# 数据源仍是 Open-Meteo 的 WMO weather_code,只做造型映射,无需和风 API key。
WMO_TO_QWEATHER = {
    0: (100, 150), 1: (103, 153), 2: (101, 151), 3: (104, 104),
    45: (501, 501), 48: (501, 501),
    51: (309, 309), 53: (309, 309), 55: (309, 309),
    56: (313, 313), 57: (313, 313),
    61: (305, 305), 63: (306, 306), 65: (307, 307),
    66: (313, 313), 67: (313, 313),
    71: (400, 400), 73: (401, 401), 75: (402, 402), 77: (407, 407),
    80: (300, 300), 81: (301, 301), 82: (301, 301),
    85: (407, 407), 86: (407, 407),
    95: (302, 302), 96: (304, 304), 99: (304, 304),
}


def _icon_code(code: int, is_day: int = 1) -> str:
    """WMO code + 昼夜 -> 本地图标编号;文件缺失时回落到 999(未知)。"""
    pair = WMO_TO_QWEATHER.get(int(code or 0), (999, 999))
    n = pair[0] if int(is_day or 0) else pair[1]
    if not (HERE / "icons" / ("%d.png" % n)).exists():
        n = 999
    return str(n)


if (HERE / "icons").exists():
    app.mount("/kindle/icons", StaticFiles(directory=str(HERE / "icons")), name="icons")
if (HERE / "fonts").exists():
    app.mount("/kindle/fonts", StaticFiles(directory=str(HERE / "fonts")), name="fonts")

# 时钟字体样式(设置页可切换)
CLOCK_STYLES = [("bold", "粗黑"), ("tech", "科技"), ("digital", "数码管"),
                ("serif", "衬线经典"), ("thin", "细体宽距")]

_lock = threading.Lock()


# ---------- 配置 ----------
def load_config() -> dict:
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"city": "北京", "latitude": 39.9042, "longitude": 116.4074,
                "interval": 900, "note": "日历 · 天气", "visible": 1, "run": 1,
                "seq": 1, "last_push": None}


def save_config(cfg: dict) -> None:
    with _lock:
        CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def bump_seq(cfg: dict) -> dict:
    cfg["seq"] = int(cfg.get("seq", 1)) + 1
    return cfg


def lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("223.5.5.5", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ---------- 生成面板 ----------
def build_frame(cfg: dict | None = None, push_usb: bool = True) -> dict:
    cfg = cfg or load_config()
    wdata = None
    if cfg.get("auto_refresh_weather", True):
        try:
            wdata = wx.fetch(cfg["latitude"], cfg["longitude"], cfg.get("city", ""))
            if wdata:
                wdata["_fetched_at"] = time.time()
        except Exception as e:
            wdata = {"location": cfg.get("city", ""), "temp": None, "code": 0,
                     "tmax": None, "tmin": None, "error": str(e)[:80]}
    # 天气结果缓存,供交互页直接渲染文字天气(避免每次开页都请求 API)
    if wdata:
        try:
            WEATHER_CACHE.write_text(json.dumps(wdata, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    img = render_panel(wdata, datetime.now(), cfg.get("note", ""))
    img.save(FRAME_FILE)

    pushed = False
    if push_usb and Path("E:/").exists():
        try:
            import shutil
            shutil.copyfile(FRAME_FILE, "E:/sidecard.png")
            pushed = True
        except Exception:
            pass

    cfg["last_push"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_config(cfg)
    return {
        "ok": True,
        "pushed_usb": pushed,
        "weather": wdata,
        "time": cfg["last_push"],
        "frame_url": f"http://{lan_ip()}:9878/kindle/frame.png",
    }


# ================= Web UI =================
HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kindle 信息屏控制台</title>
<style>
  :root{--bg:#f5f6f8;--card:#fff;--ink:#1a1d21;--sub:#6b7280;--line:#e5e7eb;--accent:#2563eb;--ok:#16a34a;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;padding:24px;max-width:1100px;margin:auto}
  h1{font-size:24px;margin:0 0 4px}
  .sub{color:var(--sub);font-size:13px;margin-bottom:20px}
  .grid{display:grid;grid-template-columns:1fr 380px;gap:20px;align-items:start}
  .card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,.04)}
  .card h2{font-size:15px;margin:0 0 16px;color:var(--sub);font-weight:600;letter-spacing:.5px}
  label{display:block;font-size:13px;font-weight:600;margin:14px 0 6px}
  select,input[type=text]{width:100%;padding:10px 12px;border:1px solid var(--line);border-radius:8px;font-size:14px;background:#fff}
  input[type=range]{width:100%;accent-color:var(--accent)}
  .row{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:var(--sub);margin-top:4px}
  .val{font-size:20px;font-weight:700;color:var(--accent)}
  .btn{display:inline-block;width:100%;padding:12px;border:0;border-radius:9px;background:var(--accent);color:#fff;font-size:15px;font-weight:600;cursor:pointer;margin-top:16px}
  .btn:hover{background:#1d4ed8}
  .btn.ghost{background:#eef2ff;color:var(--accent)}
  .btn.sm{padding:8px;font-size:13px;width:auto;margin:0 6px 0 0}
  .preview{width:100%;border:1px solid var(--line);border-radius:8px;display:block;background:#eee}
  .kv{display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line);font-size:13px}
  .kv:last-child{border:0}
  .kv b{font-weight:600}
  .dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--sub);margin-right:6px}
  .dot.on{background:var(--ok)}
  .msg{margin-top:12px;font-size:13px;padding:10px;border-radius:8px;display:none}
  .msg.ok{display:block;background:#dcfce7;color:#166534}
  .msg.err{display:block;background:#fee2e2;color:#991b1b}
  code{background:#f3f4f6;padding:2px 6px;border-radius:5px;font-size:12px}
  @media(max-width:820px){.grid{grid-template-columns:1fr}}
</style>
</head>
<body>
  <h1>Kindle 信息屏控制台</h1>
  <div class="sub">日历 + 天气 · 生成图片 → Kindle 显示</div>

  <div class="grid">
    <div class="card">
      <h2>面板预览(实时)</h2>
      <img id="preview" class="preview" src="/frame.png?t=0" alt="面板预览">
      <button class="btn" onclick="generate()">生成并推送面板</button>
      <div id="msg" class="msg"></div>
    </div>

    <div>
      <div class="card">
        <h2>显示设置</h2>
        <label>城市</label>
        <select id="city" onchange="onCity()"></select>
        <label>刷新间隔</label>
        <div class="val" id="intervalLabel">15 分钟</div>
        <input type="range" id="interval" min="60" max="86400" step="60" value="900" oninput="onInterval()">
        <div class="row"><span>1分钟</span><span>省电 ←→ 及时</span><span>24小时</span></div>
        <label>底部备注</label>
        <input type="text" id="note" value="日历 · 天气">
        <button class="btn ghost" onclick="saveSettings()">保存设置</button>
      </div>

      <div class="card" style="margin-top:20px">
        <h2>Kindle 状态</h2>
        <div class="kv"><span>在线心跳</span><b id="hb">—</b></div>
        <div class="kv"><span>刷屏次数</span><b id="paint">—</b></div>
        <div class="kv"><span>Kindle IP</span><b id="kip">—</b></div>
        <div class="kv"><span>工作模式</span><b id="mode">—</b></div>
        <div style="margin-top:14px">
          <button class="btn sm ghost" onclick="control('hide')">隐藏</button>
          <button class="btn sm ghost" onclick="control('show')">显示</button>
          <button class="btn sm ghost" onclick="control('quit')">退出</button>
        </div>
      </div>

      <div class="card" style="margin-top:20px">
        <h2>Kindle 访问地址</h2>
        <div id="url" style="font-size:13px;word-break:break-all"><code>—</code></div>
        <div class="sub" style="margin-top:8px;font-size:11px">设备需连同一 WiFi;地址变化时重新生成 host 并推送</div>
      </div>
    </div>
  </div>

<script>
const CITIES = __CITIES__;
let cfg = {};

async function api(path, opt){const r=await fetch(path,opt);return r.json();}
function fmtInterval(s){if(s<3600)return Math.round(s/60)+' 分钟';return (s/3600).toFixed(s%3600?1:0)+' 小时';}

async function init(){
  cfg = await api('/api/config');
  const sel=document.getElementById('city');
  for(const name of Object.keys(CITIES)){const o=document.createElement('option');o.value=name;o.textContent=name;sel.appendChild(o);}
  sel.value=cfg.city in CITIES?cfg.city:'北京';
  document.getElementById('interval').value=cfg.interval;
  document.getElementById('intervalLabel').textContent=fmtInterval(cfg.interval);
  document.getElementById('note').value=cfg.note||'';
  document.getElementById('url').innerHTML='<code>'+await (await fetch('/api/url')).text()+'</code>';
  refreshStatus();
  setInterval(refreshStatus,5000);
}
function onCity(){}
function onInterval(){const v=+document.getElementById('interval').value;document.getElementById('intervalLabel').textContent=fmtInterval(v);}
async function saveSettings(){
  const city=document.getElementById('city').value;
  const interval=+document.getElementById('interval').value;
  const note=document.getElementById('note').value;
  const body={city,latitude:CITIES[city][0],longitude:CITIES[city][1],interval,note};
  cfg=await api('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  showMsg('设置已保存','ok');
}
async function generate(){
  showMsg('正在获取天气并生成…','ok');
  const r=await api('/api/generate',{method:'POST'});
  if(r.ok){document.getElementById('preview').src='/frame.png?t='+Date.now();showMsg('已生成'+(r.pushed_usb?'并推送到 Kindle':'（未检测到 USB，通过 WiFi 访问）'),'ok');}
  else showMsg('生成失败:'+(r.error||''),'err');
}
async function control(cmd){
  await api('/api/control/'+cmd,{method:'POST'});
  showMsg('指令已发送: '+cmd,'ok');
}
async function refreshStatus(){
  const s=await api('/api/status');
  const online=s.ts&&s.ts!=='never';
  document.getElementById('hb').innerHTML='<span class="dot '+(online?'on':'')+'"></span>'+(online?s.ts:'未连接');
  document.getElementById('paint').textContent=s.paint||'0';
  document.getElementById('kip').textContent=s.ip||'—';
  document.getElementById('mode').textContent=s.mode||'—';
}
function showMsg(t,c){const m=document.getElementById('msg');m.textContent=t;m.className='msg '+c;setTimeout(()=>m.className='msg',4000);}
init();
</script>
</body>
</html>"""

# ============ Kindle 老浏览器界面 ============
# 主界面:时间为主体 + 下方文字天气,JS 按可视高度布局,无滚动条
# 设置页独立:手动选城市 / 刷新间隔
# 兼容 5.3.9 WebKit:不用 fetch/ES6/CSS Grid;动作走独立端点 + 302 回跳
KINDLE_UI = r"""<!DOCTYPE html>
<html><head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8">
<meta name="viewport" content="width=758,initial-scale=1,user-scalable=no">
<title>Kindle 时钟 · 日历</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;}
html,body{height:100%;overflow:hidden;background:#fff;color:#000;font-family:Arial,"Microsoft YaHei",sans-serif;}
/* 开源字体:Orbitron(OFL) / DSEG7(自由许可)。老 WebKit 不支持 @font-face 时自动回退到系统字体。 */
@font-face{font-family:'KOrbitron';src:url('/kindle/fonts/Orbitron-Bold.ttf') format('truetype');}
@font-face{font-family:'KDseg';src:url('/kindle/fonts/DSEG7Classic-Bold.ttf') format('truetype');}
#wrap{height:100%;}
#top{height:52%;text-align:center;overflow:hidden;}
#bot{height:48%;overflow:hidden;padding:0 16px;border-top:1px solid #ccc;}
#cdate{color:#333;font-weight:bold;line-height:1.2;}
#clock{color:#000;line-height:1.05;}
.cs-bold{font-family:Arial,"Microsoft YaHei",sans-serif;font-weight:bold;letter-spacing:1px;}
.cs-tech{font-family:'KOrbitron',Arial,sans-serif;font-weight:bold;letter-spacing:2px;}
.cs-digital{font-family:'KDseg','Courier New',monospace;font-weight:bold;letter-spacing:3px;}
.cs-serif{font-family:Georgia,"Times New Roman",serif;font-weight:bold;letter-spacing:2px;}
.cs-thin{font-family:Arial,"Microsoft YaHei",sans-serif;font-weight:normal;letter-spacing:8px;}
#wf{width:100%;border:0;display:block;overflow:hidden;}
#caltitle{font-weight:bold;text-align:left;line-height:1.3;padding-top:8px;}
#setbtn{position:absolute;top:6px;right:8px;display:block;padding:6px;opacity:0.5;}
#setbtn img{width:30px;height:30px;border:0;}
#cal{width:100%;border-collapse:collapse;table-layout:fixed;}
#cal td{border:1px solid #ccc;text-align:center;vertical-align:middle;}
#cal thead td{border:none;color:#333;font-weight:bold;}
#cal tbody td.other{color:#bbb;}
#cal tbody td.wknd{color:#666;}
#cal tbody td.today span{display:inline-block;background:#000;color:#fff;border-radius:6px;padding:4px 12px;}
</style>
</head><body>
<a id="setbtn" href="/kindle/settings"><img src="/kindle/icons/settings.png" width="30" height="30" alt="设置"></a>
<div id="wrap">
  <div id="top">
    <div id="cdate"><span id="gd">----</span> · <span id="lunar">__LUNAR__</span></div>
    <div id="clock" class="cs-__CLOCKSTYLE__"><span id="clktxt">--:--:--</span></div>
    <iframe id="wf" src="/kindle/weather" frameborder="0" scrolling="no"></iframe>
  </div>
  <div id="bot">
    <div id="caltitle">__CALTITLE__</div>
    <table id="cal">
      <thead><tr><td>一</td><td>二</td><td>三</td><td>四</td><td>五</td><td>六</td><td>日</td></tr></thead>
      <tbody>__CALGRID__</tbody>
    </table>
  </div>
</div>
<script>
function pad(n){return (n<10?'0':'')+n;}
var WD=['星期日','星期一','星期二','星期三','星期四','星期五','星期六'];
/* 时间基准来自服务器(NAS,Asia/Shanghai,NTP 同步),不读 Kindle 本机时间/时区。
   把服务器墙钟字段当作 UTC 数值,全部用 getUTC* 读取,绕开浏览器本地时区;
   设备时钟只用来计算"经过了多少毫秒",不参与绝对时间换算。 */
var BASE=__SRVEPOCH__;
var T0=(new Date()).getTime();
var initDay=new Date(BASE).getUTCDate();
function tick(){
  var d=new Date(BASE+((new Date()).getTime()-T0));
  // 跨天时重载一次,更新农历与月历;平时只有时钟局部刷新,整页不重载
  var dy=d.getUTCDate();
  if(dy!=initDay){location.reload();return;}
  document.getElementById('clktxt').innerHTML=pad(d.getUTCHours())+':'+pad(d.getUTCMinutes())+':'+pad(d.getUTCSeconds());
  document.getElementById('gd').innerHTML=d.getUTCFullYear()+'年'+(d.getUTCMonth()+1)+'月'+dy+'日 '+WD[d.getUTCDay()];
}
// 基准:KPW1 物理宽 758px;字号以宽度为基准,高度做封顶,保证无滚动条。
function layout(){
  var W=window.innerWidth||758;
  var H=window.innerHeight||900;
  var k=W/758;
  var topH=Math.round(H*0.52);
  var botH=H-topH;
  document.getElementById('top').style.height=topH+'px';
  document.getElementById('bot').style.height=botH+'px';
  // 上半区:日期(含农历) + 大时间 + 天气内嵌页(独立刷新)
  var ds=Math.round(34*k);
  var cs=Math.min(Math.round(130*k), Math.round(topH*0.30));
  document.getElementById('cdate').style.fontSize=ds+'px';
  var cl=document.getElementById('clock');
  cl.style.fontSize=cs+'px';
  // 不同字体宽度差异大:按实际文字宽度封顶,防止数码管/科技字体溢出屏宽
  var t=document.getElementById('clktxt');
  var maxW=W-24;
  if(t.offsetWidth>maxW){
    cs=Math.max(40,Math.floor(cs*maxW/t.offsetWidth));
    cl.style.fontSize=cs+'px';
  }
  var used=Math.round(ds*1.2+cs*1.05);
  var frameH=Math.max(150,topH-used-12);
  document.getElementById('wf').style.height=frameH+'px';
  document.getElementById('top').style.paddingTop=Math.max(0,Math.round((topH-used-frameH)/2))+'px';
  // 下半区:月历标题 + 星期表头 + 6 行网格,高度精确分配
  var ct=document.getElementById('caltitle');
  ct.style.fontSize=Math.round(28*k)+'px';
  var tbl=document.getElementById('cal');
  var th=tbl.tHead.rows[0];
  var hds=th.getElementsByTagName('td');
  for(var j=0;j<hds.length;j++){hds[j].style.fontSize=Math.round(22*k)+'px';}
  var headH=Math.round(30*k);
  th.style.height=headH+'px';
  var bodyRows=tbl.tBodies[0].rows;
  var rowH=Math.max(24,Math.floor((botH-ct.offsetHeight-headH-10)/6));
  for(var r=0;r<bodyRows.length;r++){
    bodyRows[r].style.height=rowH+'px';
    var tds=bodyRows[r].getElementsByTagName('td');
    for(var c=0;c<tds.length;c++){tds[c].style.fontSize=Math.round(26*k)+'px';}
  }
}
tick();
layout();
setInterval(tick,1000);
window.onresize=layout;
</script>
</body></html>"""

KINDLE_WEATHER = r"""<!DOCTYPE html>
<html><head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8">
<meta name="viewport" content="width=758,initial-scale=1">
__AUTO_META__
<title>天气</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;}
html,body{height:100%;overflow:hidden;background:#fff;color:#000;font-family:Arial,"Microsoft YaHei",sans-serif;}
#box{height:100%;width:100%;padding:0 16px;display:table;}
#inner{display:table-cell;vertical-align:middle;}
/* 当天信息左右分栏:必须用 table,KPW1 老 WebKit 会把百分比 inline-block 错排 */
#cur{width:100%;border-collapse:collapse;table-layout:fixed;}
#cur td{vertical-align:middle;}
#left{width:60%;text-align:left;}
#sep{width:4%;text-align:center;}
#vline{width:1px;height:78px;background:#bbb;margin:0 auto;}
#right{width:36%;text-align:right;padding-left:8px;}
/* 图标 / 温度 / 城市天气 三者同一行,城市整体右移 */
#wmain{white-space:nowrap;}
#wmain img{width:104px;height:104px;vertical-align:middle;}
#wtemp{display:inline-block;font-size:76px;font-weight:bold;vertical-align:middle;margin-left:14px;}
/* 城市 / 天气描述分两行,避免与图标温度挤在一行 */
#wtop{display:inline-block;vertical-align:middle;margin-left:28px;white-space:nowrap;text-align:left;}
#wcity{display:block;font-size:24px;font-weight:bold;color:#000;line-height:1.15;}
#wdesc{display:block;font-size:18px;color:#666;line-height:1.15;margin-top:3px;}
#stats{width:100%;border-collapse:collapse;table-layout:fixed;}
#stats td{padding:3px 0;line-height:1.2;white-space:nowrap;}
#stats .lb{width:48%;text-align:right;color:#666;font-size:16px;padding-right:12px;}
#stats .vl{width:52%;text-align:right;color:#000;font-weight:bold;font-size:20px;padding-right:2px;}
#fcwrap{margin-top:12px;border-top:1px solid #ccc;padding-top:8px;}
#fc{width:100%;border-collapse:collapse;table-layout:fixed;}
#fc td{width:14.28%;text-align:center;vertical-align:middle;border-left:1px solid #eee;}
#fc td.first{border-left:none;}
#fc .d{display:block;font-size:14px;color:#333;line-height:1.2;}
#fc img{width:30px;height:30px;display:block;margin:1px auto;}
#fc .t{display:block;font-size:16px;font-weight:bold;line-height:1.2;white-space:nowrap;}
#fc .lo{color:#666;font-weight:normal;}
</style>
</head><body>
<div id="box"><div id="inner">
  <table id="cur"><tr>
    <td id="left">
      <div id="wmain">
        <img id="wicon" src="/kindle/icons/__ICON__.png" width="104" height="104" alt="">
        <span id="wtemp">__WTEMP__</span>
        <span id="wtop"><span id="wcity">__CITY__</span><span id="wdesc">__WDESC__</span></span>
      </div>
    </td>
    <td id="sep"><div id="vline"></div></td>
    <td id="right">
      <table id="stats">
        <tr><td class="lb">最高 / 最低</td><td class="vl">__WRANGE__</td></tr>
        <tr><td class="lb">湿度</td><td class="vl">__WHUM__</td></tr>
        <tr><td class="lb">风速</td><td class="vl">__WWIND__</td></tr>
        <tr><td class="lb">降水概率</td><td class="vl">__WPOP__</td></tr>
      </table>
    </td>
  </tr></table>
  <div id="fcwrap"><table id="fc"><tbody>__FORECAST__</tbody></table></div>
</div></div>
<script>
function layout(){
  var k=(window.innerWidth||758)/758;
  var im=document.getElementById('wicon');
  var tp=document.getElementById('wtemp'), wt=document.getElementById('wtop');
  var wc=document.getElementById('wcity'), wd=document.getElementById('wdesc');
  im.style.width=Math.round(104*k)+'px'; im.style.height=Math.round(104*k)+'px';
  tp.style.fontSize=Math.round(76*k)+'px'; tp.style.marginLeft=Math.round(14*k)+'px';
  wt.style.marginLeft=Math.round(28*k)+'px';
  wc.style.fontSize=Math.round(24*k)+'px';
  wd.style.fontSize=Math.round(18*k)+'px'; wd.style.marginTop=Math.round(3*k)+'px';
  document.getElementById('vline').style.height=Math.round(78*k)+'px';
  // 按子元素实际宽度测量(块级 div 的 scrollWidth 会等于父列宽,不能用来判溢出)
  function contentW(){
    return im.offsetWidth+(parseInt(tp.style.marginLeft,10)||0)+tp.offsetWidth
          +(parseInt(wt.style.marginLeft,10)||0)+wt.offsetWidth;
  }
  // 超长城市名 / 两位数负温时按比例收缩,保证始终同一行且不溢出
  var avail=document.getElementById('left').clientWidth-6, cw=contentW();
  for(var n=0;n<3 && avail>0 && cw>avail;n++){
    var r=(avail/cw)*0.98;
    var iw=Math.max(40,Math.floor(im.offsetWidth*r));
    im.style.width=iw+'px'; im.style.height=iw+'px';
    tp.style.fontSize=Math.max(28,Math.floor(parseInt(tp.style.fontSize,10)*r))+'px';
    wc.style.fontSize=Math.max(12,Math.floor(parseInt(wc.style.fontSize,10)*r))+'px';
    wd.style.fontSize=Math.max(11,Math.floor(parseInt(wd.style.fontSize,10)*r))+'px';
    cw=contentW();
  }
  var st=document.getElementById('stats'), tds=st.getElementsByTagName('td');
  for(var i=0;i<tds.length;i++){
    tds[i].style.fontSize=Math.round((tds[i].className=='lb'?16:20)*k)+'px';
  }
  var fc=document.getElementById('fc');
  var ds=fc.getElementsByTagName('span'), ims=fc.getElementsByTagName('img');
  for(var j=0;j<ds.length;j++){
    var c=ds[j].className;
    ds[j].style.fontSize=Math.round((c=='d'?14:(c=='lo'?15:16))*k)+'px';
  }
  for(var m=0;m<ims.length;m++){
    ims[m].style.width=Math.round(30*k)+'px'; ims[m].style.height=Math.round(30*k)+'px';
  }
}
layout();window.onresize=layout;
</script>
</body></html>"""


SETTINGS_UI = r"""<!DOCTYPE html>
<html><head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8">
<meta name="viewport" content="width=758,initial-scale=1">
<title>设置</title>
<style>
*{margin:0;padding:0;}
body{background:#fff;color:#000;font-family:Arial,"Microsoft YaHei",sans-serif;padding:12px;}
h1{font-size:28px;margin-bottom:4px;}
h2{font-size:20px;margin:13px 0 7px;border-bottom:2px solid #000;padding-bottom:4px;}
.grid{font-size:0;}
.grid a{display:inline-block;font-size:17px;padding:9px 13px;margin:3px;border:2px solid #888;text-decoration:none;color:#000;min-width:84px;text-align:center;}
.grid a.on{background:#000;color:#fff;border-color:#000;}
.back{display:inline-block;font-size:20px;padding:11px 20px;margin:13px 0 6px;background:#000;color:#fff;text-decoration:none;}
.tip{font-size:14px;color:#555;margin-top:7px;line-height:1.5;}
.frm{margin:6px 0 2px;}
.frm .txt{font-size:20px;padding:8px 12px;border:2px solid #888;width:300px;}
.frm .sub{font-size:20px;padding:8px 18px;border:2px solid #000;background:#000;color:#fff;}
.msg{font-size:17px;color:#000;margin-top:6px;font-weight:bold;}
/* 时钟字体预览:与主界面共用同一套字体定义 */
@font-face{font-family:'KOrbitron';src:url('/kindle/fonts/Orbitron-Bold.ttf') format('truetype');}
@font-face{font-family:'KDseg';src:url('/kindle/fonts/DSEG7Classic-Bold.ttf') format('truetype');}
.cs-bold{font-family:Arial,"Microsoft YaHei",sans-serif;font-weight:bold;letter-spacing:1px;}
.cs-tech{font-family:'KOrbitron',Arial,sans-serif;font-weight:bold;letter-spacing:2px;}
.cs-digital{font-family:'KDseg','Courier New',monospace;font-weight:bold;letter-spacing:3px;}
.cs-serif{font-family:Georgia,"Times New Roman",serif;font-weight:bold;letter-spacing:2px;}
.cs-thin{font-family:Arial,"Microsoft YaHei",sans-serif;font-weight:normal;letter-spacing:8px;}
#pvbox{margin:9px 0 2px;border:1px solid #ccc;padding:8px 10px;text-align:center;}
#pvlabel{font-size:15px;color:#666;margin-bottom:4px;}
#pv{font-size:42px;line-height:1.25;color:#000;white-space:nowrap;}
</style>
</head><body>
<h1>设置</h1>
<div class="tip">当前 __CURCITY__ · 时间来自服务器</div>
<h2>自定义城市</h2>
<form class="frm" action="/kindle/act/setcity" method="get" accept-charset="utf-8">
  <input class="txt" type="text" name="q" size="16" value="">
  <input class="sub" type="submit" value="查找并应用">
</form>
<div class="msg">__MSG__</div>
<h2>天气刷新</h2>
<div class="grid">__REFRESH__</div>
<div class="tip">仅天气模块刷新</div>
<h2>时钟字体</h2>
<div class="grid" id="sty">__STYLES__</div>
<div id="pvbox">
  <div id="pvlabel">预览 · __STYLENAME__</div>
  <div id="pv" class="cs-__STYLECLS__"><span id="pvt">__PVTIME__</span></div>
</div>
<a class="back" href="/kindle/ui">← 返回主界面</a>
<script>
function pv(n,label){
  document.getElementById('pv').className='cs-'+n;
  document.getElementById('pvlabel').innerHTML='预览 · '+label;
  var as=document.getElementById('sty').getElementsByTagName('a');
  for(var i=0;i<as.length;i++){as[i].className=(as[i].getAttribute('data-s')==n?'on':'');}
  return true;
}
function pad(n){return (n<10?'0':'')+n;}
var PVBASE=__PVEPOCH__;
var PVT0=(new Date()).getTime();
function tick(){
  var d=new Date(PVBASE+((new Date()).getTime()-PVT0));
  document.getElementById('pvt').innerHTML=pad(d.getUTCHours())+':'+pad(d.getUTCMinutes())+':'+pad(d.getUTCSeconds());
}
tick();setInterval(tick,1000);
</script>
</body></html>"""

NOSTORE = {"Cache-Control": "no-store"}


def _server_wall_ms(dt: datetime) -> int:
    """把服务器本地墙钟时间当作 UTC 换算成毫秒,供浏览器用 getUTC* 读取。

    这样即使 Kindle 被设成 UTC 时区或本机时间不准,页面显示的仍是
    NAS(Asia/Shanghai,NTP 同步)的墙上时间。
    """
    return int(calendar.timegm(dt.timetuple())) * 1000


def _lunar_text(now: datetime) -> str:
    """返回传统农历写法,如 '农历冬月初二';缺库或异常时返回空串。"""
    if _Lunar is None:
        return ""
    try:
        l = _Lunar.fromDate(now)
        month = ("闰" if l.getMonth() < 0 else "") + l.getMonthInChinese()
        return "农历%s月%s" % (month, l.getDayInChinese())
    except Exception:
        return ""


def _calendar_html(now: datetime) -> str:
    """生成 6 行 x 7 列月历 tbody(周一起始),含前后月补位与今日高亮。"""
    y, mo, today = now.year, now.month, now.day
    first_wd = date(y, mo, 1).weekday()                  # 周一=0
    days = calendar.monthrange(y, mo)[1]
    if mo == 1:
        py, pm = y - 1, 12
    else:
        py, pm = y, mo - 1
    prev_days = calendar.monthrange(py, pm)[1]

    cells = [(prev_days - first_wd + 1 + i, "other") for i in range(first_wd)]
    for d in range(1, days + 1):
        wd = date(y, mo, d).weekday()
        cls = "today" if d == today else ("wknd" if wd >= 5 else "")
        cells.append((d, cls))
    nxt = 1
    while len(cells) < 42:
        cells.append((nxt, "other"))
        nxt += 1

    rows = []
    for r in range(6):
        tds = []
        for d, cls in cells[r * 7:(r + 1) * 7]:
            if cls == "today":
                tds.append('<td class="today"><span>%d</span></td>' % d)
            elif cls:
                tds.append('<td class="%s">%d</td>' % (cls, d))
            else:
                tds.append('<td>%d</td>' % d)
        rows.append("<tr>" + "".join(tds) + "</tr>")
    return "".join(rows)


def _refresh_weather_if_stale(min_age: int = 30) -> None:
    """天气模块专用:距上次抓取不足 min_age 秒则复用缓存,避免频繁打 API。"""
    ts = 0.0
    try:
        if WEATHER_CACHE.exists():
            ts = float(json.loads(WEATHER_CACHE.read_text(encoding="utf-8"))
                       .get("_fetched_at", 0) or 0)
    except Exception:
        ts = 0.0
    if ts and (time.time() - ts) < min_age:
        return
    cfg = load_config()
    try:
        wdata = wx.fetch(cfg["latitude"], cfg["longitude"], cfg.get("city", ""))
        wdata["_fetched_at"] = time.time()
        WEATHER_CACHE.write_text(json.dumps(wdata, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _forecast_html(raw: dict) -> str:
    """7 日预报一行:星期 + 黑白图标 + 最高/最低气温。"""
    rows = raw.get("forecast") or []
    if not rows:
        return '<tr><td colspan="7">暂无 7 日预报数据</td></tr>'
    wd = "一二三四五六日"
    tds = []
    for i, f in enumerate(rows[:7]):
        try:
            d = date.fromisoformat(str(f.get("date", ""))[:10])
            label = "今天" if i == 0 else ("周" + wd[d.weekday()])
        except Exception:
            label = "第%d天" % (i + 1)
        icon = _icon_code(f.get("code", 0), 1)   # 预报统一用白天图标
        hi, lo = f.get("tmax"), f.get("tmin")
        hit = "%d°" % round(hi) if hi is not None else "--°"
        lot = "%d°" % round(lo) if lo is not None else "--°"
        tds.append(
            '<td class="%s"><span class="d">%s</span>'
            '<img src="/kindle/icons/%s.png" width="30" height="30" alt="">'
            '<span class="t">%s <span class="lo">%s</span></span></td>'
            % ("first" if i == 0 else "", label, icon, hit, lot))
    return "<tr>" + "".join(tds) + "</tr>"


def _weather_text() -> dict:
    """返回主界面文字渲染所需的全部天气字段。"""
    w = None
    try:
        if WEATHER_CACHE.exists():
            w = json.loads(WEATHER_CACHE.read_text(encoding="utf-8"))
    except Exception:
        pass
    if not w:
        try:
            cfg = load_config()
            w = wx.fetch(cfg["latitude"], cfg["longitude"], cfg.get("city", ""))
        except Exception:
            pass
    if not w:
        w = {}

    def deg(v):
        return "--°" if v is None else ("%d°" % round(v))

    def hhmm(s):
        return s[11:16] if isinstance(s, str) and len(s) >= 16 else "--:--"

    code = int(w.get("code", 0) or 0)
    desc = WEATHER_MAP.get(code, ("未知", ""))[0]
    hi, lo = w.get("tmax"), w.get("tmin")
    rng = ("%s / %s" % (deg(hi), deg(lo))) if hi is not None and lo is not None else "--°"
    pop = w.get("pop")
    uv = w.get("uv")
    return {
        "desc": desc,
        "temp": deg(w.get("temp")),
        "feel": deg(w.get("feels")),
        "range": rng,
        "humidity": ("%d%%" % round(w["humidity"])) if w.get("humidity") is not None else "--",
        "wind": ("%g km/h" % w["wind"]) if w.get("wind") is not None else "--",
        "pop": ("%d%%" % round(pop)) if pop is not None else "--",
        "uv": ("%g" % round(uv, 1)) if uv is not None else "--",
        "sunrise": hhmm(w.get("sunrise")),
        "sunset": hhmm(w.get("sunset")),
    }


@app.get("/kindle/act/{a}")
def kindle_act(a: str, q: str = ""):
    """动作端点:执行后 302 回跳,避免 URL 带参数被 meta refresh 重复执行。"""
    cfg = load_config()
    if a == "setcity":
        q = (q or "").strip()
        if q:
            try:
                hit = wx.geocode(q)
            except Exception:
                hit = None
            if hit and hit.get("latitude") is not None:
                cfg["city"] = hit["city"]
                cfg["latitude"] = hit["latitude"]
                cfg["longitude"] = hit["longitude"]
                bump_seq(cfg)
                save_config(cfg)
                try:
                    build_frame(cfg, push_usb=False)
                except Exception:
                    pass
                return RedirectResponse(
                    "/kindle/settings?msg=" + urllib.parse.quote("已设置为 " + hit["city"]),
                    status_code=302)
            return RedirectResponse(
                "/kindle/settings?msg=" + urllib.parse.quote("未找到:" + q),
                status_code=302)
        return RedirectResponse("/kindle/settings", status_code=302)
    if a == "refresh":
        try:
            build_frame(cfg, push_usb=False)
        except Exception:
            pass
        return RedirectResponse("/kindle/ui", status_code=302)
    if a.startswith("city_"):
        name = a[5:]
        if name in wx.CITIES:
            cfg["city"] = name
            cfg["latitude"] = wx.CITIES[name][0]
            cfg["longitude"] = wx.CITIES[name][1]
            bump_seq(cfg)
            save_config(cfg)
            try:
                build_frame(cfg, push_usb=False)
            except Exception:
                pass
        return RedirectResponse("/kindle/settings", status_code=302)
    if a.startswith("style_"):
        name = a[6:]
        if name in [n for n, _ in CLOCK_STYLES]:
            cfg["clock_style"] = name
            save_config(cfg)
        return RedirectResponse("/kindle/settings", status_code=302)
    if a.startswith("auto_"):
        sec = a[5:]
        cfg["ui_refresh"] = int(sec) if sec.isdigit() else 0
        save_config(cfg)
        return RedirectResponse("/kindle/settings", status_code=302)
    return RedirectResponse("/kindle/ui", status_code=302)


@app.get("/kindle/weather", response_class=HTMLResponse)
def kindle_weather():
    """天气模块独立页:由主页面 iframe 嵌入,只有此页按间隔自刷新。"""
    cfg = load_config()
    auto = int(cfg.get("ui_refresh", 0) or 0)
    _refresh_weather_if_stale()
    w = _weather_text()
    raw = {}
    try:
        if WEATHER_CACHE.exists():
            raw = json.loads(WEATHER_CACHE.read_text(encoding="utf-8"))
    except Exception:
        pass
    icon = _icon_code(raw.get("code", 0), raw.get("is_day", 1))
    auto_meta = ('<meta http-equiv="refresh" content="%d;url=/kindle/weather">' % auto) if auto > 0 else ""
    html = KINDLE_WEATHER
    html = html.replace("__AUTO_META__", auto_meta)
    html = html.replace("__ICON__", icon)
    html = html.replace("__FORECAST__", _forecast_html(raw))
    html = html.replace("__CITY__", cfg.get("city", ""))
    for key, val in [
        ("WDESC", w["desc"]), ("WTEMP", w["temp"]),
        ("WRANGE", w["range"]), ("WHUM", w["humidity"]),
        ("WWIND", w["wind"]), ("WPOP", w["pop"]),
    ]:
        html = html.replace("__%s__" % key, val)
    return HTMLResponse(html, headers=NOSTORE)


@app.get("/kindle/ui", response_class=HTMLResponse)
def kindle_ui():
    cfg = load_config()
    style = cfg.get("clock_style", "bold")
    if style not in [n for n, _ in CLOCK_STYLES]:
        style = "bold"
    now = datetime.now()
    html = KINDLE_UI
    html = html.replace("__CLOCKSTYLE__", style)
    html = html.replace("__LUNAR__", _lunar_text(now))
    html = html.replace("__CALTITLE__", "%d年%d月" % (now.year, now.month))
    html = html.replace("__CALGRID__", _calendar_html(now))
    # 注入服务器墙钟时间作为时钟基准,Kindle 本机时间/时区不再影响显示
    html = html.replace("__SRVEPOCH__", str(_server_wall_ms(now)))
    return HTMLResponse(html, headers=NOSTORE)


@app.get("/kindle/settings", response_class=HTMLResponse)
def kindle_settings(msg: str = ""):
    cfg = load_config()
    city = cfg.get("city", "")
    auto = int(cfg.get("ui_refresh", 0) or 0)
    opts = [(0, "关闭"), (60, "1分"), (300, "5分"), (900, "15分"),
            (1800, "30分"), (3600, "1小时")]
    refresh_html = "".join(
        '<a class="%s" href="/kindle/act/auto_%d">%s</a>'
        % ("on" if auto == sec else "", sec, label)
        for sec, label in opts
    )
    style = cfg.get("clock_style", "bold")
    styles_html = "".join(
        '<a class="%s" data-s="%s" href="/kindle/act/style_%s" '
        'onclick="return pv(\'%s\',\'%s\')">%s</a>'
        % ("on" if style == n else "", n, n, n, label, label)
        for n, label in CLOCK_STYLES
    )
    html = SETTINGS_UI
    html = html.replace("__REFRESH__", refresh_html)
    html = html.replace("__STYLES__", styles_html)
    html = html.replace("__CURCITY__", city)
    html = html.replace("__MSG__", msg or "")
    html = html.replace("__STYLECLS__", style)
    html = html.replace("__STYLENAME__", dict(CLOCK_STYLES).get(style, "粗黑"))
    now = datetime.now()
    html = html.replace("__PVTIME__", now.strftime("%H:%M:%S"))
    html = html.replace("__PVEPOCH__", str(_server_wall_ms(now)))
    return HTMLResponse(html, headers=NOSTORE)


@app.get("/", response_class=HTMLResponse)
def index():
    cities_json = json.dumps(wx.CITIES, ensure_ascii=False)
    return HTML.replace("__CITIES__", cities_json)


@app.get("/api/config")
def get_config():
    return load_config()


@app.post("/api/config")
async def post_config(body: dict):
    cfg = load_config()
    allowed = ["city", "latitude", "longitude", "interval", "note",
               "auto_refresh_weather", "visible", "run", "ui_refresh",
               "clock_style"]
    for k in allowed:
        if k in body:
            cfg[k] = body[k]
    bump_seq(cfg)
    save_config(cfg)
    return cfg


@app.get("/api/url")
def get_url():
    return PlainText(f"http://{lan_ip()}:9878/kindle/frame.png")


@app.post("/api/generate")
def generate():
    try:
        return JSONResponse(build_frame(push_usb=True))
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)[:200]}, status_code=500)


@app.post("/api/control/{cmd}")
def control(cmd: str):
    cfg = load_config()
    if cmd == "hide":
        cfg["visible"] = 0
    elif cmd == "show":
        cfg["visible"] = 1
    elif cmd == "quit":
        cfg["run"] = 0
    elif cmd == "resume":
        cfg["run"] = 1
    bump_seq(cfg)
    save_config(cfg)
    # USB 兜底
    if Path("E:/").exists():
        try:
            with CTL_FILE.open("a", encoding="utf-8") as f:
                f.write(cmd + "\n")
        except Exception:
            pass
    return {"ok": True, "cmd": cmd, "seq": cfg["seq"]}


@app.get("/api/status")
def api_status():
    if STATUS_FILE.exists():
        try:
            return json.loads(STATUS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"ts": "never"}


@app.get("/weather/preview")
def weather_preview():
    cfg = load_config()
    try:
        return wx.fetch(cfg["latitude"], cfg["longitude"], cfg.get("city", ""))
    except Exception as e:
        return {"error": str(e)[:200]}


# ============ Kindle 服务端端点(兼容 Kindle 端脚本) ============
@app.get("/ping")
def ping():
    return PlainText("pong\n")


@app.get("/frame.png")
@app.get("/kindle/frame.png")
def frame():
    if FRAME_FILE.exists():
        return Response(FRAME_FILE.read_bytes(), media_type="image/png",
                        headers={"Cache-Control": "no-store"})
    return Response("no frame\n", status_code=404)


@app.get("/kindle/state.txt")
@app.get("/state.txt")
def state_txt():
    cfg = load_config()
    body = (f"interval={cfg.get('interval', 900)}\n"
            f"visible={cfg.get('visible', 1)}\n"
            f"run={cfg.get('run', 1)}\n"
            f"seq={cfg.get('seq', 1)}\n")
    return PlainText(body, headers={"Cache-Control": "no-store"})


@app.get("/heartbeat")
def heartbeat(seq: str = "", ip: str = "", paint: str = "",
              interval: str = "", mode: str = ""):
    data = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "seq": seq, "ip": ip, "paint": paint,
            "interval": interval, "mode": mode}
    with _lock:
        STATUS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return PlainText("ok\n")


@app.get("/status")
def status():
    if STATUS_FILE.exists():
        return Response(STATUS_FILE.read_bytes(), media_type="application/json")
    return Response('{"ts":"never"}', media_type="application/json")


def PlainText(text: str, headers: dict | None = None):
    return Response(text, media_type="text/plain; charset=utf-8", headers=headers or {})


def main():
    port = 9878
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    # 首次启动先生成一帧
    try:
        build_frame(push_usb=False)
    except Exception as e:
        print("[warn] 首帧生成失败:", e)
    ip = lan_ip()
    print(f"[ready] Web UI   : http://{ip}:{port}/")
    print(f"[ready] Kindle   : http://{ip}:{port}/kindle/frame.png")
    print("[ready] Ctrl+C to stop.")
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")


if __name__ == "__main__":
    main()
