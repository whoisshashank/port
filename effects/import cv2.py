import cv2
import math
import numpy as np
import random
import os
import shutil
import subprocess
import tempfile
import wave

# ===========================
# CONFIG
# ===========================

# Get input from user
INPUT_VIDEO = input("Enter input video file path: ").strip()
OUTPUT_VIDEO = input("Enter output video file path (or press Enter for 'output.mp4'): ").strip()

# Set default output name if empty
if not OUTPUT_VIDEO:
    OUTPUT_VIDEO = "output.mp4"

# Validate input file exists
if not os.path.exists(INPUT_VIDEO):
    print(f"Error: File '{INPUT_VIDEO}' not found!")
    exit(1)

MAX_ACTIVE = 18          # maximum squares visible
SPAWN_CHANCE = 0.45      # chance every frame to spawn

MIN_SIZE = 18
MAX_SIZE = 55

MIN_LIFE = 2             # frames
MAX_LIFE = 8

# ===========================

def load_audio_levels(video_path, fps):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required to read the input video's audio track.")
    if fps <= 0:
        raise RuntimeError("Could not determine a valid video frame rate.")

    temp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    audio_path = temp_file.name
    temp_file.close()

    try:
        result = subprocess.run(
            [
                ffmpeg, "-v", "error", "-y", "-i", video_path,
                "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "44100",
                "-c:a", "pcm_s16le", audio_path,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        if result.returncode:
            details = result.stderr.strip().splitlines()
            message = details[-1] if details else "No audio stream was found."
            raise RuntimeError(f"Could not read audio from the input video: {message}")

        with wave.open(audio_path, "rb") as audio_file:
            sample_rate = audio_file.getframerate()
            sample_count = audio_file.getnframes()
            samples_per_frame = sample_rate / fps
            frame_count = math.ceil(sample_count / samples_per_frame)
            levels = []

            for frame_index in range(frame_count):
                start = round(frame_index * samples_per_frame)
                end = min(round((frame_index + 1) * samples_per_frame), sample_count)
                samples = np.frombuffer(
                    audio_file.readframes(end - start),
                    dtype="<i2",
                ).astype(np.float32)
                rms = float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0
                levels.append(rms / 32768.0)

        reference_level = float(np.percentile(levels, 95)) if levels else 0.0
        if reference_level > 0:
            levels = [min(level / reference_level, 1.0) for level in levels]
        return levels
    finally:
        os.remove(audio_path)


def extract_frame_palette(frame, color_count=8):
    """Extract representative BGR colors from the current frame."""
    sample = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
    pixels = sample.reshape(-1, 3).astype(np.uint16)

    quantized = (pixels // 32) * 32 + 16
    quantized = np.clip(quantized, 0, 255)

    keys = (
        quantized[:, 0].astype(np.uint32)
        | (quantized[:, 1].astype(np.uint32) << 8)
        | (quantized[:, 2].astype(np.uint32) << 16)
    )
    unique_keys, counts = np.unique(keys, return_counts=True)
    dominant_keys = np.argsort(counts)[::-1]

    palette = []
    for index in dominant_keys:
        key = unique_keys[index]
        color = (
            int(key & 255),
            int((key >> 8) & 255),
            int((key >> 16) & 255),
        )
        if all(np.linalg.norm(np.array(color) - np.array(existing)) > 30 for existing in palette):
            palette.append(color)
        if len(palette) == color_count:
            break

    if not palette:
        average = tuple(int(channel) for channel in np.mean(sample, axis=(0, 1)))
        palette.append(average)

    return palette


class Square:

    def __init__(self,width,height,intensity,palette):

        size_scale = 0.7 + 0.6 * intensity
        self.size = int(random.randint(MIN_SIZE,MAX_SIZE) * size_scale)

        self.x = random.randint(0,width-self.size)

        self.y = random.randint(0,height-self.size)

        self.life = random.randint(MIN_LIFE,MAX_LIFE)

        self.color = random.choice(palette)

# ===========================

cap = cv2.VideoCapture(INPUT_VIDEO)

# Check if video opened successfully
if not cap.isOpened():
    print(f"Error: Could not open video file '{INPUT_VIDEO}'!")
    exit(1)

fps = cap.get(cv2.CAP_PROP_FPS)

width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

try:
    audio_levels = load_audio_levels(INPUT_VIDEO, fps)
except RuntimeError as error:
    cap.release()
    print(f"Error: {error}")
    exit(1)

output_dir = os.path.dirname(os.path.abspath(OUTPUT_VIDEO))
os.makedirs(output_dir, exist_ok=True)

render_file = tempfile.NamedTemporaryFile(
    suffix=".mp4",
    dir=output_dir,
    delete=False,
)
render_path = render_file.name
render_file.close()

writer = cv2.VideoWriter(
    render_path,
    cv2.VideoWriter_fourcc(*'mp4v'),
    fps,
    (width,height)
)
if not writer.isOpened():
    cap.release()
    os.remove(render_path)
    print(f"Error: Could not create a temporary output video in '{output_dir}'.")
    exit(1)

squares = []
frame_index = 0
palette_interval = max(1, round(fps))
frame_palette = None

while True:

    ret, frame = cap.read()

    if not ret:
        break

    audio_intensity = audio_levels[frame_index] if frame_index < len(audio_levels) else 0.0
    if frame_palette is None or frame_index % palette_interval == 0:
        frame_palette = extract_frame_palette(frame)

    # ------------------------------------
    # Remove expired squares
    # ------------------------------------

    alive = []

    for sq in squares:

        sq.life -= 1

        if sq.life > 0:
            alive.append(sq)

    squares = alive

    # ------------------------------------
    # Spawn new ones
    # ------------------------------------

    if len(squares) < MAX_ACTIVE:

        spawn_chance = SPAWN_CHANCE * (0.1 + 1.5 * audio_intensity)
        if random.random() < spawn_chance:

            max_amount = max(1, round(1 + 3 * audio_intensity))
            amount = random.randint(1, max_amount)

            for _ in range(amount):

                if len(squares) < MAX_ACTIVE:

                    squares.append(
                        Square(width,height,audio_intensity,frame_palette)
                    )

    # ------------------------------------
    # Draw
    # ------------------------------------

    for sq in squares:
        size = min(
            int(sq.size * (0.6 + 0.8 * audio_intensity)),
            width,
            height,
        )
        x = max(0, min(sq.x + (sq.size - size) // 2, width - size))
        y = max(0, min(sq.y + (sq.size - size) // 2, height - size))
        color = sq.color

        cv2.rectangle(
            frame,
            (x,y),
            (x+size,y+size),
            color,
            -1
        )

    writer.write(frame)
    frame_index += 1

cap.release()
writer.release()

ffmpeg = shutil.which("ffmpeg")
if not ffmpeg:
    os.remove(render_path)
    print("Error: FFmpeg is required to add the original audio to the output video.")
    exit(1)

mux_file = tempfile.NamedTemporaryFile(
    suffix=".mp4",
    dir=output_dir,
    delete=False,
)
mux_path = mux_file.name
mux_file.close()

try:
    try:
        result = subprocess.run(
            [
                ffmpeg, "-v", "error", "-y",
                "-i", render_path,
                "-i", INPUT_VIDEO,
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                "-movflags", "+faststart",
                mux_path,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        if result.returncode:
            details = result.stderr.strip().splitlines()
            message = details[-1] if details else "FFmpeg could not create the final video."
            raise RuntimeError(message)

        os.replace(mux_path, OUTPUT_VIDEO)
    except (RuntimeError, OSError) as error:
        print(f"Error: Could not add audio to the output video: {error}")
        exit(1)
finally:
    for temp_path in (render_path, mux_path):
        if os.path.exists(temp_path):
            os.remove(temp_path)

print(f"Done! Output saved to: {OUTPUT_VIDEO}")