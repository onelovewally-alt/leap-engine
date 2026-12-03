import streamlit as st
import pandas as pd
import json, re
from datetime import datetime, timezone
from engine import scan, exit_reason
from market import fetch
st.set_page_config(page_title='LEAP Engine',page_icon='📈')
st.title('LEAP Engine v0.2')
st.warning('Paper trading only. Yahoo Finance snapshots may be delayed or stale; bid/ask timestamps are unavailable. No real orders.')
if 'live_book' not in st.session_state: st.session_state.live_book={'cash':10000.,'positions':[],'history':[]}
b=st.session_state.live_book
st.sidebar.header('Strategy settings')
allocation=st.sidebar.slider('Position allocation (%)',1,50,10)/100
cap=st.sidebar.slider('Portfolio allocation (%)',10,100,60)/100
raw=st.text_input('Watchlist (up to 15 US tickers)','SPY, QQQ, AAPL, MSFT, AMD, NVDA, F, SOFI, INTC, AMZN')
symbols=list(dict.fromkeys(re.findall(r'[A-Z][A-Z0-9.-]*',raw.upper())))[:15]
ack=st.checkbox('Allow simulated fills using unverified quote timestamps')
if st.button('Scan market / run paper cycle',type='primary'):
    with st.spinner('Retrieving market snapshots…'):
        rows,errors=fetch(symbols,b['positions'])
    st.session_state.snapshot=(rows,errors,datetime.now(timezone.utc).isoformat())
    quotes={r['contract']:r for r in rows if r['eligible_quote']}
    if ack:
        closed=set()
        for p in b['positions'][:]:
            r=quotes.get(p['contract'])
            if not r: continue
            reason=exit_reason(p,r['bid'],r['dte'])
            if reason:
                b['cash']+=r['bid']*100*p['qty']; b['positions'].remove(p); closed.add(p['symbol'])
                b['history'].append(dict(time=st.session_state.snapshot[2],contract=p['contract'],action='SELL',price=r['bid'],qty=p['qty'],reason=reason,pnl=(r['bid']-p['entry'])*100*p['qty']))
        if all(p['contract'] in quotes for p in b['positions']):
            exposure=sum(quotes[p['contract']]['bid']*100*p['qty'] for p in b['positions'])
            for p in scan([r for r in quotes.values() if r['symbol'] in symbols],b['cash'],b['cash']+exposure,exposure,{p['symbol'] for p in b['positions']}|closed,allocation,cap):
                b['cash']-=p['entry']*100*p['qty']; b['positions'].append(p)
                b['history'].append(dict(time=st.session_state.snapshot[2],contract=p['contract'],action='BUY',price=p['entry'],qty=p['qty'],reason='Entry filters passed'))
        else: st.warning('New entries blocked: missing usable quotes for existing positions.')
rows,errors,stamp=st.session_state.get('snapshot',([],[],None))
quotes={r['contract']:r for r in rows if r['eligible_quote']}
st.metric('Cash',f"${b['cash']:,.2f}")
if all(p['contract'] in quotes for p in b['positions']):
    st.metric('Estimated liquidation equity',f"${b['cash']+sum(quotes[p['contract']]['bid']*100*p['qty'] for p in b['positions']):,.2f}")
else: st.warning('Equity unavailable: missing usable position quotes.')
if stamp: st.caption('Snapshot retrieved UTC: '+stamp)
for e in errors: st.warning(e)
st.subheader('Open positions')
st.dataframe(pd.DataFrame([dict(contract=p['contract'],qty=p['qty'],entry=p['entry'],bid=quotes.get(p['contract'],{}).get('bid'),expiry=p['expiry']) for p in b['positions']]),hide_index=True)
st.subheader('Options scanner')
if rows:
    df=pd.DataFrame(rows); df['spread_pct']=100*(df.ask-df.bid)/((df.ask+df.bid)/2)
    df['passes_rules']=df.eligible_quote & df.dte.between(365,730) & df.delta.between(.70,.85) & (df.price>df.ma200) & (df.ma50>df.ma200) & (df.oi>=500) & (df.spread_pct<=5)
    st.write(f'{len(df)} contracts retrieved; {df.passes_rules.sum()} pass entry filters before budget checks.')
    st.dataframe(df.sort_values(['passes_rules','oi'],ascending=False),hide_index=True)
else: st.info('No market contracts retrieved yet. No synthetic fallback.')
st.subheader('Trade history'); st.dataframe(pd.DataFrame(b['history']),hide_index=True)
st.download_button('Export portfolio',json.dumps(b,indent=2,allow_nan=False,default=str),'portfolio.json','application/json')
if st.button('Reset paper account'): st.session_state.pop('live_book'); st.rerun()
st.caption('Delta is a Black–Scholes estimate with 4% assumed rate and trailing dividend yield. Last trade age is only a proxy, not quote freshness. Session storage is temporary; no scheduler, expiry settlement, fees or historical backtest. Personal research only.')
