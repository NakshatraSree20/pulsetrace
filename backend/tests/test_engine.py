from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from app.db import Base
from app.models import User, Service, HealthCheck, Incident, IncidentEvent, AlertRule
from app.engine import record_check

def setup_db():
    engine=create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine,expire_on_commit=False)()

def test_failed_checks_open_one_correlated_incident_then_recovery_resolves():
    db=setup_db(); user=User(email="test@example.com",password_hash="hash"); db.add(user); db.flush()
    service=Service(owner_id=user.id,name="API",url="https://example.com",expected_status=200); db.add(service); db.commit()
    first=record_check(db,service,503,33,"Unexpected HTTP status 503")
    record_check(db,service,503,31,"Unexpected HTTP status 503")
    incidents=list(db.scalars(select(Incident)))
    assert len(incidents)==1 and incidents[0].status=="open"
    assert len(list(db.scalars(select(IncidentEvent).where(IncidentEvent.incident_id==incidents[0].id))))==2
    assert first.success is False
    record_check(db,service,200,28)
    assert incidents[0].status=="open"
    record_check(db,service,200,28)
    assert incidents[0].status=="resolved"

def test_latency_anomaly_creates_incident_after_baseline():
    db=setup_db(); user=User(email="latency@example.com",password_hash="hash"); db.add(user); db.flush()
    service=Service(owner_id=user.id,name="Slow API",url="https://example.com"); db.add(service); db.commit()
    for _ in range(7): record_check(db,service,200,100)
    record_check(db,service,200,1200)
    incident=db.scalar(select(Incident).where(Incident.service_id==service.id))
    assert incident is not None and incident.severity=="warning"

def test_alert_rule_records_breached_availability():
    db=setup_db(); user=User(email="alerts@example.com",password_hash="hash"); db.add(user); db.flush()
    service=Service(owner_id=user.id,name="Alert API",url="https://example.com"); db.add(service); db.flush()
    rule=AlertRule(owner_id=user.id,service_id=service.id,name="Availability below 100",metric="availability",operator="lt",threshold=100); db.add(rule); db.commit()
    record_check(db,service,503,20,"error")
    record_check(db,service,503,21,"error")
    from app.models import AlertEvent
    assert len(list(db.scalars(select(AlertEvent).where(AlertEvent.rule_id==rule.id))))==1

def test_private_monitor_targets_are_rejected():
    import pytest
    from fastapi import HTTPException
    from app.monitoring import validate_monitor_url
    with pytest.raises(HTTPException): validate_monitor_url("http://127.0.0.1/admin")
    with pytest.raises(HTTPException): validate_monitor_url("file:///etc/passwd")

def test_password_limit_counts_utf8_bytes():
    import pytest
    from pydantic import ValidationError
    from app.schemas import Credentials
    with pytest.raises(ValidationError): Credentials(email="valid@example.com",password="é"*37)
