"""
User models for authentication (simplified for video ingestion service).
These models are used for JWT token validation only.
"""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    """
    User roles for RBAC (Role-Based Access Control).
    """
    OPERATOR = "operator"  # Can only upload videos
    ANALYST = "analyst"    # Can upload videos and execute queries
    ADMIN = "admin"        # Full system access


class UserInDB(BaseModel):
    """
    Simplified user model for JWT token validation.
    """
    id: int
    username: str
    email: str
    password_hash: str
    full_name: Optional[str] = None
    role: str
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

