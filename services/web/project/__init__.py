import re
from flask import Flask, render_template, request, send_from_directory, redirect, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from markupsafe import Markup, escape

app = Flask(__name__)
app.config.from_object("project.config.Config")
db = SQLAlchemy(app)

# ROUTE /


@app.route("/")
def root():
    page = max(request.args.get("page", 1, type=int), 1)
    tweets = db.session.execute(text("""
        SELECT users.screen_name, tweets.created_at, tweets.text
        FROM tweets
        JOIN users USING (id_users)
        ORDER BY tweets.created_at DESC, tweets.id_tweets DESC
        LIMIT 20 OFFSET :offset
    """), {"offset": (page - 1) * 20}).fetchall()
    return render_template("root.html", tweets=tweets, page=page)

# ROUTE /create_account


@app.route("/create_account", methods=["GET", "POST"])
def create_account():
    if request.method == "GET":
        return render_template("create_account.html")

    username = request.form["username"]
    password = request.form["password"]
    if not username or not password:
        return render_template("create_account.html", error="Username and password are required.")
    if password != request.form["password2"]:
        return render_template("create_account.html", error="Passwords do not match.")

    try:
        id_users = db.session.execute(text("""
            INSERT INTO users (screen_name) VALUES (:username) RETURNING id_users
        """), {"username": username}).scalar()
        db.session.execute(text("""
            INSERT INTO credentials (id_users, username, password)
            VALUES (:id_users, :username, :password)
        """), {"id_users": id_users, "username": username,
               "password": generate_password_hash(password)})
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return render_template("create_account.html", error="That username is already taken.")

    return redirect("/login")

# ROUTE /login


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    row = db.session.execute(text("""
        SELECT id_users, password FROM credentials WHERE username = :username
    """), {"username": request.form["username"]}).first()

    if row is None or not check_password_hash(row.password, request.form["password"]):
        return render_template("login.html", error="Incorrect username or password.")

    session["id_users"] = row.id_users
    session["username"] = request.form["username"]
    return redirect("/")

# ROUTE /logout


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ROUTE /create_message


@app.route("/create_message", methods=["GET", "POST"])
def create_message():
    if "id_users" not in session:
        return redirect("/login")
    if request.method == "GET":
        return render_template("create_message.html")

    message = request.form["message"].strip()
    if not message:
        return render_template("create_message.html", error="Message can't be empty.")

    db.session.execute(text("""
        INSERT INTO tweets (id_users, created_at, text)
        VALUES (:id_users, now(), :text)
    """), {"id_users": session["id_users"], "text": message})
    db.session.commit()
    return redirect("/")

# ROUTE /search


def highlight(s):
    return Markup(str(escape(s)).replace("[[[", "<mark>").replace("]]]", "</mark>"))


@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    page = max(request.args.get("page", 1, type=int), 1)
    if not q:
        return render_template("search.html", q=q, tweets=[], page=page)

    rows = db.session.execute(text("""
        SELECT users.screen_name, tweets.created_at,
               ts_headline('english', tweets.text, plainto_tsquery('english', :q),
                           'StartSel=[[[, StopSel=]]], HighlightAll=true') AS text
        FROM tweets
        JOIN users USING (id_users)
        WHERE to_tsvector('english', tweets.text) @@ plainto_tsquery('english', :q)
        ORDER BY to_tsvector('english', tweets.text) <=> plainto_tsquery('english', :q)
        LIMIT 20 OFFSET :offset
    """), {"q": q, "offset": (page - 1) * 20}).fetchall()

    tweets = [{"screen_name": r.screen_name, "created_at": r.created_at,
               "text": highlight(r.text)} for r in rows]
    words = re.findall(r"\w+", q.lower())
    corrected = []
    for w in words:
        row = db.session.execute(text("""
            SELECT word FROM (
                SELECT word, ndoc, word <-> :w AS dist
                FROM words ORDER BY word <-> :w LIMIT 10
            ) AS candidates
            WHERE dist < 0.7
            ORDER BY dist = 0 DESC, ndoc DESC
            LIMIT 1
        """), {"w": w}).first()
        corrected.append(row.word if row else w)
    suggestion = " ".join(corrected) if corrected != words else None
    return render_template("search.html", q=q, tweets=tweets, page=page, suggestion=suggestion)


@app.route("/static/<path:filename>")
def staticfiles(filename):
    return send_from_directory(app.config["STATIC_FOLDER"], filename)
