import os
import threading
import uuid
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

from effect_processor import process_video


BASE_DIR = str(Path(__file__).resolve().parent)
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUT_DIR = os.path.join(BASE_DIR, "renders")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

jobs = {}
jobs_lock = threading.Lock()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    video = request.files.get("video")
    if not video or not video.filename:
        return jsonify({"error": "Please select a video."}), 400

    job_id = uuid.uuid4().hex
    filename = secure_filename(video.filename)
    if not filename:
        filename = "input.mp4"

    input_path = os.path.join(UPLOAD_DIR, f"{job_id}_{filename}")
    output_path = os.path.join(OUTPUT_DIR, f"{job_id}.mp4")
    video.save(input_path)

    with jobs_lock:
        jobs[job_id] = {
            "status": "queued",
            "progress": 0,
            "error": None,
            "output": None,
        }

    thread = threading.Thread(
        target=render_job,
        args=(job_id, input_path, output_path),
        daemon=True,
    )
    thread.start()
    return jsonify({"job_id": job_id})


def render_job(job_id, input_path, output_path):
    def update_progress(frame_index, total_frames):
        percent = 100 * frame_index / total_frames if total_frames else 0
        with jobs_lock:
            jobs[job_id]["status"] = "processing"
            jobs[job_id]["progress"] = round(percent, 1)

    try:
        process_video(input_path, output_path, update_progress)
        with jobs_lock:
            jobs[job_id]["status"] = "complete"
            jobs[job_id]["progress"] = 100
            jobs[job_id]["output"] = output_path
    except Exception as error:
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = str(error)
    finally:
        if os.path.exists(input_path):
            os.remove(input_path)


@app.route("/status/<job_id>")
def status(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "Job not found."}), 404
        return jsonify(job)


@app.route("/download/<job_id>")
def download(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
    if not job or job["status"] != "complete":
        return jsonify({"error": "The rendered video is not ready."}), 404
    return send_file(
        job["output"],
        mimetype="video/mp4",
        as_attachment=True,
        download_name="cube-effect.mp4",
    )


@app.route("/preview/<job_id>")
def preview(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
    if not job or job["status"] != "complete":
        return jsonify({"error": "The rendered video is not ready."}), 404
    return send_file(job["output"], mimetype="video/mp4")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
