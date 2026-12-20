import json, os, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from decimal import Decimal

def quote(token):
    url = "https://clob.polymarket.com/book?token_id=" + urllib.parse.quote(token)
    req = urllib.request.Request(url, headers={"User-Agent":"PM-NBA-Tracker/1.0"})
    with urllib.request.urlopen(req, timeout=8) as response:
        book = json.loads(response.read().decode("utf-8"))
    bids = [float(x["price"]) for x in book.get("bids",[]) if 0 <= float(x.get("price",-1)) <= 1]
    asks = [float(x["price"]) for x in book.get("asks",[]) if 0 <= float(x.get("price",-1)) <= 1]
    if not bids or not asks: return None
    bid, ask = max(bids), min(asks)
    if bid > ask: return None
    last = book.get("last_trade_price")
    last = float(last) if last not in (None,"") else None
    if last is not None and not 0 <= last <= 1: last = None
    if ask-bid > .10:
        if last is None:
            try:
                u="https://clob.polymarket.com/last-trade-price?token_id="+urllib.parse.quote(token)
                with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"PM-NBA-Tracker/1.0"}),timeout=6) as r:
                    last=float(json.loads(r.read().decode()).get("price"))
            except Exception: return None
        if last is None or not 0 <= last <= 1: return None
        return last
    return (bid+ask)/2

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path=urllib.parse.urlparse(self.path)
        if path.path == "/health":
            body=b'{"ok":true}'
            self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body); return
        if path.path == "/api/quote":
            q=urllib.parse.parse_qs(path.query); y=q.get("yes",[""])[0]; n=q.get("no",[""])[0]
            if not y or not n or len(y)>200 or len(n)>200:
                self.send_error(400,"invalid token ids"); return
            try:
                a,b=quote(y),quote(n)
                if a is None or b is None or not .85 <= a+b <= 1.15: raise ValueError("incomplete or inconsistent CLOB pair")
                body=json.dumps({"yes":a,"no":b}).encode()
                self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Cache-Control","no-store"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
            except Exception as e:
                body=json.dumps({"error":str(e)}).encode()
                self.send_response(503); self.send_header("Content-Type","application/json"); self.send_header("Cache-Control","no-store"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        if path.path in ("/","/index.html"):
            try:
                with open(os.path.join(os.path.dirname(__file__),"index.html"),"rb") as f: body=f.read()
                self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Cache-Control","no-store"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
            except OSError: self.send_error(500)
            return
        self.send_error(404)
    def log_message(self, fmt, *args): print(fmt % args, flush=True)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT","8080"))), Handler).serve_forever()
