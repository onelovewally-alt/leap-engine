import streamlit as st
import pandas as pd
import json, re
from datetime import datetime, timezone
from engine import scan, exit_reason, passes
from market import fetch
st.set_page_config(page_title='LEAP Engine',page_icon='📈')
st.title('LEAP Engine v0.3')
st.warning('Paper trading only. Yahoo Finance snapshots may be delayed or stale; bid/ask timestamps are unavailable. No real orders.')
with st.expander('Strategy settings — tap to adjust', expanded=True):
    starting=st.number_input('Starting capital (applied on reset)',min_value=100.0,max_value=1000000.0,value=10000.0,step=100.0)
    allocation=st.slider('Position allocation (%)',1,50,10)/100
    cap=st.slider('Portfolio allocation (%)',10,100,60)/100
    min_dte,max_dte=st.slider('Days to expiration',30,1500,(365,730))
    min_delta,max_delta=st.slider('Delta range',0.05,1.0,(0.70,0.85),step=0.05)
    oi=st.number_input('Minimum open interest',min_value=0,value=500,step=100)
    spread=st.slider('Maximum bid-ask spread (%)',1,50,5)/100
    profit=st.slider('Profit target (%)',5,300,50)/100
    loss=st.slider('Loss trigger (%)',5,100,25)/100
    exit_dte=st.slider('Exit at days remaining',0,730,180)
    trend=st.checkbox('Require bullish 50/200-day trend',value=True)
    auto=st.checkbox('Enable automatic paper orders',value=False)
rules=dict(min_dte=min_dte,max_dte=max_dte,min_delta=min_delta,max_delta=max_delta,oi=oi,spread=spread,profit=profit,loss=loss,exit_dte=exit_dte,trend=trend)
if 'live_book' not in st.session_state: st.session_state.live_book={'cash':float(starting),'positions':[],'history':[]}
b=st.session_state.live_book
if exit_dte>=min_dte: st.warning('Expiration exit must be below minimum entry DTE to enable new orders.')
raw=st.text_input('Watchlist (up to 15 US tickers)','SPY, QQQ, AAPL, MSFT, AMD, NVDA, F, SOFI, INTC, AMZN')
symbols=list(dict.fromkeys(re.findall(r'[A-Z][A-Z0-9.-]*',raw.upper())))[:15]
ack=st.checkbox('Allow simulated fills using unverified quote timestamps')
if st.button('Scan market / run paper cycle',type='primary'):
    with st.spinner('Retrieving market snapshots…'):
        rows,errors=fetch(symbols,b['positions'],min_dte,max_dte)
    st.session_state.snapshot=(rows,errors,datetime.now(timezone.utc).isoformat())
    quotes={r['contract']:r for r in rows if r['eligible_quote']}
    if ack and auto:
        closed=set()
        for p in b['positions'][:]:
            r=quotes.get(p['contract'])
            if not r: continue
            reason=exit_reason(p,r['bid'],r['dte'],rules)
            if reason:
                b['cash']+=r['bid']*100*p['qty']; b['positions'].remove(p); closed.add(p['symbol'])
                b['history'].append(dict(time=st.session_state.snapshot[2],contract=p['contract'],action='SELL',price=r['bid'],qty=p['qty'],reason=reason,pnl=(r['bid']-p['entry'])*100*p['qty']))
        if exit_dte<min_dte and all(p['contract'] in quotes for p in b['positions']):
            exposure=sum(quotes[p['contract']]['bid']*100*p['qty'] for p in b['positions'])
            for p in scan([r for r in quotes.values() if r['symbol'] in symbols],b['cash'],b['cash']+exposure,exposure,{p['symbol'] for p in b['positions']}|closed,allocation,cap,rules):
                b['cash']-=p['entry']*100*p['qty']; b['positions'].append(p)
                b['history'].append(dict(time=st.session_state.snapshot[2],contract=p['contract'],action='BUY',price=p['entry'],qty=p['qty'],reason='Entry filters passed'))
        else: st.warning('New entries blocked: missing usable position quotes or invalid expiration exit setting.')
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
    df['passes_rules']=[r['eligible_quote'] and passes(r,rules) for r in rows]
    st.write(f'{len(df)} contracts retrieved; {df.passes_rules.sum()} pass entry filters before budget checks.')
    st.dataframe(df.sort_values(['passes_rules','oi'],ascending=False),hide_index=True)
else: st.info('No market contracts retrieved yet. No synthetic fallback.')
st.subheader('Trade history'); st.dataframe(pd.DataFrame(b['history']),hide_index=True)
st.download_button('Export portfolio',json.dumps(b,indent=2,allow_nan=False,default=str),'portfolio.json','application/json')
if st.checkbox('Confirm reset (erases paper positions and history)') and st.button('Reset paper account'):
    st.session_state.live_book={'cash':float(starting),'positions':[],'history':[]}
    st.session_state.pop('snapshot',None)
    st.rerun()
st.caption('Delta is a Black–Scholes estimate with 4% assumed rate and trailing dividend yield. Last trade age is only a proxy, not quote freshness. Session storage is temporary; no scheduler, expiry settlement, fees or historical backtest. Personal research only.')
