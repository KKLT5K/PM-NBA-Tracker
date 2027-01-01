import os,json,re,logging,asyncio,aiohttp,html
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from telegram import BotCommand,Update,InlineKeyboardButton,InlineKeyboardMarkup
from telegram.ext import Application,CommandHandler,MessageHandler,CallbackQueryHandler,ContextTypes,filters
TOKEN=os.getenv("TELEGRAM_BOT_TOKEN","").strip(); G="https://gamma-api.polymarket.com"; C="https://clob.polymarket.com"; TAG=os.getenv("NBA_TAG_ID","745")
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),format="%(asctime)s %(levelname)s %(message)s")
for n in ("httpx","httpcore","telegram","telegram.ext"): logging.getLogger(n).setLevel(logging.WARNING)
log=logging.getLogger("nba-bot"); HTTP=None; MARKETS=[]; SETTLED_MARKETS={}; CLOSED_MARKETS={}; LIVE_PRICE_META={}


ALIASES={"掘金":"nuggets","金":"nuggets","丹佛":"nuggets","nuggets":"nuggets","开拓者":"trail blazers","开拓":"trail blazers","波特兰":"trail blazers","blazers":"trail blazers","湖人":"lakers","湖":"lakers","快船":"clippers","勇士":"warriors","太阳":"suns","独行侠":"mavericks","火箭":"rockets","马刺":"spurs","雷霆":"thunder","森林狼":"timberwolves","灰熊":"grizzlies","熊":"grizzlies","鹈鹕":"pelicans","国王":"kings","爵士":"jazz","雄鹿":"bucks","凯尔特人":"celtics","尼克斯":"knicks","篮网":"nets","76人":"76ers","76":"76ers","7":"76ers","人":"76ers","骑士":"cavaliers","步行者":"pacers","活塞":"pistons","公牛":"bulls","老鹰":"hawks","热火":"heat","魔术":"magic","黄蜂":"hornets","奇才":"wizards","猛龙":"raptors","奇":"wizards","凯":"celtics","勇":"warriors","船":"clippers","牛":"bulls","网":"nets","鹿":"bucks","雷":"thunder","狼":"timberwolves","侠":"mavericks","火":"rockets","刺":"spurs","鹰":"hawks","热":"heat","魔":"magic","蜂":"hornets","龙":"raptors","王":"kings","爵":"jazz","步":"pacers","活":"pistons","骑":"cavaliers","尼":"knicks","鹈":"pelicans"}
CN={"nuggets":"掘金","trail blazers":"开拓者","blazers":"开拓者","lakers":"湖人","clippers":"快船","warriors":"勇士","suns":"太阳","mavericks":"独行侠","rockets":"火箭","spurs":"马刺","thunder":"雷霆","timberwolves":"森林狼","grizzlies":"灰熊","pelicans":"鹈鹕","kings":"国王","jazz":"爵士","bucks":"雄鹿","celtics":"凯尔特人","knicks":"尼克斯","nets":"篮网","76ers":"76人","cavaliers":"骑士","pacers":"步行者","pistons":"活塞","bulls":"公牛","hawks":"老鹰","heat":"热火","magic":"魔术","hornets":"黄蜂","wizards":"奇才","raptors":"猛龙"}
EX=re.compile(r"spread|\bo/?u\b|over/under|total points|player|rebounds|assists|3-pointers|quarter|first half|team total|handicap|overtime|\b1h\b|\b2h\b|1st half|2nd half|first-half|second-half|half time|halftime|odd\s*/\s*even|even\s*/\s*odd|odd\s+or\s+even|total score|winning margin|margin of victory|exact\\s+margin|exact\\s+score|correct\\s+score|race to|first basket|first team to score|game total|points total|highest scoring",re.I)
async def get(url,p=None):
 async with HTTP.get(url,params=p) as r:r.raise_for_status();return await r.json()
def arr(x):
 if isinstance(x,list):return x
 try:return json.loads(x or "[]")
 except:return []
def team_names(m):
 o=[str(x).strip() for x in m["outcomes"]]
 if len(o)>1 and o[0].lower() not in ("yes","no") and o[1].lower() not in ("yes","no"):return o[0],o[1]
 # PM 赛事标题是双方球队的权威上下文；不能在 load() 中读取后丢弃。
 for s in (m.get("q") or "",m.get("title") or "",m.get("groupItemTitle") or "",m.get("event_title") or ""):
  p=re.split(r"\s+vs\.?\s+|\s+v\s+",s,maxsplit=1,flags=re.I)
  if len(p)==2:return p[0].strip(" :-"),p[1].split(":",1)[0].strip(" :-")
 return "YES","NO"

def is_game_winner_market(m):
 # Yes/No 只有明确标注为胜负市场时才可映射到球队；让分、总分、精确分差等绝不混入。
 kind=str(m.get("sportsMarketType") or "").strip().lower().replace("-","_").replace(" ","_")
 if kind in ("moneyline","winner","game_winner","moneyline_winner"):return True
 o=[str(x).strip().lower() for x in arr(m.get("outcomes"))]
 return len(o)==2 and o[0] not in ("yes","no","true","false") and o[1] not in ("yes","no","true","false") and team_key(o[0]) in ANIMALS and team_key(o[1]) in ANIMALS and team_key(o[0])!=team_key(o[1])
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
 # 这里只表示“具体比赛市场停止交易”，绝不等同于比赛结束或正式结算。
 return truthy(m.get("closed")) or m.get("active") is False

def truthy(v):
 if isinstance(v,bool):return v
 return str(v).strip().lower() in ("1","true","yes")
def settled_outcome_prices(m):
 # 只有 Gamma 明确给出最终 resolution 状态，且 outcomePrices 为 1/0，
 # 才承认 PM 已正式结算。closed/inactive/价格接近 100¢ 均不能单独证明结算。
 uma=str(m.get("umaResolutionStatus") or "").strip().lower()
 v2=str(m.get("resolutionStatus") or "").strip().lower()
 explicitly_resolved=(uma in ("resolved","settled") or v2=="resolved")
 if not explicitly_resolved:return None
 # Gamma 的 resolved / UMA settled 状态本身就是正式结算证明；
 # 不再额外要求 closed/active 字段同步，避免部分已结算市场漏结果。
 try:
  values=arr(m.get("outcomePrices"))
  if len(values)!=2:return None
  p=[float(x) for x in values]
  if any(x<0 or x>1 for x in p) or abs(sum(p)-1.0)>0.01:return None
  if p[0]>=0.999 and p[1]<=0.001:return (1.0,0.0)
  if p[1]>=0.999 and p[0]<=0.001:return (0.0,1.0)
 except (TypeError,ValueError):
  return None
 return None

def team_mentions(text):
 t=str(text or "").lower().replace(".","").replace("'","")
 found=set()
 for key,name in CN.items():
  if name.lower() in t:found.add(key)
 phrases={"golden state warriors":"warriors","new york knicks":"knicks","brooklyn nets":"nets","oklahoma city thunder":"thunder","new orleans pelicans":"pelicans","san antonio spurs":"spurs","portland trail blazers":"trail blazers","minnesota timberwolves":"timberwolves","memphis grizzlies":"grizzlies","philadelphia 76ers":"76ers","philadelphia sixers":"76ers","phoenix suns":"suns","dallas mavericks":"mavericks","indiana pacers":"pacers","milwaukee bucks":"bucks","boston celtics":"celtics","washington wizards":"wizards","cleveland cavaliers":"cavaliers","sacramento kings":"kings","atlanta hawks":"hawks","charlotte hornets":"hornets","orlando magic":"magic","miami heat":"heat","chicago bulls":"bulls","detroit pistons":"pistons","toronto raptors":"raptors","denver nuggets":"nuggets","utah jazz":"jazz","houston rockets":"rockets","los angeles lakers":"lakers","los angeles clippers":"clippers"}
 for phrase,key in phrases.items():
  if phrase in t:found.add(key)
 return found

def game_elapsed(m,now=None):
 # 统一使用 Polymarket 赛事开赛时间计算比赛经过时间；时间缺失时不猜测。
 # 结算只使用比赛专属 gameStartTime / 赛事 startTime；市场 startDate 不是比赛开赛时间。
 raw_start=m.get("game_start_at") or m.get("gameStartTime") or ""
 try:
  started=datetime.fromisoformat(str(raw_start).replace("Z","+00:00"))
  if started.tzinfo is None:started=started.replace(tzinfo=timezone.utc)
  current=now or datetime.now(timezone.utc)
  if current.tzinfo is None:current=current.replace(tzinfo=timezone.utc)
  return current.astimezone(timezone.utc)-started.astimezone(timezone.utc)
 except Exception:
  return None

def market_game_state(m,now=None):
 # 比赛状态只服从 Polymarket：正式 resolution 优先，其次市场关闭；不以开赛后经过分钟数覆盖 PM 状态。
 # 已正式结算：必须能把 PM 最终价格可靠映射到两支球队。
 if settled_team_prices(m) is not None:return "finished"
 # PM 市场关闭/停止交易但未核实正式结算：明确显示结算中，不推测胜负。
 if market_is_ended(m):return "settlement_pending"
 # 只有市场仍开放时，才用 PM 赛事开赛时间区分未开始/进行中。
 elapsed=game_elapsed(m,now)
 if elapsed is None:
  try:
   display_start=datetime.fromisoformat(str(m.get("start_at") or "").replace("Z","+00:00"))
   if display_start.tzinfo is None:display_start=display_start.replace(tzinfo=timezone.utc)
   current=now or datetime.now(timezone.utc)
   if current.tzinfo is None:current=current.replace(tzinfo=timezone.utc)
   return "scheduled" if current.astimezone(timezone.utc)<display_start.astimezone(timezone.utc) else "inprogress"
  except Exception:
   return "unknown"
 return "scheduled" if elapsed<timedelta(0) else "inprogress"

def settled_team_prices(m):
 # 只读取 Polymarket 明确标记为 resolved/settled 的最终结果。
 # 是否仍在比赛中由 market_game_state 的比赛时间保护；不要因缺少 gameStartTime 漏掉已结算结果。
 # Gamma outcomes/outcomePrices 同索引对应。球队 outcome 可直接映射；
 # Yes/No 只有问题或 groupItemTitle 明确点名唯一球队，且赛事标题能确认双方时才映射。
 values=settled_outcome_prices(m)
 if values is None:return None
 outcomes=[str(x).strip() for x in arr(m.get("outcomes"))]
 if len(outcomes)!=2:return None
 a,b=team_names(m);ka,kb=team_key(a),team_key(b)
 if ka not in ANIMALS or kb not in ANIMALS or ka==kb:return None
 outcome_keys=[team_key(x) for x in outcomes]
 if all(k in ANIMALS for k in outcome_keys) and outcome_keys[0]!=outcome_keys[1]:
  by_team={outcome_keys[0]:values[0],outcome_keys[1]:values[1]}
  return (by_team[ka],by_team[kb]) if set(by_team)=={ka,kb} else None
 if [x.lower() for x in outcomes] in (["yes","no"],["true","false"]):
  # Yes/No 仅允许 PM 明确标记的比赛胜负市场；Exact Margin 等附属盘口不代表比赛胜负。
  if not is_game_winner_market(m):return None
  mentioned=team_mentions(m.get("q") or "")
  group_team=team_key(m.get("groupItemTitle") or "")
  yes_team=next(iter(mentioned)) if len(mentioned)==1 else None
  if yes_team not in (ka,kb):yes_team=None
  if yes_team is None and group_team in (ka,kb):
   yes_team=group_team
  if yes_team in (ka,kb):
   by_team={yes_team:values[0],(kb if yes_team==ka else ka):values[1]}
   return by_team[ka],by_team[kb]
 return None

def schedule_game_is_finished(m,prices,now,start_at=None):
 # 只依据 PM 官方市场状态过滤；没有 PM 市场记录时绝不靠经过时间猜测比赛结束。
 if not m:return False
 return settled_team_prices(m) is not None or market_is_ended(m)
async def schedule_source(day,allow_market_fallback=True):
 # 赛程唯一数据源：Polymarket Gamma 市场；不请求任何第三方体育赛程或比分接口。
 tz=ZoneInfo("Asia/Shanghai");now=datetime.now(tz);events={}
 for m in list(MARKETS)+list(CLOSED_MARKETS.values()):
  if not is_game_winner_market(m):continue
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
  pair=frozenset((ka,kb))
  existing=events.get(pair)
  if existing:
   old_market=existing.get("market")
   # 同一对球队出现多条市场时，优先保留仍开放的实时市场，避免旧关闭市场覆盖当前比赛。
   if old_market and not market_is_ended(old_market) and market_is_ended(m):continue
   if old_market and market_is_ended(old_market) and not market_is_ended(m):pass
   elif old_market and float(m.get("vol") or 0)<=float(old_market.get("vol") or 0):continue
  state=market_game_state(m,now)
  status={"scheduled":"","inprogress":"inprogress","finished":"finished","settlement_pending":"settlement_pending"}.get(state,"inprogress")
  events[pair]={"home":kb,"away":ka,"dt":dt,"status":status,"home_score":None,"away_score":None,"market":m}
 if events:log.info("Loaded %d Polymarket NBA markets for Beijing date %s",len(events),day)
 else:log.info("No Polymarket NBA markets for Beijing date %s",day)
 return events

async def hydrate_settlement_from_data_api(m):
 # Gamma 状态缺失或映射不全时，使用 Polymarket 官方 Data API 的 resolution + token references 二次核验。
 condition=str(m.get("conditionId") or "").strip()
 if not condition:return False
 try:
  resolution=await get("https://data-api.polymarket.com/v2/resolutions",{"condition":condition})
  rows=resolution.get("data",[]) if isinstance(resolution,dict) else []
  if not any(str(row.get("status") or "").lower()=="resolved" for row in rows if isinstance(row,dict)):
   return False
  tokens=await get("https://data-api.polymarket.com/v2/tokens",{"condition":condition})
  token_rows=tokens.get("data",[]) if isinstance(tokens,dict) else []
  by_id={}
  for row in token_rows:
   if not isinstance(row,dict) or not row.get("resolved"):continue
   token_id=str(row.get("token_id") or "")
   raw_price=row.get("final_price")
   try:value=float(raw_price)
   except (TypeError,ValueError):continue
   if token_id and 0<=value<=1:by_id[token_id]=value
  yes_id=str(m.get("yes") or "");no_id=str(m.get("no") or "")
  if yes_id not in by_id or no_id not in by_id:return False
  p0,p1=by_id[yes_id],by_id[no_id]
  if abs(p0+p1-1.0)>0.01:return False
  m["outcomePrices"]=[p0,p1]
  m["resolutionStatus"]="resolved"
  m["dataApiResolved"]=True
  m["dataApiTokenMeta"]=[{"outcome":row.get("outcome"),"title":row.get("title"),"token_id":str(row.get("token_id") or "")} for row in token_rows if isinstance(row,dict)]
  log.info("Data API verified settlement market=%s condition=%s final_prices=(%s,%s) token_meta=%s",
   m.get("id"),condition[:14],p0,p1,m["dataApiTokenMeta"])
  return True
 except Exception as e:
  log.warning("Data API settlement verification failed market=%s condition=%s: %s",
   m.get("id"),condition[:14],e)
  return False

async def load():
 global MARKETS,SETTLED_MARKETS,CLOSED_MARKETS
 evs=[]
 for closed in ("false","true"):
  try:
   params={"tag_id":TAG,"closed":closed,"limit":200,"order":"startTime","ascending":"true"}
   if closed=="false":params["active"]="true"
   d=await get(G+"/events",params)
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
 # 单场比赛可能仍属于未关闭的 event，因此分页扫描已关闭的 NBA markets。
 # Gamma /markets 实际单页上限为 100；请求 500 也只会返回 100。
 # 必须按 100 条继续翻页，不能把第一页不足 500 条误判为扫描结束。
 try:
  offset=0;closed_total=0;page_size=100;pages=0
  for page in range(50):
   batch=await get(G+"/markets",{"tag_id":TAG,"closed":"true","limit":page_size,"offset":offset,"order":"endDate","ascending":"false"})
   if not isinstance(batch,list) or not batch:break
   evs.extend({"title":m.get("question","NBA"),"closed":True,"active":False,"markets":[m]} for m in batch)
   closed_total+=len(batch);offset+=len(batch);pages=page+1
   if len(batch)<page_size:break
  log.info("Direct Gamma closed NBA market scan fetched %d markets across %d pages",closed_total,pages)
 except Exception as e:log.warning("Direct Gamma closed NBA market scan failed: %s",e)
 found={}
 settled_found={}
 closed_found={}
 for ev in evs:
  title=ev.get("title") or ev.get("name") or "NBA"
  for m in ev.get("markets",[]) or []:
   q=m.get("question") or m.get("groupItemTitle") or title
   if EX.search(q):continue
   ids=arr(m.get("clobTokenIds"));out=arr(m.get("outcomes"))
   if not ids and isinstance(m.get("tokens"),list):ids=[x.get("token_id") for x in m["tokens"]];out=[x.get("outcome") for x in m["tokens"]]
   event_title=ev.get("title") or ev.get("name") or title
   linked_events=m.get("events") or []
   linked_title=next((str(x.get("title") or "").strip() for x in linked_events if isinstance(x,dict) and x.get("title")), "")
   # 直接扫描单个关闭市场时，外层 event.title 可能只是 question；优先取 Gamma 市场关联的真实赛事标题。
   if linked_title and (not event_title or str(event_title).strip()==str(q).strip() or str(event_title).strip().lower()=="nba"):
    event_title=linked_title
   matchup_text=str(q)+" "+str(event_title)
   has_matchup=bool(re.search(r"\bvs\.?|\bv\s",matchup_text,re.I))
   explicit_teams=len(out)>1 and all(team_key(x) in ANIMALS for x in out[:2]) and team_key(out[0])!=team_key(out[1])
   if not ids or not (has_matchup or explicit_teams):continue
   game_start_at=m.get("gameStartTime") or ev.get("startTime") or ""
   start_at=game_start_at or m.get("startDate") or ev.get("startDate") or ""
   market={"title":title,"q":q,"event_title":event_title,"slug":m.get("slug") or ev.get("slug",""),"yes":str(ids[0]),"no":str(ids[1]) if len(ids)>1 else "","outcomes":out,"outcomePrices":arr(m.get("outcomePrices")),"id":str(m.get("id") or ""),"vol":float(m.get("volume24hr") or m.get("volume24h") or 0),"liq":float(m.get("liquidity") or 0),"start_at":start_at,"game_start_at":game_start_at,"closed":truthy(m.get("closed")),"active":truthy(m.get("active",True)),"description":m.get("description") or "","groupItemTitle":m.get("groupItemTitle") or "","sportsMarketType":m.get("sportsMarketType") or "","umaResolutionStatus":m.get("umaResolutionStatus") or "","resolutionStatus":m.get("resolutionStatus") or "","conditionId":m.get("conditionId") or "","gameId":m.get("gameId") or ev.get("gameId") or "","teamAID":m.get("teamAID") or "","teamBID":m.get("teamBID") or ""}
   if market_is_ended(market):
    key=str(market.get("id") or market["yes"])
    existing=closed_found.get(key)
    if existing:
     old_a,old_b=team_names(existing);new_a,new_b=team_names(market)
     old_valid=team_key(old_a) in ANIMALS and team_key(old_b) in ANIMALS and team_key(old_a)!=team_key(old_b)
     new_valid=team_key(new_a) in ANIMALS and team_key(new_b) in ANIMALS and team_key(new_a)!=team_key(new_b)
     # 同一市场重复扫描时，禁止较差的单条问题记录覆盖已有完整对阵。
     if old_valid and not new_valid:
      market["title"]=existing.get("title") or market.get("title")
     else:
      closed_found[key]=market
    else:
     closed_found[key]=market
    continue
   found[str(ids[0])]=market
 # 每次完整重建正式结算集合，避免重复扫描时残留旧映射。
 settled_found={}
 # 对 Gamma 没有完整标记的关闭市场，逐个向 Polymarket Data API 核验正式 resolution 和 token final_price。
 unresolved=[m for m in closed_found.values() if settled_team_prices(m) is None and m.get("conditionId")]
 sem=asyncio.Semaphore(8)
 async def verify_one(m):
  async with sem:
   await hydrate_settlement_from_data_api(m)
 await asyncio.gather(*(verify_one(m) for m in unresolved),return_exceptions=True)
 for key,market in closed_found.items():
  if settled_team_prices(market) is not None:
   settled_found[key]=market
  elif market.get("dataApiResolved"):
   a,b=team_names(market)
   log.warning("Resolved PM payout could not map to both NBA teams market=%s q=%r title=%r group=%r type=%r outcomes=%r parsed=(%r,%r)",
    market.get("id"),market.get("q"),market.get("title"),market.get("groupItemTitle"),market.get("sportsMarketType"),market.get("outcomes"),a,b)
 MARKETS=list(found.values())[:500]
 SETTLED_MARKETS=settled_found
 CLOSED_MARKETS=closed_found
 log.info("Loaded %d active, %d closed and %d explicitly settled Polymarket NBA winner markets (%d checked via Data API)",
  len(MARKETS),len(CLOSED_MARKETS),len(SETTLED_MARKETS),len(unresolved))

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

def shichen_label(value):
 try:
  hour=int(str(value).split(":",1)[0])
 except Exception:return ""
 return ("子时" if hour in (23,0) else "丑时" if 1<=hour<3 else "寅时" if 3<=hour<5 else "卯时" if 5<=hour<7 else "辰时" if 7<=hour<9 else "巳时" if 9<=hour<11 else "午时" if 11<=hour<13 else "未时" if 13<=hour<15 else "申时" if 15<=hour<17 else "酉时" if 17<=hour<19 else "戌时" if 19<=hour<21 else "亥时")

def schedule_rich_blocks(day,label,offset,part,total):
 day_kind="today" if label=="今日" else "tomorrow"
 def team_row(line,market_key):
  line=str(line).strip().replace("@","")
  tokens=line.split()
  if not tokens:return {"type":"heading","size":2,"text":"—"}
  if len(tokens)==1:return {"type":"heading","size":2,"text":tokens[0]}
  result_mark=tokens[-1] if tokens[-1]=="🏆" else ""
  if result_mark:tokens=tokens[:-1]
  price=tokens[-1] if len(tokens)>1 else "—"
  animal=tokens[0]
  team=" ".join(tokens[1:-1]).strip()
  if not team:return {"type":"heading","size":2,"text":[animal+" ",{"type":"bold","text":price}]}
  gap="　"*max(1,5-len(team))
  button_text=animal+" "+team
  # 必须携带赛程行对应的精确 market ID，不能只传球队名再搜索历史比赛。
  callback=f"p:game:{market_key}:{day_kind}:{offset}" if market_key else ""
  if not callback:
   return {"type":"heading","size":2,"text":[button_text,gap,{"type":"bold","text":price},(" "+result_mark) if result_mark else ""]}
  return {"type":"heading","size":2,"text":[
   {"type":"button","button":{"text":button_text,"callback_data":callback,"style":"link"}},
   gap,{"type":"bold","text":price},(" "+result_mark) if result_mark else ""
  ]}
 blocks=[
  {"type":"heading","text":f"🏀 PM NBA · {label}赛程","size":3},
  {"type":"paragraph","text":f"📅 {day.isoformat()} · 北京时间　{offset//6+1}/{(total+5)//6}页"},
  {"type":"divider"}
 ]
 for index,item in enumerate(part):
  raw=item[0] if isinstance(item,tuple) else item
  market_key=str(item[1] or "") if isinstance(item,tuple) and len(item)>1 else ""
  lines=[line.strip() for line in str(raw).splitlines() if line.strip()]
  head=lines[0] if lines else ""
  pieces=[x.strip() for x in head.split("·")]
  if len(pieces)>=3:
   shichen=pieces[0]
   game_time=pieces[1]
   state=pieces[2]
  else:
   game_time=pieces[0] if pieces else ""
   state=pieces[1] if len(pieces)>1 else ""
   shichen=shichen_label(game_time)
  state=re.sub(r"^[^\u4e00-\u9fffA-Za-z]+","",state).strip()
  time_text=f"{shichen} · {game_time}" if shichen else game_time
  blocks.append({"type":"heading","size":2,"text":time_text})
  if state:
   state_icon="🏁" if ("结算" in state or "结束" in state) else ("🔴" if "进行" in state else "🕒")
   blocks.append({"type":"paragraph","text":f"{state_icon} {state}"})
  if len(lines)>1:blocks.append(team_row(lines[1],market_key))
  if len(lines)>2:blocks.append(team_row(lines[2],market_key))
  if index<len(part)-1:blocks.append({"type":"divider"})
 blocks.append({"type":"footer","text":"📡 Polymarket CLOB · 参考赔率"})
 return blocks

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
  top=f"{dt.month}/{dt.day} {weekdays[dt.weekday()]} {dt.strftime('%H:%M')}"
 except Exception:
  top="比赛时间暂未公布"
  dt=None
 settled=settled_team_prices(m)
 game_state=market_game_state(m)
 if settled is not None and game_state=="finished":
  pa,pb=settled
  state="🏁 PM 已结算"
 elif game_state=="settlement_pending":
  pa,pb=None,None
  state="⚪ 比赛已结束 · PM 结算中"
 elif game_state=="scheduled":
  state="🕒 未开始"
 elif game_state=="inprogress":
  state="🔴 正在进行"
 elif (pa is not None and pa>=0.995) or (pb is not None and pb>=0.995):
  state="📈 赔率接近确定 · 等待 PM 正式结算"
 elif pa is None and pb is None:
  state="⚪ 盘口暂不可用"
 else:
  state="⚪ 状态待确认"
 animal_a=ANIMALS.get(team_key(a),"❔")
 animal_b=ANIMALS.get(team_key(b),"❔")
 market_key=str(m.get("id") or m.get("yes") or "")
 refresh_data=f"p:detail:refresh:{market_key}:{return_day}:{int(return_offset)}"
 back_data=f"p:detail:back:{return_day}:{int(return_offset)}"
 # 每队一行：队名在左、赔率紧随其后；标题字号让赔率突出。
 gap_a="　"*max(1,5-len(cn(a)))
 gap_b="　"*max(1,5-len(cn(b)))
 key_a=team_key(a);key_b=team_key(b)
 winner_a=settled is not None and pa==1.0
 winner_b=settled is not None and pb==1.0
 row_a={"type":"heading","size":2,"text":[
  ("🏆 " if winner_a else animal_a+" ")+cn(a),
  gap_a,
  {"type":"bold","text":"待结算" if game_state=="settlement_pending" else fmt(pa)}
 ]}
 row_b={"type":"heading","size":2,"text":[
  ("🏆 " if winner_b else animal_b+" ")+cn(b),
  gap_b,
  {"type":"bold","text":"待结算" if game_state=="settlement_pending" else fmt(pb)}
 ]}
 vol="$"+format(m.get("vol") or 0,",.0f")
 liq="$"+format(m.get("liq") or 0,",.0f")
 return [
  {"type":"heading","text":"🏀 PM NBA · 比赛详情","size":3},
  {"type":"paragraph","text":[{"type":"bold","text":top}," · 北京时间 · ",state]},
  {"type":"divider"},
  {"type":"heading","text":"比赛双方","size":2},
  row_a,
  row_b,
  {"type":"divider"},
  {"type":"paragraph","text":[{"type":"bold","text":"24小时成交量"},"  "+vol]},
  {"type":"paragraph","text":[{"type":"bold","text":"市场流动性"},"  "+liq]},
  {"type":"paragraph","text":[{"type":"url","text":"打开 PM 市场","url":f"https://polymarket.com/event/{m.get('slug','')}"}]},
  {"type":"buttons","buttons":[
   {"text":"刷新","callback_data":refresh_data,"style":"primary"},
   {"text":"返回","callback_data":back_data}
  ]}
 ]

def detail_fallback(m,prices):
 a,b=team_names(m)
 pa,pb=prices
 raw=m.get("start_at","")
 try:
  dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
  if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
  dt=dt.astimezone(ZoneInfo("Asia/Shanghai"))
  weekdays=["周一","周二","周三","周四","周五","周六","周日"]
  top=f"{dt.month}/{dt.day} {weekdays[dt.weekday()]} {dt.strftime('%H:%M')}"
  state="🕒 未开始" if dt>datetime.now(ZoneInfo("Asia/Shanghai")) else "🔴 正在进行"
 except Exception:
  top="比赛时间暂未公布";state="⚪ 状态待确认"
 settled=settled_team_prices(m)
 game_state=market_game_state(m)
 if settled is not None and game_state=="finished":
  pa,pb=settled;state="🏁 PM 已结算"
 elif game_state=="settlement_pending":
  pa,pb=None,None
  state="⚪ 比赛已结束 · PM 结算中"
 elif game_state=="scheduled":state="🕒 未开始"
 elif game_state=="inprogress":state="🔴 正在进行"
 elif (pa is not None and pa>=0.995) or (pb is not None and pb>=0.995):state="📈 赔率接近确定 · 等待 PM 正式结算"
 aa=ANIMALS.get(team_key(a),"❔");ab=ANIMALS.get(team_key(b),"❔")
 if settled is not None:
  aa="🏆" if pa==1.0 else aa
  ab="🏆" if pb==1.0 else ab
 gap_a="　"*max(1,5-len(cn(a)))
 gap_b="　"*max(1,5-len(cn(b)))
 team_a=html.escape(f"{aa} {cn(a)}"+gap_a)
 team_b=html.escape(f"{ab} {cn(b)}"+gap_b)
 slug=html.escape(str(m.get("slug","")),quote=True)
 return (f"<b>🏀 PM NBA · 详情</b>\n"
         f"<b>{html.escape(top)}</b> · 北京时间 · {html.escape(state)}\n"
         f"{team_a}　<b>{'待结算' if game_state=='settlement_pending' else fmt(pa)}</b>\n"
         f"{team_b}　<b>{'待结算' if game_state=='settlement_pending' else fmt(pb)}</b>\n\n"
         "<b>24小时成交量</b>  $" + format(m.get('vol') or 0, ',.0f') + "\n"
         "<b>市场流动性</b>  $" + format(m.get('liq') or 0, ',.0f') + "\n"
         f'<a href="https://polymarket.com/event/{slug}">打开 PM 市场</a>')

def detail_fallback_markup(m,return_day,return_offset):
 market_key=str(m.get("id") or m.get("yes") or "")
 return InlineKeyboardMarkup([[
  InlineKeyboardButton("刷新",callback_data=f"p:detail:refresh:{market_key}:{return_day}:{int(return_offset)}"),
  InlineKeyboardButton("返回",callback_data=f"p:detail:back:{return_day}:{int(return_offset)}")
 ]])

async def rich_edit_loading(message):
 # 先在原赛程消息的位置显示加载状态，用户无需等待后台市场扫描结束。
 blocks=[
  {"type":"heading","text":"🏀 PM NBA · 比赛详情","size":3},
  {"type":"paragraph","text":"⏳ 正在读取 Polymarket 最新盘口…"}
 ]
 result=await telegram_rich_call("editMessageText",{
  "chat_id":message.chat_id,"message_id":message.message_id,
  "rich_message":{"blocks":blocks},"reply_markup":{"inline_keyboard":[]}
 })
 log.info("Schedule message switched to loading state chat=%s message=%s result_message=%s",
  message.chat_id,message.message_id,(result or {}).get("message_id") if isinstance(result,dict) else result)
 return True

async def rich_edit_detail(message,m,prices,return_day,return_offset):
 blocks=detail_rich_blocks(m,prices,return_day,return_offset)
 markup=detail_fallback_markup(m,return_day,return_offset)
 try:
  result=await telegram_rich_call("editMessageText",{
   "chat_id":message.chat_id,"message_id":message.message_id,
   "rich_message":{"blocks":blocks},"reply_markup":{"inline_keyboard":[]}
  })
  log.info("Schedule message switched to detail chat=%s message=%s result_message=%s market=%s",
   message.chat_id,message.message_id,(result or {}).get("message_id") if isinstance(result,dict) else result,m.get("id"))
  return True
 except Exception as e:
  if "message is not modified" in str(e).lower():return False
  log.warning("Rich detail edit unavailable; using standard Telegram edit: %s",e)
  await message.edit_text(detail_fallback(m,prices),parse_mode="HTML",reply_markup=markup,disable_web_page_preview=True)
  return True

async def rich_edit_schedule(message,blocks,markup,fallback_text):
 try:
  payload={"chat_id":message.chat_id,"message_id":message.message_id,
           "rich_message":{"blocks":blocks},"reply_markup":markup.to_dict()}
  await telegram_rich_call("editMessageText",payload)
  return True
 except Exception as e:
  if "message is not modified" in str(e).lower():return False
  log.warning("Rich Message edit unavailable; using standard Telegram edit: %s",e)
  await message.edit_text(fallback_text,reply_markup=markup,disable_web_page_preview=True)
  return True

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
 return msg,InlineKeyboardMarkup([[InlineKeyboardButton("🔄 刷新价格",callback_data="r:"+key)]])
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

 if action.startswith("detail:"):
  parts=action.split(":")
  try:
   if len(parts)==4 and parts[1]=="back":
    return_day=parts[2];return_offset=int(parts[3])
    if return_day not in ("today","tomorrow"):raise ValueError("invalid return page")
    class PanelUpdate: pass
    fake=PanelUpdate();fake.message=q.message
    result=await (today(fake,c,edit=True,page_offset=return_offset) if return_day=="today" else show_day(fake,1,edit=True,page_offset=return_offset))
    if result is False:
     fallback=InlineKeyboardMarkup([[InlineKeyboardButton("📅 今日赛程",callback_data="p:today"),InlineKeyboardButton("📆 明日赛程",callback_data="p:tomorrow")],[InlineKeyboardButton("🏠 返回首页",callback_data="p:home")]])
     await q.message.edit_text("⚠️ 原赛程暂时无法恢复，但已退出比赛详情。请选择继续查询：",reply_markup=fallback)
     await q.answer("已退出详情页")
    else:await q.answer("已返回原赛程")
    return
   if len(parts)==5 and parts[1]=="refresh":
    market_key=parts[2];return_day=parts[3];return_offset=int(parts[4])
    if return_day not in ("today","tomorrow"):raise ValueError("invalid return page")
    await load()
    market=next((x for x in list(MARKETS)+list(CLOSED_MARKETS.values()) if str(x.get("id") or "")==market_key or str(x.get("yes") or "")==market_key),None)
    # 列表漏掉时按详情按钮保存的 Gamma market ID 单独回查。
    if not market and market_key.isdigit():
     try:
      try:raw=await get(G+"/markets/"+market_key)
      except Exception:
       recovered=await get(G+"/markets",{"clob_token_ids":market_key,"limit":5})
       raw=recovered[0] if isinstance(recovered,list) and recovered else {}
      outcomes=arr(raw.get("outcomes"));tokens=arr(raw.get("clobTokenIds"))
      if len(tokens)>=2 and len(outcomes)>=2:
       question=raw.get("question") or ""
       market={"title":raw.get("events",[{}])[0].get("title") or question,"q":question,"slug":raw.get("slug") or "","yes":str(tokens[0]),"no":str(tokens[1]),"outcomes":outcomes,"outcomePrices":arr(raw.get("outcomePrices")),"id":str(raw.get("id") or market_key),"vol":float(raw.get("volume24hr") or raw.get("volume24hrClob") or 0),"liq":float(raw.get("liquidityNum") or raw.get("liquidityClob") or raw.get("liquidity") or 0),"start_at":raw.get("gameStartTime") or raw.get("startDate") or raw.get("endDate") or "","game_start_at":raw.get("gameStartTime") or "","closed":truthy(raw.get("closed")),"active":truthy(raw.get("active",True)),"description":raw.get("description") or "","groupItemTitle":raw.get("groupItemTitle") or "","sportsMarketType":raw.get("sportsMarketType") or "","umaResolutionStatus":raw.get("umaResolutionStatus") or "","resolutionStatus":raw.get("resolutionStatus") or "","conditionId":raw.get("conditionId") or "","gameId":raw.get("gameId") or ""}
       log.info("Directly recovered market %s from Gamma; closed=%s outcomes=%s prices=%s",market_key,market["closed"],outcomes,market["outcomePrices"])
     except Exception as e:log.warning("Direct Gamma market recovery failed for %s: %s",market_key,e)
    if not market:
     fallback=InlineKeyboardMarkup([[InlineKeyboardButton("📅 今日赛程",callback_data="p:today"),InlineKeyboardButton("📆 明日赛程",callback_data="p:tomorrow")],[InlineKeyboardButton("🏠 返回首页",callback_data="p:home")]])
     await q.message.edit_text("⚠️ 暂时无法从 Polymarket 取回这场比赛的市场记录，请稍后刷新。",reply_markup=fallback)
     await q.answer("⚠️ PM 市场记录暂时未取回",show_alert=True)
     return
    prices=settled_team_prices(market)
    if prices is None:
     prices=(None,None) if market_is_ended(market) and market_game_state(market)=="settlement_pending" else await polymarket_display_prices(market)
    is_settled=settled_team_prices(market) is not None
    log.info("Detail refresh market=%s settled=%s prices=%s",market_key,is_settled,prices)
    await rich_edit_detail(q.message,market,prices,return_day,return_offset)
    if is_settled:
     await q.answer("🏁 PM 已正式结算：详情已刷新")
    elif prices==(None,None):
     await q.answer("⚠️ PM 当前没有有效盘口，暂时无法刷新赔率",show_alert=True)
    else:
     await q.answer("✅ 已获取最新 PM 盘口")
    return
   await q.answer("详情页操作参数无效",show_alert=True)
  except Exception:
   log.exception("rich detail action failed")
   await q.answer("⚠️ 操作失败，请稍后重试",show_alert=True)
  return
 if action.startswith("game:"):
  parts=action.split(":")
  if len(parts)!=4:
   await q.answer("比赛详情参数无效",show_alert=True);return
  _,market_key,return_day,return_offset=parts
  if return_day not in ("today","tomorrow"):
   await q.answer("返回赛程参数无效",show_alert=True);return
  try:
   # 立即确认点击并编辑同一条赛程消息显示加载态；优先使用内存中的精确市场记录。
   await q.answer("正在打开比赛详情…")
   await rich_edit_loading(q.message)
   market=next((m for m in list(MARKETS)+list(CLOSED_MARKETS.values()) if str(m.get("id") or "")==market_key or str(m.get("yes") or "")==market_key),None)
   if not market:
    log.warning("Schedule market %s absent from memory; performing one recovery load",market_key)
    await load()
    market=next((m for m in list(MARKETS)+list(CLOSED_MARKETS.values()) if str(m.get("id") or "")==market_key or str(m.get("yes") or "")==market_key),None)
   if not market:
    await q.message.edit_text("⚠️ 这场比赛的 PM 市场记录暂时无法取回，请刷新赛程。")
    return
   prices=settled_team_prices(market)
   if prices is None:
    prices=(None,None) if market_is_ended(market) and market_game_state(market)=="settlement_pending" else await polymarket_display_prices(market)
   await rich_edit_detail(q.message,market,prices,return_day,int(return_offset))
  except Exception:
   log.exception("exact schedule game callback failed")
   await q.answer("⚠️ 打开比赛详情失败，请稍后重试",show_alert=True)
  return
 if action.startswith("team:"):
  parts=action.split(":")
  if len(parts)!=4:
   await q.answer("球队查询参数无效",show_alert=True);return
  _,selected_team,return_day,return_offset=parts
  if return_day not in ("today","tomorrow"):
   await q.answer("返回赛程参数无效",show_alert=True);return
  try:
   await load()
   hits=[]
   # 同时检索活跃市场与 PM 已正式结算市场，避免球队搜索漏掉已结束比赛。
   for market in list(MARKETS)+list(CLOSED_MARKETS.values()):
    a,b=team_names(market);ka,kb=team_key(a),team_key(b)
    if selected_team in (ka,kb) and ka in ANIMALS and kb in ANIMALS and ka!=kb:
     hits.append(market)
   if not hits:
    await q.answer("暂时没有找到这支球队的有效胜负大盘",show_alert=True);return
   tz=ZoneInfo("Asia/Shanghai");now=datetime.now(tz);today_date=now.date()
   def rank_team_market(market):
    try:
     dt=datetime.fromisoformat(str(market.get("start_at") or "").replace("Z","+00:00"))
     if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
     local=dt.astimezone(tz)
     if local<=now:return (0,(now-local).total_seconds(),-float(market.get("liq") or 0),-float(market.get("vol") or 0))
     days=(local.date()-today_date).days
     if days<=0:return (1,(local-now).total_seconds(),-float(market.get("liq") or 0),-float(market.get("vol") or 0))
     if days==1:return (2,(local-now).total_seconds(),-float(market.get("liq") or 0),-float(market.get("vol") or 0))
     return (3,days,(local-now).total_seconds(),-float(market.get("liq") or 0),-float(market.get("vol") or 0))
    except Exception:return (4,0,-float(market.get("liq") or 0),-float(market.get("vol") or 0))
   hits.sort(key=rank_team_market)
   market=hits[0]
   prices=settled_team_prices(market)
   if prices is None:
    prices=(None,None) if market_is_ended(market) and market_game_state(market)=="settlement_pending" else await require_live_prices(market)
   await rich_edit_detail(q.message,market,prices,return_day,int(return_offset))
   await q.answer("🏁 PM 已结算，胜负结果已显示" if settled_team_prices(market) is not None else f"已打开{CN.get(selected_team,selected_team)}的比赛")
  except Exception:
   log.exception("team cell callback failed")
   await q.answer("球队查询失败，请稍后重试",show_alert=True)
  return
 if action.startswith("refresh"):
  try:
   match=re.fullmatch(r"refresh(?::(today|tomorrow))?(?::([0-9]+))?",action)
   page_kind=match.group(1) if match and match.group(1) else ("tomorrow" if "明日赛程" in (q.message.text or "") else "today")
   page_offset=int(match.group(2)) if match and match.group(2) else 0
   class PanelUpdate: pass
   fake=PanelUpdate();fake.message=q.message
   is_tomorrow=(page_kind=="tomorrow")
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
  result=await show_day(fake,1,edit=True,page_offset=0)
  await q.answer("📭 明天没有 NBA 比赛" if result=="empty" else "已更新明日赛程")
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
  for m in list(MARKETS)+list(CLOSED_MARKETS.values()):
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
  # /today 独立于 show_day()：必须在生成卡片前单独过滤已结束比赛。
  price_by_pair={}
  async def today_price(pair,event):
   m=event.get("market") or market_by_pair.get(pair)
   if not m:return pair,event,None,(None,None)
   settled=settled_team_prices(m)
   if settled is not None:return pair,event,m,settled
   if market_is_ended(m) and market_game_state(m)=="settlement_pending":return pair,event,m,(None,None)
   try:prices=await polymarket_display_prices(m)
   except Exception:prices=(None,None)
   return pair,event,m,prices
  checked_now=datetime.now(tz)
  checked=await asyncio.gather(*(today_price(pair,event) for pair,event in games.items()))
  visible_games={}
  for pair,event,m,prices in checked:
   if event.get("status") not in ("finished","settlement_pending") and schedule_game_is_finished(m,prices,checked_now,event["dt"].isoformat()):continue
   visible_games[pair]=event
   price_by_pair[pair]=prices
  games=visible_games
  ordered=sorted(games.values(),key=lambda e:e["dt"])
  cards=[]
  for i,e in enumerate(ordered,1):
   home=e["home"];away=e["away"];status=e.get("status","")
   hs=e.get("home_score");aws=e.get("away_score")
   time=e["dt"].strftime("%H:%M")
   time=f"{shichen_label(time)} · {time}"
   away_name=f"{ANIMALS.get(away,'❔')} {CN.get(away,away)}"
   home_name=f"{ANIMALS.get(home,'❔')} {CN.get(home,home)}"
   live=status in ("inprogress","live")
   if status in ("finished","settlement_pending"):
    m=e.get("market") or market_by_pair.get(frozenset((away,home)))
    settled=settled_team_prices(m) if m else None
    if settled is not None:
     price_map={team_key(team_names(m)[0]):settled[0],team_key(team_names(m)[1]):settled[1]}
     away_value=price_map.get(away);home_value=price_map.get(home)
     away_mark=" 🏆" if away_value==1.0 else ""
     home_mark=" 🏆" if home_value==1.0 else ""
     line=f"{away_name}  {fmt(away_value)}{away_mark}\n{home_name}  {fmt(home_value)}{home_mark}"
    elif status=="settlement_pending":
     line=f"{away_name}  待结算\n{home_name}  待结算"
    elif hs is not None and aws is not None:
     away_mark=" 🏆" if aws>hs else ""
     home_mark=" 🏆" if hs>aws else ""
     line=f"{away_name}  {aws}{away_mark}\n{home_name}  {hs}{home_mark}"
    else:
     line=team_row(away_name,'比分暂缺')+'\n'+team_row(home_name,'—')
    end_label="🏁 PM 已结算" if status=="finished" else "⚪ PM 市场已关闭 · 结果待确认"
    cards.append((f"{time}  ·  {end_label}\n{line}",None))
   elif live:
    m=market_by_pair.get(frozenset((away,home)))
    if m:
     a,b=team_names(m);pa,pb=price_by_pair.get(frozenset((away,home)),(None,None))
     price_map={team_key(a):pa,team_key(b):pb}
     line=team_row(away_name,fmt(price_map.get(away)))+'\n'+team_row(home_name,fmt(price_map.get(home)))
     cards.append((f"{time}  ·  🔴 进行中\n{line}",m.get("id") or ""))
    else:
     line=team_row(away_name,'赔率暂不可用')+'\n'+team_row(home_name,'—')
     cards.append((f"{time}  ·  🔴 进行中\n{line}",None))
   else:
    m=market_by_pair.get(frozenset((away,home)))
    if m:
     a,b=team_names(m);pa,pb=price_by_pair.get(frozenset((away,home)),(None,None))
     price_map={team_key(a):pa,team_key(b):pb}
     line=f"{away_name}　{fmt(price_map.get(away))}\n{home_name}　{fmt(price_map.get(home))}"
     cards.append((f"{time}  ·  🕒 未开始\n{line}",m.get("id") or ""))
    else:
     line=f"{away_name}  赔率暂不可用\n{home_name}"
     cards.append((f"{time}  ·  🕒 未开始\n{line}",None))
  page_offsets=[page_offset]
  for off in page_offsets:
   if off<0 or off>=len(cards):raise RuntimeError("赛程页码已失效，请重新打开今日赛程")
   part=cards[off:off+6]
   body="\n──────────────\n".join(x[0] for x in part)
   if off==0:body=f"🏀 PM NBA  /  今日赛程\n📅 {day.isoformat()}  ·  北京时间\n━━━━━━━━━━━━━━━━━━\n\n"+body+"\n\n━━━━━━━━━━━━━━━━━━\n📡 数据来源：Polymarket"
   else:body=f"🏀 今日赛程 · 续 {off+1}-{off+len(part)}\n📅 {day.isoformat()}\n\n"+body
   rows=[]
   if off>0:rows.append([InlineKeyboardButton("上一页",callback_data=f"p:today:{max(0,off-6)}")])
   if off+6<len(cards):rows.append([InlineKeyboardButton("下一页",callback_data=f"p:today:{off+6}")])
   rows.append([InlineKeyboardButton("刷新",callback_data=f"p:refresh:today:{off}",api_kwargs={"style":"primary"})])
   rows.append([InlineKeyboardButton("返回",callback_data="p:home")])
   markup=InlineKeyboardMarkup(rows)
   blocks=schedule_rich_blocks(day,"今日",off,part,len(cards))
   if edit:
    changed=await rich_edit_schedule(u.message,blocks,markup,body)
   else:
    await rich_reply_schedule(u.message,blocks,markup,body)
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
  for m in list(MARKETS)+list(CLOSED_MARKETS.values()):
   raw=m.get("start_at")
   if not raw:continue
   try:
    dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
    if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
    dt=dt.astimezone(tz)
   except Exception:continue
   if dt.date()!=day:continue
   ma,mb=team_names(m);ka,kb=team_key(ma),team_key(mb);pair=frozenset((ka,kb))
   # Reject non-team markets (e.g. odd/even) before they can become schedule rows.
   if ka not in ANIMALS or kb not in ANIMALS or ka==kb:continue
   if pair not in official:
    official[pair]={"home":kb,"away":ka,"dt":dt,"status":("inprogress" if datetime.now(tz)>dt else ""),"home_score":None,"away_score":None}
  label="今日" if day_offset==0 else "明日"
  empty_text=f"🏀 PM NBA / {label}赛程\n\n📭 {day.month}月{day.day}日没有 NBA 比赛。\n\n赛程有更新时可再次查询。"
  empty_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📅 今日赛程",callback_data="p:today")],[InlineKeyboardButton("🏠 返回首页",callback_data="p:home")]])
  if not official:
   if edit:
    await u.message.edit_text(empty_text,reply_markup=empty_markup)
   else:
    await u.message.reply_text(empty_text,reply_markup=empty_markup)
   return "empty"
  market_by_pair={}
  for m in list(MARKETS)+list(CLOSED_MARKETS.values()):
   ma,mb=team_names(m);ka,kb=team_key(ma),team_key(mb)
   if ka not in ANIMALS or kb not in ANIMALS or ka==kb:continue
   raw=m.get("start_at")
   if raw:
    try:
     market_dt=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
     if market_dt.tzinfo is None:market_dt=market_dt.replace(tzinfo=timezone.utc)
     if market_dt.astimezone(tz).date()!=day:continue
    except Exception:continue
   pair=frozenset((ka,kb))
   current=market_by_pair.get(pair)
   if current is None or (market_is_ended(current) and not market_is_ended(m)) or (market_is_ended(current)==market_is_ended(m) and m["vol"]>current["vol"]):market_by_pair[pair]=m
  games=[{"event":event,"m":event.get("market") or market_by_pair.get(pair)} for pair,event in official.items()]
  games.sort(key=lambda x:x["event"]["dt"])
  if not games:
   if edit:
    await u.message.edit_text(empty_text,reply_markup=empty_markup)
   else:
    await u.message.reply_text(empty_text,reply_markup=empty_markup)
   return "empty"
  weekdays=["周一","周二","周三","周四","周五","周六","周日"]
  label="今日" if day_offset==0 else "明日"
  header=[f"🏀 NBA {label}赛程",f"📅 {day.month}月{day.day}日 {weekdays[day.weekday()]}｜北京时间",f"共 {len(games)} 场",""]
  sem=asyncio.Semaphore(6)
  async def get_prices(m):
   if not m:return (None,None)
   settled=settled_team_prices(m)
   if settled is not None:return settled
   if market_is_ended(m) and market_game_state(m)=="settlement_pending":return (None,None)
   async with sem:
    try:
     # A single unavailable market must never cancel the remaining schedule rows.
     return await polymarket_display_prices(m)
    except Exception:
     log.exception("Skipping invalid CLOB quote for one schedule market id=%s",m.get("id"))
     return (None,None)
  vals=await asyncio.gather(*(get_prices(g["m"]) for g in games),return_exceptions=True)
  vals=[(None,None) if isinstance(v,BaseException) else v for v in vals]
  # 过滤已结束比赛：先看 Polymarket 状态；盘口双方都空且已开赛 165 分钟以上时作为结算后兜底。
  checked_now=datetime.now(tz)
  visible=[(g,v) for g,v in zip(games,vals) if g["event"].get("status") in ("finished","settlement_pending") or not schedule_game_is_finished(g.get("m"),v,checked_now,g["event"]["dt"].isoformat())]
  games=[g for g,v in visible]
  vals=[v for g,v in visible]
  if not games:
   empty_text=f"🏀 PM NBA / {label}赛程\\n\\n📭 {day.month}月{day.day}日没有未结束的 NBA 比赛。"
   if edit:
    await u.message.edit_text(empty_text,reply_markup=empty_markup)
   else:
    await u.message.reply_text(empty_text,reply_markup=empty_markup)
   return "empty"
  cards=[]
  for i,(g,pv) in enumerate(zip(games,vals),1):
   e=g["event"];m=g["m"];home=e["home"];away=e["away"]
   home_txt=f"{ANIMALS.get(home,'❔')} {CN.get(home,home)}"
   away_txt=f"{ANIMALS.get(away,'❔')} {CN.get(away,away)}"
   if m:
    ma,mb=team_names(m);ka,kb=team_key(ma),team_key(mb)
    price_map={ka:pv[0],kb:pv[1]}
    h_now=price_map.get(home);a_now=price_map.get(away)
   else:h_now=a_now=None
   status=e.get("status","")
   state="🏁 PM 已结算" if status=="finished" else ("⚪ PM 市场已关闭 · 结果待确认" if status=="settlement_pending" else ("🔴 进行中" if status in ("inprogress","live") else "🕘 未开始"))
   score=""
   if status=="finished" or status in ("inprogress","live"):
    hs=e.get("home_score");ascore=e.get("away_score")
    if hs is not None and ascore is not None:score=f"　{ascore}:{hs}"
   game_time=e["dt"].strftime("%H:%M")
   mark_a=mark_h=""
   if status=="finished":
    m=g.get("m")
    settled=settled_team_prices(m) if m else None
    if settled is not None:
     ma,mb=team_names(m);price_map={team_key(ma):settled[0],team_key(mb):settled[1]}
     a_now=price_map.get(away);h_now=price_map.get(home)
     mark_a="🏆" if a_now==1.0 else ""
     mark_h="🏆" if h_now==1.0 else ""
   elif status=="settlement_pending":
    a_now=h_now=None
   price_a="待结算" if status=="settlement_pending" else fmt(a_now)
   price_h="待结算" if status=="settlement_pending" else fmt(h_now)
   suffix_a=("　"+mark_a) if mark_a else ""
   suffix_h=("　"+mark_h) if mark_h else ""
   cards.append((f"{shichen_label(game_time)} · {game_time}  ·  {state}\n{away_txt}　{price_a}{suffix_a}\n{home_txt}　{price_h}{suffix_h}",str(m.get("id") or "") if m else ""))
  page_offsets=[page_offset]
  for off in page_offsets:
   if off<0 or off>=len(cards):raise RuntimeError("赛程页码已失效，请重新发送明日赛程")
   part=cards[off:off+6];body="\n──────────────\n".join(x[0] if isinstance(x,tuple) else x for x in part)
   if off==0:body=f"🏀 PM NBA  /  {label}赛程\n📅 {day.isoformat()}  ·  北京时间\n━━━━━━━━━━━━━━━━━━\n\n"+body+"\n\n━━━━━━━━━━━━━━━━━━\n📡 数据来源：Polymarket"
   else:body=f"🏀 {label}赛程 · 续 {off+1}-{off+len(part)}\n📅 {day.isoformat()}\n\n"+body
   rows=[]
   if off>0:rows.append([InlineKeyboardButton("上一页",callback_data=f"p:tomorrow:{max(0,off-6)}")])
   if off+6<len(cards):rows.append([InlineKeyboardButton("下一页",callback_data=f"p:tomorrow:{off+6}")])
   rows.append([InlineKeyboardButton("刷新",callback_data=f"p:refresh:tomorrow:{off}",api_kwargs={"style":"primary"})])
   rows.append([InlineKeyboardButton("返回",callback_data="p:home")])
   markup=InlineKeyboardMarkup(rows)
   blocks=schedule_rich_blocks(day,label,off,part,len(cards))
   if edit:
    changed=await rich_edit_schedule(u.message,blocks,markup,body)
   else:
    await rich_reply_schedule(u.message,blocks,markup,body)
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
 q=alias(raw);qkey=team_key(q)
 # 搜索只读取启动/刷新后已加载的 PM 快照；不在用户请求路径同步扫描历史关闭市场并逐条调用 Data API。
 log.info("Team search received raw=%r normalized=%r active=%d closed=%d settled=%d",raw,qkey,len(MARKETS),len(CLOSED_MARKETS),len(SETTLED_MARKETS))
 # 只按标准化后的球队 key 精确匹配双方，不能在整段标题里做子字符串搜索。
 hits=[]
 # 正式结算市场属于关闭市场集合；按市场 ID 去重。
 search_markets={str(m.get("id") or m.get("yes")):m for m in list(MARKETS)+list(CLOSED_MARKETS.values())+list(SETTLED_MARKETS.values())}
 for m in search_markets.values():
  a,b=team_names(m);ka,kb=team_key(a),team_key(b)
  if qkey in (ka,kb) and ka in ANIMALS and kb in ANIMALS and ka!=kb:
   hits.append(m)
 log.info("Team search matched raw=%r normalized=%r hits=%d",raw,qkey,len(hits))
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
   if market_game_state(m,now) in ("finished","settlement_pending"):
    return (4,(now-local_dt).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
   if local_dt<=now:
    return (0,(now-local_dt).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
   days=(local_dt.date()-today_date).days
   if days<=0:return (1,(local_dt-now).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
   if days==1:return (2,(local_dt-now).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
   return (3,days,(local_dt-now).total_seconds(),-float(m.get("liq") or 0),-float(m.get("vol") or 0))
  except Exception:
   return (4,0,-float(m.get("liq") or 0),-float(m.get("vol") or 0))
 hits.sort(key=market_rank)
 market=hits[0]
 prices=settled_team_prices(market)
 if prices is None:
  prices=(None,None) if market_is_ended(market) and market_game_state(market)=="settlement_pending" else await require_live_prices(market)
 try:
  start=datetime.fromisoformat(str(market.get("start_at") or "").replace("Z","+00:00"))
  if start.tzinfo is None:start=start.replace(tzinfo=timezone.utc)
  return_day="tomorrow" if start.astimezone(tz).date()==today_date+timedelta(days=1) else "today"
 except Exception:return_day="today"
 await rich_reply_detail(u.message,market,prices,return_day,0)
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
 app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,search));app.add_handler(CallbackQueryHandler(refresh_live,pattern=r"^g:"));app.add_handler(CallbackQueryHandler(refresh,pattern=r"^r:"));app.run_polling(drop_pending_updates=True)
if __name__=="__main__":main()