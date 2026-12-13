from flask import Flask, render_template, request, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

app = Flask(__name__)
app.config.from_object("project.config.Config")
db = SQLAlchemy(app)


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


@app.route("/static/<path:filename>")
def staticfiles(filename):
    return send_from_directory(app.config["STATIC_FOLDER"], filename)
