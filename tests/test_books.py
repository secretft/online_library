import pytest
from app import app, db, Book, User
from werkzeug.security import generate_password_hash


@pytest.fixture
def app_instance(tmp_path):
    # Use the global app
    app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI="sqlite:///" + str(tmp_path / "test.db"),
        SECRET_KEY="test-key",
    )

    with app.app_context():
        db.drop_all()
        db.create_all()

        # Seed user and book
        user = User(
            email="user@test.com",
            password_hash=generate_password_hash("123456"),
            is_admin=False,
        )
        book = Book(title="Test Book", author="Author", description="Desc")
        db.session.add(user)
        db.session.add(book)
        db.session.commit()

    yield app


@pytest.fixture
def client(app_instance):
    return app_instance.test_client()


def text(response):
    return response.data.decode("utf-8")


def login(client):
    client.post(
        "/login",
        data={"email": "user@test.com", "password": "123456"},
        follow_redirects=True,
    )


def test_search_books(client, app_instance):
    response = client.get("/books?q=Test")
    assert response.status_code == 200
    assert "Test Book" in text(response)


def test_borrow_book(client, app_instance):
    login(client)

    response = client.post("/borrow/1", follow_redirects=True)
    assert response.status_code == 200
    assert "Ном амжилттай" in text(response)

    with app_instance.app_context():
        book = Book.query.get(1)
        assert book is not None
        assert book.available is False
