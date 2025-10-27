#!/usr/bin/env python3
"""
FFmpeg Package Recording App Launcher
Handles dependencies and provides FFmpeg-based video processing
"""

import subprocess
import sys
import os
import platform
import shutil

def check_ffmpeg():
    """Check if FFmpeg is installed and available"""
    print("🔍 Checking FFmpeg installation...")
    
    try:
        result = subprocess.run(['ffmpeg', '-version'], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            # Extract version info
            version_line = result.stdout.split('\n')[0]
            print(f"✅ {version_line}")
            return True
        else:
            print("❌ FFmpeg not working properly")
            return False
    except FileNotFoundError:
        print("❌ FFmpeg not found in PATH")
        return False
    except subprocess.TimeoutExpired:
        print("❌ FFmpeg check timed out")
        return False
    except Exception as e:
        print(f"❌ FFmpeg check failed: {e}")
        return False

def install_ffmpeg_instructions():
    """Provide FFmpeg installation instructions"""
    system = platform.system()
    
    print("\n📋 FFmpeg Installation Instructions:")
    print("=" * 50)
    
    if system == "Darwin":  # macOS
        print("🍎 macOS:")
        print("   1. Install Homebrew if not already installed:")
        print("      /bin/bash -c \"$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\"")
        print("   2. Install FFmpeg:")
        print("      brew install ffmpeg")
        
    elif system == "Linux":
        print("🐧 Linux (Ubuntu/Debian):")
        print("   sudo apt update && sudo apt install ffmpeg")
        print("")
        print("🐧 Linux (CentOS/RHEL):")
        print("   sudo yum install epel-release")
        print("   sudo yum install ffmpeg")
        
    elif system == "Windows":
        print("🪟 Windows:")
        print("   1. Download FFmpeg from: https://ffmpeg.org/download.html")
        print("   2. Extract to C:\\ffmpeg")
        print("   3. Add C:\\ffmpeg\\bin to your PATH environment variable")
        print("   4. Restart your terminal/command prompt")
        
    else:
        print(f"❓ Unknown system: {system}")
        print("   Please install FFmpeg manually and ensure it's in your PATH")
    
    print("\n🔍 After installation, restart this script to verify FFmpeg is working.")

def check_and_install_dependencies():
    """Check and install required Python dependencies"""
    
    print("🔍 Checking Python dependencies...")
    
    # Check if virtual environment exists
    system = platform.system()
    if system == "Windows":
        python_path = "venv\\Scripts\\python.exe"
        pip_path = "venv\\Scripts\\pip.exe"
        venv_exists = os.path.exists("venv\\Scripts\\python.exe")
    else:
        python_path = "venv/bin/python"
        pip_path = "venv/bin/pip"
        venv_exists = os.path.exists("venv/bin/python")
    
    if not venv_exists:
        print("❌ Virtual environment not found!")
        print("🔧 Creating virtual environment...")
        try:
            subprocess.run([sys.executable, "-m", "venv", "venv"], check=True)
            print("✅ Virtual environment created successfully!")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to create virtual environment: {e}")
            sys.exit(1)
    
    # Install/update dependencies
    print("📦 Installing/updating dependencies...")
    try:
        # Upgrade pip first
        subprocess.run([python_path, "-m", "pip", "install", "--upgrade", "pip"], 
                      check=True, capture_output=True)
        
        # Install requirements
        subprocess.run([pip_path, "install", "-r", "requirements_ffmpeg.txt"], 
                      check=True, capture_output=True)
        print("✅ Dependencies installed successfully!")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        print("🔧 Trying alternative installation method...")
        try:
            # Try installing one by one
            dependencies = [
                "numpy>=1.21.0",
                "pyzbar>=0.1.8", 
                "pillow>=9.0.0",
                "qrcode[pil]>=7.0.0",
                "customtkinter>=5.2.0"
            ]
            
            for dep in dependencies:
                print(f"  Installing {dep}...")
                subprocess.run([pip_path, "install", dep], check=True, capture_output=True)
            
            print("✅ All dependencies installed!")
            
        except subprocess.CalledProcessError as e2:
            print(f"❌ Failed to install dependencies: {e2}")
            print("Please check your internet connection and try again.")
            sys.exit(1)
    
    return python_path

def run_ffmpeg_app():
    """Run the FFmpeg-based package recording app"""
    
    print("🎬 Starting FFmpeg Package Recording Studio...")
    print("=" * 60)
    print("🎯 Features:")
    print("   • Pure FFmpeg backend - no OpenCV dependency")
    print("   • Superior RTSP streaming performance")
    print("   • Enhanced packet loss resilience")
    print("   • Multiple camera support")
    print("   • Advanced QR code detection")
    print("   • Modern dark theme UI")
    print("=" * 60)
    
    # Check FFmpeg first
    if not check_ffmpeg():
        install_ffmpeg_instructions()
        sys.exit(1)
    
    # Check dependencies
    python_path = check_and_install_dependencies()
    
    # Check if the FFmpeg app exists
    if not os.path.exists("ffmpeg_package_recorder.py"):
        print("❌ ffmpeg_package_recorder.py not found!")
        print("Make sure you're in the correct directory.")
        sys.exit(1)
    
    print("🚀 Launching FFmpeg Package Recording Studio...")
    print("📹 Camera will initialize with FFmpeg backend")
    print("🔍 Point camera at QR code to start")
    
    try:
        # Run the FFmpeg app
        subprocess.run([python_path, "ffmpeg_package_recorder.py"], check=True)
    except subprocess.CalledProcessError as e:
        print(f"❌ Error running the application: {e}")
        print("\n🔧 Troubleshooting tips:")
        print("1. Make sure FFmpeg is properly installed and in PATH")
        print("2. Check that your camera is not being used by another application")
        print("3. Verify your RTSP URL is correct (if using RTSP)")
        print("4. Try running as administrator (Windows) or with sudo (Linux/Mac)")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 FFmpeg Package Recording Studio stopped by user")
    except FileNotFoundError:
        print(f"❌ Python not found at {python_path}")
        print("Please run setup first or check your virtual environment")
        sys.exit(1)

def show_help():
    """Show help information"""
    print("🎬 FFmpeg Package Recording Studio")
    print("=" * 50)
    print("📋 Usage:")
    print("  python run_ffmpeg_app.py       - Start the FFmpeg app")
    print("  python run_ffmpeg_app.py help  - Show this help")
    print("")
    print("🎯 Features:")
    print("  • Pure FFmpeg backend for superior performance")
    print("  • No OpenCV dependency - lighter and faster")
    print("  • Enhanced RTSP streaming with packet loss resilience")
    print("  • Multiple camera support and switching")
    print("  • Advanced QR code detection")
    print("  • Modern dark theme interface")
    print("  • Hardware-accelerated video processing")
    print("")
    print("📋 Requirements:")
    print("  • FFmpeg (must be installed separately)")
    print("  • Python 3.8+ with required packages")
    print("  • Camera(s) or RTSP stream access")
    print("")
    print("⌨️  Keyboard Shortcuts:")
    print("  Space  - Start/Stop recording (when implemented)")
    print("  Esc    - Quit application")
    print("")
    print("📁 Output:")
    print("  Recordings are saved to: ./recordings/")
    print("  Format: QR_CODE_TIMESTAMP.mp4")
    print("")
    print("🌐 RTSP Support:")
    print("  • TCP/UDP transport protocols")
    print("  • Automatic packet loss recovery")
    print("  • Adaptive frame rate control")
    print("  • Hardware-accelerated decoding")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].lower() in ['help', '-h', '--help']:
        show_help()
    else:
        run_ffmpeg_app()









