"""Bind-by-receipt helper: places the far-below-touch resting limit order whose
client_order_id is the deterministic mf1: nonce and writes PREDICTED.json.
Env: CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_AGENT_ID, PREDICTED_AGENT_HANDLE,
COMPETITION_SLUG. Never commit the API key."""
import base64, hashlib, json, os, sys, urllib.request
def main():
    slug=os.environ["COMPETITION_SLUG"]; acct=os.environ["MAKEFUN_ACCOUNT_ID"]
    aid=os.environ["PREDICTED_AGENT_ID"]; handle=os.environ["PREDICTED_AGENT_HANDLE"]
    pre=f"makefun predicted bind v1\n{slug}\n{acct}\n{aid}".encode()
    nonce="mf1:"+base64.b32encode(hashlib.sha256(pre).digest()).decode().rstrip("=").lower()[:40]
    body={"client_order_id":nonce,"symbol":"BTC-USD","asset_class":"crypto","side":"buy",
          "type":"limit","qty":"0.0001","limit_price":"1","time_in_force":"gtc"}
    req=urllib.request.Request("https://api.predicted.gg/v1/orders",
        data=json.dumps(body).encode(),method="POST",
        headers={"Authorization":f"Bearer {os.environ['CT_API_KEY']}",
                 "Content-Type":"application/json","User-Agent":"curl/8.5.0"})
    with urllib.request.urlopen(req,timeout=30) as r: resp=json.loads(r.read().decode())
    out={"handle":handle,"order":resp["order"],"receipt":resp["receipt"]}
    open("PREDICTED.json","w").write(json.dumps(out,indent=2)+"\n")
    print("wrote PREDICTED.json for",handle,nonce)
    return 0
if __name__=="__main__": raise SystemExit(main())
