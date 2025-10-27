#!/usr/bin/env python3
"""
Fix Recording Issues Script
==========================

This script identifies and fixes common recording issues that cause 257-byte files:
1. Camera connection problems
2. Video writer initialization issues
3. Frame writing errors
4. Codec compatibility issues
"""

import os
import sys
import cv2
import time
import datetime
import subprocess
import json
from pathlib import Path

def check_opencv_codecs():
    """Check available OpenCV codecs"""
    print("🔍 Checking OpenCV video codecs...")
    
    try:
        # Test common codecs
        codecs_to_test = [
            ('mp4v', 'MP4V'),
            ('XVID', 'XVID'),
            ('MJPG', 'MJPG'),
            ('H264', 'H264'),
            ('avc1', 'AVC1')
        ]
        
        available_codecs = []
        
        for codec_name, fourcc_name in codecs_to_test:
            try:
                fourcc = cv2.VideoWriter_fourcc(*codec_name)
                # Try to create a test writer
                test_file = "test_codec.mp4"
                writer = cv2.VideoWriter(test_file, fourcc, 30.0, (640, 480))
                if writer.isOpened():
                    available_codecs.append((codec_name, fourcc_name))
                    print(f"✅ {fourcc_name} codec available")
                else:
                    print(f"❌ {fourcc_name} codec not available")
                writer.release()
                
                # Clean up test file
                if os.path.exists(test_file):
                    os.remove(test_file)
                    
            except Exception as e:
                print(f"❌ {fourcc_name} codec test failed: {e}")
        
        return available_codecs
        
    except Exception as e:
        print(f"❌ Codec check failed: {e}")
        return []

def test_camera_capture():
    """Test camera capture functionality"""
    print("\n📷 Testing camera capture...")
    
    try:
        # Test local camera
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("❌ Local camera (index 0) not available")
            return False
        
        # Try to read a frame
        ret, frame = cap.read()
        if not ret or frame is None:
            print("❌ Cannot read frames from local camera")
            cap.release()
            return False
        
        print(f"✅ Local camera working - Frame size: {frame.shape}")
        cap.release()
        return True
        
    except Exception as e:
        print(f"❌ Camera test failed: {e}")
        return False

def test_video_recording():
    """Test video recording with different codecs"""
    print("\n🎬 Testing video recording...")
    
    available_codecs = check_opencv_codecs()
    if not available_codecs:
        print("❌ No codecs available for testing")
        return False
    
    # Test camera
    if not test_camera_capture():
        return False
    
    # Test recording with each available codec
    for codec_name, fourcc_name in available_codecs:
        print(f"\n🧪 Testing recording with {fourcc_name} codec...")
        
        try:
            # Create test filename
            test_file = f"test_recording_{codec_name}.mp4"
            
            # Initialize camera
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                print(f"❌ Cannot open camera for {fourcc_name} test")
                continue
            
            # Initialize video writer
            fourcc = cv2.VideoWriter_fourcc(*codec_name)
            writer = cv2.VideoWriter(test_file, fourcc, 15.0, (640, 480))
            
            if not writer.isOpened():
                print(f"❌ Cannot initialize video writer with {fourcc_name}")
                cap.release()
                continue
            
            # Record for 3 seconds
            print(f"   Recording 3 seconds with {fourcc_name}...")
            start_time = time.time()
            frame_count = 0
            
            while time.time() - start_time < 3.0:
                ret, frame = cap.read()
                if ret and frame is not None:
                    # Resize frame
                    frame = cv2.resize(frame, (640, 480))
                    writer.write(frame)
                    frame_count += 1
                else:
                    print(f"⚠️ Frame read failed during {fourcc_name} test")
                    break
                
                time.sleep(1/15)  # 15 FPS
            
            # Clean up
            cap.release()
            writer.release()
            
            # Check file size
            if os.path.exists(test_file):
                file_size = os.path.getsize(test_file)
                print(f"   📊 {fourcc_name}: {frame_count} frames, {file_size} bytes")
                
                if file_size > 1000:  # More than 1KB indicates success
                    print(f"✅ {fourcc_name} recording successful!")
                    
                    # Keep one successful test file for verification
                    if not os.path.exists("successful_test_recording.mp4"):
                        os.rename(test_file, "successful_test_recording.mp4")
                        print(f"   💾 Saved as successful_test_recording.mp4")
                    else:
                        os.remove(test_file)
                    
                    return True
                else:
                    print(f"❌ {fourcc_name} produced small file ({file_size} bytes)")
                    os.remove(test_file)
            else:
                print(f"❌ {fourcc_name} test file was not created")
        
        except Exception as e:
            print(f"❌ {fourcc_name} recording test failed: {e}")
            if 'cap' in locals():
                cap.release()
            if 'writer' in locals():
                writer.release()
    
    return False

def analyze_corrupted_files():
    """Analyze the corrupted 257-byte files"""
    print("\n🔍 Analyzing corrupted recording files...")
    
    recordings_dir = Path("recordings")
    if not recordings_dir.exists():
        print("❌ Recordings directory not found")
        return
    
    corrupted_files = []
    for mp4_file in recordings_dir.glob("*.mp4"):
        file_size = mp4_file.stat().st_size
        if file_size == 257:
            corrupted_files.append(mp4_file)
    
    print(f"📊 Found {len(corrupted_files)} corrupted files (257 bytes each)")
    
    if corrupted_files:
        # Analyze one file to see what's in it
        sample_file = corrupted_files[0]
        print(f"🔬 Analyzing sample file: {sample_file.name}")
        
        try:
            with open(sample_file, 'rb') as f:
                content = f.read()
            
            # Check if it's a valid MP4 header
            if content.startswith(b'\x00\x00\x00'):
                print("   📄 File contains MP4 header but no video data")
            else:
                print("   📄 File does not contain valid MP4 header")
            
            print(f"   📊 First 50 bytes: {content[:50]}")
            
        except Exception as e:
            print(f"   ❌ Cannot analyze file: {e}")
    
    return corrupted_files

def create_improved_recording_function():
    """Create an improved recording function with better error handling"""
    print("\n🔧 Creating improved recording function...")
    
    improved_code = '''
def start_recording_improved(self):
    """Improved recording start with comprehensive error handling"""
    # Use current QR code if available, otherwise use last scanned QR code
    qr_code_to_use = self.current_qr_code or self.last_qr_code
    
    if qr_code_to_use is None:
        messagebox.showwarning("⚠️ Warning", "No QR code detected. Please scan a QR code first.")
        return
    
    try:
        # Ensure camera is working
        if not hasattr(self, 'cap') or self.cap is None:
            messagebox.showerror("❌ Error", "Camera not initialized. Please connect camera first.")
            return
        
        # Test camera by reading a frame
        if hasattr(self.cap, 'read'):
            ret, test_frame = self.cap.read()
            if not ret or test_frame is None:
                messagebox.showerror("❌ Error", "Cannot read frames from camera. Check camera connection.")
                return
        
        # Create filename with timestamp and QR code
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_qr_code = "".join(c for c in qr_code_to_use if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename = f"{self.save_directory}/{safe_qr_code}_{timestamp}.mp4"
        
        # Ensure save directory exists
        os.makedirs(self.save_directory, exist_ok=True)
        
        # Use selected aspect ratio and dimensions
        width, height = self.video_width, self.video_height
        fps = max(1, min(30, self.target_fps))  # Ensure FPS is reasonable
        
        print(f"🎬 Starting recording: {filename}")
        print(f"   📊 Resolution: {width}x{height}")
        print(f"   📊 FPS: {fps}")
        
        # Try multiple codecs in order of preference
        codecs_to_try = [
            ('mp4v', 'MP4V - Standard'),
            ('XVID', 'XVID - Fallback'),
            ('MJPG', 'MJPG - Compatibility')
        ]
        
        self.video_writer = None
        
        for codec_name, codec_desc in codecs_to_try:
            try:
                fourcc = cv2.VideoWriter_fourcc(*codec_name)
                self.video_writer = cv2.VideoWriter(filename, fourcc, fps, (width, height))
                
                if self.video_writer.isOpened():
                    print(f"✅ Video writer initialized with {codec_desc}")
                    break
                else:
                    print(f"⚠️ {codec_desc} failed to initialize")
                    self.video_writer.release()
                    self.video_writer = None
                    
            except Exception as e:
                print(f"⚠️ {codec_desc} error: {e}")
                if self.video_writer:
                    self.video_writer.release()
                    self.video_writer = None
        
        if self.video_writer is None or not self.video_writer.isOpened():
            messagebox.showerror("❌ Error", 
                "Could not initialize video writer with any codec.\\n"
                "This may be due to:\\n"
                "1. Missing codec support\\n"
                "2. Invalid resolution settings\\n"
                "3. Insufficient disk space\\n"
                "4. File permission issues")
            return
        
        # Test writing a frame immediately
        if hasattr(self.cap, 'read'):
            ret, test_frame = self.cap.read()
            if ret and test_frame is not None:
                test_frame_resized = cv2.resize(test_frame, (width, height))
                try:
                    self.video_writer.write(test_frame_resized)
                    print("✅ Test frame written successfully")
                except Exception as e:
                    print(f"❌ Test frame write failed: {e}")
                    self.video_writer.release()
                    messagebox.showerror("❌ Error", f"Cannot write frames to video file: {e}")
                    return
        
        self.recording = True
        self.recording_duration = 0
        self.frame_count = 0
        
        # Update UI
        self.record_button.configure(
            text="⏹️ Stop Recording",
            fg_color="orange",
            hover_color="darkorange"
        )
        
        qr_source = "current" if self.current_qr_code else "last scanned"
        self.status_label.configure(text=f"🔴 Recording with {qr_source} QR code: {filename}")
        self.status_indicator.configure(text="🔴")
        
        print(f"✅ Recording started successfully: {filename}")
        
    except Exception as e:
        print(f"❌ Recording start error: {e}")
        if hasattr(self, 'video_writer') and self.video_writer:
            self.video_writer.release()
        messagebox.showerror("❌ Error", f"Failed to start recording: {str(e)}")

def update_camera_feed_improved(self):
    """Improved camera feed update with better error handling"""
    try:
        ret, frame = False, None
        
        # Handle different camera backends
        if hasattr(self, 'cap') and self.cap is not None:
            if self.cap == "ultimate":
                # Handle ultimate backend
                if self.ultimate_ffmpeg_camera:
                    ret, frame = self.ultimate_ffmpeg_camera.read()
            elif self.cap == "freshest":
                # Handle freshest frame backend
                if self.freshest_camera:
                    ret, frame = self.freshest_camera.get_latest_frame()
            elif self.cap == "multiprocess":
                # Handle multiprocess backend
                if self.multiprocess_camera:
                    ret, frame = self.multiprocess_camera.get_frame()
            elif hasattr(self.cap, 'read'):
                # Standard OpenCV VideoCapture
                ret, frame = self.cap.read()
            else:
                print(f"⚠️ Unknown camera backend: {self.cap}")
        
        if ret and frame is not None:
            # Flip frame horizontally for mirror effect
            frame = cv2.flip(frame, 1)
            
            # Only scan for QR codes on LOCAL cameras when not recording
            if not self.recording and self.camera_type == "local":
                self.scan_qr_codes(frame)
            
            # Resize frame for display
            if self.video_format == "9:16":
                display_width = 450
                display_height = 800
            else:
                display_width = 800
                display_height = 450
            
            frame_resized = cv2.resize(frame, (display_width, display_height))
            
            # Convert frame for display
            frame_rgb = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
            frame_pil = Image.fromarray(frame_rgb)
            frame_ctk = ctk.CTkImage(light_image=frame_pil, dark_image=frame_pil, 
                                   size=(display_width, display_height))
            
            # Update display
            self.camera_label.configure(image=frame_ctk, text="")
            self.camera_label.image = frame_ctk
            
            # Write frame to video if recording
            if self.recording and self.video_writer is not None:
                try:
                    # Prepare frame for recording
                    recording_frame = cv2.flip(frame, 1)  # Apply mirror effect
                    recording_frame = cv2.resize(recording_frame, (self.video_width, self.video_height))
                    
                    # Write frame
                    self.video_writer.write(recording_frame)
                    self.frame_count += 1
                    
                    # Update recording duration
                    if hasattr(self, 'recording_start_time'):
                        self.recording_duration = time.time() - self.recording_start_time
                    
                except Exception as e:
                    print(f"⚠️ Frame write error: {e}")
                    # Don't stop recording for individual frame errors
        else:
            # No frame available
            if self.recording:
                print("⚠️ No frame available during recording")
    
    except Exception as e:
        print(f"⚠️ Camera feed update error: {e}")
    
    # Schedule next update
    if hasattr(self, 'root'):
        self.root.after(33, self.update_camera_feed_improved)  # ~30 FPS
'''
    
    # Save the improved function to a file
    with open("improved_recording_functions.py", "w") as f:
        f.write(improved_code)
    
    print("✅ Improved recording functions saved to improved_recording_functions.py")
    return True

def cleanup_corrupted_files(corrupted_files, confirm=True):
    """Clean up corrupted 257-byte files"""
    if not corrupted_files:
        return
    
    print(f"\n🧹 Found {len(corrupted_files)} corrupted files to clean up")
    
    if confirm:
        response = input("Do you want to delete these corrupted files? (y/N): ")
        if response.lower() != 'y':
            print("Cleanup cancelled")
            return
    
    deleted_count = 0
    for file_path in corrupted_files:
        try:
            file_path.unlink()
            deleted_count += 1
            print(f"   🗑️ Deleted: {file_path.name}")
        except Exception as e:
            print(f"   ❌ Failed to delete {file_path.name}: {e}")
    
    print(f"✅ Deleted {deleted_count} corrupted files")

def main():
    """Main function to run all diagnostic and fix procedures"""
    print("🔧 Recording Issues Diagnostic and Fix Tool")
    print("=" * 50)
    
    # Check if we're in the right directory
    if not os.path.exists("package_recorder.py"):
        print("❌ Please run this script from the pythoncamera directory")
        return False
    
    # Step 1: Check OpenCV and codecs
    print("\n📋 Step 1: Checking OpenCV and codec support")
    available_codecs = check_opencv_codecs()
    
    # Step 2: Test camera functionality
    print("\n📋 Step 2: Testing camera functionality")
    camera_ok = test_camera_capture()
    
    # Step 3: Test video recording
    print("\n📋 Step 3: Testing video recording")
    recording_ok = test_video_recording()
    
    # Step 4: Analyze corrupted files
    print("\n📋 Step 4: Analyzing existing corrupted files")
    corrupted_files = analyze_corrupted_files()
    
    # Step 5: Create improved recording functions
    print("\n📋 Step 5: Creating improved recording functions")
    improvements_created = create_improved_recording_function()
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Diagnostic Summary:")
    print(f"   OpenCV Codecs: {len(available_codecs)} available")
    print(f"   Camera Test: {'✅ Pass' if camera_ok else '❌ Fail'}")
    print(f"   Recording Test: {'✅ Pass' if recording_ok else '❌ Fail'}")
    print(f"   Corrupted Files: {len(corrupted_files) if corrupted_files else 0} found")
    print(f"   Improvements: {'✅ Created' if improvements_created else '❌ Failed'}")
    
    # Recommendations
    print("\n💡 Recommendations:")
    
    if not camera_ok:
        print("   🔧 Fix camera connection issues before recording")
    
    if not recording_ok:
        print("   🔧 Install additional codecs or use different video format")
        print("   🔧 Check disk space and file permissions")
    
    if corrupted_files:
        print(f"   🧹 Clean up {len(corrupted_files)} corrupted files")
        cleanup_corrupted_files(corrupted_files, confirm=True)
    
    if available_codecs:
        print(f"   ✅ Use one of these working codecs: {[c[0] for c in available_codecs]}")
    
    # Next steps
    print("\n🚀 Next Steps:")
    print("   1. Apply the improved recording functions to package_recorder.py")
    print("   2. Test recording with a working codec")
    print("   3. Ensure camera connection is stable")
    print("   4. Check that QR codes are being detected properly")
    
    return camera_ok and recording_ok

if __name__ == "__main__":
    try:
        success = main()
        if success:
            print("\n🎉 All tests passed! Recording should work properly now.")
        else:
            print("\n⚠️ Some issues found. Please address the recommendations above.")
        
        sys.exit(0 if success else 1)
        
    except KeyboardInterrupt:
        print("\n👋 Diagnostic cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Diagnostic failed: {e}")
        sys.exit(1)


