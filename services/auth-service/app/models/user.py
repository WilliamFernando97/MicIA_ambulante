"""
User models for authentication and user management.
"""

from pydantic import BaseModel, EmailStr, Field, validator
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


class UserCreate(BaseModel):
    """
    Model for user registration request.
    """
    username: str = Field(..., min_length=3, max_length=50, description="Unique username")
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, max_length=100, description="User password")
    full_name: Optional[str] = Field(None, max_length=100, description="User full name")
    role: UserRole = Field(default=UserRole.OPERATOR, description="User role")
    
    @validator("username")
    def username_alphanumeric(cls, v: str) -> str:
        """
        Validate username contains only alphanumeric characters and underscores.
        """
        if not v.replace("_", "").isalnum():
            raise ValueError("Username must contain only alphanumeric characters and underscores")
        return v.lower()
    
    @validator("password")
    def password_strength(cls, v: str) -> str:
        """
        Validate password strength.
        """
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "username": "john_doe",
                "email": "john.doe@example.com",
                "password": "SecurePass123!",
                "full_name": "John Doe",
                "role": "operator"
            }
        }


class UserUpdate(BaseModel):
    """
    Model for user update request.
    """
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(None, max_length=100)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "newemail@example.com",
                "full_name": "John Updated Doe",
                "role": "analyst",
                "is_active": True
            }
        }


class UserResponse(BaseModel):
    """
    Model for user response (without sensitive data).
    """
    id: int
    username: str
    email: str
    full_name: Optional[str]
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "username": "john_doe",
                "email": "john.doe@example.com",
                "full_name": "John Doe",
                "role": "operator",
                "is_active": True,
                "created_at": "2025-01-12T10:30:00",
                "updated_at": "2025-01-12T10:30:00"
            }
        }


class UserInDB(UserResponse):
    """
    Model for user stored in database (includes password hash).
    Internal use only - never expose in API responses.
    """
    password_hash: str
    
    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    """
    Model for user login request.
    """
    username: str = Field(..., description="Username or email")
    password: str = Field(..., description="User password")
    
    class Config:
        json_schema_extra = {
            "example": {
                "username": "john_doe",
                "password": "SecurePass123!"
            }
        }

