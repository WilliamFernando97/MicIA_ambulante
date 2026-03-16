"""
FastAPI dependencies for Video Ingestion Service.
Provides JWT authentication and RBAC dependencies.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
import logging
from jose import JWTError, jwt

from .config import settings
from .models.user import UserInDB, UserRole

logger = logging.getLogger(__name__)

# HTTP Bearer token security scheme
security = HTTPBearer()


class TokenError(Exception):
    """Exception for token-related errors."""
    pass


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> UserInDB:
    """
    FastAPI dependency to get current authenticated user from JWT token.
    
    Args:
        credentials: HTTP Bearer token credentials
    
    Returns:
        UserInDB model of authenticated user
    
    Raises:
        HTTPException: If token is invalid, expired, or user not found
    """
    try:
        # Extract token from credentials
        token = credentials.credentials
        
        # Decode and validate token
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM]
            )
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except JWTError as e:
            logger.warning(f"Invalid token: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Verify token type is access token
        if payload.get("type") != "access":
            logger.warning(f"Invalid token type: {payload.get('type')}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type. Access token required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Extract user information from token
        user_id = int(payload.get("sub"))
        username = payload.get("username")
        role = payload.get("role")
        
        if not all([user_id, username, role]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Create UserInDB object from token payload
        # Note: In production, you might want to verify user still exists in database
        user = UserInDB(
            id=user_id,
            username=username,
            email=f"{username}@example.com",  # Placeholder
            password_hash="",  # Not needed for authentication
            full_name=username,
            role=role,
            is_active=True,
            created_at=None,
            updated_at=None
        )
        
        logger.debug(f"User authenticated: {user.username} (role: {user.role})")
        return user
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
            headers={"WWW-Authenticate": "Bearer"},
        )


def check_user_permission(user_role: str, required_role: str) -> bool:
    """
    Check if user has required permission based on role hierarchy.
    
    Role hierarchy: admin > analyst > operator
    
    Args:
        user_role: User's current role
        required_role: Required role for the operation
    
    Returns:
        True if user has permission, False otherwise
    """
    role_hierarchy = {
        UserRole.OPERATOR.value: 1,
        UserRole.ANALYST.value: 2,
        UserRole.ADMIN.value: 3
    }
    
    user_level = role_hierarchy.get(user_role, 0)
    required_level = role_hierarchy.get(required_role, 0)
    
    return user_level >= required_level


def require_role(required_role: UserRole):
    """
    Dependency factory to require specific role or higher.
    
    Args:
        required_role: Minimum required role
    
    Returns:
        Dependency function that checks user role
    """
    async def role_checker(current_user: UserInDB = Depends(get_current_user)) -> UserInDB:
        """
        Check if current user has required role.
        
        Args:
            current_user: Current authenticated user
        
        Returns:
            UserInDB model if user has permission
        
        Raises:
            HTTPException: If user lacks required permission
        """
        if not check_user_permission(current_user.role, required_role.value):
            logger.warning(
                f"Permission denied: user={current_user.username}, "
                f"user_role={current_user.role}, required_role={required_role.value}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {required_role.value}"
            )
        
        logger.debug(f"Permission granted: user={current_user.username}, role={current_user.role}")
        return current_user
    
    return role_checker


# Convenience dependencies for specific roles
async def require_operator(
    current_user: UserInDB = Depends(require_role(UserRole.OPERATOR))
) -> UserInDB:
    """
    Dependency to require operator role or higher.
    """
    return current_user


async def require_analyst(
    current_user: UserInDB = Depends(require_role(UserRole.ANALYST))
) -> UserInDB:
    """
    Dependency to require analyst role or higher.
    """
    return current_user


async def require_admin(
    current_user: UserInDB = Depends(require_role(UserRole.ADMIN))
) -> UserInDB:
    """
    Dependency to require admin role.
    """
    return current_user

