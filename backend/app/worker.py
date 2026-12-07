from celery import Celery
from datetime import timezone
from fastapi import HTTPException
from sqlalchemy import select, desc
from .config import settings
from .db import SessionLocal
from .models import Service, HealthCheck, now
from .engine import record_check
from .monitoring import validate_monitor_url
import httpx, time

celery_app = Celery("pulsetrace", broker=settings.redis_url)
celery_app.conf.update(
    broker_connection_retry_on_startup=True,
    broker_connection_retry=True,
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
)
celery_app.conf.beat_schedule={"check-services":{"task":"app.worker.check_services","schedule":min(settings.check_interval_seconds,15)}}

@celery_app.task(name="app.worker.check_services")
def check_services():
    db=SessionLocal()
    try:
        services=list(db.scalars(select(Service).where(Service.enabled.is_(True))))
        current=now(); ids=[]
        for service in services:
            last=db.scalar(select(HealthCheck.checked_at).where(HealthCheck.service_id==service.id).order_by(desc(HealthCheck.checked_at)).limit(1))
            if last is None:
                ids.append(service.id); continue
            if last.tzinfo is None: last=last.replace(tzinfo=timezone.utc)
            if (current-last).total_seconds()>=service.check_interval: ids.append(service.id)
    finally: db.close()
    for sid in ids: check_one.delay(sid)

@celery_app.task(name="app.worker.check_one", autoretry_for=(Exception,), retry_backoff=True, max_retries=2)
def check_one(service_id):
    db=SessionLocal()
    try:
        service=db.get(Service,service_id)
        if not service or not service.enabled:return
        start=time.perf_counter()
        try:
            validate_monitor_url(service.url)
            response=httpx.get(service.url,timeout=10,follow_redirects=False,headers={"User-Agent":"PulseTrace/1.0"})
            record_check(db,service,response.status_code,(time.perf_counter()-start)*1000,
                         None if response.status_code==service.expected_status else f"Unexpected HTTP status {response.status_code}")
        except HTTPException as exc:
            record_check(db,service,None,(time.perf_counter()-start)*1000,str(exc.detail))
        except httpx.HTTPError as exc: record_check(db,service,None,(time.perf_counter()-start)*1000,str(exc))
    finally: db.close()
