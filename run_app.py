#!/usr/bin/env python3
"""
Convenience script to run the Package Recording App
Automatically uses the virtual environment if it exists
"""

import subprocess
import sys
import os
import platform

def run_app():
    """Run the package recording app using virtual environment"""
    
    # Check if virtual environment exists
    system = platform.system()
    if system == "Windows":
        python_path = "venv\\Scripts\\python.exe"
        venv_exists = os.path.exists("venv\\Scripts\\python.exe")
    else:
        python_path = "venv/bin/python"
        venv_exists = os.path.exists("venv/bin/python")
    
    if not venv_exists:
        print("❌ Virtual environment not found!")
        print("Please run setup first: python setup_venv.py")
        sys.exit(1)
    
    # Check if package_recorder.py exists
    if not os.path.exists("package_recorder.py"):
        print("❌ package_recorder.py not found!")
        print("Make sure you're in the correct directory.")
        sys.exit(1)
    
    print("🚀 Starting Package Recording App...")
    print("📹 Make sure your camera is not being used by another application")
    print("=" * 50)
    
    try:
        # Run the app using the virtual environment's Python
        subprocess.run([python_path, "package_recorder.py"], check=True)
    except subprocess.CalledProcessError as e:
        print(f"❌ Error running the application: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 Application stopped by user")
    except FileNotFoundError:
        print(f"❌ Python not found at {python_path}")
        print("Please run setup first: python setup_venv.py")
        sys.exit(1)

if __name__ == "__main__":
    run_app() 