
from flask import Flask, render_template, request, jsonify
import hashlib
import sqlite3
import os

app = Flask(__name__)

# Use the same database location every time
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "file_integrity.db")


# Database connection
def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# Create database tables
def create_table():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            file_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS verification_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            result TEXT NOT NULL,
            verified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()

    print("Database and tables ready!")
    print("Database location:", DATABASE)


# Home page
@app.route("/")
def home():
    return render_template("index.html")


# Dashboard Statistics
@app.route("/dashboard")
def dashboard():

    conn = get_db_connection()

    try:
        total_files = conn.execute(
            "SELECT COUNT(*) FROM files"
        ).fetchone()[0]

        safe_count = conn.execute(
            "SELECT COUNT(*) FROM verification_history WHERE result = 'SAFE'"
        ).fetchone()[0]

        tampered_count = conn.execute(
            "SELECT COUNT(*) FROM verification_history WHERE result = 'TAMPERED'"
        ).fetchone()[0]

        total_verifications = conn.execute(
            "SELECT COUNT(*) FROM verification_history"
        ).fetchone()[0]

        return render_template(
            "dashboard.html",
            total_files=total_files,
            safe_count=safe_count,
            tampered_count=tampered_count,
            total_verifications=total_verifications
        )

    finally:
        conn.close()



# Generate hash and save in database
@app.route("/generate-hash", methods=["POST"])
def generate_hash():

    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "Please select a file"}), 400

    try:
        sha256 = hashlib.sha256()

        while True:
            chunk = file.stream.read(4096)

            if not chunk:
                break

            sha256.update(chunk)

        file_hash = sha256.hexdigest()

        print("GENERATED HASH:", file_hash, flush=True)

        conn = get_db_connection()

        try:
            cursor = conn.execute(
                "INSERT INTO files (filename, file_hash) VALUES (?, ?)",
                (file.filename, file_hash)
            )

            conn.commit()

            record_id = cursor.lastrowid

            print("DATABASE INSERT SUCCESSFUL!", flush=True)
            print("DATABASE PATH:", DATABASE, flush=True)
            print("Record ID:", record_id)

        finally:
            conn.close()

        return jsonify({
            "success": True,
            "id": record_id,
            "filename": file.filename,
            "hash": file_hash,
            "message": "File hash saved successfully!"
        })

    except sqlite3.Error as e:
        print("Database error:", e)
        return jsonify({"error": "Database storage failed"}), 500

    except Exception as e:
        print("Unexpected error:", e)
        return jsonify({"error": "Something went wrong"}), 500


# View all stored records
@app.route("/records", methods=["GET"])
def get_records():

    conn = get_db_connection()

    try:
        records = conn.execute(
            "SELECT * FROM files ORDER BY id DESC"
        ).fetchall()

        return jsonify([dict(record) for record in records])

    finally:
        conn.close()


# File History Dashboard
@app.route("/history")
def history():
    return render_template("history.html")


# File Integrity Verification
@app.route("/verify", methods=["POST"])
def verify_file():

    if "file" not in request.files:
        return jsonify({"error": "Please upload a file"}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    record_id = request.form.get("record_id", type=int)

    if not record_id:
        return jsonify({"error": "Please select a valid file record"}), 400

    # Find original hash in database
    conn = get_db_connection()

    try:
        record = conn.execute(
            "SELECT * FROM files WHERE id = ?",
            (record_id,)
        ).fetchone()

    finally:
        conn.close()

    if record is None:
        return jsonify({
            "error": "Original file record not found"
        }), 404

    # Generate new hash
    sha256 = hashlib.sha256()

    while True:
        chunk = file.stream.read(4096)

        if not chunk:
            break

        sha256.update(chunk)

    new_hash = sha256.hexdigest()
    original_hash = record["file_hash"]

    # Compare hashes
    if new_hash == original_hash:
        status = "SAFE"
        message = "File is unchanged. Integrity verified."

    else:
        status = "TAMPERED"
        message = "File has been modified!"

    # SAVE VERIFICATION RESULT IN DATABASE
    conn = get_db_connection()

    try:
        conn.execute(
            """
            INSERT INTO verification_history (filename, result)
            VALUES (?, ?)
            """,
            (file.filename, status)
        )

        conn.commit()

        print("Verification history saved:", file.filename, status)

    finally:
        conn.close()

    return jsonify({
        "record_id": record["id"],
        "original_filename": record["filename"],
        "uploaded_filename": file.filename,
        "original_hash": original_hash,
        "new_hash": new_hash,
        "status": status,
        "message": message
    })


# Verification page
@app.route("/verify-page")
def verify_page():
    return render_template("verify.html")


# Verification History Page
@app.route("/verification-history")
def verification_history():

    conn = get_db_connection()

    try:
        history = conn.execute(
            "SELECT * FROM verification_history ORDER BY id DESC"
        ).fetchall()

        return render_template(
            "verification.html",
            history=history
        )

    finally:
        conn.close()


# Run application
if __name__ == "__main__":
    create_table()
    app.run(debug=True)
