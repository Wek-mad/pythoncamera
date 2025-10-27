#!/usr/bin/env python3
"""
Test script to diagnose app startup issues
"""

import sys
import traceback
import signal

def timeout_handler(signum, frame):
    print("⏰ Test timeout - GUI might be hanging")
    sys.exit(1)

def test_app_startup():
    """Test the app startup step by step"""
    print("🔧 APP STARTUP DIAGNOSTIC TEST")
    print("=" * 40)
    
    try:
        # Set timeout for GUI test
        signal.signal(signal.SIGALRM, timeout_handler)
        signal.alarm(10)  # 10 second timeout
        
        print("1️⃣ Testing imports...")
        from package_recorder import EnhancedPackageRecorderApp
        print("   ✅ Imports successful")
        
        print("2️⃣ Testing app initialization...")
        app = EnhancedPackageRecorderApp()
        print("   ✅ App initialization successful")
        
        print("3️⃣ Testing first camera update...")
        app.update_camera_feed()
        print("   ✅ First camera update successful")
        
        print("4️⃣ Testing GUI setup...")
        # Check if essential GUI components exist
        if hasattr(app, 'root') and app.root:
            print("   ✅ Root window exists")
        if hasattr(app, 'camera_label') and app.camera_label:
            print("   ✅ Camera label exists")
        if hasattr(app, 'record_button') and app.record_button:
            print("   ✅ Record button exists")
        
        print("5️⃣ Testing adaptive timing attributes...")
        if hasattr(app, 'last_frame_time'):
            print(f"   ✅ last_frame_time: {app.last_frame_time}")
        if hasattr(app, 'target_frame_interval'):
            print(f"   ✅ target_frame_interval: {app.target_frame_interval}")
        if hasattr(app, 'adaptive_delay'):
            print(f"   ✅ adaptive_delay: {app.adaptive_delay}")
        
        print("6️⃣ Testing frame processing...")
        # Try to process a few frames
        for i in range(3):
            try:
                app.update_camera_feed()
                print(f"   ✅ Frame update {i+1} successful")
            except Exception as e:
                print(f"   ❌ Frame update {i+1} failed: {e}")
                break
        
        print("7️⃣ Testing GUI mainloop (2 second test)...")
        # Test the GUI loop briefly
        app.root.after(2000, app.root.quit)  # Quit after 2 seconds
        app.root.mainloop()
        print("   ✅ GUI mainloop test successful")
        
        signal.alarm(0)  # Cancel timeout
        print("\n🎉 ALL TESTS PASSED!")
        print("✅ App should start successfully")
        
        return True
        
    except Exception as e:
        signal.alarm(0)  # Cancel timeout
        print(f"\n❌ TEST FAILED: {e}")
        print("\n📋 Full traceback:")
        traceback.print_exc()
        
        print(f"\n🔧 DIAGNOSIS:")
        if "time" in str(e).lower():
            print("   • Issue with timing/time module")
        if "attribute" in str(e).lower():
            print("   • Missing attribute issue")
        if "gui" in str(e).lower() or "tkinter" in str(e).lower():
            print("   • GUI/Tkinter issue")
        if "camera" in str(e).lower():
            print("   • Camera initialization issue")
        
        return False

def test_minimal_gui():
    """Test minimal GUI without camera"""
    print("\n🖼️ MINIMAL GUI TEST")
    print("=" * 25)
    
    try:
        import customtkinter as ctk
        
        print("1️⃣ Creating minimal GUI...")
        root = ctk.CTk()
        root.title("Test GUI")
        root.geometry("300x200")
        
        label = ctk.CTkLabel(root, text="Test GUI Working")
        label.pack(pady=20)
        
        button = ctk.CTkButton(root, text="Close", command=root.quit)
        button.pack(pady=10)
        
        print("2️⃣ Testing GUI display (2 seconds)...")
        root.after(2000, root.quit)
        root.mainloop()
        
        print("   ✅ Minimal GUI test successful")
        return True
        
    except Exception as e:
        print(f"   ❌ Minimal GUI test failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 ENHANCED PACKAGE RECORDER - STARTUP DIAGNOSTIC")
    print("=" * 60)
    
    # Test minimal GUI first
    gui_ok = test_minimal_gui()
    
    if gui_ok:
        # Test full app
        app_ok = test_app_startup()
        
        if app_ok:
            print("\n🎊 CONCLUSION: App should work fine!")
            print("   Try running: python run_enhanced_app.py")
        else:
            print("\n⚠️ CONCLUSION: App has startup issues")
            print("   Check the error details above")
    else:
        print("\n❌ CONCLUSION: Basic GUI issues detected")
        print("   Check CustomTkinter installation")
    
    print("\n📋 If issues persist:")
    print("   1. Check all dependencies are installed")
    print("   2. Try running with: venv/bin/python package_recorder.py")
    print("   3. Check console output for specific errors")

