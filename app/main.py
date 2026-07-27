from fastapi import FastAPI, UploadFile, File, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy.orm import Session
import pandas as pd
from io import BytesIO
from .database import Base, engine, SessionLocal
from .models import ReconciliationRun, ExceptionItem, AuditEvent
from .storage import store_bytes
from fastapi.responses import StreamingResponse
import csv, io, uuid

app = FastAPI(title='FinRecon Cloud', version='3.0.0', description='Cloud-ready financial reconciliation and exception workflow')
app.mount('/static', StaticFiles(directory='static'), name='static')
templates = Jinja2Templates(directory='templates')
Base.metadata.create_all(bind=engine)
REQUIRED = {'transaction_id','trade_date','settlement_date','account','currency','amount','reference_id'}

def get_db():
    db=SessionLocal()
    try: yield db
    finally: db.close()

def clean(df):
    df.columns=[c.strip().lower() for c in df.columns]
    missing=REQUIRED-set(df.columns)
    if missing: raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
    df['amount']=pd.to_numeric(df['amount'], errors='coerce')
    for c in ['trade_date','settlement_date']:
        df[c]=pd.to_datetime(df[c], errors='coerce').dt.date
    return df

def reconcile(internal, external):
    a,b=clean(internal.copy()),clean(external.copy())
    dup_a=set(a.loc[a.duplicated('transaction_id',keep=False),'transaction_id'])
    dup_b=set(b.loc[b.duplicated('transaction_id',keep=False),'transaction_id'])
    m=a.drop_duplicates('transaction_id').merge(b.drop_duplicates('transaction_id'),on='transaction_id',how='outer',suffixes=('_internal','_external'),indicator=True)
    def classify(r):
        tid=r['transaction_id']
        if tid in dup_a or tid in dup_b:return 'DUPLICATE'
        if r['_merge']=='left_only':return 'MISSING_EXTERNAL'
        if r['_merge']=='right_only':return 'MISSING_INTERNAL'
        if pd.isna(r['amount_internal']) or pd.isna(r['amount_external']) or abs(r['amount_internal']-r['amount_external'])>0.01:return 'AMOUNT_BREAK'
        if r['settlement_date_internal']!=r['settlement_date_external']:return 'DATE_BREAK'
        if str(r['reference_id_internal'])!=str(r['reference_id_external']):return 'REFERENCE_BREAK'
        return 'MATCHED'
    m['result']=m.apply(classify,axis=1)
    return m

@app.get('/',response_class=HTMLResponse)
def home(request:Request): return templates.TemplateResponse('index.html',{'request':request})
@app.get('/health')
def health(): return {'status':'ok','version':'3.0.0'}

@app.post('/api/reconcile')
async def api_reconcile(internal:UploadFile=File(...), external:UploadFile=File(...), db:Session=Depends(get_db)):
    try:
        internal_bytes=await internal.read(); external_bytes=await external.read()
        run_token=str(uuid.uuid4())
        internal_key=store_bytes(internal_bytes,f'runs/{run_token}/internal_{internal.filename}')
        external_key=store_bytes(external_bytes,f'runs/{run_token}/external_{external.filename}')
        a=pd.read_csv(BytesIO(internal_bytes)); b=pd.read_csv(BytesIO(external_bytes)); out=reconcile(a,b)
        counts=out['result'].value_counts().to_dict(); total=len(out); matched=int(counts.get('MATCHED',0)); exceptions=total-matched; rate=round(matched/total*100 if total else 0,2)
        run=ReconciliationRun(internal_filename=internal.filename,external_filename=external.filename,internal_object_key=internal_key,external_object_key=external_key,total=total,matched=matched,exceptions=exceptions,reconciliation_rate=rate)
        db.add(run); db.flush()
        exception_rows=out.loc[out.result!='MATCHED']
        for _,r in exception_rows.iterrows():
            def s(k):
                v=r.get(k,''); return '' if pd.isna(v) else str(v)
            db.add(ExceptionItem(run_id=run.id,transaction_id=s('transaction_id'),exception_type=s('result'),amount_internal=s('amount_internal'),amount_external=s('amount_external'),settlement_date_internal=s('settlement_date_internal'),settlement_date_external=s('settlement_date_external')))
        db.commit()
        return {'run_id':run.id,'total':total,'matched':matched,'exceptions':exceptions,'reconciliation_rate':rate,'counts':counts}
    except Exception as e:
        db.rollback(); raise HTTPException(status_code=400,detail=str(e))

@app.get('/api/runs')
def runs(db:Session=Depends(get_db)):
    rows=db.query(ReconciliationRun).order_by(ReconciliationRun.id.desc()).limit(20).all()
    return [{'id':r.id,'created_at':r.created_at.isoformat(),'total':r.total,'matched':r.matched,'exceptions':r.exceptions,'reconciliation_rate':r.reconciliation_rate} for r in rows]

@app.get('/api/exceptions')
def exceptions(run_id:int|None=None,status:str|None=None,db:Session=Depends(get_db)):
    q=db.query(ExceptionItem)
    if run_id:q=q.filter(ExceptionItem.run_id==run_id)
    if status:q=q.filter(ExceptionItem.status==status.upper())
    rows=q.order_by(ExceptionItem.id.desc()).limit(500).all()
    return [{'id':x.id,'run_id':x.run_id,'transaction_id':x.transaction_id,'exception_type':x.exception_type,'amount_internal':x.amount_internal,'amount_external':x.amount_external,'settlement_date_internal':x.settlement_date_internal,'settlement_date_external':x.settlement_date_external,'status':x.status,'owner':x.owner,'comment':x.comment} for x in rows]

class ExceptionUpdate(BaseModel):
    status:str|None=None; owner:str|None=None; comment:str|None=None
@app.patch('/api/exceptions/{exception_id}')
def update_exception(exception_id:int,payload:ExceptionUpdate,db:Session=Depends(get_db)):
    x=db.get(ExceptionItem,exception_id)
    if not x: raise HTTPException(404,'Exception not found')
    if payload.status:
        allowed={'OPEN','INVESTIGATING','RESOLVED'}
        if payload.status.upper() not in allowed: raise HTTPException(400,'Status must be OPEN, INVESTIGATING or RESOLVED')
        x.status=payload.status.upper()
    if payload.owner is not None:x.owner=payload.owner[:120]
    if payload.comment is not None:x.comment=payload.comment[:2000]
    db.add(AuditEvent(exception_id=x.id,actor=payload.owner or x.owner or 'analyst',action='EXCEPTION_UPDATED',details=f'status={x.status}; owner={x.owner}; comment={x.comment[:200]}'))
    db.commit(); return {'ok':True,'id':x.id,'status':x.status,'owner':x.owner,'comment':x.comment}


@app.get('/api/dashboard')
def dashboard(db:Session=Depends(get_db)):
    runs=db.query(ReconciliationRun).all(); ex=db.query(ExceptionItem).all()
    return {'runs':len(runs),'transactions':sum(r.total for r in runs),'matched':sum(r.matched for r in runs),'exceptions':len(ex),'open':sum(x.status=='OPEN' for x in ex),'investigating':sum(x.status=='INVESTIGATING' for x in ex),'resolved':sum(x.status=='RESOLVED' for x in ex),'exception_types':{t:sum(x.exception_type==t for x in ex) for t in sorted(set(x.exception_type for x in ex))}}

@app.get('/api/exceptions/{exception_id}/audit')
def audit(exception_id:int,db:Session=Depends(get_db)):
    return [{'id':a.id,'actor':a.actor,'action':a.action,'details':a.details,'created_at':a.created_at.isoformat()} for a in db.query(AuditEvent).filter(AuditEvent.exception_id==exception_id).order_by(AuditEvent.id.desc()).all()]

@app.get('/api/runs/{run_id}/report.csv')
def report(run_id:int,db:Session=Depends(get_db)):
    rows=db.query(ExceptionItem).filter(ExceptionItem.run_id==run_id).all(); buf=io.StringIO(); w=csv.writer(buf); w.writerow(['transaction_id','exception_type','status','owner','amount_internal','amount_external','settlement_date_internal','settlement_date_external','comment'])
    for x in rows:w.writerow([x.transaction_id,x.exception_type,x.status,x.owner,x.amount_internal,x.amount_external,x.settlement_date_internal,x.settlement_date_external,x.comment])
    return StreamingResponse(iter([buf.getvalue()]),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename=finrecon_run_{run_id}_exceptions.csv'})
