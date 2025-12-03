from flask import (
    Flask,
    render_template,
    redirect,
    url_for,
    request,
    session,
    flash,
)
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from models import db, User, Book, Borrow


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    with app.app_context():
        db.create_all()
        seed_admin_and_books()

    return app


def seed_admin_and_books():
    """Анхны админ болон хэдэн номыг үүсгэнэ (байхгүй бол)."""
    if not User.query.filter_by(email="admin@library.com").first():
        admin = User(
            email="admin@library.com",
            password_hash=generate_password_hash("admin123"),
            is_admin=True,
        )
        db.session.add(admin)

    if Book.query.count() == 0:
        sample_books = [
            Book(
                title="Clean Code",
                author="Robert C. Martin",
                description="A handbook of agile software craftsmanship.",
            ),
            Book(
                title="Design Patterns",
                author="Erich Gamma",
                description="Elements of reusable object-oriented software.",
            ),
            Book(
                title="Python Crash Course",
                author="Eric Matthes",
                description="A hands-on, project-based introduction to programming.",
            ),
        ]
        db.session.add_all(sample_books)

    db.session.commit()


app = create_app()


# ---------- Helper functions ----------

def current_user():
    if "user_id" in session:
        return User.query.get(session["user_id"])
    return None


def login_required(func):
    from functools import wraps

    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Энэ хэсэг рүү орохын тулд логин хийнэ үү.", "warning")
            return redirect(url_for("login"))
        return func(*args, **kwargs)

    return wrapper


def admin_required(func):
    from functools import wraps

    @wraps(func)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or not user.is_admin:
            flash("Админ эрх шаардлагатай.", "danger")
            return redirect(url_for("index"))
        return func(*args, **kwargs)

    return wrapper


# ---------- Routes ----------

@app.route("/")
def index():
    books = Book.query.limit(5).all()
    return render_template("index.html", books=books, user=current_user())


# --- Auth ---

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        confirm = request.form.get("confirm", "").strip()

        if not email or not password:
            flash("Email ба нууц үг хоосон байж болохгүй!", "danger")
            return render_template("register.html")

        if password != confirm:
            flash("Нууц үг таарахгүй байна!", "danger")
            return render_template("register.html")

        existing = User.query.filter_by(email=email).first()
        if existing:
            flash("Ийм email бүртгэлтэй байна!", "danger")
            return render_template("register.html")

        user = User(
            email=email,
            password_hash=generate_password_hash(password),
            is_admin=False,
        )
        db.session.add(user)
        db.session.commit()

        flash("Амжилттай бүртгэгдлээ! Одоо нэвтэрнэ үү.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session["user_id"] = user.id
            flash("Амжилттай нэвтэрлээ!", "success")
            return redirect(url_for("index"))
        else:
            flash("Email эсвэл нууц үг буруу байна!", "danger")
            return render_template("login.html")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Амжилттай гарлаа.", "info")
    return redirect(url_for("index"))


# --- Books / Search ---

@app.route("/books")
def books():
    query = request.args.get("q", "").strip()
    if query:
        books = Book.query.filter(
            (Book.title.ilike(f"%{query}%")) | (Book.author.ilike(f"%{query}%"))
        ).all()
    else:
        books = Book.query.all()
    return render_template("books.html", books=books, query=query, user=current_user())


@app.route("/books/<int:book_id>")
def book_detail(book_id):
    book = Book.query.get_or_404(book_id)
    return render_template("book_detail.html", book=book, user=current_user())


# --- Borrow ---

@app.route("/borrow/<int:book_id>", methods=["POST"])
@login_required
def borrow(book_id):
    user = current_user()
    book = Book.query.get_or_404(book_id)

    if not book.available:
        flash("Энэ ном түрээслэгдсэн байна.", "warning")
        return redirect(url_for("book_detail", book_id=book.id))

    borrow = Borrow(user_id=user.id, book_id=book.id)
    book.available = False
    db.session.add(borrow)
    db.session.commit()

    flash("Ном амжилттай захиаллаа!", "success")
    return redirect(url_for("book_detail", book_id=book.id))


@app.route("/my-borrows")
@login_required
def my_borrows():
    user = current_user()
    borrows = Borrow.query.filter_by(user_id=user.id).all()
    return render_template("books.html", borrows=borrows, user=user)


# --- Admin: Manage books ---

@app.route("/admin/books")
@admin_required
def admin_books():
    books = Book.query.all()
    return render_template("admin_books.html", books=books, user=current_user())


@app.route("/admin/books/new", methods=["GET", "POST"])
@admin_required
def admin_book_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        description = request.form.get("description", "").strip()

        if not title or not author:
            flash("Гарчиг болон зохиогч заавал байна!", "danger")
            return render_template("admin_book_form.html", book=None)

        book = Book(title=title, author=author, description=description)
        db.session.add(book)
        db.session.commit()
        flash("Ном амжилттай нэмэгдлээ!", "success")
        return redirect(url_for("admin_books"))

    return render_template("admin_book_form.html", book=None, user=current_user())


@app.route("/admin/books/<int:book_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_book_edit(book_id):
    book = Book.query.get_or_404(book_id)
    if request.method == "POST":
        book.title = request.form.get("title", "").strip()
        book.author = request.form.get("author", "").strip()
        book.description = request.form.get("description", "").strip()
        available = request.form.get("available") == "on"
        book.available = available

        db.session.commit()
        flash("Ном амжилттай шинэчлэгдлээ!", "success")
        return redirect(url_for("admin_books"))

    return render_template("admin_book_form.html", book=book, user=current_user())


@app.route("/admin/books/<int:book_id>/delete", methods=["POST"])
@admin_required
def admin_book_delete(book_id):
    book = Book.query.get_or_404(book_id)

    if book.borrows:
        flash("Энэ ном дээр захиалга байгаа тул устгах боломжгүй!", "danger")
        return redirect(url_for("admin_books"))

    db.session.delete(book)
    db.session.commit()
    flash("Ном устгагдлаа.", "info")
    return redirect(url_for("admin_books"))


if __name__ == "__main__":
    app.run(debug=True)
