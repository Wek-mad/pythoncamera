#!/usr/bin/env python3
"""
Enhanced Package Recording App Launcher
Handles dependencies and provides a smooth startup experience
"""

import subprocess
import sys
import os
import platform

def check_and_install_dependencies():
    """Check and install required dependencies"""
    
    print("🔍 Checking dependencies...")
    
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
        subprocess.run([python_path, "-m", "pip", "install", "--upgrade", "pip"], check=True, capture_output=True)
        
        # Install requirements
        subprocess.run([pip_path, "install", "-r", "requirements.txt"], check=True, capture_output=True)
        print("✅ Dependencies installed successfully!")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        print("🔧 Trying alternative installation method...")
        try:
            # Try installing one by one
            dependencies = [
                "opencv-python>=4.8.0",
                "pyzbar>=0.1.8", 
                "pillow>=9.0.0",
                "numpy>=1.21.0",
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

def run_enhanced_app():
    """Run the enhanced package recording app"""
    
    print("🎬 Starting Enhanced Package Recording Studio...")
    print("=" * 60)
    print("🎯 Features:")
    print("   • Modern dark theme UI")
    print("   • Multiple camera support")
    print("   • High-resolution recording")
    print("   • Advanced settings")
    print("   • Better QR code detection")
    print("   • Recording timer")
    print("   • Keyboard shortcuts (Space to record, Esc to quit)")
    print("=" * 60)
    
    # Check dependencies first
    python_path = check_and_install_dependencies()
    
    # Check if the enhanced app exists
    if not os.path.exists("package_recorder.py"):
        print("❌ package_recorder.py not found!")
        print("Make sure you're in the correct directory.")
        sys.exit(1)
    
    print("🚀 Launching Enhanced Package Recording Studio...")
    print("📹 Camera will initialize automatically")
    print("🔍 Point camera at QR code to start")
    
    try:
        # Run the enhanced app
        subprocess.run([python_path, "package_recorder.py"], check=True)
    except subprocess.CalledProcessError as e:
        print(f"❌ Error running the application: {e}")
        print("\n🔧 Troubleshooting tips:")
        print("1. Make sure your camera is not being used by another application")
        print("2. Check that your camera drivers are up to date")
        print("3. Try running as administrator (Windows) or with sudo (Linux/Mac)")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 Enhanced Package Recording Studio stopped by user")
    except FileNotFoundError:
        print(f"❌ Python not found at {python_path}")
        print("Please run setup first: python setup_venv.py")
        sys.exit(1)

def show_help():
    """Show help information"""
    print("🎬 Enhanced Package Recording Studio")
    print("=" * 50)
    print("📋 Usage:")
    print("  python run_enhanced_app.py       - Start the enhanced app")
    print("  python run_enhanced_app.py help  - Show this help")
    print("")
    print("🎯 Features:")
    print("  • Modern dark theme interface")
    print("  • Multiple camera support and switching")
    print("  • High-resolution recording (up to 4K)")
    print("  • Advanced camera settings (exposure, focus)")
    print("  • Better QR code detection with visual feedback")
    print("  • Recording timer and status indicators")
    print("  • Keyboard shortcuts for quick actions")
    print("  • Quality presets and custom settings")
    print("")
    print("⌨️  Keyboard Shortcuts:")
    print("  Space  - Start/Stop recording")
    print("  Esc    - Quit application")
    print("")
    print("📁 Output:")
    print("  Recordings are saved to: ./recordings/")
    print("  Format: QR_CODE_TIMESTAMP.mp4")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].lower() in ['help', '-h', '--help']:
    
        show_help()
    else:
        run_enhanced_app() 