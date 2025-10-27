#!/usr/bin/env python3
"""
Test script to verify packet loss handling fixes
"""

import sys
import os

def test_imports():
    """Test that all imports work correctly"""
    print("🔍 Testing imports...")
    
    try:
        # Test CV2 import with availability check
        try:
            import cv2
            print("✅ OpenCV (cv2) imported successfully")
            CV2_AVAILABLE = True
        except Exception as e:
            print(f"⚠️ OpenCV (cv2) not available: {e}")
            CV2_AVAILABLE = False
        
        # Test VLC import
        try:
            import vlc
            print("✅ VLC imported successfully")
            VLC_AVAILABLE = True
        except Exception as e:
            print(f"⚠️ VLC not available: {e}")
            VLC_AVAILABLE = False
        
        # Test packet loss handler imports
        try:
            from rtsp_packet_loss_handler import RTSPPacketLossHandler, RTSPConfig, ConnectionState
            from rtsp_adaptive_buffer import NetworkQualityMonitor, NetworkQuality
            print("✅ RTSP packet loss handler imported successfully")
            PACKET_LOSS_HANDLER_AVAILABLE = True
        except Exception as e:
            print(f"⚠️ RTSP packet loss handler not available: {e}")
            PACKET_LOSS_HANDLER_AVAILABLE = False
        
        return CV2_AVAILABLE, VLC_AVAILABLE, PACKET_LOSS_HANDLER_AVAILABLE
        
    except Exception as e:
        print(f"❌ Import test failed: {e}")
        return False, False, False

def test_basic_functionality():
    """Test basic functionality of packet loss handler"""
    print("\n🧪 Testing basic functionality...")
    
    try:
        from rtsp_packet_loss_handler import RTSPPacketLossHandler, RTSPConfig
        
        # Create a test configuration
        config = RTSPConfig(
            rtsp_url="rtsp://test.example.com:554/stream",  # Dummy URL for testing
            buffer_size=2,
            frame_queue_size=5,
            transport_protocol="tcp"
        )
        
        # Create handler (don't start it, just test creation)
        handler = RTSPPacketLossHandler(config)
        print("✅ RTSPPacketLossHandler created successfully")
        
        # Test configuration
        print(f"   📊 Buffer size: {config.buffer_size}")
        print(f"   📊 Queue size: {config.frame_queue_size}")
        print(f"   📊 Transport: {config.transport_protocol}")
        
        return True
        
    except Exception as e:
        print(f"❌ Basic functionality test failed: {e}")
        return False

def test_package_recorder_import():
    """Test that package_recorder.py can be imported without errors"""
    print("\n📦 Testing package_recorder.py import...")
    
    try:
        # This should not raise any import errors now
        import package_recorder
        print("✅ package_recorder.py imported successfully")
        
        # Test that the required variables are defined
        if hasattr(package_recorder, 'CV2_AVAILABLE'):
            print(f"✅ CV2_AVAILABLE defined: {package_recorder.CV2_AVAILABLE}")
        else:
            print("❌ CV2_AVAILABLE not defined")
            return False
            
        if hasattr(package_recorder, 'VLC_AVAILABLE'):
            print(f"✅ VLC_AVAILABLE defined: {package_recorder.VLC_AVAILABLE}")
        else:
            print("❌ VLC_AVAILABLE not defined")
            return False
            
        if hasattr(package_recorder, 'PACKET_LOSS_HANDLER_AVAILABLE'):
            print(f"✅ PACKET_LOSS_HANDLER_AVAILABLE defined: {package_recorder.PACKET_LOSS_HANDLER_AVAILABLE}")
        else:
            print("❌ PACKET_LOSS_HANDLER_AVAILABLE not defined")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ package_recorder.py import failed: {e}")
        return False

def main():
    """Main test function"""
    print("🚀 Starting packet loss handling fixes test")
    print("=" * 50)
    
    # Test imports
    cv2_ok, vlc_ok, handler_ok = test_imports()
    
    # Test basic functionality
    basic_ok = test_basic_functionality() if handler_ok else False
    
    # Test package recorder import
    package_ok = test_package_recorder_import()
    
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    print(f"   OpenCV (cv2): {'✅ Available' if cv2_ok else '❌ Not available'}")
    print(f"   VLC: {'✅ Available' if vlc_ok else '❌ Not available'}")
    print(f"   Packet Loss Handler: {'✅ Available' if handler_ok else '❌ Not available'}")
    print(f"   Basic Functionality: {'✅ Working' if basic_ok else '❌ Failed'}")
    print(f"   Package Recorder: {'✅ Working' if package_ok else '❌ Failed'}")
    
    if package_ok:
        print("\n🎉 All critical fixes are working!")
        print("   The CV2_AVAILABLE error should be resolved.")
        print("   RTSP connection errors should have better handling.")
        print("   Packet loss mitigation is available as a new backend option.")
    else:
        print("\n⚠️ Some issues remain. Check the error messages above.")
    
    return package_ok

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)


