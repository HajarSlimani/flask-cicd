"""Application Flask de gestion de taches avec stockage SQLite."""
import os
import sqlite3
from pathlib import Path

from flask import Flask, abort, g, jsonify, redirect, render_template, request, url_for

from validation import normalize_title


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=os.environ.get("DATABASE_PATH", str(Path(app.instance_path) / "tasks.sqlite3")),
    )
    if test_config:
        app.config.update(test_config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"], timeout=10)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    with app.app_context():
        db = get_db()
        db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
            )
        """)
        db.commit()

    @app.get("/")
    def index():
        tasks = get_db().execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()
        return render_template("index.html", tasks=tasks)

    @app.post("/tasks")
    def add_task():
        try:
            title = normalize_title(request.form.get("title", ""))
        except ValueError as error:
            abort(400, description=str(error))
        db = get_db()
        db.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
        db.commit()
        return redirect(url_for("index"), code=303)

    @app.post("/tasks/<int:task_id>/toggle")
    def toggle_task(task_id):
        db = get_db()
        result = db.execute("UPDATE tasks SET done = 1 - done WHERE id = ?", (task_id,))
        if result.rowcount == 0:
            abort(404)
        db.commit()
        return redirect(url_for("index"), code=303)

    @app.post("/tasks/<int:task_id>/delete")
    def delete_task(task_id):
        db = get_db()
        result = db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        if result.rowcount == 0:
            abort(404)
        db.commit()
        return redirect(url_for("index"), code=303)

    @app.get("/health")
    def health():
        try:
            get_db().execute("SELECT 1 FROM tasks LIMIT 1").fetchone()
        except sqlite3.Error:
            return jsonify(status="error"), 503
        return jsonify(status="ok"), 200

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
