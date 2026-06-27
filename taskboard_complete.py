"""
TaskBoard — Complete Backend (Single File)
==========================================
This file merges config.py, db.py, app.py, and wsgi.py into one
so you can read the entire backend top-to-bottom.

To run:  pip install flask psycopg2-binary python-dotenv flask-cors gunicorn
         python taskboard_complete.py
"""

import datetime
import os

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS


# ╔═══════════════════════════════════════════════════════════════╗
# ║  SECTION 1: CONFIGURATION                                     ║
# ║  All secrets come from environment variables — NEVER hardcode  ║
# ╚═══════════════════════════════════════════════════════════════╝

load_dotenv()

SECRET_KEY      = os.environ.get("SECRET_KEY", os.urandom(32).hex())
POSTGRES_USER   = os.environ.get("POSTGRES_USER", "appuser")
POSTGRES_PASS   = os.environ.get("POSTGRES_PASSWORD", "changeme")
POSTGRES_DB     = os.environ.get("POSTGRES_DB", "taskboard")
POSTGRES_HOST   = os.environ.get("POSTGRES_HOST", "localhost")
POSTGRES_PORT   = os.environ.get("POSTGRES_PORT", "5432")

DATABASE_URL = (
    f"postgresql://{POSTGRES_USER}:{POSTGRES_PASS}"
    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)

CSP_POLICY = (
    "default-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "script-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:;"
)


# ╔═══════════════════════════════════════════════════════════════╗
# ║  SECTION 2: DATABASE HELPERS                                   ║
# ╚═══════════════════════════════════════════════════════════════╝

def get_connection():
    """Open a new PostgreSQL connection with dict-cursor."""
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)


def init_db():
    """Create the tasks table if it doesn't already exist."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id          SERIAL PRIMARY KEY,
                    title       VARCHAR(200)  NOT NULL,
                    description TEXT          DEFAULT '',
                    completed   BOOLEAN       DEFAULT FALSE,
                    created_at  TIMESTAMP     DEFAULT NOW()
                );
            """)
        conn.commit()
    finally:
        conn.close()


# ╔═══════════════════════════════════════════════════════════════╗
# ║  SECTION 3: FLASK APP SETUP                                    ║
# ╚═══════════════════════════════════════════════════════════════╝

app = Flask(__name__, static_folder="static", static_url_path="")
app.secret_key = SECRET_KEY
CORS(app)


# ╔═══════════════════════════════════════════════════════════════╗
# ║  SECTION 4: SECURITY HEADERS (runs after every response)       ║
# ╚═══════════════════════════════════════════════════════════════╝

@app.after_request
def set_security_headers(response):
    response.headers["Content-Security-Policy"]   = CSP_POLICY
    response.headers["X-Content-Type-Options"]     = "nosniff"
    response.headers["X-Frame-Options"]            = "DENY"
    response.headers["X-XSS-Protection"]           = "1; mode=block"
    response.headers["Referrer-Policy"]            = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"]         = "geolocation=(), camera=(), microphone=()"
    response.headers["Strict-Transport-Security"]  = "max-age=31536000; includeSubDomains"
    return response


# ╔═══════════════════════════════════════════════════════════════╗
# ║  SECTION 5: ROUTES                                             ║
# ╚═══════════════════════════════════════════════════════════════╝

@app.route("/health", methods=["GET"])
def health():
    status = {"status": "healthy", "timestamp": datetime.datetime.utcnow().isoformat()}
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
        conn.close()
        status["database"] = "connected"
    except Exception as exc:
        status["status"] = "degraded"
        status["database"] = str(exc)
        return jsonify(status), 503
    return jsonify(status), 200


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/tasks", methods=["POST"])
def create_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "title is required"}), 400
    description = (data.get("description") or "").strip()

    conn = get_connection()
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


@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tasks ORDER BY created_at DESC;")
            tasks = cur.fetchall()
    finally:
        conn.close()
    for task in tasks:
        if isinstance(task.get("created_at"), datetime.datetime):
            task["created_at"] = task["created_at"].isoformat()
    return jsonify(tasks), 200


@app.route("/api/tasks/<int:task_id>", methods=["GET"])
def get_task(task_id):
    conn = get_connection()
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
    data = request.get_json(silent=True) or {}
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tasks WHERE id = %s;", (task_id,))
            existing = cur.fetchone()
        if existing is None:
            return jsonify({"error": "task not found"}), 404

        title       = (data.get("title") or "").strip() or existing["title"]
        description = data.get("description", existing["description"])
        completed   = data.get("completed", existing["completed"])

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
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tasks WHERE id = %s RETURNING id;", (task_id,))
            deleted = cur.fetchone()
        conn.commit()
    finally:
        conn.close()
    if deleted is None:
        return jsonify({"error": "task not found"}), 404
    return jsonify({"deleted": deleted["id"]}), 200


# ╔═══════════════════════════════════════════════════════════════╗
# ║  SECTION 6: ENTRY POINT                                        ║
# ╚═══════════════════════════════════════════════════════════════╝

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("APP_PORT", 5000))
    debug = os.environ.get("FLASK_ENV") == "development"
    print(f"🚀 TaskBoard starting on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=debug)
