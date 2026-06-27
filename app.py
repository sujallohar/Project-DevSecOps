"""
TaskBoard — Flask application entry-point.

A lightweight task-list API built for DevOps pipeline demos.
All credentials come from environment variables (see .env.example).
"""

import datetime
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from config import Config
from db import get_connection, init_db

# ── Bootstrap ────────────────────────────────────────────────
load_dotenv()  # only useful in local dev; ignored in Docker

app = Flask(__name__, static_folder="static", static_url_path="")
cfg = Config()
app.secret_key = cfg.SECRET_KEY
CORS(app)  # allow cross-origin during development


# ── Security Headers (after_request) ─────────────────────────
@app.after_request
def set_security_headers(response):
    """Inject security headers into every response."""
    response.headers["Content-Security-Policy"] = cfg.CSP_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
    response.headers["Strict-Transport-Security"] = (
        "max-age=31536000; includeSubDomains"
    )
    return response


# ── Health Check ──────────────────────────────────────────────
@app.route("/health", methods=["GET"])
def health():
    """
    Health-check endpoint for load balancers and CI pipelines.
    Returns 200 if the app is up and the DB is reachable.
    """
    status = {"status": "healthy", "timestamp": datetime.datetime.utcnow().isoformat()}
    try:
        conn = get_connection(cfg.DATABASE_URL)
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
        conn.close()
        status["database"] = "connected"
    except Exception as exc:
        status["status"] = "degraded"
        status["database"] = str(exc)
        return jsonify(status), 503
    return jsonify(status), 200


# ── Serve Frontend ────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory("static", "index.html")


# ── CRUD: Tasks ───────────────────────────────────────────────

@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    """Return all tasks, newest first."""
    conn = get_connection(cfg.DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tasks ORDER BY created_at DESC;")
            tasks = cur.fetchall()
    finally:
        conn.close()
    # Serialize datetime objects
    for task in tasks:
        if isinstance(task.get("created_at"), datetime.datetime):
            task["created_at"] = task["created_at"].isoformat()
    return jsonify(tasks), 200


@app.route("/api/tasks", methods=["POST"])
def create_task():
    """Create a new task. Body: { title, description? }."""
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "title is required"}), 400
    description = (data.get("description") or "").strip()

    conn = get_connection(cfg.DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tasks (title, description) VALUES (%s, %s) RETURNING *;",
                (title, description),
            )
            task = cur.fetchone()
        conn.commit()
    finally:
        conn.close()
    if isinstance(task.get("created_at"), datetime.datetime):
        task["created_at"] = task["created_at"].isoformat()
    return jsonify(task), 201


@app.route("/api/tasks/<int:task_id>", methods=["GET"])
def get_task(task_id):
    """Get a single task by ID."""
    conn = get_connection(cfg.DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tasks WHERE id = %s;", (task_id,))
            task = cur.fetchone()
    finally:
        conn.close()
    if task is None:
        return jsonify({"error": "task not found"}), 404
    if isinstance(task.get("created_at"), datetime.datetime):
        task["created_at"] = task["created_at"].isoformat()
    return jsonify(task), 200


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    """Update a task. Body may contain: title, description, completed."""
    data = request.get_json(silent=True) or {}

    conn = get_connection(cfg.DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tasks WHERE id = %s;", (task_id,))
            existing = cur.fetchone()
        if existing is None:
            return jsonify({"error": "task not found"}), 404

        title = (data.get("title") or "").strip() or existing["title"]
        description = data.get("description", existing["description"])
        completed = data.get("completed", existing["completed"])

        with conn.cursor() as cur:
            cur.execute(
                """UPDATE tasks
                   SET title = %s, description = %s, completed = %s
                   WHERE id = %s
                   RETURNING *;""",
                (title, description, completed, task_id),
            )
            task = cur.fetchone()
        conn.commit()
    finally:
        conn.close()
    if isinstance(task.get("created_at"), datetime.datetime):
        task["created_at"] = task["created_at"].isoformat()
    return jsonify(task), 200


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    """Delete a task by ID."""
    conn = get_connection(cfg.DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM tasks WHERE id = %s RETURNING id;", (task_id,)
            )
            deleted = cur.fetchone()
        conn.commit()
    finally:
        conn.close()
    if deleted is None:
        return jsonify({"error": "task not found"}), 404
    return jsonify({"deleted": deleted["id"]}), 200


# ── Entry ─────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db(cfg.DATABASE_URL)
    port = int(os.environ.get("APP_PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_ENV") == "development")
