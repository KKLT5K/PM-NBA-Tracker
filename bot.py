import os,json,re,logging,asyncio,aiohttp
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
  bids=book.get("bids") or [];asks=book.get("asks") or []
  if not bids or not asks:
   raise RuntimeError("CLOB order book is missing bids or asks")
  bid=max(float(x["price"]) for x in bids if x.get("price") is not None)
  ask=min(float(x["price"]) for x in asks if x.get("price") is not None)
  if not (0<=bid<=1 and 0<=ask<=1) or bid>ask:
   raise RuntimeError("CLOB best bid/ask is invalid")
  raw_last=book.get("last_trade_price")
  last=float(raw_last) if raw_last is not None else None
  if last is not None and not 0<=last<=1:
   raise RuntimeError("CLOB last trade price is invalid")
  spread=ask-bid
  if spread>0.10:
   if last is None:
    raise RuntimeError("CLOB spread exceeds 10c and no last trade is available")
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

def make_candles(history, period):
 # 使用 Polymarket 历史价格采样点聚合 OHLC，不伪造或插值价格。
 bucket_seconds = {"1h":60,"6h":300,"1d":900,"1w":3600,"all":86400}[period]
 buckets = {}
 for point in history:
  try:
   ts=int(point["t"]); price_value=float(point["p"])
   if not (0 <= price_value <= 1): continue
   bucket=(ts//bucket_seconds)*bucket_seconds
   buckets.setdefault(bucket,[]).append((ts,price_value))
  except (KeyError,TypeError,ValueError):
   continue
 candles=[]
 for bucket, points in sorted(buckets.items()):
  points.sort(key=lambda x:x[0])
  values=[x[1] for x in points]
  candles.append((bucket,values[0],max(values),min(values),values[-1]))
 return candles

def png_chunk(kind, data):
 import struct,zlib
 payload=kind+data
 return struct.pack(">I",len(data))+payload+struct.pack(">I",zlib.crc32(payload)&0xffffffff)

def draw_kline_png(candles):
 # 纯标准库绘制 PNG，避免增加 Pillow/Matplotlib 依赖或影响现有 Bot 启动。
 import struct,zlib
 width,height=720,420
 bg=(16,22,34); grid=(43,54,70); green=(42,205,151); red=(255,103,119)
 pixels=bytearray(bg*(width*height))
 def pixel(x,y,color):
  if 0<=x<width and 0<=y<height:
   p=(y*width+x)*3;pixels[p:p+3]=bytes(color)
 def line(x0,y0,x1,y1,color):
  dx=abs(x1-x0);sx=1 if x0<x1 else -1
  dy=-abs(y1-y0);sy=1 if y0<y1 else -1
  err=dx+dy
  while True:
   pixel(x0,y0,color)
   if x0==x1 and y0==y1:break
   e2=2*err
   if e2>=dy:err+=dy;x0+=sx
   if e2<=dx:err+=dx;y0+=sy
 def rect(x0,y0,x1,y1,color):
  for yy in range(max(0,y0),min(height,y1+1)):
   for xx in range(max(0,x0),min(width,x1+1)):
    pixel(xx,yy,color)
 left,right,top,bottom=48,704,24,382
 for i in range(6):
  y=top+(bottom-top)*i//5
  line(left,y,right,y,grid)
 for i in range(9):
  x=left+(right-left)*i//8
  line(x,top,x,bottom,grid)
 lo=min(c[3] for c in candles);hi=max(c[2] for c in candles)
 pad=max((hi-lo)*0.08,0.008);lo=max(0,lo-pad);hi=min(1,hi+pad)
 if hi<=lo:hi=min(1,lo+0.02)
 def yy(v):
  return int(bottom-(v-lo)/(hi-lo)*(bottom-top))
 count=len(candles);step=(right-left)/max(1,count)
 body=max(2,min(12,int(step*0.58)))
 for i,c in enumerate(candles):
  _,op,high,low,close=c
  x=int(left+(i+0.5)*step)
  color=green if close>=op else red
  line(x,yy(high),x,yy(low),color)
  y1=yy(op);y2=yy(close)
  if abs(y2-y1)<2:y2=y1+2
  rect(x-body//2,min(y1,y2),x+body//2,max(y1,y2),color)
 raw=b"".join(b"\x00"+bytes(pixels[y*width*3:(y+1)*width*3]) for y in range(height))
 return (b"\x89PNG\r\n\x1a\n"+
  png_chunk(b"IHDR",struct.pack(">2I5B",width,height,8,2,0,0,0))+
  png_chunk(b"IDAT",zlib.compress(raw,6))+png_chunk(b"IEND",b""))

async def get_kline_history(token, period):
 # 2026 年新版 Polymarket Data API v2：token_id + interval/bucket_seconds，
 # 响应为 data[{timestamp, price, resolution_seconds}]。
 settings={
  # 让图上每个周期的蜡烛数量保持可读，单位为秒。
  "1h":("1h",60),"6h":("6h",300),"1d":("1d",900),
  "1w":("1w",3600),"all":("max",None)
 }
 interval,bucket_seconds=settings[period]
 params={"token_id":token,"interval":interval}
 if bucket_seconds is not None:params["bucket_seconds"]=bucket_seconds
 history=[]
 while True:
  data=await get("https://data-api.polymarket.com/v2/prices-history",params)
  if not isinstance(data,dict):break
  rows=data.get("data",[])
  for point in rows if isinstance(rows,list) else []:
   if isinstance(point,dict) and point.get("timestamp") is not None and point.get("price") is not None:
    history.append({"t":point["timestamp"],"p":point["price"]})
  pagination=data.get("pagination") or {}
  cursor=pagination.get("next_cursor")
  if not pagination.get("has_more") or not cursor:break
  params=dict(params,cursor=cursor)
 history.sort(key=lambda p:int(p["t"]))
 if not history:raise RuntimeError("Polymarket 暂无该周期历史价格")
 candles=make_candles(history,period)
 if not candles:raise RuntimeError("历史价格点不足，暂时无法生成 K 线")
 return candles

async def show_kline(q, market, side, period):
 token=market.get("yes") if side=="y" else market.get("no")
 if not token:raise RuntimeError("该市场缺少对应结果的 token_id")
 candles=await get_kline_history(token,period)
 a,b=team_names(market)
 label=cn(a) if side=="y" else cn(b)
 current=await polymarket_display_price(token)
 current_text=(fmt(current) if current is not None else "暂无实时盘口")
 low=min(c[3] for c in candles);high=max(c[2] for c in candles)
 period_label={"1h":"1H","6h":"6H","1d":"1D","1w":"1W","all":"全部可用历史"}[period]
 caption=(f"📈 Polymarket 历史价格 · {label}\n"
  f"周期：{period_label}  |  当前盘口：{current_text}\n"
  f"区间：{fmt(low)}–{fmt(high)}  |  K线：{len(candles)} 根\n"
  f"数据：Polymarket Data API v2（真实采样点聚合 OHLC）")
 key=market.get("id") or market.get("yes","")
 if len(key)>55:key=market.get("yes","")[:45]
 buttons=[
  [InlineKeyboardButton("YES · "+cn(a),callback_data=f"k:{key}:y:{period}"),
   InlineKeyboardButton("NO · "+cn(b),callback_data=f"k:{key}:n:{period}")],
  [InlineKeyboardButton(p.upper(),callback_data=f"k:{key}:{side}:{p}") for p in ("1h","6h","1d","1w","all")],
  [InlineKeyboardButton("✖ 关闭 K 线",callback_data="k:close")]
 ]
 from io import BytesIO
 photo=BytesIO(draw_kline_png(candles));photo.name="polymarket-kline.png"
 # 先发送新图，再删除旧图；不能删除旧图后再 reply_photo 到已删除的消息。
 sent=await q.get_bot().send_photo(
  chat_id=q.message.chat_id,photo=photo,caption=caption,
  reply_markup=InlineKeyboardMarkup(buttons)
 )
 if getattr(q.message,"photo",None):
  try:await q.message.delete()
  except Exception:log.warning("Old K-line image could not be deleted after replacement")

async def kline_callback(u,c):
 q=u.callback_query
 try:
  parts=q.data.split(":")
  if len(parts)==2 and parts[1]=="close":
   await q.answer("已关闭 K 线")
   await q.message.delete()
   return
  if len(parts)!=4:raise RuntimeError("K线参数无效")
  _,key,side,period=parts
  if side not in ("y","n") or period not in ("1h","6h","1d","1w","all"):
   raise RuntimeError("K线周期或结果无效")
  market=next((m for m in MARKETS if m.get("id")==key or m.get("yes","").startswith(key)),None)
  if not market:
   await load()
   market=next((m for m in MARKETS if m.get("id")==key or m.get("yes","").startswith(key)),None)
  if not market:raise RuntimeError("找不到这场 Polymarket 市场，请重新搜索球队")
  await q.answer("正在读取 PM 历史价格…")
  await show_kline(q,market,side,period)
 except Exception as e:
  log.exception("Polymarket K-line render failed")
  try:await q.message.reply_text("⚠️ K线暂时无法生成："+str(e)[:150])
  except Exception:pass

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
def alias(s):
 t=s.strip().lower()
 for a in sorted(ALIASES,key=len,reverse=True):
  if a in t:return ALIASES[a]
 # 30 支球队中文全名支持任意连续片段搜索，例如“森林”匹配森林狼、“尔特”匹配凯尔特人。
 if t:
  matches={key for key,name in CN.items() if t in name.lower()}
  if len(matches)==1:return next(iter(matches))
 return t
async def render(m,prices=None):
 a,b=team_names(m)
 pa,pb=prices if prices is not None else await polymarket_display_prices(m)
 # 不用一方价格反推另一方；两边报价必须分别从 Polymarket 取得。
 raw=m.get("start_at","")
 try:
  dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
  if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
  dt=dt.astimezone(ZoneInfo("Asia/Shanghai"))
  weekdays=["周一","周二","周三","周四","周五","周六","周日"]
  date_line=f"📅 比赛时间：{dt.month}月{dt.day}日 {weekdays[dt.weekday()]} {dt.strftime('%H:%M')}（北京时间）"
 except Exception:
  dt=None
  date_line="📅 比赛时间：暂未公布"
 # 用户规则：任一方赔率达到 100¢（按界面分值四舍五入）时，显示已结束。
 # 使用 99.5¢ 阈值，与 fmt() 的 ROUND_HALF_UP 显示规则保持一致。
 price_resolved=(pa is not None and pa>=0.995) or (pb is not None and pb>=0.995)
 if price_resolved:
  state_line="🏁 已结束"
 elif dt is not None:
  state_line="🕒 未开始" if dt>datetime.now(ZoneInfo("Asia/Shanghai")) else "🔴 正在进行"
 else:
  state_line="⚪ 状态待确认"
 animal_a=ANIMALS.get(team_key(a),"❔");animal_b=ANIMALS.get(team_key(b),"❔")
 # 状态基于 Polymarket 市场仍开放与开赛时间推断；closed/inactive 市场已在搜索候选阶段过滤。
 # Polymarket 对阵名称右侧球队按现有约定标记为主场。
 msg=f"🏀 **{animal_a} {cn(a)} vs @{animal_b} {cn(b)}**\n{state_line}\n\n{date_line}\n\n🔵 {animal_a} {cn(a)}：**{fmt(pa)}**\n🔴 @{animal_b} {cn(b)}：**{fmt(pb)}**\n\n24小时成交量：$"+f"{m['vol']:,.0f}"+f"\n流动性：$"+f"{m['liq']:,.0f}"+f"\n[打开 Polymarket 大盘](https://polymarket.com/event/{m['slug']})"
 key=m["id"] or m["yes"]
 if len(key)>55:key=m["yes"][:45]
 return msg,InlineKeyboardMarkup([[InlineKeyboardButton("📈 查看 K 线",callback_data="k:"+key+":y:1d"),InlineKeyboardButton("🔄 刷新价格",callback_data="r:"+key)]])
async def start(u,c):
 text="🏀 PM NBA 赔率终端\n\n📅 北京时间\n🟢 机器人运行正常\n🔗 数据来源：Polymarket\n\n选择功能，或直接发送球队名称查询。"
 keyboard=InlineKeyboardMarkup([
  [InlineKeyboardButton("📅 今日赛程",callback_data="p:today"),InlineKeyboardButton("📆 明日赛程",callback_data="p:tomorrow")],
  [InlineKeyboardButton("🔎 球队查询",callback_data="p:search"),InlineKeyboardButton("🔄 刷新赔率",callback_data="p:refresh")],
 ])
 await u.message.reply_text(text,reply_markup=keyboard)
async def panel_action(u,c):
 q=u.callback_query
 action=q.data[2:]
 if action.startswith("refresh"):
  try:
   match=re.fullmatch(r"refresh(?::([0-9]+))?",action)
   page_offset=int(match.group(1)) if match and match.group(1) else 0
   class PanelUpdate: pass
   fake=PanelUpdate();fake.message=q.message
   is_tomorrow="明日赛程" in (q.message.text or "")
   if is_tomorrow:
    result=await show_day(fake,1,edit=True,page_offset=page_offset)
   else:
    result=await today(fake,c,edit=True,page_offset=page_offset)
   if result is False:
    await q.answer("⚠️ 刷新失败：未能完整获取最新 CLOB 盘口")
   elif result == "unchanged":
    await q.answer("🎉 已获取最新 PM 盘口，赔率无变化")
   else:
    await q.answer("🎉 已获取最新 PM 盘口")
  except Exception:
   log.exception("panel refresh failed")
   await q.answer("⚠️ 刷新失败：获取最新 PM 盘口失败")
  return
 await q.answer()
 page_match=re.fullmatch(r"(today|tomorrow):(\d+)",action)
 if page_match:
  page_offset=int(page_match.group(2))
  class PanelUpdate: pass
  fake=PanelUpdate();fake.message=q.message
  if page_match.group(1)=="today":
   await today(fake,c,edit=True,page_offset=page_offset)
  else:
   await show_day(fake,1,edit=True,page_offset=page_offset)
  return
 if action=="home":
  text="🏀 PM NBA 赔率终端\n\n📅 北京时间\n🟢 机器人运行正常\n🔗 数据来源：Polymarket\n\n选择功能，或直接发送球队名称查询。"
  keyboard=InlineKeyboardMarkup([
   [InlineKeyboardButton("📅 今日赛程",callback_data="p:today"),InlineKeyboardButton("📆 明日赛程",callback_data="p:tomorrow")],
   [InlineKeyboardButton("🔎 球队查询",callback_data="p:search"),InlineKeyboardButton("🔄 刷新赔率",callback_data="p:refresh")],
  ])
  await q.message.edit_text(text,reply_markup=keyboard)
 elif action=="today":
  class PanelUpdate: pass
  fake=PanelUpdate();fake.message=q.message
  await today(fake,c,edit=True)
 elif action=="tomorrow":
  class PanelUpdate: pass
  fake=PanelUpdate();fake.message=q.message
  await show_day(fake,1,edit=True,page_offset=0)
 elif action=="search":
  await q.message.edit_text("🔎 球队查询\n\n请直接发送球队名称，例如：76人、森林狼、湖人。",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🏠 返回首页",callback_data="p:home")]]))

async def today(u,c,edit=False,page_offset=0):
 try:
  await load()
  tz=ZoneInfo("Asia/Shanghai")
  day=datetime.now(tz).date()
  games=await schedule_source(day)
  if not games:
   empty_text="🏀 PM NBA / 今日赛程\n\n📭 Polymarket 暂时没有今日 NBA 胜负市场。\n\n可以查看明日赛程，或稍后重新查询。"
   empty_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📆 明日赛程",callback_data="p:tomorrow")],[InlineKeyboardButton("🏠 返回首页",callback_data="p:home")]])
   if edit:
    await u.message.edit_text(empty_text,reply_markup=empty_markup)
    return "updated"
   await u.message.reply_text(empty_text,reply_markup=empty_markup)
   return False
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
     line=f"{away_name}  {aws} {away_mark}\n{home_name}  {hs} {home_mark}"
    else:
     line=team_row(away_name,'比分暂缺')+'\n'+team_row(home_name,'—')
    cards.append((f"{i:02d}  ·  {time}  ·  🏁 已结束\n{line}",None))
   elif live:
    m=market_by_pair.get(frozenset((away,home)))
    if m:
     a,b=team_names(m);pa,pb=await (require_live_prices(m) if edit else polymarket_display_prices(m))
     price_map={team_key(a):pa,team_key(b):pb}
     line=team_row(away_name,fmt(price_map.get(away)))+'\n'+team_row(home_name,fmt(price_map.get(home)))
     cards.append((f"{i:02d}  ·  {time}  ·  🔴 进行中\n{line}",m.get("id") or ""))
    else:
     line=team_row(away_name,'赔率暂不可用')+'\n'+team_row(home_name,'—')
     cards.append((f"{i:02d}  ·  {time}  ·  🔴 进行中\n{line}",None))
   else:
    m=market_by_pair.get(frozenset((away,home)))
    if m:
     a,b=team_names(m);pa,pb=await (require_live_prices(m) if edit else polymarket_display_prices(m))
     price_map={team_key(a):pa,team_key(b):pb}
     line=f"{away_name}　{fmt(price_map.get(away))}\n{home_name}　{fmt(price_map.get(home))}"
     cards.append((f"{i:02d}  ·  {time}  ·  🕒 未开始\n{line}",m.get("id") or ""))
    else:
     line=f"{away_name}  赔率暂不可用\n{home_name}"
     cards.append((f"{i:02d}  ·  {time}  ·  🕒 未开始\n{line}",None))
  page_offsets=[page_offset]
  for off in page_offsets:
   if off<0 or off>=len(cards):raise RuntimeError("赛程页码已失效，请重新打开今日赛程")
   part=cards[off:off+6]
   body="\n──────────────\n".join(x[0] for x in part)
   if off==0:body=f"🏀 PM NBA  /  今日赛程\n📅 {day.isoformat()}  ·  北京时间\n━━━━━━━━━━━━━━━━━━\n\n"+body+"\n\n━━━━━━━━━━━━━━━━━━\n📡 数据来源：Polymarket"
   else:body=f"🏀 今日赛程 · 续 {off+1}-{off+len(part)}\n📅 {day.isoformat()}\n\n"+body
   nav=[]
   if off>0:nav.append(InlineKeyboardButton("⬅️ 上一页",callback_data=f"p:today:{max(0,off-6)}"))
   if off+6<len(cards):nav.append(InlineKeyboardButton("下一页 ➡️",callback_data=f"p:today:{off+6}"))
   markup=InlineKeyboardMarkup(([nav] if nav else [])+[[InlineKeyboardButton("🔄 刷新本页赔率",callback_data=f"p:refresh:{off}")],[InlineKeyboardButton("🏠 返回首页",callback_data="p:home")]])
   if edit:
    old_body=u.message.text or ""
    if body!=old_body:
     await u.message.edit_text(body,reply_markup=markup,disable_web_page_preview=True)
     changed=True
    else:
     changed=False
   else:
    await u.message.reply_text(body,reply_markup=markup,disable_web_page_preview=True)
  return ("updated" if changed else "unchanged") if edit else True
 except Exception:
  log.exception("today schedule failed")
  if edit:return False
  await u.message.reply_text("读取今日 NBA 赛程失败，请稍后再试。")
  return False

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
  pa,pb=await require_live_prices(m)
  ka,kb=team_key(a),team_key(b)
  line=f"{ANIMALS.get(ka,'❔')} {cn(a)} {fmt(pa)}　@{ANIMALS.get(kb,'❔')} {cn(b)} {fmt(pb)}"
  lines=old.split("\n")
  replaced=False
  for idx in range(len(lines)-1):
   if (cn(a) in lines[idx] and cn(b) in lines[idx+1]) or (cn(b) in lines[idx] and cn(a) in lines[idx+1]):
    for pos in (idx,idx+1):
     team_key_here=ka if cn(a) in lines[pos] else kb
     team_name_here=cn(a) if team_key_here==ka else cn(b)
     team_price_here=pa if team_key_here==ka else pb
     animal_here=ANIMALS.get(team_key_here,"❔")
     away_marker="@" if "@" in lines[pos] else ""
     lines[pos]=f"{animal_here} {away_marker}{team_name_here} {fmt(team_price_here)}"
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
  await q.answer("🎉 已获取最新 PM 盘口")
 except Exception:
  log.exception("today odds refresh failed")
  await q.answer("⚠️ 刷新失败")

async def show_day(u,day_offset,edit=False,page_offset=0):
 try:
  await load()
  tz=ZoneInfo("Asia/Shanghai")
  day=datetime.now(tz).date()+timedelta(days=day_offset)
  official=await schedule_source(day)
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
   if edit:return False
   await u.message.reply_text("当天暂时没有找到比赛数据，请稍后再试。")
   return False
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
    return await (require_live_prices(m) if edit else polymarket_display_prices(m))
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
   cards.append(f"{i:02d}  ·  {e['dt'].strftime('%H:%M')}  ·  {state}{score}\n{away_txt}　{fmt(a_now)}\n{home_txt}　{fmt(h_now)}")
  page_offsets=[page_offset]
  for off in page_offsets:
   if off<0 or off>=len(cards):raise RuntimeError("赛程页码已失效，请重新发送明日赛程")
   part=cards[off:off+6];body="\n──────────────\n".join(part)
   if off==0:body=f"🏀 PM NBA  /  {label}赛程\n📅 {day.isoformat()}  ·  北京时间\n━━━━━━━━━━━━━━━━━━\n\n"+body+"\n\n━━━━━━━━━━━━━━━━━━\n📡 数据来源：Polymarket"
   else:body=f"🏀 {label}赛程 · 续 {off+1}-{off+len(part)}\n📅 {day.isoformat()}\n\n"+body
   nav=[]
   if off>0:nav.append(InlineKeyboardButton("⬅️ 上一页",callback_data=f"p:tomorrow:{max(0,off-6)}"))
   if off+6<len(cards):nav.append(InlineKeyboardButton("下一页 ➡️",callback_data=f"p:tomorrow:{off+6}"))
   markup=InlineKeyboardMarkup(([nav] if nav else [])+[[InlineKeyboardButton("🔄 刷新本页赔率",callback_data=f"p:refresh:{off}")],[InlineKeyboardButton("🏠 返回首页",callback_data="p:home")]])
   if edit:
    old_body=u.message.text or ""
    if body!=old_body:
     await u.message.edit_text(body,reply_markup=markup,disable_web_page_preview=True)
     changed=True
    else:
     changed=False
   else:
    await u.message.reply_text(body,reply_markup=markup,disable_web_page_preview=True)
  return ("updated" if changed else "unchanged") if edit else True
 except Exception as e:
  log.warning("day schedule failed: %s",e)
  if edit:return False
  await u.message.reply_text("暂时无法读取赛程，请稍后再试。")
  return False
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
 # 结果严格按：未结束且已开赛（视为进行中）→ 北京时间今天未开赛 → 明天 → 后天及以后。
 # 是否结束只认 Polymarket closed/active 状态，不再用“开赛超过 N 小时”粗暴过滤。
 tz=ZoneInfo("Asia/Shanghai");now=datetime.now(tz);today_date=now.date()
 def market_rank(m):
  raw_start=m.get("start_at") or ""
  try:
   dt=datetime.fromisoformat(str(raw_start).replace("Z","+00:00"))
   if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
   local_dt=dt.astimezone(tz)
   if local_dt<=now:
    return (0,(now-local_dt).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
   days=(local_dt.date()-today_date).days
   if days<=0:return (1,(local_dt-now).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
   if days==1:return (2,(local_dt-now).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
   return (3,days,(local_dt-now).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
  except Exception:
   return (4,0,-float(m.get("liq") or 0),-float(m.get("vol") or 0))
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
  pa,pb=await require_live_prices(m)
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
  await q.answer("✅ 已获取最新盘口")
 except Exception:
  log.exception("market odds refresh failed")
  await q.answer("⚠️ 刷新失败")

async def init(app):
 global HTTP
 HTTP=aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=18),headers={"User-Agent":"PM-NBA-Tracker/2.0"});await load()
 await app.bot.set_my_commands([
  BotCommand("start","打开控制面板"),
  BotCommand("today","查看今日赛程"),
  BotCommand("tomorrow","查看明日赛程"),
  BotCommand("help","查看使用帮助"),
 ])
async def shutdown(app):
 if HTTP:await HTTP.close()
def main():
 if not TOKEN:raise SystemExit("请先设置 TELEGRAM_BOT_TOKEN")
 app=Application.builder().token(TOKEN).post_init(init).post_shutdown(shutdown).build()
 app.add_handler(CommandHandler("start",start));app.add_handler(CommandHandler("help",start));app.add_handler(CallbackQueryHandler(panel_action,pattern=r"^p:"));app.add_handler(CommandHandler("today",today));app.add_handler(CommandHandler("nba",today));app.add_handler(CommandHandler("tomorrow",tomorrow))
 app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,search));app.add_handler(CallbackQueryHandler(refresh_live,pattern=r"^g:"));app.add_handler(CallbackQueryHandler(refresh,pattern=r"^r:"));app.add_handler(CallbackQueryHandler(kline_callback,pattern=r"^k:"));app.run_polling(drop_pending_updates=True)
if __name__=="__main__":main()
