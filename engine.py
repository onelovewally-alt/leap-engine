from datetime import date
from math import isfinite

def scan(rows, cash, equity, exposure, held, allocation=.10, cap=.60):
    orders=[]
    for r in sorted(rows,key=lambda x: abs(x['delta']-.775)):
        mid=(r['bid']+r['ask'])/2
        if not all(isfinite(r[k]) for k in ("delta","price","ma50","ma200","oi","bid","ask")): continue
        if not (r['symbol'] not in held and 365<=r['dte']<=730 and .70<=r['delta']<=.85 and r['price']>r['ma200'] and r['ma50']>r['ma200'] and r['oi']>=500 and r['bid']>0 and r['ask']>=r['bid'] and mid>0 and (r['ask']-r['bid'])/mid<=.05): continue
        cost=r['ask']*100
        qty=int(min(cash,equity*allocation,equity*cap-exposure)//cost)
        if qty<1: continue
        orders.append(dict(r,qty=qty,entry=r['ask'],opened=str(date.today())))
        cash-=qty*cost; exposure+=qty*cost; held.add(r['symbol'])
    return orders

def exit_reason(p,bid,dte):
    ret=bid/p['entry']-1
    return 'Profit target' if ret>=.5 else 'Loss trigger' if ret<=-.25 else 'Expiration exit' if dte<=180 else None

def demo_rows():
    return [dict(symbol=s,contract=s+'-DEMO-C',price=price,ma50=ma50,ma200=ma200,dte=540,delta=delta,oi=oi,bid=bid,ask=ask) for s,price,ma50,ma200,delta,oi,bid,ask in [('DEMO-A',30,28,25,.78,1200,8.8,9),('DEMO-B',24,23,20,.74,800,6.9,7.1),('DEMO-C',35,32,30,.79,1000,12,12.3),('DEMO-D',20,22,24,.76,900,5.9,6.1)]]
