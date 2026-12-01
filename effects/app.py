import os
import subprocess
import sys
import threading
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_file
from werkzeug.utils import secure_filename


BASE_DIR = Path(__file__).resolve().parent
SCRIPT_PATH = BASE_DIR / "import cv2.py"
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "renders"
ALLOWED_ORIGINS = {
    origin.strip()
    for origin in os.environ.get(
        "PORTFOLIO_ORIGINS",
        "http://localhost:5500,http://127.0.0.1:5500",
    ).split(",")
    if origin.strip()
}
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

jobs = {}
jobs_lock = threading.Lock()
render_slot = threading.Lock()


@app.after_request
def allow_live_server_origin(response):
    origin = request.headers.get("Origin")
    if origin in ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.vary.add("Origin")
    return response


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "Choose a video smaller than 500 MB."}), 413


@app.route("/api/upload", methods=["POST"])
def upload():
    video = request.files.get("video")
    if not video or not video.filename:
        return jsonify({"error": "Please select a video."}), 400

    filename = secure_filename(video.filename)
    if not filename:
        return jsonify({"error": "The video filename is not valid."}), 400

    if not render_slot.acquire(blocking=False):
        return jsonify({"error": "A video is already rendering. Please try again later."}), 429

    job_id = uuid.uuid4().hex
    input_path = UPLOAD_DIR / f"{job_id}_{filename}"
    output_path = OUTPUT_DIR / f"{job_id}.mp4"

    try:
        video.save(input_path)
        with jobs_lock:
            jobs[job_id] = {"status": "queued", "error": None, "output": None}

        thread = threading.Thread(
            target=render_job,
            args=(job_id, input_path, output_path),
            daemon=True,
        )
        thread.start()
    except Exception:
        if input_path.exists():
            os.remove(input_path)
        render_slot.release()
        raise
    return jsonify({"job_id": job_id})


def render_job(job_id, input_path, output_path):
    with jobs_lock:
        jobs[job_id]["status"] = "processing"

    try:
        result = subprocess.run(
            [sys.executable, str(SCRIPT_PATH)],
            input=f"{input_path}\n{output_path}\n",
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=BASE_DIR,
        )
        if result.returncode:
            lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
            detail = lines[-1] if lines else "The video renderer failed."
            if "Error:" in detail:
                detail = detail[detail.rfind("Error:") + len("Error:"):].strip()
            raise RuntimeError(detail)
        if not output_path.is_file():
            raise RuntimeError("The renderer finished without producing a video.")

        with jobs_lock:
            jobs[job_id]["status"] = "complete"
            jobs[job_id]["output"] = str(output_path)
    except Exception as error:
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = str(error)
    finally:
        try:
            if input_path.exists():
                os.remove(input_path)
        finally:
            render_slot.release()


@app.route("/api/status/<job_id>")
def status(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "Job not found."}), 404
        return jsonify({"status": job["status"], "error": job["error"]})


def completed_output(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job or job["status"] != "complete":
            return None
        return job["output"]


@app.route("/api/preview/<job_id>")
def preview(job_id):
    output_path = completed_output(job_id)
    if not output_path:
        return jsonify({"error": "The rendered video is not ready."}), 404
    return send_file(output_path, mimetype="video/mp4")


@app.route("/api/download/<job_id>")
def download(job_id):
    output_path = completed_output(job_id)
    if not output_path:
        return jsonify({"error": "The rendered video is not ready."}), 404
    return send_file(
        output_path,
        mimetype="video/mp4",
        as_attachment=True,
        download_name="underscored-render.mp4",
    )


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
    )
