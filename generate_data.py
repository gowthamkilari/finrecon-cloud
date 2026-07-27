import pandas as pd, numpy as np
from pathlib import Path
rng=np.random.default_rng(42); n=100000
ids=[f'TXN{i:07d}' for i in range(1,n+1)]
trade=pd.Timestamp('2026-01-01')+pd.to_timedelta(rng.integers(0,180,n),unit='D')
base=pd.DataFrame({'transaction_id':ids,'trade_date':trade.date,'settlement_date':(trade+pd.to_timedelta(rng.integers(1,3,n),unit='D')).date,'account':rng.choice(['ACC1001','ACC1002','ACC1003','ACC1004'],n),'currency':rng.choice(['INR','USD','EUR','GBP'],n,p=[.55,.25,.12,.08]),'amount':np.round(rng.lognormal(8,1,n),2),'reference_id':[f'REF{i:07d}' for i in range(1,n+1)]})
ext=base.copy()
# amount breaks
for i in rng.choice(n,2000,replace=False): ext.loc[i,'amount']=round(ext.loc[i,'amount']+rng.uniform(10,500),2)
# date breaks
for i in rng.choice(n,1000,replace=False): ext.loc[i,'settlement_date']=(pd.Timestamp(ext.loc[i,'settlement_date'])+pd.Timedelta(days=1)).date()
# reference breaks
for i in rng.choice(n,500,replace=False): ext.loc[i,'reference_id']='BAD'+ext.loc[i,'reference_id']
# missing external/internal
ext=ext.drop(rng.choice(ext.index,700,replace=False))
extra=base.sample(500,random_state=7).copy(); extra['transaction_id']=[f'EXT{i:07d}' for i in range(1,501)]; extra['reference_id']=[f'EXTREF{i:07d}' for i in range(1,501)]; ext=pd.concat([ext,extra],ignore_index=True)
# duplicates
ext=pd.concat([ext,ext.sample(300,random_state=8)],ignore_index=True)
Path('data').mkdir(exist_ok=True);base.to_csv('data/internal_ledger.csv',index=False);ext.to_csv('data/external_settlement.csv',index=False)
print(len(base),len(ext))
