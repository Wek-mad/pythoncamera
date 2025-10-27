#!/usr/bin/env python3
"""
Simple launcher that uses the FFmpeg-based package recorder
This avoids all OpenCV issues by using the pure FFmpeg implementation
"""

import subprocess
import sys
import os

def main():
    """Launch the FFmpeg-based package recorder"""
    
    print("🚀 Starting FFmpeg Package Recording Studio...")
    print("✅ Using pure FFmpeg backend - no OpenCV dependency")
    print("🎯 Superior RTSP performance and packet loss handling")
    print()
    
    # Check if FFmpeg backend files exist
    if not os.path.exists("ffmpeg_backend.py"):
        print("❌ ffmpeg_backend.py not found!")
        print("Make sure all FFmpeg backend files are present.")
        sys.exit(1)
    
    if not os.path.exists("ffmpeg_package_recorder.py"):
        print("❌ ffmpeg_package_recorder.py not found!")
        print("Make sure all FFmpeg backend files are present.")
        sys.exit(1)
    
    try:
        # Launch the FFmpeg-based app directly
        subprocess.run([sys.executable, "ffmpeg_package_recorder.py"], check=True)
    except KeyboardInterrupt:
        print("\n👋 Application stopped by user")
    except FileNotFoundError as e:
        print(f"❌ Python interpreter not found: {e}")
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"❌ Application error: {e}")
        print("\n🔧 Troubleshooting:")
        print("1. Make sure FFmpeg is installed: brew install ffmpeg")
        print("2. Install dependencies: pip install -r requirements_ffmpeg.txt")
        print("3. Check that your camera is not being used by another app")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()









