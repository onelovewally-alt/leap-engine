from datetime import datetime, date, timezone
from zoneinfo import ZoneInfo
from math import log, sqrt, erf, exp, isfinite

def today(): return datetime.now(ZoneInfo('America/New_York')).date()
def delta(s,k,t,iv,r=.04,q=0):
    if min(s,k,t,iv)<=0: return float('nan')
    return exp(-q*t)*(1+erf((log(s/k)+(r-q+iv*iv/2)*t)/(iv*sqrt(t)*sqrt(2))))/2

def fetch(symbols, positions, min_dte=365, max_dte=730):
    import yfinance as yf
    rows=[]; errors=[]
    for symbol in sorted(set(symbols)|{p['symbol'] for p in positions}):
        try:
            ticker=yf.Ticker(symbol)
            h=ticker.history(period='2y',auto_adjust=False)
            c=h['Close'].dropna(); adj=h['Adj Close'].dropna()
            if len(adj)<200 or not len(c): raise ValueError('Insufficient price history')
            s=float(c.iloc[-1]); ma50=float(adj.iloc[-50:].mean()*s/adj.iloc[-1]); ma200=float(adj.iloc[-200:].mean()*s/adj.iloc[-1])
            age=(today()-c.index[-1].date()).days
            q=max(0,float(h['Dividends'].tail(252).sum())/s)
            expiries=set(ticker.options)
            wanted={e for e in expiries if min_dte<=(date.fromisoformat(e)-today()).days<=max_dte and symbol in symbols}
            wanted|={p['expiry'] for p in positions if p['symbol']==symbol}
            if not wanted: errors.append(f'{symbol}: no eligible expirations')
            for e in sorted(wanted):
                try:
                    dte=(date.fromisoformat(e)-today()).days
                    chain=ticker.option_chain(e).calls
                    if chain is None or chain.empty: raise ValueError('Empty chain')
                    for _,x in chain.iterrows():
                        if x.get('contractSize')!='REGULAR' or x.get('currency')!='USD': continue
                        bid,ask,k,iv,oi=[float(x.get(a,float('nan'))) for a in ('bid','ask','strike','impliedVolatility','openInterest')]
                        if not all(isfinite(v) for v in (bid,ask,k)) or bid<=0 or ask<bid or k<=0: continue
                        last=x.get('lastTradeDate'); trade_age=(datetime.now(timezone.utc)-last.to_pydatetime()).total_seconds()/86400 if last is not None and str(last)!='NaT' else 999
                        fresh=0<=trade_age<=4 and 0<=age<=4
                        rows.append(dict(symbol=symbol,contract=str(x['contractSymbol']),expiry=e,dte=dte,price=s,ma50=ma50,ma200=ma200,strike=k,iv=iv,delta=delta(s,k,dte/365,iv,q=q),oi=oi,bid=bid,ask=ask,last_trade=str(last),eligible_quote=fresh,breakeven=k+ask))
                except Exception as exc: errors.append(f'{symbol} {e}: {exc}')
        except Exception as exc: errors.append(f'{symbol}: {exc}')
    return rows,errors
