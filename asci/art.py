import argparse
import json
import cv2
import os
import time
import numpy as np


def resolve_video_path(path):
    """
    Normalize and try to resolve a video path:
      - strip surrounding quotes
      - expand ~
      - if absolute, return normalized absolute path
      - if relative, try script directory then cwd
    Returns absolute path (may not exist).
    """
    if not path:
        return path

    p = path.strip().strip('"').strip("'")
    p = os.path.expanduser(p)
    p = os.path.normpath(p)

    if not os.path.isabs(p):
        # On Windows, a drive-letter path may still be absolute even if current platform path logic differs.
        if os.name == 'nt' or (':' in p and ('\\' in p or '/' in p)):
            try:
                import ntpath
                if ntpath.isabs(p):
                    return ntpath.normpath(p)
            except ImportError:
                pass

        # try script directory first
        try:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            alt = os.path.join(script_dir, p)
            if os.path.exists(alt):
                return os.path.abspath(alt)
        except NameError:
            # __file__ may not be available in some run contexts
            pass

        # fallback to cwd
        p = os.path.abspath(p)

    return p


def convert_frame_to_ascii(frame, width=80, bright_only=False, threshold=140):
    """
    Convert a frame to ASCII art using a character set based on brightness
    """

    ascii_chars = " .:ahckdpre8apdhnbotpiyj180-6=yhbnyp-=rmnxbcvii193rwglsnbczadyeor90f()^&$%#@!-=+*#%@"
    if bright_only:
        ascii_chars = "#%@"
    
    height = int(frame.shape[0] * width / frame.shape[1] / 2) 
    if height == 0:
        height = 1
        
    resized_frame = cv2.resize(frame, (width, height))

    if len(resized_frame.shape) > 2:
        gray_frame = cv2.cvtColor(resized_frame, cv2.COLOR_BGR2GRAY)
    else:
        gray_frame = resized_frame
    
    normalized = gray_frame / 255.0
    ascii_frame = ""
    
    for row in normalized:
        for pixel in row:
            if bright_only:
                if pixel * 255 <= threshold:
                    ascii_frame += " "
                    continue
                pixel = (pixel * 255 - threshold) / (255 - threshold)
            index = int(pixel * (len(ascii_chars) - 1)) 
            ascii_frame += ascii_chars[index]
        ascii_frame += "\n"
    
    return ascii_frame


def export_web_video(video_path, output_path, width=64, sample_fps=15, threshold=140, video_name=None):
    video_path = resolve_video_path(video_path)
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")
    if width <= 0:
        raise ValueError("ASCII frame width must be greater than zero.")
    if sample_fps <= 0:
        raise ValueError("Sample FPS must be greater than zero.")
    if threshold < 0 or threshold >= 255:
        raise ValueError("Brightness threshold must be between 0 and 254.")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file: {video_path}")

    video_fps = cap.get(cv2.CAP_PROP_FPS)
    if video_fps <= 0:
        cap.release()
        raise RuntimeError(f"Could not read the video's frame rate: {video_path}")

    stride = max(1, int(round(video_fps / sample_fps)))
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames = []
    try:
        for frame_index in range(0, frame_count, stride):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ret, frame = cap.read()
            if not ret:
                raise RuntimeError(f"Could not read frame {frame_index} from: {video_path}")
            frames.append(convert_frame_to_ascii(frame, width, bright_only=True, threshold=threshold))
    finally:
        cap.release()

    if not frames:
        raise RuntimeError(f"No video frames were generated from: {video_path}")

    video_name = video_name or os.path.splitext(os.path.basename(video_path))[0]
    poster_frame = max(range(len(frames)), key=lambda index: frames[index].count("#") + frames[index].count("%") + frames[index].count("@"))
    animation = {
        "interval": stride / video_fps * 1000,
        "posterFrame": poster_frame,
        "frames": frames,
    }

    output_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as output:
        output.write("window.asciiVideoFrames = window.asciiVideoFrames || {};\n")
        output.write("window.asciiVideoFrames[")
        output.write(json.dumps(video_name))
        output.write("] = ")
        output.write(json.dumps(animation, separators=(",", ":")))
        output.write(";\n")

    print(f"Generated {len(frames)} ASCII frames ({width} columns) at {output_path}")


def play_video_in_terminal(video_path, width=80, fps=30):
    """
    Play Ser Harwin Strong a video in the terminal using ASCII characters
    """
    video_path = resolve_video_path(video_path)
    if not os.path.exists(video_path):
        print("Error: Video file not found.")
        print(f"  Path provided: {video_path}")
        print(f"  Absolute path checked: {os.path.abspath(video_path)}")
        print(f"  Working directory: {os.getcwd()}")
        parent = os.path.dirname(os.path.abspath(video_path))
        try:
            print("\nFiles in directory:")
            for f in os.listdir(parent)[:50]:
                print(" ", f)
        except Exception:
            pass
        return
    
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"Error: Could not open video file '{video_path}'. OpenCV failed to open the file (check codecs/ffmpeg).")
        return

    video_fps = cap.get(cv2.CAP_PROP_FPS)
    frame_delay = 1.0 / video_fps if video_fps > 0 else 1.0 / fps
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            ascii_art = convert_frame_to_ascii(frame, width)
            
            os.system('cls' if os.name == 'nt' else 'clear')
            print(ascii_art)
            
            time.sleep(frame_delay)
            
    except KeyboardInterrupt:
        print("\nVideo playback interrupted.")
    
    finally:
        cap.release()

if __name__ == "__main__":

    parser = argparse.ArgumentParser(description="Render video frames as ASCII art.")
    parser.add_argument("--export-web", metavar="VIDEO", help="Export bright-pixel ASCII frames for a web animation.")
    parser.add_argument("--output", help="Output JavaScript file used with --export-web.")
    parser.add_argument("--name", help="Animation key for the web player.")
    parser.add_argument("--width", type=int, default=64, help="ASCII frame width (default: 64).")
    parser.add_argument("--sample-fps", type=float, default=15, help="Web animation sample rate (default: 15).")
    parser.add_argument("--threshold", type=int, default=140, help="Minimum brightness for web ASCII pixels (default: 140).")
    args = parser.parse_args()

    if args.export_web:
        video_name = args.name or os.path.splitext(os.path.basename(args.export_web))[0]
        output_path = args.output or os.path.join(os.path.dirname(os.path.abspath(__file__)), "generated", video_name + ".js")
        export_web_video(args.export_web, output_path, args.width, args.sample_fps, args.threshold, video_name)
    else:
        video_path = input("Enter the path to the video file: ").strip()

        try:
            width = int(input("Enter terminal width (default 80): ") or "80")
        except ValueError:
            width = 80

        try:
            fps = int(input("Enter FPS (default: use video FPS): ") or "0")
        except ValueError:
            fps = 0

        play_video_in_terminal(video_path, width, fps)