"""Live predicted.gg race bot (paper only, stdlib only).

Strategy: multi-horizon momentum with volatility scaling, diversified across a
liquid universe, gross exposure capped for MPPM(gamma=10). Every race order is
tagged mf1.<commit8>.<n>. The sandbox entrypoint (main.py) never trades; this
bot runs on the entrant's own machine with CT_API_KEY in the environment.

Signals come from public market data (Kraken OHLC for crypto, Yahoo chart for
equities) because predicted.gg serves no quotes. Rebalance is deliberately
slow (default 30 min) to keep variance and spread costs down: gamma=10 punishes
daily variance roughly (gamma/2)*sigma^2, so a steady small edge beats lottery
leverage. A hard equity stop flattens the book if drawdown breaches the limit,
and FLATTEN_AT (ISO UTC) flattens before the race deadline reading.
"""
import json, math, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone

API=os.environ.get("PREDICTED_API_URL","https://api.predicted.gg")
KEY=os.environ.get("CT_API_KEY","")
COMMIT8=os.environ.get("RACE_COMMIT8","")
ASSET_CLASS=os.environ.get("ASSET_CLASS","crypto")
GROSS=float(os.environ.get("GROSS_EXPOSURE","1.20"))
MAX_SINGLE=float(os.environ.get("MAX_SINGLE","0.35"))
STOP_DD=float(os.environ.get("STOP_DRAWDOWN","0.03"))
POLL=int(os.environ.get("POLL_INTERVAL_SEC","1800"))
FLATTEN_AT=os.environ.get("FLATTEN_AT","")
CRYPTO=[("BTC-USD","XBTUSD"),("ETH-USD","ETHUSD"),("SOL-USD","SOLUSD"),
        ("XRP-USD","XRPUSD"),("DOGE-USD","DOGEUSD"),("ADA-USD","ADAUSD"),
        ("LINK-USD","LINKUSD"),("AVAX-USD","AVAXUSD")]
STOCKS=["SPY","QQQ","AAPL","MSFT","NVDA","AMZN","META","GOOGL","AVGO","AMD"]
_seq=int(os.environ.get("ORDER_SEQ_START","0"))

def http(url,method="GET",data=None,auth=False):
    h={"User-Agent":"curl/8.5.0","Accept":"application/json","Content-Type":"application/json"}
    if auth: h["Authorization"]=f"Bearer {KEY}"
    body=json.dumps(data).encode() if data is not None else None
    req=urllib.request.Request(url,data=body,method=method,headers=h)
    with urllib.request.urlopen(req,timeout=30) as r:
        return json.loads(r.read().decode())

def closes_crypto(pair):
    d=http(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60")
    series=list(d["result"].values())[0]
    return [float(c[4]) for c in series]

def closes_stock(sym):
    url=(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
         "?range=5d&interval=60m&includePrePost=false")
    d=http(url)
    q=d["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    return [float(x) for x in q if x]

def score(closes):
    """Blend 6h/24h momentum, penalised by realised hourly volatility."""
    if len(closes)<25: return 0.0, closes[-1] if closes else 0.0
    r6=closes[-1]/closes[-7]-1; r24=closes[-1]/closes[-25]-1
    rets=[math.log(closes[i]/closes[i-1]) for i in range(len(closes)-24,len(closes))]
    vol=(sum(r*r for r in rets)/len(rets))**0.5 or 1e-6
    return (0.6*r6+0.4*r24)/max(vol,0.002), closes[-1]

def targets(equity):
    universe=CRYPTO if ASSET_CLASS=="crypto" else [(s,s) for s in STOCKS]
    scored=[]
    for sym,feed in universe:
        try:
            closes=closes_crypto(feed) if ASSET_CLASS=="crypto" else closes_stock(sym)
            s,px=score(closes); scored.append((s,sym,px))
            print(f"{sym} score={s:.3f} px={px}")
        except Exception as e:
            print(f"{sym} signal failed: {e}",file=sys.stderr)
    scored.sort(reverse=True)
    picks=[x for x in scored if x[0]>0][:6] or scored[:3]
    weights={}
    total=sum(max(s,0.05) for s,_,_ in picks) or 1.0
    for s,sym,px in picks:
        w=min(MAX_SINGLE,GROSS*max(s,0.05)/total)
        weights[sym]=equity*w
    return weights

CHUNK=float(os.environ.get("CHUNK_USD","2500"))
def order(sym,side,notional=None,qty=None):
    # predicted.gg caps an order at 10% of the last minute's traded volume,
    # so large entries are worked in small chunks with pauses between them.
    if notional is not None and notional>CHUNK:
        left=notional
        while left>0:
            part=min(CHUNK,left); _order_once(sym,side,notional=part)
            left-=part; time.sleep(3)
        return None
    return _order_once(sym,side,notional=notional,qty=qty)

def _order_once(sym,side,notional=None,qty=None):
    global _seq; _seq+=1
    body={"client_order_id":f"mf1.{COMMIT8}.{_seq}","symbol":sym,
          "asset_class":ASSET_CLASS,"side":side,"type":"market","time_in_force":"gtc"}
    if ASSET_CLASS=="stock": body["extended_hours"]=False
    if notional is not None: body["notional"]=f"{notional:.2f}"
    if qty is not None: body["qty"]=f"{qty:.8f}"
    try:
        resp=http(API+"/v1/orders","POST",body,auth=True)
        o=resp.get("order",{})
        print(body["client_order_id"],side,sym,body.get("notional") or body.get("qty"),o.get("status"),o.get("filled_qty"))
        return resp
    except urllib.error.HTTPError as e:
        raw=e.read().decode()
        print(body["client_order_id"],"HTTP",e.code,raw[:300],file=sys.stderr)
        # volume cap: retry once at 90% of the venue's stated max qty
        try:
            max_qty=float(json.loads(raw)["details"]["max_qty"])
            if max_qty>0: return _order_once(sym,side,qty=max_qty*0.9)
        except Exception: pass

def positions():
    d=http(API+"/v1/positions",auth=True)
    return {p["symbol"]:p for p in d.get("items",[]) if float(p.get("qty") or 0)!=0}

def flatten(pos):
    for sym,p in pos.items():
        q=float(p["qty"])
        order(sym,"sell" if q>0 else "buy",qty=abs(q))

def step(peak):
    acct=http(API+"/v1/account",auth=True)
    equity=float(acct["equity"]); peak=max(peak,equity)
    pos=positions()
    print(f"equity={equity:.2f} peak={peak:.2f} positions={list(pos)}")
    if FLATTEN_AT and datetime.now(timezone.utc).isoformat()>=FLATTEN_AT:
        flatten(pos); return peak,True
    if peak>0 and equity<peak*(1-STOP_DD):
        print("drawdown stop: flatten"); flatten(pos); return peak,True
    want=targets(equity)
    # exit names no longer wanted
    for sym,p in pos.items():
        if sym not in want:
            q=float(p["qty"]); order(sym,"sell" if q>0 else "buy",qty=abs(q))
    # enter / top up in two tranches (also clears the >=10 fills gate early)
    for sym,notional in want.items():
        cur=float(pos[sym]["market_value"]) if sym in pos and pos[sym].get("market_value") else 0.0
        delta=notional-cur
        if delta>equity*0.01:
            order(sym,"buy",notional=delta/2); time.sleep(2)
            order(sym,"buy",notional=delta/2); time.sleep(2)
        elif delta<-equity*0.01 and sym in pos:
            px=float(pos[sym].get("mark_price") or 0)
            if px>0: order(sym,"sell",qty=min(abs(float(pos[sym]["qty"])),abs(delta)/px))
    return peak,False

def main():
    if not KEY or len(COMMIT8)!=8:
        print("CT_API_KEY and RACE_COMMIT8 (8 hex) required",file=sys.stderr); return 1
    peak=0.0
    while True:
        try: peak,done=step(peak)
        except Exception as e: print("step failed:",e,file=sys.stderr); done=False
        if done or os.environ.get("ONCE")=="1": return 0
        time.sleep(POLL)
if __name__=="__main__": raise SystemExit(main())
