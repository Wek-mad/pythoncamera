#!/usr/bin/env python3
"""
Quick Recording Fix Test
======================

This script tests if the recording fix is working by:
1. Testing camera functionality
2. Testing video writer
3. Creating a small test recording
"""

import cv2
import os
import time
import datetime

def test_camera():
    """Test if camera is working"""
    print("📷 Testing camera...")
    
    try:
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("❌ Camera not available")
            return False, None
        
        ret, frame = cap.read()
        if not ret or frame is None:
            print("❌ Cannot read frames from camera")
            cap.release()
            return False, None
        
        print(f"✅ Camera working - Frame size: {frame.shape}")
        return True, cap
        
    except Exception as e:
        print(f"❌ Camera test failed: {e}")
        return False, None

def test_video_writer(frame, width=640, height=480):
    """Test video writer with a sample frame"""
    print("🎬 Testing video writer...")
    
    # Create test filename
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    test_file = f"test_recording_{timestamp}.mp4"
    
    # Try different codecs
    codecs_to_try = [
        ('mp4v', 'MP4V'),
        ('XVID', 'XVID'),
        ('MJPG', 'MJPG')
    ]
    
    for codec_name, codec_desc in codecs_to_try:
        try:
            print(f"   Testing {codec_desc}...")
            
            fourcc = cv2.VideoWriter_fourcc(*codec_name)
            writer = cv2.VideoWriter(test_file, fourcc, 15.0, (width, height))
            
            if not writer.isOpened():
                print(f"   ❌ {codec_desc} writer failed to open")
                continue
            
            # Write test frame
            test_frame = cv2.resize(frame, (width, height))
            writer.write(test_frame)
            writer.release()
            
            # Check file size
            if os.path.exists(test_file):
                file_size = os.path.getsize(test_file)
                print(f"   📊 {codec_desc}: {file_size} bytes")
                
                if file_size > 1000:  # More than 1KB
                    print(f"✅ {codec_desc} working!")
                    # Keep this test file
                    final_name = f"recording_test_success_{codec_name}.mp4"
                    os.rename(test_file, final_name)
                    print(f"   💾 Saved as {final_name}")
                    return True, codec_name
                else:
                    print(f"   ❌ {codec_desc} file too small")
                    os.remove(test_file)
            else:
                print(f"   ❌ {codec_desc} file not created")
                
        except Exception as e:
            print(f"   ❌ {codec_desc} error: {e}")
    
    return False, None

def create_test_recording(cap, codec='mp4v', duration=5):
    """Create a test recording"""
    print(f"\n🎥 Creating {duration}-second test recording...")
    
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"full_test_recording_{timestamp}.mp4"
    
    try:
        # Initialize writer
        fourcc = cv2.VideoWriter_fourcc(*codec)
        writer = cv2.VideoWriter(filename, fourcc, 15.0, (640, 480))
        
        if not writer.isOpened():
            print("❌ Cannot initialize video writer for full test")
            return False
        
        print(f"   📁 Recording to: {filename}")
        
        start_time = time.time()
        frame_count = 0
        
        while time.time() - start_time < duration:
            ret, frame = cap.read()
            if ret and frame is not None:
                # Process frame like the app does
                frame = cv2.flip(frame, 1)  # Mirror effect
                frame = cv2.resize(frame, (640, 480))
                
                writer.write(frame)
                frame_count += 1
                
                # Show progress
                if frame_count % 30 == 0:  # Every 2 seconds at 15fps
                    elapsed = time.time() - start_time
                    print(f"   📊 {frame_count} frames, {elapsed:.1f}s")
            else:
                print("⚠️ Frame read failed during recording")
                break
            
            time.sleep(1/15)  # 15 FPS
        
        writer.release()
        
        # Check final file
        if os.path.exists(filename):
            file_size = os.path.getsize(filename)
            print(f"✅ Test recording complete!")
            print(f"   📊 Frames: {frame_count}")
            print(f"   📊 Duration: {duration}s")
            print(f"   📊 File size: {file_size:,} bytes ({file_size/1024/1024:.1f} MB)")
            print(f"   📁 File: {filename}")
            
            if file_size > 100000:  # More than 100KB
                print("🎉 Recording test PASSED!")
                return True
            else:
                print("❌ File size too small - recording may have failed")
                return False
        else:
            print("❌ Recording file was not created")
            return False
            
    except Exception as e:
        print(f"❌ Recording test failed: {e}")
        return False

def main():
    """Main test function"""
    print("🧪 Recording Fix Test")
    print("=" * 25)
    
    # Test 1: Camera
    camera_ok, cap = test_camera()
    if not camera_ok:
        print("❌ Cannot proceed without working camera")
        return False
    
    try:
        # Test 2: Video Writer
        ret, frame = cap.read()
        if ret and frame is not None:
            writer_ok, best_codec = test_video_writer(frame)
            if not writer_ok:
                print("❌ Video writer tests failed")
                return False
        else:
            print("❌ Cannot get frame for video writer test")
            return False
        
        # Test 3: Full Recording
        recording_ok = create_test_recording(cap, best_codec)
        
        # Summary
        print("\n" + "=" * 25)
        print("📊 Test Results:")
        print(f"   Camera: {'✅' if camera_ok else '❌'}")
        print(f"   Video Writer: {'✅' if writer_ok else '❌'} (best: {best_codec})")
        print(f"   Full Recording: {'✅' if recording_ok else '❌'}")
        
        if camera_ok and writer_ok and recording_ok:
            print("\n🎉 ALL TESTS PASSED!")
            print("Your recording should now work properly.")
            print("\n💡 Tips:")
            print("   • Make sure camera is connected before starting recording")
            print("   • Scan QR code before recording")
            print("   • Check that video files are now several MB in size")
        else:
            print("\n⚠️ Some tests failed. Check the errors above.")
        
        return camera_ok and writer_ok and recording_ok
        
    finally:
        if cap:
            cap.release()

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


