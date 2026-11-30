import argparse
import json
import cv2
import os
import time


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


def convert_frame_to_ascii(frame, width=80, white_threshold=200):
    """
    Convert a frame to ASCII art using a character set based on brightness
    """

    ascii_chars = " .:ahckdpre8apdhnbotpiyj180-6=yhbnyp-=rmnxbcvii193rwglsnbczadyeor90f()^&$%#@!-=+*#%@"
    
    height = int(frame.shape[0] * width / frame.shape[1] / 2) 
    if height == 0:
        height = 1
        
    if len(frame.shape) > 2:
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    else:
        gray_frame = frame

    resized_frame = cv2.resize(gray_frame, (width, height))
    
    normalized = resized_frame / 255.0
    ascii_frame = ""
    
    for row in normalized:
        for pixel in row:
            if pixel * 255 < white_threshold:
                ascii_frame += " "
                continue
            index = int(pixel * (len(ascii_chars) - 1)) 
            ascii_frame += ascii_chars[index]
        ascii_frame += "\n"
    
    return ascii_frame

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


def render_video_to_js(video_path, output_path, name, width=80, fps=8, white_threshold=200):
    video_path = resolve_video_path(video_path)
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")
    if width < 1:
        raise ValueError("ASCII width must be greater than zero.")
    if fps < 1:
        raise ValueError("Render FPS must be greater than zero.")
    if not 0 <= white_threshold <= 255:
        raise ValueError("White threshold must be between 0 and 255.")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file: {video_path}")

    source_fps = cap.get(cv2.CAP_PROP_FPS)
    frame_step = max(1, round(source_fps / fps)) if source_fps > 0 else 1
    frame_interval_ms = round(1000 * frame_step / source_fps) if source_fps > 0 else round(1000 / fps)
    frames = []
    frame_number = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if frame_number % frame_step == 0:
                frames.append(convert_frame_to_ascii(frame, width, white_threshold))
            frame_number += 1
    finally:
        cap.release()

    if not frames:
        raise RuntimeError(f"No frames could be read from video file: {video_path}")

    output_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    player_data = json.dumps(
        {"interval": frame_interval_ms, "frames": frames},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    with open(output_path, "w", encoding="utf-8") as output:
        output.write("window.portfolioAsciiFrames = window.portfolioAsciiFrames || {};\n")
        output.write(f"window.portfolioAsciiFrames[{json.dumps(name)}] = {player_data};\n")

    print(f"Rendered {len(frames)} frames to {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render a video as ASCII animation.")
    parser.add_argument(
        "--render",
        nargs=3,
        metavar=("VIDEO", "OUTPUT", "NAME"),
        help="render ASCII frames to a JavaScript data file",
    )
    parser.add_argument("--width", type=int, default=80, help="ASCII frame width")
    parser.add_argument("--fps", type=int, default=8, help="rendered frame rate")
    parser.add_argument("--white-threshold", type=int, default=200, help="render only pixels at or above this grayscale brightness")
    args = parser.parse_args()

    if args.render:
        render_video_to_js(*args.render, width=args.width, fps=args.fps, white_threshold=args.white_threshold)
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