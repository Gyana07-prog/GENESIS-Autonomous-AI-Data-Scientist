"""Shared Pydantic schemas for API requests and responses."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(ORMBase):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[str] = None


class ProjectResponse(ORMBase):
    id: str
    owner_id: str
    name: str
    description: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime


class JobResponse(ORMBase):
    id: str
    project_id: Optional[str]
    job_type: str
    status: str
    progress: int
    message: str
    result_json: Optional[Dict[str, Any]]
    error_message: Optional[str]
    cancel_requested: bool
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]


class AuditLogResponse(ORMBase):
    id: str
    action: str
    resource_type: str
    resource_id: Optional[str]
    details_json: Dict[str, Any]
    created_at: datetime
