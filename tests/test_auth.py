import pytest
from app import app, db, User
from werkzeug.security import check_password_hash

@pytest.fixture
def app_instance(tmp_path):
    # Use the global app, not create_app()
    app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI="sqlite:///" + str(tmp_path / "test.db"),
        SECRET_KEY="test-key",
    )

    with app.app_context():
        db.drop_all()
        db.create_all()

    yield app


@pytest.fixture
def client(app_instance):
    return app_instance.test_client()


def text(response):
    """Convert response.data (bytes) to string."""
    return response.data.decode("utf-8")


def test_register_and_login(client, app_instance):
    # Register
    response = client.post(
        "/register",
        data={
            "email": "user@test.com",
            "password": "123456",
            "confirm": "123456",
        },
        follow_redirects=True,
    )
    assert "Амжилттай бүртгэгдлээ" in text(response)

    # Check user exists
    with app_instance.app_context():
        user = User.query.filter_by(email="user@test.com").first()
        assert user is not None
        assert check_password_hash(user.password_hash, "123456")

    # Login
    response = client.post(
        "/login",
        data={"email": "user@test.com", "password": "123456"},
        follow_redirects=True,
    )
    assert "Амжилттай нэвтэрлээ" in text(response)

    # Logout
    response = client.get("/logout", follow_redirects=True)
    assert "Амжилттай гарлаа" in text(response)
