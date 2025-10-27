#!/usr/bin/env python3
"""
Setup script to create virtual environment and install dependencies
for the Package Recording App
"""

import subprocess
import sys
import os
import platform

def run_command(command, description):
    """Run a shell command and handle errors"""
    print(f"\n{description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, 
                              capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error during {description}")
        print(f"Error: {e.stderr}")
        return False

def setup_virtual_environment():
    """Set up virtual environment and install dependencies"""
    print("🚀 Setting up Package Recording App Environment")
    print("=" * 50)
    
    # Check Python version
    python_version = sys.version_info
    if python_version.major < 3 or (python_version.major == 3 and python_version.minor < 7):
        print("❌ Python 3.7 or higher is required")
        sys.exit(1)
    
    print(f"✅ Python {python_version.major}.{python_version.minor}.{python_version.micro} detected")
    
    # Create virtual environment
    venv_path = "venv"
    if not os.path.exists(venv_path):
        if not run_command("python3 -m venv venv", "Creating virtual environment"):
            print("❌ Failed to create virtual environment")
            sys.exit(1)
    else:
        print("✅ Virtual environment already exists")
    
    # Determine activation script based on OS
    system = platform.system()
    if system == "Windows":
        activate_script = "venv\\Scripts\\activate"
        pip_command = "venv\\Scripts\\pip"
        python_command = "venv\\Scripts\\python"
    else:
        activate_script = "source venv/bin/activate"
        pip_command = "venv/bin/pip"
        python_command = "venv/bin/python"
    
    # Upgrade pip
    if not run_command(f"{pip_command} install --upgrade pip", "Upgrading pip"):
        print("⚠️ Warning: Failed to upgrade pip, continuing anyway")
    
    # Install requirements
    if not run_command(f"{pip_command} install -r requirements.txt", "Installing Python dependencies"):
        print("❌ Failed to install Python dependencies")
        sys.exit(1)
    
    # Install system dependencies based on OS
    print("\n📋 System Dependencies:")
    if system == "Darwin":  # macOS
        print("For macOS, you need to install zbar:")
        print("Run: brew install zbar")
        print("If you don't have Homebrew, install it from: https://brew.sh/")
    elif system == "Linux":
        print("For Linux (Ubuntu/Debian), you need to install zbar:")
        print("Run: sudo apt-get install libzbar0")
    elif system == "Windows":
        print("For Windows, the Python packages should be sufficient.")
        print("If you encounter issues, you may need Visual C++ redistributables.")
    
    print("\n🎉 Setup Complete!")
    print("=" * 50)
    print("To run the application:")
    print(f"1. Activate virtual environment: {activate_script}")
    print(f"2. Run the app: {python_command} package_recorder.py")
    print("\nOr use the run script: python run_app.py")

if __name__ == "__main__":
    setup_virtual_environment() 