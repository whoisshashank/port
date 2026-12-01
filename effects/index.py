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


def convert_frame_to_ascii(frame, width=80):
    """
    Convert a frame to ASCII art using a character set based on brightness
    """

    ascii_chars = " .:ahckdpre8apdhnbotpiyj180-6=yhbnyp-=rmnxbcvii193rwglsnbczadyeor90f()^&$%#@!-=+*#%@"
    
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

if __name__ == "__main__":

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