from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, HttpUrl, ConfigDict, field_validator

class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=72)

    @field_validator("password")
    @classmethod
    def limit_bcrypt_bytes(cls, value: str):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value
class Token(BaseModel): access_token: str; token_type: str = "bearer"
class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120); url: HttpUrl; environment: str = "production"
    check_interval: int = Field(default=60, ge=15, le=3600); expected_status: int = Field(default=200, ge=100, le=599)
class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; name: str; url: str; environment: str; check_interval: int; expected_status: int; enabled: bool; created_at: datetime
class RuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160); service_id: int | None = None
    metric: str = "availability"; operator: str = "lt"; threshold: float = 95; window_minutes: int = Field(default=5, ge=1, le=1440)
class RuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; name: str; service_id: int | None; metric: str; operator: str; threshold: float; window_minutes: int; enabled: bool
class StatusUpdate(BaseModel): status: str
