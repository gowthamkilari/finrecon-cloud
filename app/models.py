from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text
from .database import Base

class ReconciliationRun(Base):
    __tablename__='reconciliation_runs'
    id=Column(Integer,primary_key=True); created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
    internal_filename=Column(String(255)); external_filename=Column(String(255)); internal_object_key=Column(String(500)); external_object_key=Column(String(500))
    total=Column(Integer,default=0); matched=Column(Integer,default=0); exceptions=Column(Integer,default=0); reconciliation_rate=Column(Float,default=0)

class ExceptionItem(Base):
    __tablename__='exception_items'
    id=Column(Integer,primary_key=True); run_id=Column(Integer,index=True,nullable=False); transaction_id=Column(String(128),index=True); exception_type=Column(String(64),index=True)
    amount_internal=Column(String(64)); amount_external=Column(String(64)); settlement_date_internal=Column(String(64)); settlement_date_external=Column(String(64))
    status=Column(String(32),default='OPEN',index=True); owner=Column(String(120),default='Unassigned'); comment=Column(Text,default='')
    created_at=Column(DateTime,default=datetime.utcnow,nullable=False); updated_at=Column(DateTime,default=datetime.utcnow,onupdate=datetime.utcnow,nullable=False)

class AuditEvent(Base):
    __tablename__='audit_events'
    id=Column(Integer,primary_key=True); exception_id=Column(Integer,index=True,nullable=False); actor=Column(String(120),default='system'); action=Column(String(80),nullable=False); details=Column(Text,default=''); created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
