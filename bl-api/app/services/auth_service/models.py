from pydantic import BaseModel, Field
from typing import Dict, Optional

class BaseAuth(BaseModel):
    """Base model with shared fields."""
    client_id: str = Field(min_length=8, max_length=32)

class Credentials(BaseAuth):
    """Authentication credentials model."""
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8)

class RefreshToken(BaseAuth):
    """Refresh token model."""
    pass

class AuthorizedUser(BaseModel):
    """Authorized user model with authentication state and user information."""
    auth_required: bool = Field(default=False)
    auth_method: str = Field(default="")
    authorized: bool = Field(default=False)
    new_token: str = Field(default="")
    client_info: Optional[Dict] = Field(default=None)
    user_info: Optional[Dict] = Field(default=None)