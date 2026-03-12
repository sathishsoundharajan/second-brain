import os
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

import sys
backend_path = Path(__file__).parent.parent
sys.path.append(str(backend_path))

from main import app
from config import settings
from database import reset_connection, init_db

@pytest.fixture(autouse=True)
def test_db():
    """Sets up a temporary database for each test."""
    temp_db = Path("data/test_brain.db")
    temp_db.parent.mkdir(parents=True, exist_ok=True)
    
    # Save original path
    original_path = settings.DATABASE_PATH
    original_secret = settings.API_SECRET
    
    settings.DATABASE_PATH = str(temp_db)
    settings.API_SECRET = ""
    
    # Reset connection and init DB
    reset_connection()
    init_db()
    
    yield
    
    # Teardown
    reset_connection()
    if temp_db.exists():
        temp_db.unlink()
    
    # Restore original path/secret
    settings.DATABASE_PATH = original_path
    settings.API_SECRET = original_secret

@pytest.fixture
def client():
    """Returns a FastAPI test client."""
    with TestClient(app) as c:
        yield c
