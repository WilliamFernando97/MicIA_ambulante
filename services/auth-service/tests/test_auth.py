"""
Unit tests for Auth Service authentication endpoints.
"""

import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta

from app.models.user import UserRole
from app.services.jwt_service import decode_token, TokenExpiredError, TokenInvalidError
from app.services.auth_service import get_user_by_username


class TestUserRegistration:
    """Tests for user registration endpoint."""
    
    def test_user_registration_success(self, test_client: TestClient):
        """Test successful user registration."""
        response = test_client.post(
            "/api/auth/register",
            json={
                "username": "newuser",
                "email": "newuser@test.com",
                "password": "SecurePass123!",
                "full_name": "New User",
                "role": "operator"
            }
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["username"] == "newuser"
        assert data["email"] == "newuser@test.com"
        assert data["full_name"] == "New User"
        assert data["role"] == "operator"
        assert data["is_active"] is True
        assert "password" not in data
        assert "password_hash" not in data
    
    def test_user_registration_duplicate_username(self, test_client: TestClient):
        """Test registration with duplicate username."""
        # Register first user
        test_client.post(
            "/api/auth/register",
            json={
                "username": "duplicate",
                "email": "user1@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        # Try to register with same username
        response = test_client.post(
            "/api/auth/register",
            json={
                "username": "duplicate",
                "email": "user2@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"].lower()
    
    def test_user_registration_duplicate_email(self, test_client: TestClient):
        """Test registration with duplicate email."""
        # Register first user
        test_client.post(
            "/api/auth/register",
            json={
                "username": "user1",
                "email": "duplicate@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        # Try to register with same email
        response = test_client.post(
            "/api/auth/register",
            json={
                "username": "user2",
                "email": "duplicate@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"].lower()
    
    def test_user_registration_weak_password(self, test_client: TestClient):
        """Test registration with weak password."""
        response = test_client.post(
            "/api/auth/register",
            json={
                "username": "weakpass",
                "email": "weakpass@test.com",
                "password": "weak",
                "role": "operator"
            }
        )
        
        assert response.status_code == 400
    
    def test_user_registration_invalid_email(self, test_client: TestClient):
        """Test registration with invalid email."""
        response = test_client.post(
            "/api/auth/register",
            json={
                "username": "invalidemail",
                "email": "not-an-email",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        assert response.status_code == 400


class TestLogin:
    """Tests for user login endpoint."""
    
    def test_login_success(self, test_client: TestClient):
        """Test successful login."""
        # Register user
        test_client.post(
            "/api/auth/register",
            json={
                "username": "loginuser",
                "email": "loginuser@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        # Login
        response = test_client.post(
            "/api/auth/login",
            json={
                "username": "loginuser",
                "password": "SecurePass123!"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data
        assert "user" in data
        assert data["user"]["username"] == "loginuser"
    
    def test_login_with_email(self, test_client: TestClient):
        """Test login with email instead of username."""
        # Register user
        test_client.post(
            "/api/auth/register",
            json={
                "username": "emaillogin",
                "email": "emaillogin@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        # Login with email
        response = test_client.post(
            "/api/auth/login",
            json={
                "username": "emaillogin@test.com",
                "password": "SecurePass123!"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["user"]["username"] == "emaillogin"
    
    def test_login_invalid_credentials(self, test_client: TestClient):
        """Test login with invalid credentials."""
        # Register user
        test_client.post(
            "/api/auth/register",
            json={
                "username": "validuser",
                "email": "validuser@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        # Try login with wrong password
        response = test_client.post(
            "/api/auth/login",
            json={
                "username": "validuser",
                "password": "WrongPassword123!"
            }
        )
        
        assert response.status_code == 401
        assert "invalid" in response.json()["detail"].lower()
    
    def test_login_nonexistent_user(self, test_client: TestClient):
        """Test login with nonexistent user."""
        response = test_client.post(
            "/api/auth/login",
            json={
                "username": "nonexistent",
                "password": "SecurePass123!"
            }
        )
        
        assert response.status_code == 401


class TestJWTGeneration:
    """Tests for JWT token generation and validation."""
    
    def test_jwt_generation(self, test_client: TestClient):
        """Test JWT token generation."""
        # Register and login
        test_client.post(
            "/api/auth/register",
            json={
                "username": "jwtuser",
                "email": "jwtuser@test.com",
                "password": "SecurePass123!",
                "role": "analyst"
            }
        )
        
        response = test_client.post(
            "/api/auth/login",
            json={
                "username": "jwtuser",
                "password": "SecurePass123!"
            }
        )
        
        data = response.json()
        access_token = data["access_token"]
        
        # Decode and validate token
        payload = decode_token(access_token)
        assert payload["username"] == "jwtuser"
        assert payload["role"] == "analyst"
        assert payload["type"] == "access"
        assert "sub" in payload
        assert "exp" in payload
        assert "iat" in payload
    
    def test_jwt_contains_user_info(self, test_client: TestClient):
        """Test JWT token contains correct user information."""
        # Register and login
        test_client.post(
            "/api/auth/register",
            json={
                "username": "tokenuser",
                "email": "tokenuser@test.com",
                "password": "SecurePass123!",
                "role": "admin"
            }
        )
        
        response = test_client.post(
            "/api/auth/login",
            json={
                "username": "tokenuser",
                "password": "SecurePass123!"
            }
        )
        
        data = response.json()
        payload = decode_token(data["access_token"])
        
        # Verify user info in token
        user = get_user_by_username("tokenuser")
        assert payload["sub"] == str(user.id)
        assert payload["username"] == user.username
        assert payload["role"] == user.role


class TestTokenRefresh:
    """Tests for token refresh endpoint."""
    
    def test_token_refresh_success(self, test_client: TestClient):
        """Test successful token refresh."""
        # Register and login
        test_client.post(
            "/api/auth/register",
            json={
                "username": "refreshuser",
                "email": "refreshuser@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        login_response = test_client.post(
            "/api/auth/login",
            json={
                "username": "refreshuser",
                "password": "SecurePass123!"
            }
        )
        
        refresh_token = login_response.json()["refresh_token"]
        
        # Refresh token
        response = test_client.post(
            "/api/auth/refresh",
            json={"refresh_token": refresh_token}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data
    
    def test_token_refresh_invalid_token(self, test_client: TestClient):
        """Test token refresh with invalid token."""
        response = test_client.post(
            "/api/auth/refresh",
            json={"refresh_token": "invalid.token.here"}
        )
        
        assert response.status_code == 401
    
    def test_token_refresh_with_access_token(self, test_client: TestClient):
        """Test token refresh with access token (should fail)."""
        # Register and login
        test_client.post(
            "/api/auth/register",
            json={
                "username": "wrongtoken",
                "email": "wrongtoken@test.com",
                "password": "SecurePass123!",
                "role": "operator"
            }
        )
        
        login_response = test_client.post(
            "/api/auth/login",
            json={
                "username": "wrongtoken",
                "password": "SecurePass123!"
            }
        )
        
        access_token = login_response.json()["access_token"]
        
        # Try to refresh with access token
        response = test_client.post(
            "/api/auth/refresh",
            json={"refresh_token": access_token}
        )
        
        assert response.status_code == 401


class TestGetCurrentUser:
    """Tests for get current user endpoint."""
    
    def test_get_current_user_success(self, test_client: TestClient, operator_token: str):
        """Test getting current user information."""
        response = test_client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {operator_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "operator_test"
        assert data["role"] == "operator"
        assert "password" not in data
        assert "password_hash" not in data
    
    def test_get_current_user_no_token(self, test_client: TestClient):
        """Test getting current user without token."""
        response = test_client.get("/api/auth/me")
        
        assert response.status_code == 403
    
    def test_get_current_user_invalid_token(self, test_client: TestClient):
        """Test getting current user with invalid token."""
        response = test_client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer invalid.token.here"}
        )
        
        assert response.status_code == 401


class TestRBACPermissions:
    """Tests for role-based access control."""
    
    def test_operator_role(self, test_client: TestClient, operator_token: str):
        """Test operator role permissions."""
        response = test_client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {operator_token}"}
        )
        
        assert response.status_code == 200
        assert response.json()["role"] == "operator"
    
    def test_analyst_role(self, test_client: TestClient, analyst_token: str):
        """Test analyst role permissions."""
        response = test_client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {analyst_token}"}
        )
        
        assert response.status_code == 200
        assert response.json()["role"] == "analyst"
    
    def test_admin_role(self, test_client: TestClient, admin_token: str):
        """Test admin role permissions."""
        response = test_client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        assert response.json()["role"] == "admin"
    
    def test_role_hierarchy(self):
        """Test role hierarchy (admin > analyst > operator)."""
        from app.services.auth_service import check_user_permission
        
        # Admin can do everything
        assert check_user_permission("admin", "operator") is True
        assert check_user_permission("admin", "analyst") is True
        assert check_user_permission("admin", "admin") is True
        
        # Analyst can do analyst and operator tasks
        assert check_user_permission("analyst", "operator") is True
        assert check_user_permission("analyst", "analyst") is True
        assert check_user_permission("analyst", "admin") is False
        
        # Operator can only do operator tasks
        assert check_user_permission("operator", "operator") is True
        assert check_user_permission("operator", "analyst") is False
        assert check_user_permission("operator", "admin") is False


class TestLogout:
    """Tests for logout endpoint."""
    
    def test_logout_success(self, test_client: TestClient, operator_token: str):
        """Test successful logout."""
        response = test_client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {operator_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "username" in data
    
    def test_logout_no_token(self, test_client: TestClient):
        """Test logout without token."""
        response = test_client.post("/api/auth/logout")
        
        assert response.status_code == 403


class TestHealthCheck:
    """Tests for health check endpoint."""
    
    def test_health_check(self, test_client: TestClient):
        """Test health check endpoint."""
        response = test_client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "auth-service"
        assert "version" in data
        assert "checks" in data
        assert "database" in data["checks"]

