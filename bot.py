import os,json,re,logging,asyncio,aiohttp
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from telegram import Update,InlineKeyboardButton,InlineKeyboardMarkup
from telegram.ext import Application,CommandHandler,MessageHandler,CallbackQueryHandler,ContextTypes,filters
TOKEN=os.getenv("TELEGRAM_BOT_TOKEN","").strip(); G="https://gamma-api.polymarket.com"; C="https://clob.polymarket.com"; TAG=os.getenv("NBA_TAG_ID","745")
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),format="%(asctime)s %(levelname)s %(message)s")
for n in ("httpx","httpcore","telegram","telegram.ext"): logging.getLogger(n).setLevel(logging.WARNING)
log=logging.getLogger("nba-bot"); HTTP=None; MARKETS=[]
ALIASES={"掘金":"nuggets","金":"nuggets","丹佛":"nuggets","nuggets":"nuggets","开拓者":"trail blazers","波特兰":"trail blazers","blazers":"trail blazers","湖人":"lakers","湖":"lakers","快船":"clippers","勇士":"warriors","太阳":"suns","独行侠":"mavericks","火箭":"rockets","马刺":"spurs","雷霆":"thunder","森林狼":"timberwolves","灰熊":"grizzlies","熊":"grizzlies","鹈鹕":"pelicans","国王":"kings","爵士":"jazz","雄鹿":"bucks","凯尔特人":"celtics","尼克斯":"knicks","篮网":"nets","76人":"76ers","骑士":"cavaliers","步行者":"pacers","活塞":"pistons","公牛":"bulls","老鹰":"hawks","热火":"heat","魔术":"magic","黄蜂":"hornets","奇才":"wizards","猛龙":"raptors","奇":"wizards","凯":"celtics","勇":"warriors","船":"clippers","牛":"bulls","网":"nets","鹿":"bucks","雷":"thunder","狼":"timberwolves","侠":"mavericks","火":"rockets","刺":"spurs","鹰":"hawks","热":"heat","魔":"magic","蜂":"hornets","龙":"raptors","王":"kings","爵":"jazz","步":"pacers","活":"pistons","骑":"cavaliers","尼":"knicks","鹈":"pelicans"}
CN={"nuggets":"掘金","trail blazers":"开拓者","blazers":"开拓者","lakers":"湖人","clippers":"快船","warriors":"勇士","suns":"太阳","mavericks":"独行侠","rockets":"火箭","spurs":"马刺","thunder":"雷霆","timberwolves":"森林狼","grizzlies":"灰熊","pelicans":"鹈鹕","kings":"国王","jazz":"爵士","bucks":"雄鹿","celtics":"凯尔特人","knicks":"尼克斯","nets":"篮网","76ers":"76人","cavaliers":"骑士","pacers":"步行者","pistons":"活塞","bulls":"公牛","hawks":"老鹰","heat":"热火","magic":"魔术","hornets":"黄蜂","wizards":"奇才","raptors":"猛龙"}
EX=re.compile(r"spread|\bo/?u\b|over/under|total points|player|rebounds|assists|3-pointers|quarter|first half|team total|handicap",re.I)
async def get(url,p=None):
 async with HTTP.get(url,params=p) as r:r.raise_for_status();return await r.json()
def arr(x):
 if isinstance(x,list):return x
 try:return json.loads(x or "[]")
 except:return []
def team_names(m):
 o=[str(x).strip() for x in m["outcomes"]]
 if len(o)>1 and o[0].lower() not in ("yes","no") and o[1].lower() not in ("yes","no"):return o[0],o[1]
 for s in (m["q"],m["title"]):
  p=re.split(r"\s+vs\.?\s+|\s+v\s+",s,maxsplit=1,flags=re.I)
  if len(p)==2:return p[0].strip(" :-"),p[1].strip(" :-")
 return "YES","NO"
def cn(s):
 for k,v in CN.items():
  if k in s.lower():return v
 return s
def team_key(s):
 t=str(s).lower().replace(".","").replace("'","").strip()
 for phrase,key in {
  "los angeles lakers":"lakers","la lakers":"lakers",
  "los angeles clippers":"clippers","la clippers":"clippers",
  "golden state warriors":"warriors","new york knicks":"knicks",
  "brooklyn nets":"nets","oklahoma city thunder":"thunder",
  "new orleans pelicans":"pelicans","san antonio spurs":"spurs",
  "portland trail blazers":"trail blazers","trail blazers":"trail blazers",
  "minnesota timberwolves":"timberwolves","memphis grizzlies":"grizzlies",
  "philadelphia 76ers":"76ers","philadelphia sixers":"76ers",
  "phoenix suns":"suns","dallas mavericks":"mavericks",
  "indiana pacers":"pacers","milwaukee bucks":"bucks",
  "boston celtics":"celtics","washington wizards":"wizards",
  "cleveland cavaliers":"cavaliers","sacramento kings":"kings",
  "atlanta hawks":"hawks","charlotte hornets":"hornets",
  "orlando magic":"magic","miami heat":"heat","chicago bulls":"bulls",
  "detroit pistons":"pistons","toronto raptors":"raptors",
  "denver nuggets":"nuggets","utah jazz":"jazz","houston rockets":"rockets"
 }.items():
  if phrase in t:return key
 return t
ANIMALS={"celtics":"🐕","nets":"🐐","knicks":"🐕","76ers":"🐕","raptors":"🐷","bulls":"🐎","cavaliers":"🐕","pistons":"🐍","pacers":"🐐","bucks":"🐒","hawks":"🐕","hornets":"🐉","heat":"🐉","magic":"🐍","wizards":"🐂","warriors":"🐕","clippers":"🐕","lakers":"🐷","suns":"🐒","kings":"🐷","mavericks":"🐒","rockets":"🐐","grizzlies":"🐷","pelicans":"🐉","spurs":"🐐","nuggets":"🐐","timberwolves":"🐍","thunder":"🐐","trail blazers":"🐕","jazz":"🐅"}
SCHEDULE_CACHE={}
async def schedule_source(day):
 cached=SCHEDULE_CACHE.get(day.isoformat())
 if cached and (datetime.now(timezone.utc)-cached["at"]).total_seconds()<900:return cached["events"]
 date=day.isoformat()
 urls=[
  f"https://www.sofascore.com/api/v1/sport/basketball/scheduled-events/{date}",
  f"https://www.sofascore.com/api/v1/sport/basketball/scheduled-events/{date}?_={int(datetime.now(timezone.utc).timestamp())}"
 ]
 headers={
  "User-Agent":"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
  "Accept":"application/json, text/plain, */*",
  "Referer":"https://www.sofascore.com/",
  "Origin":"https://www.sofascore.com",
  "Cache-Control":"no-cache"
 }
 last=None
 for url in urls:
  try:
   async with HTTP.get(url,headers=headers) as resp:
    resp.raise_for_status();payload=await resp.json(content_type=None)
   events={}
   for item in payload.get("events",[]):
    home=item.get("homeTeam") or {};away=item.get("awayTeam") or {}
    kh=team_key(home.get("name",""));ka=team_key(away.get("name",""))
    if not kh or not ka or kh==ka:continue
    stamp=item.get("startTimestamp")
    if not stamp:continue
    dt=datetime.fromtimestamp(int(stamp),timezone.utc).astimezone(ZoneInfo("Asia/Shanghai"))
    if dt.date()!=day:continue
    events[frozenset((kh,ka))]={"home":kh,"away":ka,"dt":dt}
   if events:
    SCHEDULE_CACHE[date]={"at":datetime.now(timezone.utc),"events":events}
    log.info("SofaScore loaded %d NBA games for %s",len(events),date)
    return events
   last=RuntimeError("SofaScore returned no matching NBA events")
  except Exception as e:
   last=e;log.warning("SofaScore schedule request failed: %s",e)
 log.warning("SofaScore unavailable for %s; use right-hand team as home per display convention: %s",date,last)
 return {}

async def load():
 global MARKETS
 try:
  d=await get(G+"/events",{"tag_id":TAG,"closed":"false","limit":100,"order":"startTime","ascending":"true"})
  evs=d if isinstance(d,list) else d.get("events",[])
 except Exception as e:log.warning("NBA event lookup: %s",e);evs=[]
 if not evs:
  d=await get(G+"/events",{"closed":"false","limit":200,"order":"volume24hr","ascending":"false"})
  evs=d if isinstance(d,list) else d.get("events",[])
  evs=[e for e in evs if "nba" in str(e.get("title","")).lower() or "basketball" in str(e.get("slug","")).lower()]
 found={}
 for ev in evs:
  title=ev.get("title") or ev.get("name") or "NBA"
  for m in ev.get("markets",[]) or []:
   q=m.get("question") or m.get("groupItemTitle") or title
   if m.get("closed") or m.get("active") is False or EX.search(q):continue
   ids=arr(m.get("clobTokenIds"));out=arr(m.get("outcomes"))
   if not ids and isinstance(m.get("tokens"),list):ids=[x.get("token_id") for x in m["tokens"]];out=[x.get("outcome") for x in m["tokens"]]
   if not ids or not (re.search(r"\bvs\.?",q,re.I) or (len(out)>1 and out[0].lower() not in ("yes","no") and out[1].lower() not in ("yes","no"))):continue
   found[str(ids[0])]={"title":title,"q":q,"slug":m.get("slug") or ev.get("slug",""),"yes":str(ids[0]),"no":str(ids[1]) if len(ids)>1 else "","outcomes":out,"id":str(m.get("id") or ""),"vol":float(m.get("volume24hr") or m.get("volume24h") or 0),"liq":float(m.get("liquidity") or 0),"start_at":ev.get("startTime") or ev.get("startDate") or m.get("gameStartTime") or m.get("startDate") or ""}
 MARKETS=list(found.values())[:300];log.info("Loaded %d NBA winner markets",len(MARKETS))
async def price(t):
 if not t:return None
 try:
  d=await get(C+"/price",{"token_id":t,"side":"BUY"});return float(d["price"]) if d.get("price") is not None else None
 except:return None
def fmt(p):return "—" if p is None else f"{p*100:.0f}¢"
def alias(s):
 t=s.strip().lower()
 for a in sorted(ALIASES,key=len,reverse=True):
  if a in t:return ALIASES[a]
 return t
async def render(m):
 a,b=team_names(m);pa,pb=await asyncio.gather(price(m["yes"]),price(m["no"]))
 if pb is None and pa is not None:pb=1-pa
 msg=f"🏀 **{cn(a)} vs {cn(b)}**\n\n🔵 {cn(a)}：**{fmt(pa)}**\n🔴 {cn(b)}：**{fmt(pb)}**\n\n24小时成交量：$"+f"{m['vol']:,.0f}"+f"\n流动性：$"+f"{m['liq']:,.0f}"+f"\n[打开 Polymarket 大盘](https://polymarket.com/event/{m['slug']})"
 key=m["id"] or m["yes"]
 if len(key)>55:key=m["yes"][:45]
 return msg,InlineKeyboardMarkup([[InlineKeyboardButton("🔄 刷新价格",callback_data="r:"+key)]])
async def start(u,c):await u.message.reply_text("🏀 PM NBA 大盘监控\n直接发送球队名查询，例如：掘金、湖人、凯尔特人。\n发送“明天”或 /tomorrow 查看明日比赛目录。\n/today 查看当前胜负盘。\n行情只显示两队胜负价格，可点刷新按钮。")
async def today(u,c):
 await load();lines=["🏀 当前 NBA 胜负大盘"]
 for m in MARKETS[:30]:
  a,b=team_names(m);lines.append(f"{cn(a)} vs {cn(b)}")
 await u.message.reply_text("\n".join(lines) if len(lines)>1 else "暂时没有找到 NBA 胜负盘。")

async def tomorrow(u,c):
 try:
  await load()
  tz=ZoneInfo("Asia/Shanghai")
  day=datetime.now(tz).date()+timedelta(days=1)
  official=await schedule_source(day)
  games={}
  for m in MARKETS:
   raw=m.get("start_at")
   if not raw:continue
   try:
    dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
    if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
    dt=dt.astimezone(tz)
   except Exception:continue
   if dt.date()!=day:continue
   a,b=team_names(m);ka,kb=team_key(a),team_key(b)
   pair=frozenset((ka,kb))
   event=official.get(pair)
   if event and abs((event["dt"]-dt).total_seconds())<=4*3600:
    home=event["home"];game_dt=event["dt"]
   else:
    # Polymarket matchup ordering: right-hand team is treated as home when SofaScore is unavailable.
    home=kb;game_dt=dt
   if pair not in games or m["vol"]>games[pair]["m"]["vol"]:
    games[pair]={"m":m,"dt":game_dt,"a":a,"b":b,"home":home,"away":ka if home==kb else kb}
  if not games:
   await u.message.reply_text(f"📅 {day.month}月{day.day}日暂时没有找到对应的 NBA 胜负大盘。")
   return
  weekdays=["周一","周二","周三","周四","周五","周六","周日"]
  ordered=sorted(games.values(),key=lambda x:x["dt"])
  header=[f"🏀 NBA 明日赛程",f"📅 {day.month}月{day.day}日 {weekdays[day.weekday()]}｜北京时间",f"共 {len(ordered)} 场胜负大盘",""]
  cards=[]
  for i,g in enumerate(ordered,1):
   m=g["m"];a,b=team_names(m)
   pa,pb=await asyncio.gather(price(m["yes"]),price(m["no"]))
   if pb is None and pa is not None:pb=1-pa
   ka,kb=team_key(a),team_key(b)
   first=f"{ANIMALS.get(ka,'❔')} {cn(a)}"
   second=f"{ANIMALS.get(kb,'❔')} {cn(b)}"
   if ka==g["home"]:first="@"+first
   elif kb==g["home"]:second="@"+second
   else:continue
   cards.append(f"{i:02d}　🕘 {g['dt'].strftime('%H:%M')}\n🔵 {first} {fmt(pa)}　🔴 {second} {fmt(pb)}")
  for offset in range(0,len(cards),6):
   part=cards[offset:offset+6]
   body="\n\n".join(part)
   if offset==0:
    body="\n".join(header)+body
   else:
    body=f"🏀 NBA 明日赛程（续 {offset+1}-{offset+len(part)}）\n\n"+body
   await u.message.reply_text(body,disable_web_page_preview=True)
 except Exception as e:
  log.warning("tomorrow market schedule failed: %s",e)
  await u.message.reply_text("暂时无法读取赛程，请稍后再试。")
async def search(u,c):
 raw=(u.message.text or "").strip()
 if not raw:return
 if raw in ("明天","明日","明天比赛","明天赛程","明日赛程","明日比赛","明天比赛列表","赛程","比赛目录"):
  await tomorrow(u,c);return
 q=alias(raw);await load();hits=[]
 for m in MARKETS:
  a,b=team_names(m)
  if q in " ".join([m["title"],m["q"],a,b]).lower():hits.append(m)
 if not hits:await u.message.reply_text(f"暂时没有找到“{raw}”对应的胜负大盘。");return
 msg,kb=await render(hits[0]);await u.message.reply_text(msg,parse_mode="Markdown",reply_markup=kb,disable_web_page_preview=True)
async def refresh(u,c):
 q=u.callback_query;await q.answer("正在刷新…");await load();key=q.data[2:]
 m=next((x for x in MARKETS if x["id"]==key or x["yes"]==key),None)
 if not m:await q.edit_message_text("市场已更新，请重新发送球队名查询。");return
 msg,kb=await render(m);await q.edit_message_text(msg,parse_mode="Markdown",reply_markup=kb,disable_web_page_preview=True)
async def init(app):
 global HTTP
 HTTP=aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=18),headers={"User-Agent":"PM-NBA-Tracker/2.0"});await load()
async def shutdown(app):
 if HTTP:await HTTP.close()
def main():
 if not TOKEN:raise SystemExit("请先设置 TELEGRAM_BOT_TOKEN")
 app=Application.builder().token(TOKEN).post_init(init).post_shutdown(shutdown).build()
 app.add_handler(CommandHandler("start",start));app.add_handler(CommandHandler("help",start));app.add_handler(CommandHandler("today",today));app.add_handler(CommandHandler("nba",today));app.add_handler(CommandHandler("tomorrow",tomorrow))
 app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,search));app.add_handler(CallbackQueryHandler(refresh,pattern=r"^r:"));app.run_polling(drop_pending_updates=True)
if __name__=="__main__":main()
