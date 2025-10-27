#!/usr/bin/env python3
"""
Quick Camera Test
================

Test to verify camera is working and can be accessed properly.
"""

import cv2
import platform

def test_camera_access():
    """Test basic camera access"""
    print("🔍 Testing camera access...")
    
    # Test different camera initialization methods
    camera_methods = []
    
    if platform.system() == "Darwin":  # macOS
        camera_methods = [
            (0, cv2.CAP_AVFOUNDATION, "AVFoundation (macOS)"),
            (0, cv2.CAP_ANY, "Default (macOS)"),
            (1, cv2.CAP_AVFOUNDATION, "AVFoundation Camera 1"),
        ]
    else:
        camera_methods = [
            (0, cv2.CAP_ANY, "Default Camera"),
            (0, cv2.CAP_V4L2, "V4L2 (Linux)"),
            (1, cv2.CAP_ANY, "Camera 1"),
        ]
    
    working_cameras = []
    
    for index, backend, name in camera_methods:
        try:
            print(f"   Testing {name}...")
            cap = cv2.VideoCapture(index, backend)
            
            if cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None:
                    print(f"   ✅ {name} - Working! Frame size: {frame.shape}")
                    working_cameras.append((index, backend, name))
                else:
                    print(f"   ❌ {name} - Opens but no frames")
                cap.release()
            else:
                print(f"   ❌ {name} - Failed to open")
                
        except Exception as e:
            print(f"   ❌ {name} - Error: {e}")
    
    return working_cameras

def main():
    """Main test function"""
    print("🧪 Quick Camera Test")
    print("=" * 20)
    
    working_cameras = test_camera_access()
    
    print(f"\n📊 Results:")
    print(f"   Working cameras: {len(working_cameras)}")
    
    if working_cameras:
        print("   ✅ Camera access is working!")
        print("   📋 Working configurations:")
        for index, backend, name in working_cameras:
            print(f"      • {name} (index: {index})")
        
        print("\n💡 Recommendation:")
        print("   • Your camera hardware is working")
        print("   • The issue is in the dual camera mode logic")
        print("   • Try switching to 'Local Camera' mode instead of 'Vertical (Dual)'")
        
        return True
    else:
        print("   ❌ No working cameras found")
        print("\n🔧 Troubleshooting:")
        print("   • Check camera permissions in System Settings")
        print("   • Close other apps that might be using the camera")
        print("   • Try restarting your computer")
        
        return False

if __name__ == "__main__":
    try:
        success = main()
        exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n👋 Test cancelled")
        exit(1)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        exit(1)


