"""
Authentication routes for user registration, login, token refresh, and user info.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from typing import Dict, Any
import logging

from ..models.user import UserCreate, UserResponse, UserLogin, UserInDB
from ..models.token import TokenResponse, RefreshTokenRequest, TokenRefreshResponse
from ..services.auth_service import (
    create_user,
    authenticate_user,
    UserAlreadyExistsError,
    InvalidCredentialsError,
    AuthenticationError,
)
from ..services.jwt_service import (
    create_access_token,
    create_refresh_token,
    decode_token,
    TokenExpiredError,
    TokenInvalidError,
)
from ..dependencies import get_current_user, security
from ..config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="Create a new user account with username, email, and password."
)
async def register(user_data: UserCreate) -> UserResponse:
    """
    Register a new user.
    
    Args:
        user_data: User registration data
    
    Returns:
        Created user information (without password)
    
    Raises:
        HTTPException 400: If username or email already exists
        HTTPException 500: If user creation fails
    """
    try:
        logger.info(f"Registration attempt: username={user_data.username}, email={user_data.email}")
        
        # Create user
        user = create_user(user_data)
        
        logger.info(
            f"User registered successfully: username={user.username}, "
            f"id={user.id}, role={user.role}"
        )
        
        # Return user response (excludes password_hash)
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at
        )
    
    except UserAlreadyExistsError as e:
        logger.warning(f"Registration failed - user exists: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    except AuthenticationError as e:
        logger.error(f"Registration failed - auth error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create user account"
        )
    
    except Exception as e:
        logger.error(f"Registration failed - unexpected error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during registration"
        )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login user",
    description="Authenticate user and return access and refresh tokens."
)
async def login(credentials: UserLogin) -> TokenResponse:
    """
    Authenticate user and return JWT tokens.
    
    Args:
        credentials: Username/email and password
    
    Returns:
        Access token, refresh token, and user information
    
    Raises:
        HTTPException 401: If credentials are invalid
        HTTPException 500: If authentication fails
    """
    try:
        logger.info(f"Login attempt: username={credentials.username}")
        
        # Authenticate user
        user = authenticate_user(credentials.username, credentials.password)
        
        # Create access and refresh tokens
        access_token = create_access_token(
            user_id=user.id,
            username=user.username,
            role=user.role
        )
        
        refresh_token = create_refresh_token(
            user_id=user.id,
            username=user.username,
            role=user.role
        )
        
        logger.info(
            f"Login successful: username={user.username}, "
            f"id={user.id}, role={user.role}"
        )
        
        # Return tokens and user info
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user={
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role,
                "is_active": user.is_active
            }
        )
    
    except InvalidCredentialsError as e:
        logger.warning(f"Login failed - invalid credentials: username={credentials.username}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    except AuthenticationError as e:
        logger.error(f"Login failed - auth error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication failed"
        )
    
    except Exception as e:
        logger.error(f"Login failed - unexpected error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during login"
        )


@router.post(
    "/refresh",
    response_model=TokenRefreshResponse,
    summary="Refresh access token",
    description="Generate a new access token using a valid refresh token."
)
async def refresh_token(request: RefreshTokenRequest) -> TokenRefreshResponse:
    """
    Refresh access token using refresh token.
    
    Args:
        request: Refresh token request
    
    Returns:
        New access token
    
    Raises:
        HTTPException 401: If refresh token is invalid or expired
    """
    try:
        logger.debug("Token refresh attempt")
        
        # Decode and validate refresh token
        try:
            payload = decode_token(request.refresh_token)
        except TokenExpiredError:
            logger.warning("Token refresh failed - token expired")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has expired",
                headers={"WWW-Authenticate": "Bearer"}
            )
        except TokenInvalidError as e:
            logger.warning(f"Token refresh failed - invalid token: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        # Verify token type is refresh
        if payload.get("type") != "refresh":
            logger.warning(f"Token refresh failed - invalid token type: {payload.get('type')}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type. Refresh token required",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        # Create new access token
        user_id = int(payload.get("sub"))
        username = payload.get("username")
        role = payload.get("role")
        
        access_token = create_access_token(
            user_id=user_id,
            username=username,
            role=role
        )
        
        logger.info(f"Token refreshed successfully: username={username}, id={user_id}")
        
        return TokenRefreshResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Token refresh failed - unexpected error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to refresh token"
        )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user",
    description="Get information about the currently authenticated user."
)
async def get_me(current_user: UserInDB = Depends(get_current_user)) -> UserResponse:
    """
    Get current authenticated user information.
    
    Args:
        current_user: Current authenticated user from JWT token
    
    Returns:
        Current user information
    """
    logger.debug(f"User info requested: username={current_user.username}, id={current_user.id}")
    
    return UserResponse(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
        updated_at=current_user.updated_at
    )


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    summary="Logout user",
    description="Logout the current user. Note: JWT tokens are stateless, so client must discard tokens."
)
async def logout(current_user: UserInDB = Depends(get_current_user)) -> Dict[str, str]:
    """
    Logout current user.
    
    Note: Since JWT tokens are stateless, the server cannot invalidate them.
    The client must discard the tokens. In a production system, you might
    implement a token blacklist using Redis.
    
    Args:
        current_user: Current authenticated user
    
    Returns:
        Success message
    """
    logger.info(f"User logged out: username={current_user.username}, id={current_user.id}")
    
    return {
        "message": "Logout successful. Please discard your tokens.",
        "username": current_user.username
    }

