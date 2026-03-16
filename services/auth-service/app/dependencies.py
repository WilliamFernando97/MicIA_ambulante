"""
FastAPI dependencies for authentication and authorization.
Provides dependency functions for JWT token validation and RBAC.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
import logging

from .services.jwt_service import decode_token, TokenExpiredError, TokenInvalidError
from .services.auth_service import get_user_by_id, check_user_permission
from .models.user import UserInDB, UserRole

logger = logging.getLogger(__name__)

# HTTP Bearer token security scheme
security = HTTPBearer()


class PermissionDeniedError(Exception):
    """Exception raised when user lacks required permissions."""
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
            payload = decode_token(token)
        except TokenExpiredError:
            logger.warning("Token expired")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except TokenInvalidError as e:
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
        
        # Get user from database
        user_id = int(payload.get("sub"))
        user = get_user_by_id(user_id)
        
        if not user:
            logger.warning(f"User not found: {user_id}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Check if user is active
        if not user.is_active:
            logger.warning(f"Inactive user attempted access: {user.username}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive",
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


async def get_current_active_user(
    current_user: UserInDB = Depends(get_current_user)
) -> UserInDB:
    """
    FastAPI dependency to get current active user.
    
    Args:
        current_user: Current authenticated user
    
    Returns:
        UserInDB model of active user
    
    Raises:
        HTTPException: If user is inactive
    """
    if not current_user.is_active:
        logger.warning(f"Inactive user attempted access: {current_user.username}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )
    
    return current_user


def require_role(required_role: UserRole):
    """
    Dependency factory to require specific role or higher.
    
    Args:
        required_role: Minimum required role
    
    Returns:
        Dependency function that checks user role
    
    Example:
        @app.get("/admin/users", dependencies=[Depends(require_role(UserRole.ADMIN))])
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


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False))
) -> Optional[UserInDB]:
    """
    FastAPI dependency to get current user if token is provided, None otherwise.
    Useful for endpoints that work with or without authentication.
    
    Args:
        credentials: Optional HTTP Bearer token credentials
    
    Returns:
        UserInDB model if authenticated, None otherwise
    """
    if credentials is None:
        return None
    
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None
    except Exception as e:
        logger.error(f"Error getting optional user: {e}")
        return None

