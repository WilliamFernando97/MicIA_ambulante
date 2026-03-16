"""
JWT token service for authentication.
Handles creation, verification, and decoding of JWT tokens.
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
import logging

from ..config import settings
from ..models.token import TokenPayload

logger = logging.getLogger(__name__)


class TokenError(Exception):
    """Base exception for token-related errors."""
    pass


class TokenExpiredError(TokenError):
    """Exception raised when token has expired."""
    pass


class TokenInvalidError(TokenError):
    """Exception raised when token is invalid."""
    pass


def create_access_token(
    user_id: int,
    username: str,
    role: str,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT access token.
    
    Args:
        user_id: User ID
        username: Username
        role: User role (operator, analyst, admin)
        expires_delta: Optional custom expiration time
    
    Returns:
        Encoded JWT token string
    
    Raises:
        TokenError: If token creation fails
    """
    try:
        if expires_delta is None:
            expires_delta = timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
        
        now = datetime.utcnow()
        expire = now + expires_delta
        
        payload = {
            "sub": str(user_id),
            "username": username,
            "role": role,
            "exp": expire,
            "iat": now,
            "type": "access"
        }
        
        encoded_jwt = jwt.encode(
            payload,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        
        logger.info(f"Access token created for user: {username} (ID: {user_id})")
        return encoded_jwt
    
    except Exception as e:
        logger.error(f"Failed to create access token: {e}")
        raise TokenError(f"Failed to create access token: {e}")


def create_refresh_token(
    user_id: int,
    username: str,
    role: str,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT refresh token.
    
    Args:
        user_id: User ID
        username: Username
        role: User role
        expires_delta: Optional custom expiration time
    
    Returns:
        Encoded JWT refresh token string
    
    Raises:
        TokenError: If token creation fails
    """
    try:
        if expires_delta is None:
            expires_delta = timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
        
        now = datetime.utcnow()
        expire = now + expires_delta
        
        payload = {
            "sub": str(user_id),
            "username": username,
            "role": role,
            "exp": expire,
            "iat": now,
            "type": "refresh"
        }
        
        encoded_jwt = jwt.encode(
            payload,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        
        logger.info(f"Refresh token created for user: {username} (ID: {user_id})")
        return encoded_jwt
    
    except Exception as e:
        logger.error(f"Failed to create refresh token: {e}")
        raise TokenError(f"Failed to create refresh token: {e}")


def verify_token(token: str, token_type: str = "access") -> bool:
    """
    Verify if a token is valid and not expired.
    
    Args:
        token: JWT token string
        token_type: Expected token type ("access" or "refresh")
    
    Returns:
        True if token is valid, False otherwise
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
        
        # Check token type
        if payload.get("type") != token_type:
            logger.warning(f"Token type mismatch. Expected: {token_type}, Got: {payload.get('type')}")
            return False
        
        # Check expiration
        exp = payload.get("exp")
        if exp is None:
            logger.warning("Token missing expiration claim")
            return False
        
        if datetime.utcnow() > datetime.fromtimestamp(exp):
            logger.warning("Token has expired")
            return False
        
        return True
    
    except JWTError as e:
        logger.warning(f"Token verification failed: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error during token verification: {e}")
        return False


def decode_token(token: str) -> Dict[str, Any]:
    """
    Decode and validate a JWT token.
    
    Args:
        token: JWT token string
    
    Returns:
        Decoded token payload as dictionary
    
    Raises:
        TokenExpiredError: If token has expired
        TokenInvalidError: If token is invalid
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
        
        # Validate required fields
        required_fields = ["sub", "username", "role", "exp", "iat", "type"]
        for field in required_fields:
            if field not in payload:
                raise TokenInvalidError(f"Token missing required field: {field}")
        
        # Check expiration
        exp = payload.get("exp")
        if datetime.utcnow() > datetime.fromtimestamp(exp):
            raise TokenExpiredError("Token has expired")
        
        logger.debug(f"Token decoded successfully for user: {payload.get('username')}")
        return payload
    
    except jwt.ExpiredSignatureError:
        logger.warning("Token has expired")
        raise TokenExpiredError("Token has expired")
    
    except JWTError as e:
        logger.warning(f"Invalid token: {e}")
        raise TokenInvalidError(f"Invalid token: {e}")
    
    except Exception as e:
        logger.error(f"Unexpected error during token decoding: {e}")
        raise TokenInvalidError(f"Failed to decode token: {e}")


def get_token_payload(token: str) -> TokenPayload:
    """
    Decode token and return as TokenPayload model.
    
    Args:
        token: JWT token string
    
    Returns:
        TokenPayload model instance
    
    Raises:
        TokenExpiredError: If token has expired
        TokenInvalidError: If token is invalid
    """
    try:
        payload = decode_token(token)
        
        return TokenPayload(
            sub=payload["sub"],
            username=payload["username"],
            role=payload["role"],
            exp=datetime.fromtimestamp(payload["exp"]),
            iat=datetime.fromtimestamp(payload["iat"]),
            type=payload["type"]
        )
    
    except (TokenExpiredError, TokenInvalidError):
        raise
    except Exception as e:
        logger.error(f"Failed to create TokenPayload: {e}")
        raise TokenInvalidError(f"Failed to parse token payload: {e}")

