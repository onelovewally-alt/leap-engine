import streamlit as st
import pandas as pd
import json
from engine import scan, exit_reason, demo_rows
st.set_page_config(page_title='LEAP Engine',page_icon='📈',layout='centered')
st.title('LEAP Engine')
st.warning('Paper trading only • synthetic quotes • no live orders or scheduled scans')
if 'book' not in st.session_state: st.session_state.book={'cash':10000.,'positions':[],'history':[]}
b=st.session_state.book
rows=demo_rows()
st.sidebar.header('Strategy settings')
allocation=st.sidebar.slider('Maximum position allocation (%)',1,25,10)/100
cap=st.sidebar.slider('Maximum portfolio allocation (%)',10,100,60)/100
scenario=st.slider('Simulated change in option quotes (%)',-100,100,0)
quotes={r['contract']:r['bid']*(1+scenario/100) for r in rows}
for r in rows:
    r['bid']*=1+scenario/100; r['ask']*=1+scenario/100
value=sum(quotes[p['contract']]*100*p['qty'] for p in b['positions'])
equity=b['cash']+value
c1,c2=st.columns(2); c1.metric('Portfolio equity',f'${equity:,.2f}'); c2.metric('Cash',f"${b['cash']:,.2f}")
if st.button('Run automated paper trading cycle',type='primary'):
    closed=set()
    for p in b['positions'][:]:
        bid=quotes[p['contract']]; reason=exit_reason(p,bid,p['dte'])
        if reason:
            b['cash']+=bid*100*p['qty']; b['positions'].remove(p); closed.add(p['symbol']); b['history'].append(dict(symbol=p['symbol'],action='SELL',price=bid,qty=p['qty'],reason=reason,pnl=(bid-p['entry'])*100*p['qty']))
    exposure=sum(quotes[p['contract']]*100*p['qty'] for p in b['positions'])
    for p in scan(rows,b['cash'],b['cash']+exposure,exposure,{p['symbol'] for p in b['positions']}|closed,allocation,cap):
        b['cash']-=p['entry']*100*p['qty']; b['positions'].append(p); b['history'].append(dict(symbol=p['symbol'],action='BUY',price=p['entry'],qty=p['qty'],reason='Entry filters passed'))
    st.rerun()
st.subheader('Open positions')
if b['positions']:
    st.dataframe(pd.DataFrame([dict(symbol=p['symbol'],contracts=p['qty'],entry=p['entry'],bid=quotes[p['contract']],pnl=round((quotes[p['contract']]-p['entry'])*100*p['qty'],2)) for p in b['positions']]),hide_index=True)
else: st.info('No open positions. Run a trading cycle to test the rules.')
st.subheader('Synthetic options scanner'); st.dataframe(pd.DataFrame(rows),hide_index=True)
st.subheader('Trade history'); st.dataframe(pd.DataFrame(b['history']),hide_index=True)
st.download_button('Export portfolio JSON',json.dumps(b,indent=2),'portfolio.json','application/json')
if st.button('Reset paper account'): st.session_state.pop('book'); st.rerun()
st.caption('Demo uses fixed delta, trend and days-to-expiry inputs. Quotes are hypothetical. Session state can reset; exported JSON is for records only. No fees, taxes, historical backtest or live market feed.')
