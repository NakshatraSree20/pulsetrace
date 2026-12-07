from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi import Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, desc, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from .config import settings
from .db import get_db, SessionLocal
from . import models, schemas
from .security import current_user, hash_password, verify_password, make_token
from .engine import record_check
from .monitoring import validate_monitor_url
import httpx, time
import redis

logger=logging.getLogger("pulsetrace")

@asynccontextmanager
async def lifespan(app):
    if settings.seed_demo:
        db=SessionLocal()
        try:
            demo_email="operator@example.com"
            demo_user=db.scalar(select(models.User).where(models.User.email==demo_email))
            if not demo_user:
                demo_user=db.scalar(select(models.User).where(models.User.email=="operator@pulsetrace.local"))
                if demo_user:
                    demo_user.email=demo_email
                    db.commit()
            if not demo_user:
                user=models.User(email=demo_email,password_hash=hash_password("PulseTrace-Demo-2026!")); db.add(user); db.flush()
                svc=models.Service(owner_id=user.id,name="PulseTrace Demo API",url="https://httpbin.org/status/200",environment="demo",check_interval=60); db.add(svc); db.commit()
        except Exception:
            db.rollback()
            logger.exception("Demo seed failed; API will continue and readiness will report dependency health")
        finally: db.close()
    yield

app=FastAPI(title="PulseTrace API",version="1.0.0",description="API reliability monitoring and incident intelligence",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in settings.frontend_origins.split(",")],allow_credentials=True,allow_methods=["*"],allow_headers=["*"])

@app.get("/health/live",tags=["health"])
def live(): return {"status":"ok"}
@app.get("/health/ready",tags=["health"])
def ready(db:Session=Depends(get_db)):
    try:
        db.execute(select(1))
        client=redis.Redis.from_url(settings.redis_url,socket_connect_timeout=1,socket_timeout=1)
        try: client.ping()
        finally: client.close()
        return {"status":"ready","database":"ok","redis":"ok"}
    except Exception as exc: raise HTTPException(503,"A required dependency is unavailable") from exc

@app.post("/api/auth/register",response_model=schemas.Token,status_code=201,tags=["auth"])
def register(body:schemas.Credentials,db:Session=Depends(get_db)):
    if db.scalar(select(models.User).where(models.User.email==body.email.lower())): raise HTTPException(409,"Email already registered")
    user=models.User(email=body.email.lower(),password_hash=hash_password(body.password)); db.add(user)
    try: db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409,"Email already registered") from exc
    db.refresh(user)
    return {"access_token":make_token(user)}
@app.post("/api/auth/login",response_model=schemas.Token,tags=["auth"])
def login(body:schemas.Credentials,db:Session=Depends(get_db)):
    user=db.scalar(select(models.User).where(models.User.email==body.email.lower()))
    if not user or not verify_password(body.password,user.password_hash): raise HTTPException(401,"Incorrect email or password")
    return {"access_token":make_token(user)}
@app.get("/api/auth/me",tags=["auth"])
def me(user=Depends(current_user)): return {"id":user.id,"email":user.email}

@app.get("/api/services",response_model=list[schemas.ServiceOut],tags=["services"])
def services(db:Session=Depends(get_db),user=Depends(current_user)):
    return list(db.scalars(select(models.Service).where(models.Service.owner_id==user.id).order_by(models.Service.name)))
@app.post("/api/services",response_model=schemas.ServiceOut,status_code=201,tags=["services"])
def add_service(body:schemas.ServiceCreate,db:Session=Depends(get_db),user=Depends(current_user)):
    validate_monitor_url(str(body.url))
    svc=models.Service(owner_id=user.id,name=body.name,url=str(body.url),environment=body.environment,check_interval=body.check_interval,expected_status=body.expected_status)
    db.add(svc); db.commit(); db.refresh(svc); return svc
@app.delete("/api/services/{service_id}",status_code=204,tags=["services"])
def delete_service(service_id:int,db:Session=Depends(get_db),user=Depends(current_user)):
    svc=db.scalar(select(models.Service).where(models.Service.id==service_id,models.Service.owner_id==user.id))
    if not svc: raise HTTPException(404,"Service not found")
    db.delete(svc); db.commit()
@app.post("/api/services/{service_id}/check",tags=["services"])
def manual_check(service_id:int,db:Session=Depends(get_db),user=Depends(current_user)):
    svc=db.scalar(select(models.Service).where(models.Service.id==service_id,models.Service.owner_id==user.id))
    if not svc: raise HTTPException(404,"Service not found")
    validate_monitor_url(svc.url)
    start=time.perf_counter()
    try:
        res=httpx.get(svc.url,timeout=10,follow_redirects=False,headers={"User-Agent":"PulseTrace/1.0"})
        chk=record_check(db,svc,res.status_code,(time.perf_counter()-start)*1000,None if res.status_code==svc.expected_status else f"Unexpected HTTP status {res.status_code}")
    except httpx.HTTPError as exc: chk=record_check(db,svc,None,(time.perf_counter()-start)*1000,str(exc))
    return {"id":chk.id,"success":chk.success,"status_code":chk.status_code,"latency_ms":chk.latency_ms,"checked_at":chk.checked_at}

@app.get("/api/dashboard",tags=["metrics"])
def dashboard(db:Session=Depends(get_db),user=Depends(current_user)):
    svcs=list(db.scalars(select(models.Service).where(models.Service.owner_id==user.id)))
    total=success=0; latencies=[]; series=[]
    for svc in svcs:
        checks=list(db.scalars(select(models.HealthCheck).where(models.HealthCheck.service_id==svc.id).order_by(desc(models.HealthCheck.checked_at)).limit(50)))
        total+=len(checks); success+=sum(c.success for c in checks); latencies += [c.latency_ms for c in checks if c.success]
        latest=checks[0] if checks else None
        series.append({"service_id":svc.id,"service_name":svc.name,"url":svc.url,"environment":svc.environment,
            "status":"up" if latest and latest.success else ("down" if latest else "pending"),
            "latency_ms":latest.latency_ms if latest else None,"last_checked":latest.checked_at if latest else None,
            "checks":len(checks),"availability":round(100*sum(c.success for c in checks)/len(checks),1) if checks else None})
    active=db.scalar(select(func.count()).select_from(models.Incident).where(models.Incident.owner_id==user.id,models.Incident.status!="resolved")) or 0
    return {"services":len(svcs),"active_incidents":active,"availability":round(100*success/total,2) if total else None,
       "avg_latency_ms":round(sum(latencies)/len(latencies),1) if latencies else None,"checks_count":total,"service_health":series}

@app.get("/api/services/{service_id}/metrics",tags=["metrics"])
def metrics(service_id:int,limit:int=Query(default=100,ge=1,le=500),db:Session=Depends(get_db),user=Depends(current_user)):
    svc=db.scalar(select(models.Service).where(models.Service.id==service_id,models.Service.owner_id==user.id))
    if not svc: raise HTTPException(404,"Service not found")
    checks=list(db.scalars(select(models.HealthCheck).where(models.HealthCheck.service_id==service_id).order_by(desc(models.HealthCheck.checked_at)).limit(min(limit,500))))
    return [{"checked_at":c.checked_at,"latency_ms":c.latency_ms,"success":c.success,"status_code":c.status_code,"error":c.error} for c in reversed(checks)]

@app.get("/api/incidents",tags=["incidents"])
def incidents(db:Session=Depends(get_db),user=Depends(current_user)):
    rows=db.execute(select(models.Incident,models.Service.name).join(models.Service).where(models.Incident.owner_id==user.id).order_by(desc(models.Incident.started_at)).limit(100)).all()
    return [{"id":i.id,"service_id":i.service_id,"service_name":name,"title":i.title,"severity":i.severity,"status":i.status,"started_at":i.started_at,"resolved_at":i.resolved_at} for i,name in rows]
@app.patch("/api/incidents/{incident_id}",tags=["incidents"])
def update_incident(incident_id:int,body:schemas.StatusUpdate,db:Session=Depends(get_db),user=Depends(current_user)):
    if body.status not in {"open","acknowledged","resolved"}: raise HTTPException(422,"Status must be open, acknowledged, or resolved")
    incident=db.scalar(select(models.Incident).where(models.Incident.id==incident_id,models.Incident.owner_id==user.id))
    if not incident: raise HTTPException(404,"Incident not found")
    incident.status=body.status; incident.resolved_at=models.now() if body.status=="resolved" else None
    db.add(models.IncidentEvent(incident_id=incident.id,event_type=body.status,message=f"Incident {body.status}",evidence={"status":body.status})); db.commit()
    return {"id":incident.id,"status":incident.status}
@app.get("/api/incidents/{incident_id}/timeline",tags=["incidents"])
def timeline(incident_id:int,db:Session=Depends(get_db),user=Depends(current_user)):
    incident=db.scalar(select(models.Incident).where(models.Incident.id==incident_id,models.Incident.owner_id==user.id))
    if not incident: raise HTTPException(404,"Incident not found")
    events=list(db.scalars(select(models.IncidentEvent).where(models.IncidentEvent.incident_id==incident_id).order_by(models.IncidentEvent.created_at)))
    checks=list(db.scalars(select(models.HealthCheck).where(models.HealthCheck.service_id==incident.service_id,models.HealthCheck.checked_at>=incident.started_at).order_by(models.HealthCheck.checked_at).limit(100)))
    combined=[{"type":e.event_type,"message":e.message,"evidence":e.evidence,"at":e.created_at} for e in events]+[
        {"type":"health_check","message":"Health check succeeded" if c.success else "Health check failed","evidence":{"status_code":c.status_code,"latency_ms":c.latency_ms,"error":c.error},"at":c.checked_at} for c in checks]
    return sorted(combined,key=lambda event:str(event["at"]))
@app.get("/api/incidents/{incident_id}/investigation",tags=["intelligence"])
def investigate(incident_id:int,db:Session=Depends(get_db),user=Depends(current_user)):
    incident=db.scalar(select(models.Incident).where(models.Incident.id==incident_id,models.Incident.owner_id==user.id))
    if not incident: raise HTTPException(404,"Incident not found")
    checks=list(db.scalars(select(models.HealthCheck).where(models.HealthCheck.service_id==incident.service_id,models.HealthCheck.checked_at>=incident.started_at).order_by(models.HealthCheck.checked_at).limit(100)))
    failures=[c for c in checks if not c.success]; lat=[c.latency_ms for c in checks]
    evidence={"observations":len(checks),"failed_checks":len(failures),"failure_rate_pct":round(100*len(failures)/len(checks),1) if checks else 0,
              "latency_min_ms":round(min(lat),1) if lat else None,"latency_max_ms":round(max(lat),1) if lat else None,
              "first_failure":failures[0].checked_at.isoformat() if failures else None,"latest_error":failures[-1].error if failures else None}
    summary=("Repeated endpoint failures were observed after incident start." if failures else "Latency deviation was detected; no failed status checks are recorded in this incident window.")
    source="deterministic"
    if settings.openai_api_key:
        try:
            response=httpx.post("https://api.openai.com/v1/chat/completions",timeout=8,
                headers={"Authorization":f"Bearer {settings.openai_api_key}"},
                json={"model":settings.ai_model,"temperature":0,"messages":[
                    {"role":"system","content":"Summarize API incident telemetry in 2 concise sentences. Use only supplied facts. Never claim a root cause that the telemetry does not prove. If evidence is insufficient, say so."},
                    {"role":"user","content":f"Incident: {incident.title}; severity: {incident.severity}; telemetry: {evidence}"}]})
            response.raise_for_status()
            candidate=response.json()["choices"][0]["message"]["content"]
            if isinstance(candidate,str) and candidate.strip():
                summary=candidate.strip()
                source="llm"
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            logger.warning("Optional AI investigation failed; returning deterministic evidence summary",exc_info=True)
    return {"incident_id":incident.id,"summary":summary,"analysis_source":source,"confidence":"evidence-limited","evidence":evidence,
            "next_steps":["Compare the incident start with recent deployments and dependency changes.","Inspect upstream dependency health and server logs for the same time window.","Resolve only after repeated checks return to the expected status."],
            "disclaimer":"This summary uses recorded telemetry and does not establish a confirmed root cause."}

@app.get("/api/alerts/rules",response_model=list[schemas.RuleOut],tags=["alerts"])
def list_rules(db:Session=Depends(get_db),user=Depends(current_user)): return list(db.scalars(select(models.AlertRule).where(models.AlertRule.owner_id==user.id)))
@app.post("/api/alerts/rules",response_model=schemas.RuleOut,status_code=201,tags=["alerts"])
def add_rule(body:schemas.RuleCreate,db:Session=Depends(get_db),user=Depends(current_user)):
    if body.metric not in {"availability","latency","error_rate"} or body.operator not in {"lt","gt"}: raise HTTPException(422,"Unsupported metric or operator")
    if body.service_id and not db.scalar(select(models.Service).where(models.Service.id==body.service_id,models.Service.owner_id==user.id)): raise HTTPException(404,"Service not found")
    rule=models.AlertRule(owner_id=user.id,**body.model_dump()); db.add(rule); db.commit(); db.refresh(rule); return rule
@app.get("/api/alerts",tags=["alerts"])
def alert_events(db:Session=Depends(get_db),user=Depends(current_user)):
    rows=db.execute(select(models.AlertEvent,models.Service.name).join(models.Service).where(models.AlertEvent.owner_id==user.id).order_by(desc(models.AlertEvent.created_at)).limit(100)).all()
    return [{"id":a.id,"service_id":a.service_id,"service_name":name,"message":a.message,"value":a.value,"created_at":a.created_at} for a,name in rows]
