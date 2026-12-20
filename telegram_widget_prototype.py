"""Isolated Telegram HTML Widget visual prototype for PM NBA cards."""
import json
import os
import urllib.request
import zlib
from html import escape

def build_widget_html(data=None):
    data = data or {
        "away": "湖人", "away_animal": "🐷", "away_price": "35¢", "away_prob": "35%",
        "home": "掘金", "home_animal": "🐑", "home_price": "66¢", "home_prob": "66%",
        "status": "未开始", "time": "12月20日 10:00（北京时间）",
        "volume": "$128,430", "liquidity": "$84,210",
        "bid": "34¢", "ask": "36¢", "spread": "2¢",
        "updated": "演示数据 · 非实时赔率",
        "event_url": "https://polymarket.com/"
    }
    fields = {
        "STATUS": "● " + str(data.get("status", "未开始")),
        "TIME": data.get("time", "—"), "AWAY_ANIMAL": data.get("away_animal", "❔"),
        "AWAY": data.get("away", "客队"), "AWAY_PRICE": data.get("away_price", "—"),
        "AWAY_PROB": data.get("away_prob", "—"), "HOME_ANIMAL": data.get("home_animal", "❔"),
        "HOME": data.get("home", "主队"), "HOME_PRICE": data.get("home_price", "—"),
        "HOME_PROB": data.get("home_prob", "—"), "VOLUME": data.get("volume", "—"),
        "LIQUIDITY": data.get("liquidity", "—"), "BID": data.get("bid", "—"),
        "ASK": data.get("ask", "—"), "SPREAD": data.get("spread", "—"),
        "UPDATED": data.get("updated", "—")
    }
    html = """<div class="wrap">
<div class="top"><div><div class="eyebrow">PM NBA · MATCH MARKET</div><div class="heading">比赛详情</div></div><span class="live">{{STATUS}}</span></div>
<div class="time">{{TIME}}</div>
<div class="teams">
<section class="team away"><div class="animal">{{AWAY_ANIMAL}}</div><div class="name">{{AWAY}}</div><div class="price">{{AWAY_PRICE}}</div><div class="prob">胜出概率 {{AWAY_PROB}}</div></section>
<section class="team home"><div class="animal">{{HOME_ANIMAL}}</div><div class="name">{{HOME}}</div><div class="price">{{HOME_PRICE}}</div><div class="prob">胜出概率 {{HOME_PROB}}</div></section>
</div>
<div class="section-title">市场数据</div>
<div class="stats">
<div class="stat"><span>24小时成交量</span><b>{{VOLUME}}</b></div>
<div class="stat"><span>市场流动性</span><b>{{LIQUIDITY}}</b></div>
<div class="stat"><span>最佳买价</span><b>{{BID}}</b></div>
<div class="stat"><span>最佳卖价</span><b>{{ASK}}</b></div>
<div class="stat"><span>买卖价差</span><b>{{SPREAD}}</b></div>
<div class="stat"><span>数据来源</span><b>Polymarket CLOB</b></div>
</div>
<div class="footer"><span>更新时间：{{UPDATED}}</span><button id="open">打开 PM 市场 ↗</button></div>
<div class="note">赔率卡片原型 · 刷新交互尚未接入</div>
</div>
<style>
*{box-sizing:border-box}
.wrap{font-family:system-ui,sans-serif;color:var(--tg-theme-text-color);padding:12px;background:var(--tg-theme-bg-color)}
.top{display:flex;justify-content:space-between;align-items:center}
.eyebrow{font-size:10px;letter-spacing:1.2px;color:var(--tg-theme-hint-color);font-weight:700}
.heading{font-size:20px;font-weight:800;margin-top:3px}
.live{font-size:11px;font-weight:700;color:var(--tg-theme-accent-text-color);background:var(--tg-theme-secondary-bg-color);padding:6px 9px;border-radius:20px}
.time{font-size:12px;color:var(--tg-theme-hint-color);margin:9px 0 13px}
.teams{display:grid;grid-template-columns:1fr 1fr;gap:9px}
.team{min-width:0;text-align:center;padding:12px 5px 11px;border-radius:13px;background:var(--tg-theme-secondary-bg-color);border:1px solid var(--tg-theme-section-separator-color)}
.animal{font-size:24px}.name{font-size:14px;font-weight:750;margin-top:4px;white-space:nowrap}
.price{font-size:29px;font-weight:850;letter-spacing:-1px;margin-top:7px}
.away .price{color:var(--tg-theme-link-color)}.home .price{color:var(--tg-theme-accent-text-color)}
.prob{font-size:10px;color:var(--tg-theme-hint-color);margin-top:1px}
.section-title{font-size:13px;font-weight:750;margin:15px 0 7px}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:1px 12px;border-top:1px solid var(--tg-theme-section-separator-color)}
.stat{display:flex;flex-direction:column;gap:3px;padding:8px 0;border-bottom:1px solid var(--tg-theme-section-separator-color);min-width:0}
.stat span{font-size:10px;color:var(--tg-theme-hint-color)}
.stat b{font-size:13px;font-weight:700;overflow-wrap:anywhere}
.footer{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:11px}
.footer span{font-size:10px;color:var(--tg-theme-hint-color);min-width:0}
button{border:0;border-radius:9px;padding:8px 10px;background:var(--tg-theme-button-color);color:var(--tg-theme-button-text-color);font:600 11px system-ui;white-space:nowrap}
.note{font-size:9px;color:var(--tg-theme-hint-color);margin-top:9px;text-align:center}
</style>
<script>
document.getElementById("open").addEventListener("click",function(){TelegramWidget.openLink("{{EVENT_URL}}");});
</script>"""
    fields["EVENT_URL"] = data.get("event_url", "https://polymarket.com/")
    for key, value in fields.items():
        html = html.replace("{{" + key + "}}", escape(str(value), quote=True))
    raw = html.encode("utf-8")
    compressed = zlib.compress(raw, 9)
    if len(raw) > 32768 or len(compressed) > 4096:
        raise ValueError("Widget exceeds Telegram size limits: html=%d compressed=%d" % (len(raw), len(compressed)))
    return html

def send_demo_widget(chat_id, data=None):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    html = build_widget_html(data)
    payload = {"chat_id": chat_id, "html": html,
               "caption": "🏀 PM NBA · 赔率卡片原型（演示数据，非实时）"}
    request = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/sendWidget",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("Usage: TELEGRAM_BOT_TOKEN=... python telegram_widget_prototype.py <chat_id>")
    result = send_demo_widget(sys.argv[1])
    print("Widget sent:", result.get("ok"), "message_id:", (result.get("result") or {}).get("message_id"))
