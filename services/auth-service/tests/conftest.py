"""
Pytest configuration and fixtures for Auth Service tests.
"""

import pytest
from fastapi.testclient import TestClient
from typing import Generator, Dict, Any
import psycopg2
from psycopg2 import pool
import os

from app.main import app
from app.config import settings
from app.database import db
from app.services.jwt_service import create_access_token, create_refresh_token
from app.services.auth_service import create_user, hash_password
from app.models.user import UserCreate, UserRole


# Test database configuration
TEST_DB_NAME = "vllm_graphquery_test"


@pytest.fixture(scope="session")
def test_database():
    """
    Create a test database for the entire test session.
    """
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
    
    # Connect to default postgres database to create test database
    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        database="postgres",
        user="postgres",
        password="changeme_postgres_password"
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    
    # Create test database
    try:
        cur.execute("DROP DATABASE IF EXISTS vllm_graphquery_test")
        cur.execute("CREATE DATABASE vllm_graphquery_test")
    except Exception as e:
        print(f"Database setup error: {e}")
    finally:
        cur.close()
        conn.close()
    
    yield
    
    # Cleanup after tests
    # Note: In production, you might want to drop the test database


@pytest.fixture
def test_client():
    """
    Create a test client for the FastAPI application.
    """
    from app.main import app
    
    with TestClient(app) as client:
        yield client


@pytest.fixture
def test_user_data() -> Dict[str, Any]:
    """
    Fixture providing test user data.
    """
    return {
        "username": "testuser",
        "email": "test@example.com",
        "password": "TestPassword123!",
        "full_name": "Test User",
        "role": "operator"
    }


@pytest.fixture
def test_admin_user() -> Dict[str, Any]:
    """
    Fixture for test admin user data.
    """
    return {
        "username": "admin_test",
        "email": "admin@test.com",
        "password": "AdminPass123!",
        "full_name": "Admin User",
        "role": "admin"
    }


@pytest.fixture
def test_analyst_user() -> Dict[str, Any]:
    """
    Fixture for test analyst user data.
    """
    return {
        "username": "analyst_test",
        "email": "analyst@test.com",
        "password": "AnalystPass123!",
        "full_name": "Test Analyst",
        "role": "analyst"
    }


@pytest.fixture
def test_operator_user() -> Dict[str, Any]:
    """
    Fixture for test operator user data.
    """
    return {
        "username": "operator_test",
        "email": "operator@test.com",
        "password": "OperatorPass123!",
        "full_name": "Test Operator",
        "role": "operator"
    }


@pytest.fixture
def auth_headers(test_client: TestClient) -> Dict[str, str]:
    """
    Fixture to get authentication headers with valid JWT token.
    """
    # Register and login a test user
    register_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password": "TestPass123!",
        "role": "operator"
    }
    
    # Register user
    response = test_client.post("/api/auth/register", json=register_data)
    
    # Login to get token
    login_data = {
        "username": "testuser",
        "password": "TestPassword123!"
    }
    response = test_client.post("/api/auth/login", json=login_data)
    token = response.json()["access_token"]
    
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_user_data():
    """
    Fixture for test user data.
    """
    return {
        "username": "testuser",
        "email": "test@example.com",
        "password": "TestPassword123!",
        "full_name": "Test User",
        "role": "operator"
    }


@pytest.fixture
def test_admin_user():
    """
    Fixture for test admin user credentials.
    """
    return {
        "username": "admin",
        "password": "AdminPass123!"
    }


@pytest.fixture
def test_operator_user():
    """
    Fixture for test operator user credentials.
    """
    return {
        "username": "operator_test",
        "email": "operator@test.com",
        "password": "TestPass123!",
        "role": "operator"
    }


@pytest.fixture
def test_analyst_user():
    """
    Fixture for test analyst user.
    """
    return {
        "username": "analyst_test",
        "email": "analyst@test.com",
        "password": "TestPassword123!",
        "full_name": "Test Analyst",
        "role": "analyst"
    }


@pytest.fixture
def test_admin_user():
    """
    Fixture for test admin user.
    """
    return {
        "username": "admin_test",
        "email": "admin@test.com",
        "password": "AdminPass123!",
        "full_name": "Admin User",
        "role": "admin"
    }


@pytest.fixture
def auth_headers(test_client: TestClient) -> Dict[str, str]:
    """
    Fixture to get authentication headers with valid JWT token.
    """
    # Register and login a test user
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password": "TestPass123!",
        "role": "operator"
    }
    
    # Register user
    response = test_client.post("/api/auth/register", json=user_data)
    
    # Login to get token
    login_response = test_client.post(
        "/api/auth/login",
        json={"username": user_data["username"], "password": user_data["password"]}
    )
    
    token_data = login_response.json()
    access_token = token_data["access_token"]
    
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture
def admin_token(test_client: TestClient, test_db: Database) -> str:
    """
    Create admin user and return access token.
    """
    # Create admin user
    admin_data = UserCreate(
        username="admin_test",
        email="admin@test.com",
        password="AdminPass123!",
        full_name="Admin User",
        role=UserRole.ADMIN
    )
    
    create_user(admin_data)
    
    # Login and get token
    response = test_client.post(
        "/api/auth/login",
        json={
            "username": "admin_test",
            "password": "AdminPass123!"
        }
    )
    
    return response.json()["access_token"]


@pytest.fixture
def analyst_token(test_client: TestClient, test_db: Database) -> str:
    """
    Create analyst user and return access token.
    """
    # Create analyst user
    analyst_data = UserCreate(
        username="analyst_test",
        email="analyst@test.com",
        password="AnalystPass123!",
        full_name="Analyst User",
        role=UserRole.ANALYST
    )
    
    create_user(analyst_data)
    
    # Login and get token
    response = test_client.post(
        "/api/auth/login",
        json={
            "username": "analyst_test",
            "password": "AnalystPass123!"
        }
    )
    
    return response.json()["access_token"]


@pytest.fixture
def operator_token(test_client: TestClient, test_db: Database) -> str:
    """
    Create operator user and return access token.
    """
    # Create operator user
    operator_data = UserCreate(
        username="operator_test",
        email="operator@test.com",
        password="OperatorPass123!",
        full_name="Operator User",
        role=UserRole.OPERATOR
    )
    
    create_user(operator_data)
    
    # Login and get token
    response = test_client.post(
        "/api/auth/login",
        json={
            "username": "operator_test",
            "password": "OperatorPass123!"
        }
    )
    
    return response.json()["access_token"]

