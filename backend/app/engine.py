from datetime import timedelta
from statistics import mean, pstdev
from sqlalchemy import select, desc
from sqlalchemy.orm import Session
from .models import Service, HealthCheck, Incident, IncidentEvent, AlertRule, AlertEvent, now

def record_check(db: Session, service: Service, status_code, latency_ms, error=None):
    ok = status_code == service.expected_status and error is None
    check = HealthCheck(service_id=service.id, status_code=status_code, latency_ms=latency_ms, success=ok, error=(error or "")[:500] or None)
    db.add(check); db.flush()
    samples = list(db.scalars(select(HealthCheck).where(HealthCheck.service_id==service.id).order_by(desc(HealthCheck.checked_at),desc(HealthCheck.id)).limit(30)))
    latency_values = [c.latency_ms for c in samples[1:] if c.success]
    baseline = mean(latency_values) if len(latency_values) >= 5 else None
    spread = pstdev(latency_values) if len(latency_values) >= 5 else 0
    anomalous = not ok or (baseline is not None and latency_ms > max(baseline * 2, baseline + 3 * spread, 1000))
    if anomalous:
        title = f"{'Endpoint failure' if not ok else 'Latency anomaly'}: {service.name}"
        fingerprint = f"service:{service.id}:availability" if not ok else f"service:{service.id}:latency"
        incident = db.scalar(select(Incident).where(Incident.fingerprint==fingerprint, Incident.status!="resolved"))
        if not incident:
            incident = Incident(owner_id=service.owner_id, service_id=service.id, title=title,
                                severity="critical" if not ok else "warning", fingerprint=fingerprint)
            db.add(incident); db.flush()
            db.add(IncidentEvent(incident_id=incident.id, event_type="detected", message=title,
                 evidence={"status_code":status_code,"latency_ms":latency_ms,"error":error,"baseline_ms":round(baseline,2) if baseline else None}))
        else:
            db.add(IncidentEvent(incident_id=incident.id, event_type="signal", message="Additional anomalous health check",
                 evidence={"status_code":status_code,"latency_ms":latency_ms,"error":error}))
    else:
        open_incidents=list(db.scalars(select(Incident).where(Incident.service_id==service.id,Incident.status.in_(["open","acknowledged"]))))
        recent=list(db.scalars(select(HealthCheck).where(HealthCheck.service_id==service.id).order_by(desc(HealthCheck.checked_at)).limit(2)))
        if len(recent)==2 and all(c.success for c in recent):
            for incident in open_incidents:
                incident.status="resolved"; incident.resolved_at=now()
                db.add(IncidentEvent(incident_id=incident.id,event_type="resolved",message="Two consecutive health checks returned to normal",evidence={"status_code":status_code,"latency_ms":latency_ms}))
    _evaluate_rules(db, service, samples)
    db.commit(); db.refresh(check)
    return check

def _evaluate_rules(db, service, samples):
    rules = list(db.scalars(select(AlertRule).where(AlertRule.owner_id==service.owner_id, AlertRule.enabled==True,
                        (AlertRule.service_id==service.id)|(AlertRule.service_id.is_(None)))))
    for rule in rules:
        recent = samples[:max(1, min(30, rule.window_minutes))]
        if not recent: continue
        if rule.metric == "availability": value=100*sum(c.success for c in recent)/len(recent)
        elif rule.metric == "latency": value=mean(c.latency_ms for c in recent)
        else: value=100*sum(not c.success for c in recent)/len(recent)
        matched = value < rule.threshold if rule.operator=="lt" else value > rule.threshold
        if matched:
            last_alert=db.scalar(select(AlertEvent.created_at).where(AlertEvent.rule_id==rule.id).order_by(desc(AlertEvent.created_at)).limit(1))
            if last_alert:
                if last_alert.tzinfo is None: last_alert=last_alert.replace(tzinfo=now().tzinfo)
                if last_alert>=now()-timedelta(minutes=rule.window_minutes): continue
            db.add(AlertEvent(owner_id=service.owner_id,service_id=service.id,rule_id=rule.id,
                message=f"{rule.name}: {value:.1f} {rule.operator} {rule.threshold}",value=value))
