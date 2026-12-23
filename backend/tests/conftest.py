import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.server import app

from backend.model import User
from backend.server import password_hasher

@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    Base.metadata.create_all(bind=test_engine)

    db = TestingSessionLocal()
    db.add_all([
        User(
            username="test_doctor",
            password=password_hasher.hash("test_password"),
            role="doctor",
            display_name="Test Doctor",
        ),
        User(
            username="test_reception",
            password=password_hasher.hash("test_password"),
            role="reception",
            display_name="Test Reception",
        ),
        User(
            username="test_pharmacy",
            password=password_hasher.hash("test_password"),
            role="pharmacy",
            display_name="Test Pharmacy",
        ),
        User(
            username="test_lab",
            password=password_hasher.hash("test_password"),
            role="lab",
            display_name="Test Lab",
        ),
    ])
    db.commit()
    db.close()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    test_client = TestClient(app)

    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()
