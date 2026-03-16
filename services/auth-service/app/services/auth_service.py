"""
Authentication service for user management and authentication.
Handles password hashing, user creation, and authentication.
"""

from typing import Optional, Dict, Any
from passlib.context import CryptContext
import logging

from ..database import get_db
from ..models.user import UserCreate, UserInDB, UserRole

logger = logging.getLogger(__name__)

# Password hashing context with bcrypt (cost factor 12)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)


class AuthenticationError(Exception):
    """Base exception for authentication errors."""
    pass


class UserNotFoundError(AuthenticationError):
    """Exception raised when user is not found."""
    pass


class UserAlreadyExistsError(AuthenticationError):
    """Exception raised when user already exists."""
    pass


class InvalidCredentialsError(AuthenticationError):
    """Exception raised when credentials are invalid."""
    pass


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt with cost factor 12.
    
    Args:
        password: Plain text password
    
    Returns:
        Hashed password string
    """
    try:
        hashed = pwd_context.hash(password)
        logger.debug("Password hashed successfully")
        return hashed
    except Exception as e:
        logger.error(f"Failed to hash password: {e}")
        raise AuthenticationError(f"Failed to hash password: {e}")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against its hash.
    
    Args:
        plain_password: Plain text password
        hashed_password: Hashed password from database
    
    Returns:
        True if password matches, False otherwise
    """
    try:
        result = pwd_context.verify(plain_password, hashed_password)
        logger.debug(f"Password verification result: {result}")
        return result
    except Exception as e:
        logger.error(f"Password verification error: {e}")
        return False


def get_user_by_username(username: str) -> Optional[UserInDB]:
    """
    Retrieve user by username from database.
    
    Args:
        username: Username to search for
    
    Returns:
        UserInDB model if found, None otherwise
    """
    try:
        db = get_db()
        query = """
            SELECT id, username, email, password_hash, full_name, role, 
                   is_active, created_at, updated_at
            FROM users
            WHERE username = %s
        """
        
        result = db.execute_query(query, (username.lower(),), fetch_one=True)
        
        if result:
            logger.debug(f"User found: {username}")
            return UserInDB(**dict(result))
        
        logger.debug(f"User not found: {username}")
        return None
    
    except Exception as e:
        logger.error(f"Error retrieving user by username: {e}")
        raise AuthenticationError(f"Failed to retrieve user: {e}")


def get_user_by_email(email: str) -> Optional[UserInDB]:
    """
    Retrieve user by email from database.
    
    Args:
        email: Email to search for
    
    Returns:
        UserInDB model if found, None otherwise
    """
    try:
        db = get_db()
        query = """
            SELECT id, username, email, password_hash, full_name, role, 
                   is_active, created_at, updated_at
            FROM users
            WHERE email = %s
        """
        
        result = db.execute_query(query, (email.lower(),), fetch_one=True)
        
        if result:
            logger.debug(f"User found by email: {email}")
            return UserInDB(**dict(result))
        
        logger.debug(f"User not found by email: {email}")
        return None
    
    except Exception as e:
        logger.error(f"Error retrieving user by email: {e}")
        raise AuthenticationError(f"Failed to retrieve user: {e}")


def get_user_by_id(user_id: int) -> Optional[UserInDB]:
    """
    Retrieve user by ID from database.
    
    Args:
        user_id: User ID to search for
    
    Returns:
        UserInDB model if found, None otherwise
    """
    try:
        db = get_db()
        query = """
            SELECT id, username, email, password_hash, full_name, role, 
                   is_active, created_at, updated_at
            FROM users
            WHERE id = %s
        """
        
        result = db.execute_query(query, (user_id,), fetch_one=True)
        
        if result:
            logger.debug(f"User found by ID: {user_id}")
            return UserInDB(**dict(result))
        
        logger.debug(f"User not found by ID: {user_id}")
        return None
    
    except Exception as e:
        logger.error(f"Error retrieving user by ID: {e}")
        raise AuthenticationError(f"Failed to retrieve user: {e}")


def create_user(user_data: UserCreate) -> UserInDB:
    """
    Create a new user in the database.
    
    Args:
        user_data: UserCreate model with user information
    
    Returns:
        UserInDB model of created user
    
    Raises:
        UserAlreadyExistsError: If username or email already exists
        AuthenticationError: If user creation fails
    """
    try:
        # Check if username already exists
        existing_user = get_user_by_username(user_data.username)
        if existing_user:
            logger.warning(f"Username already exists: {user_data.username}")
            raise UserAlreadyExistsError(f"Username '{user_data.username}' already exists")
        
        # Check if email already exists
        existing_email = get_user_by_email(user_data.email)
        if existing_email:
            logger.warning(f"Email already exists: {user_data.email}")
            raise UserAlreadyExistsError(f"Email '{user_data.email}' already exists")
        
        # Hash password
        password_hash = hash_password(user_data.password)
        
        # Insert user into database
        db = get_db()
        query = """
            INSERT INTO users (username, email, password_hash, full_name, role, is_active)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id, username, email, password_hash, full_name, role, 
                      is_active, created_at, updated_at
        """
        
        result = db.execute_query(
            query,
            (
                user_data.username.lower(),
                user_data.email.lower(),
                password_hash,
                user_data.full_name,
                user_data.role.value,
                True
            ),
            fetch_one=True
        )
        
        if result:
            logger.info(f"User created successfully: {user_data.username} (role: {user_data.role.value})")
            return UserInDB(**dict(result))
        
        raise AuthenticationError("Failed to create user: No result returned")
    
    except UserAlreadyExistsError:
        raise
    except Exception as e:
        logger.error(f"Error creating user: {e}")
        raise AuthenticationError(f"Failed to create user: {e}")


def authenticate_user(username: str, password: str) -> Optional[UserInDB]:
    """
    Authenticate a user with username and password.
    
    Args:
        username: Username or email
        password: Plain text password
    
    Returns:
        UserInDB model if authentication successful, None otherwise
    
    Raises:
        InvalidCredentialsError: If credentials are invalid
        AuthenticationError: If authentication process fails
    """
    try:
        # Try to find user by username first
        user = get_user_by_username(username)
        
        # If not found, try by email
        if not user:
            user = get_user_by_email(username)
        
        # User not found
        if not user:
            logger.warning(f"Authentication failed: User not found - {username}")
            raise InvalidCredentialsError("Invalid username or password")
        
        # Check if user is active
        if not user.is_active:
            logger.warning(f"Authentication failed: User inactive - {username}")
            raise InvalidCredentialsError("User account is inactive")
        
        # Verify password
        if not verify_password(password, user.password_hash):
            logger.warning(f"Authentication failed: Invalid password - {username}")
            raise InvalidCredentialsError("Invalid username or password")
        
        logger.info(f"User authenticated successfully: {user.username} (role: {user.role})")
        return user
    
    except InvalidCredentialsError:
        raise
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise AuthenticationError(f"Authentication failed: {e}")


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
    
    has_permission = user_level >= required_level
    
    logger.debug(
        f"Permission check: user_role={user_role} (level={user_level}), "
        f"required_role={required_role} (level={required_level}), "
        f"has_permission={has_permission}"
    )
    
    return has_permission

