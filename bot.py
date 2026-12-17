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
 # 搜索和赔率查询只保留未结束赛事；超过 5 小时的开赛市场视为过期，避免旧比赛残留。
 if bool(m.get("closed")):return True
 raw=m.get("start_at") or ""
 if raw:
  try:
   dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
   if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
   if datetime.now(timezone.utc)-dt.astimezone(timezone.utc)>timedelta(hours=5):return True
  except Exception:pass
 return False
async def espn_schedule_source(day):
 # ESPN 公开比分接口作为 SofaScore 被云端拒绝访问时的备用数据源。
 events={}
 tz=ZoneInfo("Asia/Shanghai")
 for d in (day-timedelta(days=1),day,day+timedelta(days=1)):
  try:
   payload=await get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard",{"dates":d.strftime("%Y%m%d"),"limit":500})
   for item in payload.get("events",[]):
    raw=item.get("date")
    if not raw:continue
    dt=datetime.fromisoformat(str(raw).replace("Z","+00:00")).astimezone(tz)
    if dt.date()!=day:continue
    comps=item.get("competitions") or []
    if not comps:continue
    comp=comps[0]
    competitors=comp.get("competitors") or []
    away=next((x for x in competitors if x.get("homeAway")=="away"),None)
    home=next((x for x in competitors if x.get("homeAway")=="home"),None)
    if not away or not home:continue
    ka=team_key((away.get("team") or {}).get("displayName") or (away.get("team") or {}).get("name",""))
    kh=team_key((home.get("team") or {}).get("displayName") or (home.get("team") or {}).get("name",""))
    if ka not in ANIMALS or kh not in ANIMALS:continue
    st=((comp.get("status") or item.get("status") or {}).get("type") or {})
    state=str(st.get("state") or "").lower()
    status="finished" if st.get("completed") or state=="post" else ("inprogress" if state=="in" else "")
    def score_num(v):
     try:return int(float(v))
     except (TypeError,ValueError):return None
    hs=score_num(home.get("score"));aws=score_num(away.get("score"))
    events[frozenset((ka,kh))]={"home":kh,"away":ka,"dt":dt,"status":status,"home_score":hs,"away_score":aws}
  except Exception as e:
   log.warning("ESPN scoreboard request failed for %s: %s",d,e)
 if events:log.info("ESPN loaded %d NBA games for Beijing date %s",len(events),day)
 return events

async def nba_cdn_schedule_source(day):
 # NBA 官方 CDN 实时比分源；可返回赛程、比赛状态和最终比分。
 events={}
 try:
  payload=await get("https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json")
  board=payload.get("scoreboard") or {}
  for item in board.get("games") or []:
   home=item.get("homeTeam") or {};away=item.get("awayTeam") or {}
   kh=team_key(" ".join(str(home.get(k,"")) for k in ("teamCity","teamName")))
   ka=team_key(" ".join(str(away.get(k,"")) for k in ("teamCity","teamName")))
   if kh not in ANIMALS or ka not in ANIMALS:continue
   raw=item.get("gameTimeUTC")
   if not raw:continue
   dt=datetime.fromisoformat(str(raw).replace("Z","+00:00")).astimezone(ZoneInfo("Asia/Shanghai"))
   if dt.date()!=day:continue
   state=int(item.get("gameStatus") or 1)
   status="finished" if state==3 else ("inprogress" if state==2 else "")
   def score_num(v):
    try:return int(float(v))
    except (TypeError,ValueError):return None
   events[frozenset((kh,ka))]={"home":kh,"away":ka,"dt":dt,"status":status,"home_score":score_num(home.get("score")),"away_score":score_num(away.get("score"))}
  if events:log.info("NBA CDN loaded %d games for Beijing date %s",len(events),day)
 except Exception as e:
  log.warning("NBA CDN scoreboard request failed for %s: %s",day,e)
 return events

async def data_nba_schedule_source(day):
 # NBA mobile public feed: full season schedule/results, separate host from cdn.nba.com.
 events={}
 season=day.year if day.month>=10 else day.year-1
 url=f"https://data.nba.com/data/10s/v2015/json/mobile_teams/nba/{season}/league/00_full_schedule.json"
 try:
  payload=await get(url)
  games=[]
  for block in payload.get("lscd",[]) or []:
   games.extend(((block.get("mscd") or {}).get("g") or []))
  tz=ZoneInfo("Asia/Shanghai")
  for item in games:
   raw=item.get("gdtutc") or item.get("gameTimeUTC") or item.get("gdt")
   if raw:
    try:
     dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
     if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
     dt=dt.astimezone(tz)
    except Exception:continue
   else:
    rawday=item.get("gdte")
    if not rawday:continue
    try:dt=datetime.fromisoformat(str(rawday)).replace(tzinfo=ZoneInfo("America/New_York")).astimezone(tz)
    except Exception:continue
   if dt.date()!=day:continue
   home=item.get("hls") or {};away=item.get("vls") or {}
   kh=team_key(" ".join(str(home.get(k,"")) for k in ("tc","tn")))
   ka=team_key(" ".join(str(away.get(k,"")) for k in ("tc","tn")))
   if kh not in ANIMALS or ka not in ANIMALS:continue
   st=str(item.get("stt") or "").lower()
   status="finished" if ("final" in st or "game over" in st) else ("inprogress" if ("progress" in st or "quarter" in st or "half" in st) else "")
   def score_num(v):
    try:return int(float(v))
    except (TypeError,ValueError):return None
   hs=score_num(home.get("s"));aws=score_num(away.get("s"))
   events[frozenset((kh,ka))]={"home":kh,"away":ka,"dt":dt,"status":status,"home_score":hs,"away_score":aws}
  if events:log.info("data.nba.com loaded %d NBA games for Beijing date %s",len(events),day)
 except Exception as e:
  log.warning("data.nba.com schedule request failed for %s: %s",day,e)
 return events

async def schedule_source(day,allow_market_fallback=True):
 cached=SCHEDULE_CACHE.get(day.isoformat())
 if cached and (datetime.now(timezone.utc)-cached["at"]).total_seconds()<300:
  if cached.get("trusted",False) or allow_market_fallback:return cached["events"]
 # SofaScore 的日期接口按其赛程日期返回；中国时区比赛可能来自前一日（美国当地日期），因此合并前一日和当日，再按北京时间筛选。
 dates=[(day-timedelta(days=1)).isoformat(),day.isoformat()]
 headers={
  "User-Agent":"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
  "Accept":"application/json, text/plain, */*",
  "Referer":"https://www.sofascore.com/",
  "Origin":"https://www.sofascore.com",
  "Cache-Control":"no-cache"
 }
 events={};last=None
 for date in dates:
  url=f"https://www.sofascore.com/api/v1/sport/basketball/scheduled-events/{date}"
  try:
   async with HTTP.get(url,headers=headers) as resp:
    resp.raise_for_status();payload=await resp.json(content_type=None)
   for item in payload.get("events",[]):
    home=item.get("homeTeam") or {};away=item.get("awayTeam") or {}
    kh=team_key(home.get("name",""));ka=team_key(away.get("name",""))
    if not kh or not ka or kh==ka:continue
    stamp=item.get("startTimestamp")
    if not stamp:continue
    dt=datetime.fromtimestamp(int(stamp),timezone.utc).astimezone(ZoneInfo("Asia/Shanghai"))
    if dt.date()!=day:continue
    status_obj=item.get("status") or {}
    status=str(status_obj.get("type") or "").lower()
    # 只保留 NBA 比赛；SofaScore 的 NBA 赛事通常带有 tournament/category 信息。
    tournament=item.get("tournament") or {}
    category=tournament.get("category") or {}
    league_text=" ".join(str(x or "") for x in (tournament.get("name"),category.get("name"))).lower()
    if "nba" not in league_text and "nba" not in str(item.get("uniqueTournament",{}).get("name","")).lower():
     # SofaScore 个别响应缺少赛事元数据时，保留已知 NBA 球队之间的比赛。
     if kh not in ANIMALS or ka not in ANIMALS:continue
    hs=(item.get("homeScore") or {}).get("current")
    aws=(item.get("awayScore") or {}).get("current")
    events[frozenset((kh,ka))]={"home":kh,"away":ka,"dt":dt,"status":status,"home_score":hs,"away_score":aws}
  except Exception as e:
   last=e;log.warning("SofaScore schedule request failed for %s: %s",date,e)
 if not events:
  log.warning("SofaScore returned no games for Beijing date %s; last error: %s; trying ESPN",day,last)
  events=await espn_schedule_source(day)
 if not events:
  log.warning("ESPN unavailable for Beijing date %s; trying NBA official CDN",day)
  events=await nba_cdn_schedule_source(day)
 if not events:
  log.warning("NBA CDN unavailable for Beijing date %s; trying data.nba.com season feed",day)
  events=await data_nba_schedule_source(day)
 trusted=bool(events)
 if not events and MARKETS and allow_market_fallback:
  # 仅供赛程展示的最后兜底；绝不能作为球队搜索的官方核验依据。
  tz=ZoneInfo("Asia/Shanghai");now=datetime.now(tz)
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
   if ka not in ANIMALS or kb not in ANIMALS or ka==kb:continue
   status="finished" if m.get("closed") else ("inprogress" if now>=dt and now<=dt+timedelta(hours=4) else ("" if now<dt else ""))
   events[frozenset((ka,kb))]={"home":kb,"away":ka,"dt":dt,"status":status,"home_score":None,"away_score":None}
  if events:log.warning("Using Polymarket schedule fallback for %s; scores may be unavailable",day)
 if events:
  SCHEDULE_CACHE[day.isoformat()]={"at":datetime.now(timezone.utc),"events":events,"trusted":trusted}
  log.info("Loaded %d NBA games for Beijing date %s",len(events),day)
  return events
 log.warning("No schedule provider returned games for Beijing date %s",day)
 return {}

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
   start_at=ev.get("startTime") or ev.get("startDate") or m.get("gameStartTime") or m.get("startDate") or ""
   market={"title":title,"q":q,"slug":m.get("slug") or ev.get("slug",""),"yes":str(ids[0]),"no":str(ids[1]) if len(ids)>1 else "","outcomes":out,"outcome_prices":arr(m.get("outcomePrices")),"id":str(m.get("id") or ""),"vol":float(m.get("volume24hr") or m.get("volume24h") or 0),"liq":float(m.get("liquidity") or 0),"start_at":start_at,"closed":False}
   if market_is_ended(market):continue
   found[str(ids[0])]=market
 MARKETS=list(found.values())[:500];log.info("Loaded %d NBA winner markets (including closed)",len(MARKETS))

async def polymarket_display_price(token):
 """Match Polymarket UI: midpoint normally; last trade when spread exceeds 10c."""
 if not token:return None
 try:
  book=await get(C+"/book",{"token_id":token})
  bids=book.get("bids") or [];asks=book.get("asks") or []
  bid=max((float(x["price"]) for x in bids if x.get("price") is not None),default=None)
  ask=min((float(x["price"]) for x in asks if x.get("price") is not None),default=None)
  last=book.get("last_trade_price")
  last=float(last) if last is not None else None
  if bid is not None and ask is not None:
   spread=ask-bid
   value=last if spread>0.10 and last is not None else (bid+ask)/2
  else:
   value=last
  if value is not None and 0<=value<=1:return value
  raise RuntimeError("Polymarket order book has no usable display price")
 except Exception as e:
  log.warning("Display quote failed token=%s: %s",str(token)[:12],e)
  return None

async def price(t):
 return await polymarket_display_price(t)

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

def market_prices(m):
 vals=arr(m.get("outcome_prices"))
 parsed=[]
 for value in vals[:2]:
  try:
   number=float(value)
   parsed.append(number if 0<=number<=1 else None)
  except (TypeError,ValueError):
   parsed.append(None)
 while len(parsed)<2:parsed.append(None)
 return parsed[0],parsed[1]

def fmt(p):
 if p is None:return "—"
 from decimal import Decimal,ROUND_HALF_UP
 cents=(Decimal(str(p))*100).quantize(Decimal("1"),rounding=ROUND_HALF_UP)
 return f"{cents}¢"
def alias(s):
 t=s.strip().lower()
 for a in sorted(ALIASES,key=len,reverse=True):
  if a in t:return ALIASES[a]
 return t
async def render(m,prices=None):
 a,b=team_names(m)
 pa,pb=prices if prices is not None else await asyncio.gather(price(m["yes"]),price(m["no"]))
 # 主客场以官方赛程为准；如果市场标题顺序相反，连同赔率一起换位。
 official_home=m.get("_official_home")
 official_away=m.get("_official_away")
 if official_home and official_away and team_key(a)==official_home and team_key(b)==official_away:
  a,b=b,a;pa,pb=pb,pa
 # 不用一方价格反推另一方；两边报价必须分别从 Polymarket 取得。
 raw=m.get("start_at","")
 try:
  dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
  if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
  dt=dt.astimezone(ZoneInfo("Asia/Shanghai"))
  weekdays=["周一","周二","周三","周四","周五","周六","周日"]
  date_line=f"📅 比赛时间：{dt.month}月{dt.day}日 {weekdays[dt.weekday()]} {dt.strftime('%H:%M')}（北京时间）"
 except Exception:
  date_line="📅 比赛时间：暂未公布"
 animal_a=ANIMALS.get(team_key(a),"❔");animal_b=ANIMALS.get(team_key(b),"❔")
 # Polymarket 对阵名称右侧球队按现有约定标记为主场。
 msg=f"🏀 **{animal_a} {cn(a)} vs @{animal_b} {cn(b)}**\n\n{date_line}\n\n🔵 {animal_a} {cn(a)}：**{fmt(pa)}**\n🔴 @{animal_b} {cn(b)}：**{fmt(pb)}**\n\n24小时成交量：$"+f"{m['vol']:,.0f}"+f"\n流动性：$"+f"{m['liq']:,.0f}"+f"\n[打开 Polymarket 大盘](https://polymarket.com/event/{m['slug']})"
 key=m["id"] or m["yes"]
 if len(key)>55:key=m["yes"][:45]
 return msg,InlineKeyboardMarkup([[InlineKeyboardButton("🔄 刷新价格",callback_data="r:"+key)]])
async def start(u,c):await u.message.reply_text("🏀 PM NBA 大盘监控\n直接发送球队名查询，例如：掘金、湖人、凯尔特人。\n发送“明天”或 /tomorrow 查看明日比赛目录。\n/today 查看当前胜负盘。\n行情只显示两队胜负价格，可点刷新按钮。")
async def today(u,c):
 try:
  await load()
  tz=ZoneInfo("Asia/Shanghai")
  day=datetime.now(tz).date()
  games=await schedule_source(day)
  if not games:
   await u.message.reply_text("暂时无法取得今日 NBA 赛程和比分，请稍后再试。")
   return
  market_by_pair={}
  for m in MARKETS:
   a,b=team_names(m);ka,kb=team_key(a),team_key(b)
   pair=frozenset((ka,kb))
   if ka not in ANIMALS or kb not in ANIMALS:continue
   raw=m.get("start_at")
   if raw:
    try:
     md=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
     if md.tzinfo is None:md=md.replace(tzinfo=timezone.utc)
     if md.astimezone(tz).date()!=day:continue
    except Exception:pass
   if pair not in market_by_pair or m["vol"]>market_by_pair[pair]["vol"]:
    market_by_pair[pair]=m
  ordered=sorted(games.values(),key=lambda e:e["dt"])
  cards=[]
  for i,e in enumerate(ordered,1):
   home=e["home"];away=e["away"];status=e.get("status","")
   hs=e.get("home_score");aws=e.get("away_score")
   time=e["dt"].strftime("%H:%M")
   away_name=f"{ANIMALS.get(away,'❔')} {CN.get(away,away)}"
   home_name=f"@{ANIMALS.get(home,'❔')} {CN.get(home,home)}"
   live=status in ("inprogress","live")
   if status=="finished":
    if hs is not None and aws is not None:
     away_mark="✅" if aws>hs else ("❌" if aws<hs else "➖")
     home_mark="✅" if hs>aws else ("❌" if hs<aws else "➖")
     line=f"{away_name} {aws} {away_mark}　{home_name} {hs} {home_mark}"
    else:
     line=f"{away_name} 比分暂缺　{home_name}"
    cards.append((f"{i:02d}　🏁已结束　🕘 {time}\n{line}",None))
   elif live:
    m=market_by_pair.get(frozenset((away,home)))
    if m:
     a,b=team_names(m);pa,pb=await asyncio.gather(polymarket_display_price(m["yes"]),polymarket_display_price(m["no"]))
     price_map={team_key(a):pa,team_key(b):pb}
     line=f"{away_name} {fmt(price_map.get(away))}　{home_name} {fmt(price_map.get(home))}"
     cards.append((f"{i:02d}　🔴进行中　🕘 {time}\n{line}",m.get("id") or ""))
    else:
     line=f"{away_name} 赔率暂不可用　{home_name}"
     cards.append((f"{i:02d}　🔴进行中　🕘 {time}\n{line}",None))
   else:
    m=market_by_pair.get(frozenset((away,home)))
    if m:
     a,b=team_names(m);pa,pb=await asyncio.gather(polymarket_display_price(m["yes"]),polymarket_display_price(m["no"]))
     price_map={team_key(a):pa,team_key(b):pb}
     line=f"{away_name} {fmt(price_map.get(away))}　{home_name} {fmt(price_map.get(home))}"
     cards.append((f"{i:02d}　🕘未开始　🕘 {time}\n{line}",m.get("id") or ""))
    else:
     line=f"{away_name} 赔率暂不可用　{home_name}"
     cards.append((f"{i:02d}　🕘未开始　🕘 {time}\n{line}",None))
  for off in range(0,len(cards),6):
   part=cards[off:off+6]
   body="\n\n".join(x[0] for x in part)
   if off==0:body=f"🏀 NBA 今日赛程  日期📅{day.isoformat()}\n\n"+body
   else:body=f"🏀 NBA 今日赛程（续 {off+1}-{off+len(part)}）  日期📅{day.isoformat()}\n\n"+body
   buttons=[]
   for block,market_id in part:
    if market_id:
     teamline=block.split("\n",1)[1]
     parts=teamline.split()
     team_label=parts[1] if len(parts)>1 else "比赛"
     label=f"🔄刷新{team_label}赔率"
     buttons.append([InlineKeyboardButton(label,callback_data="g:"+str(market_id))])
   markup=InlineKeyboardMarkup(buttons) if buttons else None
   await u.message.reply_text(body,reply_markup=markup,disable_web_page_preview=True)
 except Exception:
  log.exception("today schedule failed")
  await u.message.reply_text("读取今日 NBA 赛程失败，请稍后再试。")

async def refresh_live(u,c):
 q=u.callback_query
 old=q.message.text or ""
 markup=q.message.reply_markup
 try:
  market_id=q.data[2:]
  m=next((x for x in MARKETS if x.get("id")==market_id),None)
  if not m:
   await load()
   m=next((x for x in MARKETS if x.get("id")==market_id),None)
  if not m:
   await q.answer("⚠️ 暂时无法获取最新市场数据，请稍后重试。")
   return
  a,b=team_names(m)
  pa,pb=await asyncio.gather(require_live_price(m["yes"]),require_live_price(m["no"]))
  ka,kb=team_key(a),team_key(b)
  line=f"{ANIMALS.get(ka,'❔')} {cn(a)} {fmt(pa)}　@{ANIMALS.get(kb,'❔')} {cn(b)} {fmt(pb)}"
  lines=old.split("\n")
  replaced=False
  for idx,textline in enumerate(lines):
   if cn(a) in textline and cn(b) in textline and ("¢" in textline or "赔率暂不可用" in textline):
    lines[idx]=line
    replaced=True
    break
  if not replaced:
   await q.answer("⚠️ 这场比赛的赛程行已变化，请重新发送 /today 查询。")
   return
  updated_text="\n".join(lines)
  # Telegram 返回的 message.text 是解析后的纯文本；这里直接编辑更新行，若内容未变则不发编辑请求。
  if updated_text!=old:
   try:
    await q.edit_message_text(updated_text,reply_markup=markup,disable_web_page_preview=True)
   except Exception as edit_error:
    if "Message is not modified" not in str(edit_error):
     raise
  await q.answer("✅ 赔率更新成功")
 except Exception:
  log.exception("today odds refresh failed")
  await q.answer("⚠️ 刷新失败，请稍后重试。")

async def show_day(u,day_offset):
 try:
  await load()
  tz=ZoneInfo("Asia/Shanghai")
  day=datetime.now(tz).date()+timedelta(days=day_offset)
  official=await schedule_source(day)
  # SofaScore is the preferred source. If it blocks the cloud server, fall back to Polymarket's own matchup/time and the user's right-side-home convention.
  for m in MARKETS:
   raw=m.get("start_at")
   if not raw:continue
   try:
    dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
    if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
    dt=dt.astimezone(tz)
   except Exception:continue
   if dt.date()!=day:continue
   ma,mb=team_names(m);ka,kb=team_key(ma),team_key(mb);pair=frozenset((ka,kb))
   if pair not in official:
    official[pair]={"home":kb,"away":ka,"dt":dt,"status":("finished" if (m.get("closed") or (datetime.now(tz)-dt)>timedelta(hours=3)) else ("inprogress" if datetime.now(tz)>dt else "")),"home_score":None,"away_score":None}
  if not official:
   await u.message.reply_text("当天暂时没有找到比赛数据，请稍后再试。")
   return
  market_by_pair={}
  for m in MARKETS:
   ma,mb=team_names(m);ka,kb=team_key(ma),team_key(mb)
   pair=frozenset((ka,kb))
   if pair not in market_by_pair or m["vol"]>market_by_pair[pair]["vol"]:market_by_pair[pair]=m
  games=[{"event":event,"m":market_by_pair.get(pair)} for pair,event in official.items()]
  games.sort(key=lambda x:x["event"]["dt"])
  if not games:
   await u.message.reply_text(f"📅 {day.month}月{day.day}日没有找到 NBA 比赛。");return
  weekdays=["周一","周二","周三","周四","周五","周六","周日"]
  label="今日" if day_offset==0 else "明日"
  header=[f"🏀 NBA {label}赛程",f"📅 {day.month}月{day.day}日 {weekdays[day.weekday()]}｜北京时间",f"共 {len(games)} 场（包含已结束比赛）",""]
  sem=asyncio.Semaphore(6)
  async def get_prices(m):
   if not m:return (None,None,None,None)
   async with sem:
    return await asyncio.gather(price(m["yes"]),price(m["no"]))
  vals=await asyncio.gather(*(get_prices(g["m"]) for g in games))
  cards=[]
  for i,(g,pv) in enumerate(zip(games,vals),1):
   e=g["event"];m=g["m"];home=e["home"];away=e["away"]
   home_txt="@"+f"{ANIMALS.get(home,'❔')} {CN.get(home,home)}"
   away_txt=f"{ANIMALS.get(away,'❔')} {CN.get(away,away)}"
   if m:
    ma,mb=team_names(m);ka,kb=team_key(ma),team_key(mb)
    price_map={ka:pv[0],kb:pv[1]}
    h_now=price_map.get(home);a_now=price_map.get(away)
   else:h_now=a_now=None
   status=e.get("status","")
   state="🏁 已结束" if status=="finished" else ("🔴 进行中" if status in ("inprogress","live") else "🕘 未开始")
   score=""
   if status=="finished" or status in ("inprogress","live"):
    hs=e.get("home_score");ascore=e.get("away_score")
    if hs is not None and ascore is not None:score=f"　{ascore}:{hs}"
   cards.append(f"{i:02d}　{state}{score}　🕘 {e['dt'].strftime('%H:%M')}\n{away_txt} {fmt(a_now)}　{home_txt} {fmt(h_now)}")
  for off in range(0,len(cards),6):
   part=cards[off:off+6];body="\n\n".join(part)
   if off==0:body="\n".join(header)+body
   else:body=f"🏀 NBA {label}赛程（续 {off+1}-{off+len(part)}）\n\n"+body
   await u.message.reply_text(body,disable_web_page_preview=True)
 except Exception as e:
  log.warning("day schedule failed: %s",e)
  await u.message.reply_text("暂时无法读取赛程，请稍后再试。")
async def tomorrow(u,c):
 await show_day(u,1)

async def search(u,c):
 raw=(u.message.text or "").strip()
 if not raw:return
 if raw in ("今天","今日","今天比赛","今天赛程","今日赛程","今日比赛","今天比赛列表"):
  await today(u,c);return
 if raw in ("明天","明日","明天比赛","明天赛程","明日赛程","明日比赛","明天比赛列表","明日比赛列表","赛程","比赛目录"):
  await tomorrow(u,c);return
 q=alias(raw);qkey=team_key(q);await load()
 # 只按标准化后的球队 key 精确匹配双方，不能在整段标题里做子字符串搜索。
 hits=[]
 for m in MARKETS:
  if market_is_ended(m):continue
  a,b=team_names(m);ka,kb=team_key(a),team_key(b)
  if qkey in (ka,kb) and ka in ANIMALS and kb in ANIMALS and ka!=kb:
   hits.append(m)
 if not hits:await u.message.reply_text(f"暂时没有找到“{raw}”对应的胜负大盘。");return
 # 完全以 Polymarket 当前开放的胜负市场为准，不调用 NBA 官方赛程核验。
 # 同一球队有多个市场时：优先最近的未开赛市场；若已开赛，则选最近开赛且仍开放的市场；最后按流动性、成交量排序。
 tz=ZoneInfo("Asia/Shanghai");now=datetime.now(timezone.utc)
 def market_rank(m):
  raw_start=m.get("start_at") or ""
  try:
   dt=datetime.fromisoformat(str(raw_start).replace("Z","+00:00"))
   if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
   seconds=(dt.astimezone(timezone.utc)-now).total_seconds()
   if seconds>=0:return (0,seconds,-float(m.get("liq") or 0),-float(m.get("vol") or 0))
   return (1,abs(seconds),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
  except Exception:
   return (2,0,-float(m.get("liq") or 0),-float(m.get("vol") or 0))
 hits.sort(key=market_rank)
 msg,kb=await render(hits[0]);await u.message.reply_text(msg,parse_mode="Markdown",reply_markup=kb,disable_web_page_preview=True)
async def refresh(u,c):
 q=u.callback_query
 old=q.message.text or ""
 markup=q.message.reply_markup
 try:
  key=q.data[2:]
  m=next((x for x in MARKETS if x["id"]==key or x["yes"]==key),None)
  if not m:
   await load()
   m=next((x for x in MARKETS if x["id"]==key or x["yes"]==key),None)
  if not m:
   await q.answer("⚠️ 暂时无法获取最新市场数据，请稍后重试。")
   return
  pa,pb=await asyncio.gather(require_live_price(m["yes"]),require_live_price(m["no"]))
  a,b=team_names(m)
  msg,kb=await render(m,(pa,pb))
  # Telegram 的旧消息文本是解析后的纯文本，而 msg 含 Markdown 标记；先规范化后比较，避免无变化时触发 BadRequest。
  plain_msg=msg.replace("**","")
  plain_msg=re.sub(r"\[([^\]]+)\]\([^)]+\)",r"\1",plain_msg)
  if plain_msg!=old:
   try:
    await q.edit_message_text(msg,parse_mode="Markdown",reply_markup=kb,disable_web_page_preview=True)
   except Exception as edit_error:
    if "Message is not modified" not in str(edit_error):
     raise
  await q.answer("✅ 赔率更新成功")
 except Exception:
  log.exception("market odds refresh failed")
  await q.answer("⚠️ 刷新失败，请稍后重试。")

async def init(app):
 global HTTP
 HTTP=aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=18),headers={"User-Agent":"PM-NBA-Tracker/2.0"});await load()
async def shutdown(app):
 if HTTP:await HTTP.close()
def main():
 if not TOKEN:raise SystemExit("请先设置 TELEGRAM_BOT_TOKEN")
 app=Application.builder().token(TOKEN).post_init(init).post_shutdown(shutdown).build()
 app.add_handler(CommandHandler("start",start));app.add_handler(CommandHandler("help",start));app.add_handler(CommandHandler("today",today));app.add_handler(CommandHandler("nba",today));app.add_handler(CommandHandler("tomorrow",tomorrow))
 app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,search));app.add_handler(CallbackQueryHandler(refresh_live,pattern=r"^g:"));app.add_handler(CallbackQueryHandler(refresh,pattern=r"^r:"));app.run_polling(drop_pending_updates=True)
if __name__=="__main__":main()
