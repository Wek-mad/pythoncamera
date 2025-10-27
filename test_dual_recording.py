#!/usr/bin/env python3
"""
Test script for Dual Camera Recording
Validates dual camera recording functionality and file integrity
"""

import cv2
import os
import numpy as np
import time
from datetime import datetime

def test_video_file_integrity(video_path):
    """Test if a video file is valid and readable"""
    print(f"🔍 Testing video file: {video_path}")
    
    if not os.path.exists(video_path):
        print(f"❌ File does not exist: {video_path}")
        return False
    
    # Check file size
    file_size = os.path.getsize(video_path)
    print(f"📏 File size: {file_size:,} bytes")
    
    if file_size == 0:
        print("❌ File is empty (0 bytes)")
        return False
    
    if file_size < 1000:  # Less than 1KB is suspicious
        print("⚠️ File is very small, may be corrupted")
    
    # Try to open with OpenCV
    try:
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            print("❌ Cannot open video file with OpenCV")
            return False
        
        # Get video properties
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        print(f"📊 Video properties:")
        print(f"   📐 Dimensions: {width}x{height}")
        print(f"   🎞️ Frame count: {frame_count}")
        print(f"   📈 FPS: {fps}")
        
        if frame_count == 0:
            print("❌ No frames in video file")
            cap.release()
            return False
        
        # Try to read first few frames
        frames_read = 0
        for i in range(min(10, frame_count)):  # Test first 10 frames
            ret, frame = cap.read()
            if ret and frame is not None:
                frames_read += 1
            else:
                break
        
        cap.release()
        
        print(f"✅ Successfully read {frames_read} frames")
        
        if frames_read == 0:
            print("❌ Could not read any frames")
            return False
        
        print("✅ Video file appears to be valid")
        return True
        
    except Exception as e:
        print(f"❌ Error testing video file: {e}")
        return False

def create_test_dual_frame():
    """Create a test dual camera frame for validation"""
    # Create mock local camera frame (top)
    local_frame = np.zeros((360, 640, 3), dtype=np.uint8)
    local_frame[:] = (50, 100, 150)  # Blue-ish color
    cv2.putText(local_frame, "LOCAL CAMERA", (50, 180), 
                cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)
    cv2.putText(local_frame, datetime.now().strftime("%H:%M:%S"), (400, 50), 
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
    
    # Create mock RTSP camera frame (bottom)
    rtsp_frame = np.zeros((360, 640, 3), dtype=np.uint8)
    rtsp_frame[:] = (150, 50, 100)  # Reddish color
    cv2.putText(rtsp_frame, "RTSP CAMERA", (50, 180), 
                cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)
    cv2.putText(rtsp_frame, "10.10.10.122", (400, 50), 
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
    
    # Combine vertically (like dual camera mode)
    combined_frame = np.vstack([local_frame, rtsp_frame])
    
    return combined_frame

def test_dual_recording_simulation():
    """Simulate dual camera recording to test the process"""
    print("🎬 DUAL CAMERA RECORDING SIMULATION")
    print("=" * 50)
    
    # Test parameters
    output_file = "test_dual_recording.mp4"
    duration = 5  # seconds
    fps = 15
    width, height = 720, 1280  # 9:16 format
    
    print(f"📋 Test parameters:")
    print(f"   📁 Output file: {output_file}")
    print(f"   ⏱️ Duration: {duration} seconds")
    print(f"   📈 FPS: {fps}")
    print(f"   📐 Dimensions: {width}x{height}")
    
    try:
        # Initialize video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        writer = cv2.VideoWriter(output_file, fourcc, fps, (width, height))
        
        if not writer.isOpened():
            print("❌ Could not initialize video writer")
            return False
        
        print("✅ Video writer initialized")
        
        # Generate and write frames
        total_frames = duration * fps
        print(f"🎞️ Writing {total_frames} frames...")
        
        for i in range(total_frames):
            # Create test dual frame
            dual_frame = create_test_dual_frame()
            
            # Add frame counter
            cv2.putText(dual_frame, f"Frame: {i+1}/{total_frames}", (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            
            # Resize to recording dimensions (like the app does)
            recording_frame = cv2.resize(dual_frame, (width, height))
            
            # Write frame
            writer.write(recording_frame)
            
            # Progress update
            if (i + 1) % 15 == 0:
                print(f"   📹 Progress: {i+1}/{total_frames} frames written")
        
        writer.release()
        print("✅ Recording simulation complete")
        
        # Test the created file
        print("\n🔍 TESTING CREATED FILE:")
        print("-" * 30)
        is_valid = test_video_file_integrity(output_file)
        
        if is_valid:
            print("🎉 Dual camera recording simulation successful!")
        else:
            print("❌ Dual camera recording simulation failed!")
        
        # Cleanup
        try:
            if os.path.exists(output_file):
                os.remove(output_file)
                print("🧹 Test file cleaned up")
        except:
            pass
        
        return is_valid
        
    except Exception as e:
        print(f"❌ Recording simulation error: {e}")
        return False

def analyze_recent_recordings():
    """Analyze recent recordings in the recordings folder"""
    print("\n📁 ANALYZING RECENT RECORDINGS")
    print("=" * 40)
    
    recordings_dir = "recordings"
    if not os.path.exists(recordings_dir):
        print(f"❌ Recordings directory not found: {recordings_dir}")
        return
    
    # Get all mp4 files
    video_files = [f for f in os.listdir(recordings_dir) if f.endswith('.mp4')]
    
    if not video_files:
        print("❌ No video files found in recordings directory")
        return
    
    # Sort by modification time (newest first)
    video_files.sort(key=lambda x: os.path.getmtime(os.path.join(recordings_dir, x)), reverse=True)
    
    print(f"📊 Found {len(video_files)} video files")
    
    # Analyze recent files (up to 5)
    for i, filename in enumerate(video_files[:5]):
        print(f"\n📹 File {i+1}: {filename}")
        file_path = os.path.join(recordings_dir, filename)
        
        # Get file info
        file_size = os.path.getsize(file_path)
        mod_time = datetime.fromtimestamp(os.path.getmtime(file_path))
        
        print(f"   📅 Created: {mod_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"   📏 Size: {file_size:,} bytes")
        
        # Test file integrity
        is_valid = test_video_file_integrity(file_path)
        
        if not is_valid:
            print(f"   ⚠️ This file appears to be corrupted!")
        
        print()

def provide_troubleshooting_tips():
    """Provide troubleshooting tips for dual camera recording"""
    print("\n🔧 DUAL CAMERA RECORDING TROUBLESHOOTING")
    print("=" * 50)
    
    print("🎯 COMMON ISSUES AND SOLUTIONS:")
    print("-" * 35)
    
    issues = [
        {
            "issue": "Empty or very small video files",
            "causes": [
                "No frames being written to video writer",
                "Video writer not properly initialized",
                "Invalid frame dimensions"
            ],
            "solutions": [
                "Check console for 'Dual recording progress' messages",
                "Verify both cameras are connected and working",
                "Ensure QR code is detected before recording"
            ]
        },
        {
            "issue": "Video files won't play",
            "causes": [
                "Incorrect codec or format",
                "Corrupted frames during recording",
                "Mismatched dimensions"
            ],
            "solutions": [
                "Try different video players (VLC, QuickTime)",
                "Check recording dimensions match video format",
                "Restart the application and try again"
            ]
        },
        {
            "issue": "Only one camera visible in recording",
            "causes": [
                "One camera not connected properly",
                "Frame combination failing",
                "Backend not supporting dual mode"
            ],
            "solutions": [
                "Check both camera connections",
                "Switch RTSP backend to 'multiprocess'",
                "Verify RTSP URL is correct"
            ]
        }
    ]
    
    for i, item in enumerate(issues, 1):
        print(f"\n{i}. {item['issue']}")
        print("   Possible causes:")
        for cause in item['causes']:
            print(f"     • {cause}")
        print("   Solutions:")
        for solution in item['solutions']:
            print(f"     ✅ {solution}")
    
    print("\n💡 ADDITIONAL TIPS:")
    print("-" * 20)
    print("• Use 'multiprocess' backend for RTSP cameras")
    print("• Ensure stable network connection for RTSP")
    print("• Check console output for error messages")
    print("• Try recording shorter videos first (5-10 seconds)")
    print("• Verify QR code detection is working before recording")

if __name__ == "__main__":
    print("🎬 DUAL CAMERA RECORDING TEST SUITE")
    print("=" * 60)
    print("🎯 This script tests dual camera recording functionality")
    print("   and helps diagnose issues with bad video files.")
    print()
    
    try:
        # Run recording simulation
        simulation_success = test_dual_recording_simulation()
        
        # Analyze existing recordings
        analyze_recent_recordings()
        
        # Provide troubleshooting tips
        provide_troubleshooting_tips()
        
        print("\n" + "=" * 60)
        print("🎉 DUAL CAMERA RECORDING TEST COMPLETE!")
        print("-" * 40)
        
        if simulation_success:
            print("✅ Recording simulation: PASSED")
            print("🎬 Dual camera recording should work correctly")
        else:
            print("❌ Recording simulation: FAILED")
            print("🔧 Check the troubleshooting tips above")
        
        print("\n📋 NEXT STEPS:")
        print("1. Run the enhanced app: python run_enhanced_app.py")
        print("2. Switch to dual camera mode")
        print("3. Record a short test video")
        print("4. Check console output for debugging info")
        print("5. Verify the created video file plays correctly")
        
    except Exception as e:
        print(f"\n❌ Test suite failed: {e}")
        import traceback
        traceback.print_exc()

