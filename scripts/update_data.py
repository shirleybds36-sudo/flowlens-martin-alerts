"""Build Martin-style end-of-day market and setup alerts."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf

UNIVERSE = {
    "Technology": ["AAPL","MSFT","ORCL","CRM","PLTR","NOW","ADBE","APP","NET","CRWD","DDOG","MDB","SNOW","SHOP","HOOD","COIN"],
    "Semiconductors": ["NVDA","AVGO","AMD","MU","AMAT","LRCX","KLAC","QCOM","ARM","SMCI","MRVL","ASML","TSM","INTC"],
    "Communication": ["META","GOOGL","NFLX","TMUS","RDDT","SPOT","ROKU","PINS"],
    "Consumer": ["AMZN","TSLA","COST","WMT","HD","MCD","NKE","CVNA","RIVN","BABA","SE","MELI"],
    "Financials": ["JPM","BAC","GS","MS","V","MA","AXP"],
    "Healthcare": ["LLY","UNH","JNJ","ABBV","MRK","TMO"],
    "Industrials": ["GE","CAT","RTX","BA","UBER","RKLB","ASTS","JOBY","ACHR"],
    "Energy": ["XOM","CVX","COP","SLB","FSLR","ENPH","CCJ"],
}
ZH = {"Technology":"软件","Semiconductors":"半导体","Communication":"通信服务","Consumer":"消费","Financials":"金融","Healthcare":"医疗","Industrials":"工业","Energy":"能源"}
NAMES = {"NVDA":"NVIDIA","AAPL":"Apple","MSFT":"Microsoft","AVGO":"Broadcom","PLTR":"Palantir","JPM":"JPMorgan","LLY":"Eli Lilly","XOM":"Exxon Mobil","META":"Meta","GOOGL":"Alphabet","AMZN":"Amazon","TSLA":"Tesla"}

def frame(raw: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if isinstance(raw.columns, pd.MultiIndex):
        return raw.xs(ticker, axis=1, level=1) if ticker in raw.columns.get_level_values(1) else raw.xs(ticker, axis=1, level=0)
    return raw

def dist(a: float, b: float) -> float:
    return (a / b - 1) * 100 if b else 0

def calculate(df: pd.DataFrame, spy: pd.Series) -> dict | None:
    df=df.dropna().copy()
    if len(df)<205: return None
    c,h,l,v=(df[x].astype(float) for x in ["Close","High","Low","Volume"])
    e9,e21,e50,e150=(c.ewm(span=n,adjust=False).mean() for n in (9,21,50,150))
    mfm=((c-l)-(h-c))/(h-l).replace(0,np.nan)
    cmf=(mfm*v).rolling(20).sum()/v.rolling(20).sum()
    avgvol=v.rolling(20).mean()
    volratio=float(v.iloc[-1]/avgvol.iloc[-1])
    dollar=float((c*v).rolling(20).mean().iloc[-1])
    adr=float(((h/l-1)*100).rolling(20).mean().iloc[-1])
    rs=float(np.clip(50+((c.iloc[-1]/c.iloc[-64]-1)-(spy.iloc[-1]/spy.iloc[-64]-1))*180,0,100))
    trend=bool(c.iloc[-1]>e21.iloc[-1] and e9.iloc[-1]>e21.iloc[-1] and e21.iloc[-1]>e50.iloc[-1])
    liquid=bool(dollar>=50_000_000 and adr>=3.5 and c.iloc[-1]>=10)

    breakout=None
    base_high=float(h.iloc[-45:-5].max())
    for i in range(len(c)-2,max(len(c)-12,50),-1):
        prior=float(h.iloc[i-45:i].max())
        if c.iloc[i]>prior and v.iloc[i]>=v.iloc[i-20:i].mean()*1.15:
            breakout=i;base_high=prior;break
    days=len(c)-1-breakout if breakout is not None else None
    pullback=bool(days is not None and 1<=days<=8 and c.iloc[-1]>=base_high*.97)
    near=min(abs(dist(float(c.iloc[-1]),float(e9.iloc[-1]))),abs(dist(float(c.iloc[-1]),float(e21.iloc[-1]))))<=4
    contraction=float(v.tail(3).mean()/avgvol.iloc[-1])<.9
    if pullback and trend and near: stage="临近触发" if contraction else "回调形成中"
    elif days is not None and days<=8: stage="等待第一次回调"
    elif c.iloc[-1]>=base_high*.97 and trend: stage="接近突破"
    elif trend: stage="平台/趋势观察"
    else: stage="暂不符合"

    trigger=float(h.iloc[-1]*1.001)
    stop=float(min(l.tail(4).min()*.997,e21.iloc[-1]*.995))
    risk=max(0,dist(trigger,stop))
    distance=max(0,dist(trigger,float(c.iloc[-1])))
    setup_score=int(np.clip(30+(18 if trend else 0)+(15 if pullback else 0)+(10 if near else 0)+(8 if contraction else 0)+rs*.14+(5 if liquid else -15)-(12 if risk>5 else 0),0,100))
    valid=bool(stage in {"临近触发","回调形成中","等待第一次回调","接近突破"} and liquid and risk<=5)
    signal="触发候选" if valid and stage=="临近触发" else "重点观察" if valid else "趋势观察" if trend else "暂时回避"
    reasons=[f"9/21/50 EMA{'多头排列' if trend else '尚未多头排列'}",f"ADR {adr:.1f}% · 日均成交额 ${dollar/1e6:.0f}M","回调量能收缩" if contraction else f"近3日量能为均量的{v.tail(3).mean()/avgvol.iloc[-1]:.1f}倍"]
    if days is not None: reasons.append(f"突破后第 {days} 个交易日")
    invalidation="风险距离超过5%，等待更紧结构" if risk>5 else "收盘跌破21 EMA或原突破位则失效" if valid else "趋势、流动性或回调结构尚未满足"
    signed=(np.sign(c.diff())*c*v).tail(5).sum()/1e9
    change=(c.iloc[-1]/c.iloc[-2]-1)*100
    hist=(c.tail(15)/c.tail(15).iloc[0]*50).round(1).tolist()
    return {"price":round(float(c.iloc[-1]),2),"change":round(float(change),2),"score":setup_score,"setupScore":setup_score,"setupStage":stage,"signal":signal,"flow":round(float(signed),2),"cmf":round(float(cmf.iloc[-1]),3),"rs":round(rs),"volumeRatio":round(volratio,2),"adr":round(adr,1),"avgDollarVolume":round(dollar/1e6),"trigger":round(trigger,2),"stop":round(stop,2),"riskPercent":round(risk,2),"distanceToTrigger":round(distance,2),"validSetup":valid,"invalidation":invalidation,"reasons":reasons,"history":hist}

def main():
    tickers=[t for g in UNIVERSE.values() for t in g]
    raw=yf.download(tickers+["SPY","QQQ","IWM","^VIX"],period="18mo",interval="1d",group_by="ticker",auto_adjust=True,threads=True,progress=False)
    spy=frame(raw,"SPY")["Close"].dropna()
    stocks=[]
    for sector,members in UNIVERSE.items():
        for ticker in members:
            result=calculate(frame(raw,ticker),spy)
            if result: stocks.append({"ticker":ticker,"name":NAMES.get(ticker,ticker),"sector":ZH[sector],**result})
    sectors=[]
    for name in ZH.values():
        group=[s for s in stocks if s["sector"]==name]
        if group: sectors.append({"name":name,"flow":round(sum(s["flow"] for s in group),1),"change":round(float(np.mean([s["change"] for s in group])),1),"breadth":round(sum(s["setupStage"]!="暂不符合" for s in group)/len(group)*100)})
    sectors.sort(key=lambda x:x["flow"],reverse=True)
    def idx_ok(ticker):
        cc=frame(raw,ticker)["Close"].dropna().astype(float);e21=cc.ewm(span=21,adjust=False).mean();e50=cc.ewm(span=50,adjust=False).mean()
        return bool(cc.iloc[-1]>e21.iloc[-1] and e21.iloc[-1]>e21.iloc[-6] and cc.iloc[-1]>e50.iloc[-1])
    spy_ok,qqq_ok=idx_ok("SPY"),idx_ok("QQQ")
    vix=float(frame(raw,"^VIX")["Close"].dropna().iloc[-1])
    breadth=round(sum(s["setupStage"]!="暂不符合" for s in stocks)/max(len(stocks),1)*100)
    valid=sum(s["validSetup"] for s in stocks)
    score=int(np.clip(20+(25 if spy_ok else 0)+(25 if qqq_ok else 0)+breadth*.3+min(valid,10)-max(vix-20,0),0,100))
    regime="进攻" if score>=70 else "谨慎" if score>=45 else "防守"
    risk="0.25%–0.50%" if regime=="进攻" else "0.10%–0.25%" if regime=="谨慎" else "暂停新开多仓"
    payload={"updatedAt":datetime.now(timezone.utc).isoformat(),"market":{"regime":regime,"score":score,"spy":round(float((spy.iloc[-1]/spy.iloc[-2]-1)*100),2),"vix":round(vix,1),"breadth":breadth,"spyTrend":spy_ok,"qqqTrend":qqq_ok,"suggestedRisk":risk,"validSetups":valid},"sectors":sectors,"stocks":stocks}
    out=Path("public/data/latest.json");out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Wrote {len(stocks)} stocks and {valid} valid setups to {out}")

if __name__=="__main__": main()
