import os,json,re,logging,asyncio,aiohttp,html
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from telegram import BotCommand,Update,InlineKeyboardButton,InlineKeyboardMarkup
from telegram.ext import Application,CommandHandler,MessageHandler,CallbackQueryHandler,ContextTypes,filters
TOKEN=os.getenv("TELEGRAM_BOT_TOKEN","").strip(); G="https://gamma-api.polymarket.com"; C="https://clob.polymarket.com"; TAG=os.getenv("NBA_TAG_ID","745")
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),format="%(asctime)s %(levelname)s %(message)s")
for n in ("httpx","httpcore","telegram","telegram.ext"): logging.getLogger(n).setLevel(logging.WARNING)
log=logging.getLogger("nba-bot"); HTTP=None; MARKETS=[]; LIVE_PRICE_META={}

ALIASES={"掘金":"nuggets","金":"nuggets","丹佛":"nuggets","nuggets":"nuggets","开拓者":"trail blazers","开拓":"trail blazers","波特兰":"trail blazers","blazers":"trail blazers","湖人":"lakers","湖":"lakers","快船":"clippers","勇士":"warriors","太阳":"suns","独行侠":"mavericks","火箭":"rockets","马刺":"spurs","雷霆":"thunder","森林狼":"timberwolves","灰熊":"grizzlies","熊":"grizzlies","鹈鹕":"pelicans","国王":"kings","爵士":"jazz","雄鹿":"bucks","凯尔特人":"celtics","尼克斯":"knicks","篮网":"nets","76人":"76ers","76":"76ers","7":"76ers","人":"76ers","骑士":"cavaliers","步行者":"pacers","活塞":"pistons","公牛":"bulls","老鹰":"hawks","热火":"heat","魔术":"magic","黄蜂":"hornets","奇才":"wizards","猛龙":"raptors","奇":"wizards","凯":"celtics","勇":"warriors","船":"clippers","牛":"bulls","网":"nets","鹿":"bucks","雷":"thunder","狼":"timberwolves","侠":"mavericks","火":"rockets","刺":"spurs","鹰":"hawks","热":"heat","魔":"magic","蜂":"hornets","龙":"raptors","王":"kings","爵":"jazz","步":"pacers","活":"pistons","骑":"cavaliers","尼":"knicks","鹈":"pelicans"}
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
 # Resolve the full team identity first. Substring matching makes "nets" match inside "hornets".
 key=team_key(s)
 return CN.get(key,s)
def team_key(s):
 t=str(s).lower().replace(".","").replace("'","").strip()
 # 固定映射：先匹配中文队名，再匹配 NBA 三字母代码和英文全名。
 aliases={
  "凯尔特人":"celtics","篮网":"nets","尼克斯":"knicks","76人":"76ers","费城76人":"76ers",
  "猛龙":"raptors","公牛":"bulls","骑士":"cavaliers","活塞":"pistons","步行者":"pacers",
  "雄鹿":"bucks","老鹰":"hawks","黄蜂":"hornets","热火":"heat","魔术":"magic","奇才":"wizards",
  "勇士":"warriors","快船":"clippers","湖人":"lakers","太阳":"suns","国王":"kings",
  "独行侠":"mavericks","火箭":"rockets","灰熊":"grizzlies","鹈鹕":"pelicans","马刺":"spurs",
  "掘金":"nuggets","森林狼":"timberwolves","雷霆":"thunder","开拓者":"trail blazers","爵士":"jazz"
 }
 for name,key in aliases.items():
  if name in t:return key
 codes={"bos":"celtics","bkn":"nets","nyk":"knicks","phi":"76ers","tor":"raptors","chi":"bulls","cle":"cavaliers","det":"pistons","ind":"pacers","mil":"bucks","atl":"hawks","cha":"hornets","cho":"hornets","mia":"heat","orl":"magic","was":"wizards","gsw":"warriors","lac":"clippers","lal":"lakers","phx":"suns","pho":"suns","sac":"kings","dal":"mavericks","hou":"rockets","mem":"grizzlies","nop":"pelicans","sas":"spurs","den":"nuggets","min":"timberwolves","okc":"thunder","por":"trail blazers","uta":"jazz","celtics":"celtics","nets":"nets","knicks":"knicks","sixers":"76ers","76ers":"76ers","raptors":"raptors","bulls":"bulls","cavaliers":"cavaliers","pacers":"pacers","pistons":"pistons","bucks":"bucks","hawks":"hawks","hornets":"hornets","heat":"heat","magic":"magic","wizards":"wizards","warriors":"warriors","clippers":"clippers","lakers":"lakers","suns":"suns","kings":"kings","mavericks":"mavericks","rockets":"rockets","grizzlies":"grizzlies","pelicans":"pelicans","spurs":"spurs","nuggets":"nuggets","timberwolves":"timberwolves","thunder":"thunder","jazz":"jazz"}
 if t in codes:return codes[t]
 for phrase,key in {
  "los angeles lakers":"lakers","la lakers":"lakers","los angeles clippers":"clippers","la clippers":"clippers",
  "golden state warriors":"warriors","new york knicks":"knicks","brooklyn nets":"nets","oklahoma city thunder":"thunder",
  "new orleans pelicans":"pelicans","san antonio spurs":"spurs","portland trail blazers":"trail blazers",
  "trail blazers":"trail blazers","minnesota timberwolves":"timberwolves","memphis grizzlies":"grizzlies",
  "philadelphia 76ers":"76ers","philadelphia sixers":"76ers","phoenix suns":"suns","dallas mavericks":"mavericks",
  "indiana pacers":"pacers","milwaukee bucks":"bucks","boston celtics":"celtics","washington wizards":"wizards",
  "cleveland cavaliers":"cavaliers","sacramento kings":"kings","atlanta hawks":"hawks","charlotte hornets":"hornets",
  "orlando magic":"magic","miami heat":"heat","chicago bulls":"bulls","detroit pistons":"pistons",
  "toronto raptors":"raptors","denver nuggets":"nuggets","utah jazz":"jazz","houston rockets":"rockets"
 }.items():
  if phrase in t:return key
 return t

ANIMALS={"celtics":"🐶","nets":"🐑","knicks":"🐶","76ers":"🐶","raptors":"🐷","bulls":"🐴","cavaliers":"🐶","pistons":"🐍","pacers":"🐑","bucks":"🐵","hawks":"🐶","hornets":"🐲","heat":"🐲","magic":"🐍","wizards":"🐮","warriors":"🐶","clippers":"🐶","lakers":"🐷","suns":"🐵","kings":"🐷","mavericks":"🐵","rockets":"🐑","grizzlies":"🐷","pelicans":"🐲","spurs":"🐑","nuggets":"🐑","timberwolves":"🐍","thunder":"🐑","trail blazers":"🐶","jazz":"🐯"}
SCHEDULE_CACHE={}
def market_is_ended(m):
 # 只按 Polymarket 的真实市场结束状态过滤；不能用开赛已过几小时推断比赛结束。
 return bool(m.get("closed")) or m.get("active") is False
async def schedule_source(day,allow_market_fallback=True):
 # 赛程唯一数据源：Polymarket Gamma 市场；不请求任何第三方体育赛程或比分接口。
 tz=ZoneInfo("Asia/Shanghai");now=datetime.now(tz);events={}
 for m in MARKETS:
  raw=m.get("start_at") or ""
  if not raw:continue
  try:
   dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
   if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
   dt=dt.astimezone(tz)
  except Exception:continue
  if dt.date()!=day:continue
  a,b=team_names(m);ka,kb=team_key(a),team_key(b)
  if ka not in ANIMALS or kb not in ANIMALS or ka==kb:continue
  if m.get("closed"):status="finished"
  elif now<dt:status=""
  elif now<=dt+timedelta(hours=4):status="inprogress"
  else:status="finished"
  events[frozenset((ka,kb))]={"home":kb,"away":ka,"dt":dt,"status":status,"home_score":None,"away_score":None}
 if events:log.info("Loaded %d Polymarket NBA markets for Beijing date %s",len(events),day)
 else:log.info("No Polymarket NBA markets for Beijing date %s",day)
 return events

async def load():
 global MARKETS
 evs=[]
 for closed in ("false",):
  try:
   d=await get(G+"/events",{"tag_id":TAG,"active":"true","closed":closed,"limit":200,"order":"startTime","ascending":"true"})
   batch=d if isinstance(d,list) else d.get("events",[])
   evs.extend(batch)
  except Exception as e:log.warning("NBA event lookup closed=%s: %s",closed,e)
 if not evs:
  for closed in ("false","true"):
   try:
    d=await get(G+"/events",{"active":"true","closed":closed,"limit":300,"order":"volume24hr","ascending":"false"})
    batch=d if isinstance(d,list) else d.get("events",[])
    evs.extend(e for e in batch if "nba" in str(e.get("title","")).lower() or "basketball" in str(e.get("slug","")).lower())
   except Exception as e:log.warning("NBA fallback event lookup: %s",e)
 found={}
 for ev in evs:
  if ev.get("closed") is True or ev.get("active") is False:continue
  title=ev.get("title") or ev.get("name") or "NBA"
  for m in ev.get("markets",[]) or []:
   q=m.get("question") or m.get("groupItemTitle") or title
   if m.get("active") is False or m.get("closed") is True:continue
   if EX.search(q):continue
   ids=arr(m.get("clobTokenIds"));out=arr(m.get("outcomes"))
   if not ids and isinstance(m.get("tokens"),list):ids=[x.get("token_id") for x in m["tokens"]];out=[x.get("outcome") for x in m["tokens"]]
   if not ids or not (re.search(r"\\bvs\\.?",q,re.I) or (len(out)>1 and str(out[0]).lower() not in ("yes","no") and str(out[1]).lower() not in ("yes","no"))):continue
   start_at=m.get("gameStartTime") or ev.get("startTime") or m.get("startDate") or ev.get("startDate") or ""
   market={"title":title,"q":q,"slug":m.get("slug") or ev.get("slug",""),"yes":str(ids[0]),"no":str(ids[1]) if len(ids)>1 else "","outcomes":out,"id":str(m.get("id") or ""),"vol":float(m.get("volume24hr") or m.get("volume24h") or 0),"liq":float(m.get("liquidity") or 0),"start_at":start_at,"closed":bool(m.get("closed") or ev.get("closed")),"active":bool(m.get("active",ev.get("active",True)))}
   if market_is_ended(market):continue
   found[str(ids[0])]=market
 MARKETS=list(found.values())[:500];log.info("Loaded %d active Polymarket NBA winner markets",len(MARKETS))

async def polymarket_display_price(token):
 """Fetch a fresh CLOB order book; never substitute Gamma snapshots."""
 if not token:return None
 request_started=datetime.now(timezone.utc)
 try:
  book=await get(C+"/book",{"token_id":token})
  fetched_at=datetime.now(timezone.utc)
  # Ignore malformed/empty CLOB levels instead of letting one bad row abort the whole schedule.
  bids=book.get("bids") or [];asks=book.get("asks") or []
  def valid_prices(levels):
   values=[]
   for level in levels:
    try:
     raw=level.get("price") if isinstance(level,dict) else None
     if raw is None or str(raw).strip()=="":continue
     value=float(raw)
     if 0<=value<=1:values.append(value)
    except (TypeError,ValueError,AttributeError):
     continue
   return values
  bid_levels=valid_prices(bids);ask_levels=valid_prices(asks)
  if not bid_levels or not ask_levels:
   raise RuntimeError("CLOB order book has no valid bid/ask levels")
  bid=max(bid_levels);ask=min(ask_levels)
  if bid>ask:
   raise RuntimeError("CLOB best bid/ask is invalid")
  raw_last=book.get("last_trade_price")
  try:
   last=float(raw_last) if raw_last is not None and str(raw_last).strip()!="" else None
  except (TypeError,ValueError):
   last=None
  if last is not None and not 0<=last<=1:
   last=None
  spread=ask-bid
  if spread>0.10 and last is None:
   # /book may omit last_trade_price; query the dedicated CLOB endpoint before giving up.
   try:
    trade=await get(C+"/last-trade-price",{"token_id":token})
    raw_trade=trade.get("price") if isinstance(trade,dict) else None
    candidate=float(raw_trade) if raw_trade is not None and str(raw_trade).strip()!="" else None
    if candidate is not None and 0<=candidate<=1:
     last=candidate
     log.info("CLOB last trade recovered via /last-trade-price token=%s price=%.4f",str(token)[:12],last)
   except Exception as trade_error:
    log.warning("CLOB dedicated last-trade lookup failed token=%s: %s",str(token)[:12],trade_error)
  if spread>0.10:
   if last is None:
    raise RuntimeError("CLOB spread exceeds 10c and dedicated last-trade lookup returned no valid price")
   value=last
  else:
   value=(bid+ask)/2
  meta={"source":"Polymarket CLOB /book","fetched_at":fetched_at.isoformat(timespec="seconds"),"bid":bid,"ask":ask,"last_trade":last,"display_price":value}
  LIVE_PRICE_META[token]=meta
  log.info("CLOB quote source=%s fetched_at=%s token=%s bid=%.4f ask=%.4f last=%s display=%.4f",
   meta["source"],meta["fetched_at"],str(token)[:12],bid,ask,last,value)
  return value
 except Exception as e:
  LIVE_PRICE_META.pop(token,None)
  failed_at=datetime.now(timezone.utc).isoformat(timespec="seconds")
  log.warning("CLOB quote failed request_started=%s failed_at=%s token=%s: %s",
   request_started.isoformat(timespec="seconds"),failed_at,str(token)[:12],e)
  return None

async def price(t):
 return await polymarket_display_price(t)

async def polymarket_display_prices(m):
 """Both outcome prices must come from valid, freshly fetched CLOB books."""
 pa,pb=await asyncio.gather(
  polymarket_display_price(m.get("yes")),
  polymarket_display_price(m.get("no"))
 )
 if pa is None or pb is None:
  log.error("CLOB binary quote incomplete market=%s prices=(%s,%s)",m.get("id"),pa,pb)
  return None,None
 if not 0.85 <= pa+pb <= 1.15:
  log.error("CLOB binary quote inconsistent market=%s prices=(%s,%s) sum=%.4f",m.get("id"),pa,pb,pa+pb)
  return None,None
 return pa,pb

async def require_live_prices(m):
 pa,pb=await polymarket_display_prices(m)
 if pa is None or pb is None:
  raise RuntimeError("Polymarket returned an inconsistent or unavailable binary price pair")
 return pa,pb


async def require_live_price(t):
 if not t:raise RuntimeError("missing Polymarket token id")
 value=await polymarket_display_price(t)
 if value is None:raise RuntimeError("Polymarket returned no valid UI display price")
 return value
OPEN_PRICE_CACHE={}
async def opening_price(token):
 if not token:return None
 if token in OPEN_PRICE_CACHE:return OPEN_PRICE_CACHE[token]
 try:
  d=await get(C+"/prices-history",{"market":token,"interval":"max","fidelity":60})
  hist=d.get("history",[]) if isinstance(d,dict) else []
  if not hist:
   now=int(datetime.now(timezone.utc).timestamp())
   d=await get(C+"/prices-history",{"market":token,"startTs":now-365*86400,"endTs":now,"fidelity":1440})
   hist=d.get("history",[]) if isinstance(d,dict) else []
  hist=sorted((x for x in hist if x.get("p") is not None),key=lambda x:x.get("t",0))
  value=float(hist[0]["p"]) if hist else None
  OPEN_PRICE_CACHE[token]=value
  log.info("Opening history token=%s points=%d value=%s",token[:12],len(hist),value)
  return value
 except Exception as e:
  log.debug("Opening price unavailable: %s",e)
  OPEN_PRICE_CACHE[token]=None
  return None

def display_width(s):
 import unicodedata
 return sum(2 if unicodedata.east_asian_width(ch) in ('F','W') or ord(ch)>=0x1F000 else 1 for ch in str(s) if not unicodedata.combining(ch))
def team_row(name,p):
 name=str(name)
 return name+' '*max(0,16-display_width(name))+str(p if p is not None else '—').rjust(5)
def fmt(p):
 if p is None:return "—"
 from decimal import Decimal,ROUND_HALF_UP
 cents=(Decimal(str(p))*100).quantize(Decimal("1"),rounding=ROUND_HALF_UP)
 return f"{cents}¢"


async def telegram_rich_call(method,payload):
 # Use Telegram Bot API directly so Rich Messages work even if the installed PTB wrapper predates Bot API 10.x.
 if HTTP is None:raise RuntimeError("Telegram HTTP session is not ready")
 async with HTTP.post(f"https://api.telegram.org/bot{TOKEN}/{method}",json=payload) as response:
  data=await response.json(content_type=None)
 if not data.get("ok"):
  raise RuntimeError(data.get("description") or f"Telegram {method} failed")
 return data.get("result")

def schedule_rich_blocks(day,label,offset,part,total):
 # Keep the existing table layout; make only the team name an in-cell callback button.
 day_kind="today" if label=="今日" else "tomorrow"
 def team_cell(line):
  line=str(line).strip().replace("@","")
  tokens=line.split()
  if not tokens:return "—"
  if len(tokens)==1:return tokens[0]
  price=tokens[-1]
  team=" ".join(tokens[1:-1]).strip()
  if not team:return f"{tokens[0]}\n{price}"
  full_name=f"{tokens[0]} {team}"
  key=team_key(team)
  return [
   {"type":"button","button":{"text":full_name,"callback_data":f"p:team:{key}:{day_kind}:{offset}","style":"link"}},
   f"\n{price}"
  ]
 rows=[[
  {"text":"时间","is_header":True,"align":"center"},
  {"text":"客","is_header":True,"align":"center"},
  {"text":"主","is_header":True,"align":"center"}
 ]]
 for item in part:
  raw=item[0] if isinstance(item,tuple) else item
  lines=[line.strip() for line in str(raw).splitlines() if line.strip()]
  head=lines[0] if lines else ""
  pieces=[x.strip() for x in head.split("·")]
  game_time=pieces[0] if pieces else ""
  state=pieces[1] if len(pieces)>1 else ""
  state=re.sub(r"^[^\u4e00-\u9fffA-Za-z]+","",state).strip() or "—"
  time_cell=f"{game_time}\n{state}"
  away=team_cell(lines[1]) if len(lines)>1 else "—"
  home=team_cell(lines[2]) if len(lines)>2 else "—"
  rows.append([
   {"text":time_cell,"align":"center"},
   {"text":away,"align":"center"},
   {"text":home,"align":"center"}
  ])
 page=f"{offset//6+1}/{(total+5)//6}页"
 date_text=f"📅 {day.isoformat()} · 北京时间　{page}"
 return [
  {"type":"heading","text":f"🏀 PM NBA · {label}赛程","size":3},
  {"type":"paragraph","text":date_text},
  {"type":"divider"},
  {"type":"table","is_compact":True,"is_bordered":True,"cells":rows},
  {"type":"footer","text":"📡 Polymarket CLOB 参考赔率"}
 ]

async def rich_reply_schedule(message,blocks,markup,fallback_text):
 try:
  payload={"chat_id":message.chat_id,"rich_message":{"blocks":blocks},"reply_markup":markup.to_dict()}
  return await telegram_rich_call("sendRichMessage",payload)
 except Exception as e:
  log.warning("Rich Message send unavailable; using standard Telegram message: %s",e)
  return await message.reply_text(fallback_text,reply_markup=markup,disable_web_page_preview=True)

async def rich_reply_detail(message,m,prices,return_day,return_offset=0):
 blocks=detail_rich_blocks(m,prices,return_day,return_offset)
 markup=detail_fallback_markup(m,return_day,return_offset)
 fallback=detail_fallback(m,prices)
 try:
  payload={"chat_id":message.chat_id,"rich_message":{"blocks":blocks}}
  return await telegram_rich_call("sendRichMessage",payload)
 except Exception as e:
  log.warning("Rich detail send unavailable; using standard Telegram message: %s",e)
  return await message.reply_text(fallback,parse_mode="HTML",reply_markup=markup,disable_web_page_preview=True)



def detail_rich_blocks(m,prices,return_day,return_offset):
 a,b=team_names(m)
 pa,pb=prices
 raw=m.get("start_at","")
 try:
  dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
  if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
  dt=dt.astimezone(ZoneInfo("Asia/Shanghai"))
  weekdays=["周一","周二","周三","周四","周五","周六","周日"]
  top=f"{dt.month}月{dt.day}日 {weekdays[dt.weekday()]} · {dt.strftime('%H:%M')}（北京时间）"
 except Exception:
  top="比赛时间暂未公布"
  dt=None
 if (pa is not None and pa>=0.995) or (pb is not None and pb>=0.995):
  state="🏁 已结束"
 elif pa is None and pb is None:
  state="⚪ 盘口暂不可用（可能已结算）"
 elif dt is not None:
  state="🕒 未开始" if dt>datetime.now(ZoneInfo("Asia/Shanghai")) else "🔴 正在进行"
 else:
  state="⚪ 状态待确认"
 animal_a=ANIMALS.get(team_key(a),"❔")
 animal_b=ANIMALS.get(team_key(b),"❔")
 market_key=str(m.get("id") or m.get("yes") or "")
 refresh_data=f"p:detail:refresh:{market_key}:{return_day}:{int(return_offset)}"
 back_data=f"p:detail:back:{return_day}:{int(return_offset)}"
 # 原生 Rich Message 紧凑表格：左侧队名，右侧赔率明确右对齐。
 odds_table={
  "type":"table",
  "is_compact":True,
  "cells":[
   [
    {"text":[{"type":"bold","text":f"{animal_a} {cn(a)}"}],"align":"left","valign":"middle"},
    {"text":[{"type":"bold","text":fmt(pa)}],"align":"right","valign":"middle"}
   ],
   [
    {"text":[{"type":"bold","text":f"{animal_b} {cn(b)}"}],"align":"left","valign":"middle"},
    {"text":[{"type":"bold","text":fmt(pb)}],"align":"right","valign":"middle"}
   ]
  ]
 }
 volume_text="24小时成交量  $" + f"{m['vol']:,.0f}" + "\n流动性  $" + f"{m['liq']:,.0f}"
 return [
  {"type":"paragraph","text":[{"type":"bold","text":top},"\n"+state]},
  {"type":"divider"},
  team_a,
  team_b,
  {"type":"divider"},
  {"type":"paragraph","text":volume_text},
  {"type":"paragraph","text":[{"type":"url","text":"打开 Polymarket 大盘","url":f"https://polymarket.com/event/{m.get('slug','')}"}]},
  {"type":"buttons","buttons":[
   {"text":"🔄 刷新赔率","callback_data":refresh_data,"style":"primary"},
   {"text":"↩️ 返回赛程","callback_data":back_data}
  ]}
 ]
 volume_text="24小时成交量  $" + f"{m['vol']:,.0f}" + "\n流动性  $" + f"{m['liq']:,.0f}"
 return [
  {"type":"paragraph","text":[{"type":"bold","text":top},"\n"+state]},
  {"type":"divider"},
  team_a,
  team_b,
  {"type":"divider"},
  {"type":"paragraph","text":volume_text},
  {"type":"paragraph","text":[{"type":"url","text":"打开 Polymarket 大盘","url":f"https://polymarket.com/event/{m.get('slug','')}"}]},
  {"type":"buttons","buttons":[
   {"text":"🔄 刷新赔率","callback_data":refresh_data,"style":"primary"},
   {"text":"↩️ 返回赛程","callback_data":back_data}
  ]}
 ]
