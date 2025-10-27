#!/usr/bin/env python3
"""
Apply Recording Fix Script
=========================

This script applies the necessary fixes to package_recorder.py to resolve
the 257-byte recording issue.
"""

import os
import shutil
import datetime

def backup_original_file():
    """Create a backup of the original package_recorder.py"""
    original_file = "package_recorder.py"
    backup_file = f"package_recorder_backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.py"
    
    try:
        shutil.copy2(original_file, backup_file)
        print(f"✅ Backup created: {backup_file}")
        return backup_file
    except Exception as e:
        print(f"❌ Failed to create backup: {e}")
        return None

def apply_recording_fixes():
    """Apply the recording fixes to package_recorder.py"""
    print("🔧 Applying recording fixes to package_recorder.py...")
    
    # Create backup first
    backup_file = backup_original_file()
    if not backup_file:
        print("❌ Cannot proceed without backup")
        return False
    
    try:
        # Read the current file
        with open("package_recorder.py", "r") as f:
            content = f.read()
        
        # Apply fixes
        fixes_applied = []
        
        # Fix 1: Improve start_recording function with better error handling
        if "def start_recording(self):" in content:
            # Find and replace the start_recording function
            start_marker = "def start_recording(self):"
            end_marker = "def stop_recording(self):"
            
            start_pos = content.find(start_marker)
            end_pos = content.find(end_marker)
            
            if start_pos != -1 and end_pos != -1:
                improved_start_recording = '''def start_recording(self):
        """Enhanced recording start with comprehensive error handling"""
        # Use current QR code if available, otherwise use last scanned QR code
        qr_code_to_use = self.current_qr_code or self.last_qr_code
        
        if qr_code_to_use is None:
            messagebox.showwarning("⚠️ Warning", "No QR code detected. Please scan a QR code first.")
            return
        
        try:
            # Ensure camera is working BEFORE starting recording
            if not hasattr(self, 'cap') or self.cap is None:
                messagebox.showerror("❌ Error", "Camera not initialized. Please connect camera first.")
                return
            
            # Test camera by reading a frame
            test_frame_success = False
            if hasattr(self.cap, 'read') and callable(self.cap.read):
                try:
                    ret, test_frame = self.cap.read()
                    if ret and test_frame is not None:
                        test_frame_success = True
                        print("✅ Camera test successful - frames available")
                    else:
                        print("⚠️ Camera test failed - no frames available")
                except Exception as e:
                    print(f"⚠️ Camera test error: {e}")
            elif self.cap in ["ultimate", "freshest", "multiprocess", "vlc", "vlc_ultra"]:
                # Special backends - assume they work if connected
                test_frame_success = True
                print(f"✅ Special backend ({self.cap}) - assuming operational")
            
            if not test_frame_success:
                messagebox.showerror("❌ Error", 
                    "Cannot read frames from camera. Please check:\\n"
                    "1. Camera connection\\n"
                    "2. Camera permissions\\n"
                    "3. Camera is not being used by another application")
                return
            
            # Create filename with timestamp and QR code
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_qr_code = "".join(c for c in qr_code_to_use if c.isalnum() or c in (' ', '-', '_')).rstrip()
            filename = f"{self.save_directory}/{safe_qr_code}_{timestamp}.mp4"
            
            # Ensure save directory exists
            os.makedirs(self.save_directory, exist_ok=True)
            
            # Use selected aspect ratio and dimensions
            width, height = self.video_width, self.video_height
            fps = max(5, min(30, self.target_fps))  # Ensure FPS is reasonable (5-30)
            
            print(f"🎬 Starting recording:")
            print(f"   📁 File: {filename}")
            print(f"   📊 Resolution: {width}x{height}")
            print(f"   📊 FPS: {fps}")
            print(f"   🏷️ QR Code: {qr_code_to_use[:50]}")
            
            # Try multiple codecs in order of preference
            codecs_to_try = [
                ('mp4v', 'MP4V (Standard)'),
                ('XVID', 'XVID (Fallback)'),
                ('MJPG', 'MJPG (Compatibility)')
            ]
            
            self.video_writer = None
            
            for codec_name, codec_desc in codecs_to_try:
                try:
                    if not CV2_AVAILABLE:
                        print("❌ OpenCV not available - cannot initialize video writer")
                        break
                    
                    fourcc = cv2.VideoWriter_fourcc(*codec_name)
                    self.video_writer = cv2.VideoWriter(filename, fourcc, fps, (width, height))
                    
                    if self.video_writer and self.video_writer.isOpened():
                        print(f"✅ Video writer initialized with {codec_desc}")
                        break
                    else:
                        print(f"⚠️ {codec_desc} failed to initialize")
                        if self.video_writer:
                            self.video_writer.release()
                        self.video_writer = None
                        
                except Exception as e:
                    print(f"⚠️ {codec_desc} error: {e}")
                    if self.video_writer:
                        self.video_writer.release()
                    self.video_writer = None
            
            if not CV2_AVAILABLE:
                messagebox.showerror("❌ Error", 
                    "OpenCV is not available. Cannot initialize video recording.\\n"
                    "Please install OpenCV: pip install opencv-python")
                return
            
            if self.video_writer is None or not self.video_writer.isOpened():
                messagebox.showerror("❌ Error", 
                    "Could not initialize video writer with any codec.\\n\\n"
                    "This may be due to:\\n"
                    "• Missing codec support\\n"
                    "• Invalid resolution settings\\n"
                    "• Insufficient disk space\\n"
                    "• File permission issues\\n\\n"
                    f"Attempted resolution: {width}x{height}\\n"
                    f"Target FPS: {fps}")
                return
            
            # CRITICAL: Test writing a frame immediately
            frame_write_success = False
            if test_frame_success:
                try:
                    # Get a test frame and write it
                    if hasattr(self.cap, 'read') and callable(self.cap.read):
                        ret, test_frame = self.cap.read()
                        if ret and test_frame is not None:
                            # Resize and write test frame
                            test_frame_resized = cv2.resize(test_frame, (width, height))
                            self.video_writer.write(test_frame_resized)
                            frame_write_success = True
                            print("✅ Test frame written successfully")
                        else:
                            print("⚠️ Could not get test frame for writing")
                    else:
                        # For special backends, assume frame writing will work
                        frame_write_success = True
                        print("✅ Special backend - assuming frame writing will work")
                        
                except Exception as e:
                    print(f"❌ Test frame write failed: {e}")
                    self.video_writer.release()
                    self.video_writer = None
                    messagebox.showerror("❌ Error", 
                        f"Cannot write frames to video file: {e}\\n\\n"
                        "This may be due to:\\n"
                        "• Codec compatibility issues\\n"
                        "• Disk space problems\\n"
                        "• File permission issues")
                    return
            
            if not frame_write_success:
                print("❌ Frame writing test failed")
                if self.video_writer:
                    self.video_writer.release()
                    self.video_writer = None
                messagebox.showerror("❌ Error", "Frame writing test failed. Recording cannot start.")
                return
            
            # SUCCESS - Set recording state
            self.recording = True
            self.recording_duration = 0
            self.frame_count = 1  # We already wrote one test frame
            self.recording_start_time = time.time()
            
            # Update UI
            self.record_button.configure(
                text="⏹️ Stop Recording",
                fg_color="orange",
                hover_color="darkorange"
            )
            
            qr_source = "current" if self.current_qr_code else "last scanned"
            self.status_label.configure(text=f"🔴 Recording with {qr_source} QR code: {os.path.basename(filename)}")
            self.status_indicator.configure(text="🔴")
            
            print(f"🎉 Recording started successfully!")
            print(f"   📁 File: {filename}")
            print(f"   🎬 Ready to record frames...")
            
        except Exception as e:
            print(f"❌ Recording start error: {e}")
            if hasattr(self, 'video_writer') and self.video_writer:
                self.video_writer.release()
                self.video_writer = None
            messagebox.showerror("❌ Error", f"Failed to start recording: {str(e)}")

    '''
                
                # Replace the function
                before_function = content[:start_pos]
                after_function = content[end_pos:]
                content = before_function + improved_start_recording + after_function
                fixes_applied.append("Enhanced start_recording function with comprehensive error handling")
        
        # Fix 2: Improve frame writing in update_camera_feed
        if "self.video_writer.write(recording_frame)" in content:
            # Add better error handling around frame writing
            old_write_line = "self.video_writer.write(recording_frame)"
            new_write_block = '''try:
                        self.video_writer.write(recording_frame)
                        self.frame_count += 1
                        
                        # Log progress every 100 frames
                        if self.frame_count % 100 == 0:
                            print(f"📊 Recording progress: {self.frame_count} frames written")
                            
                    except Exception as write_error:
                        print(f"⚠️ Frame write error (frame {self.frame_count}): {write_error}")
                        # Don't stop recording for individual frame errors, but log them'''
            
            content = content.replace(old_write_line, new_write_block)
            fixes_applied.append("Enhanced frame writing with error handling and progress logging")
        
        # Fix 3: Add import for time if not present
        if "import time" not in content:
            # Add time import after other imports
            import_pos = content.find("import datetime")
            if import_pos != -1:
                content = content[:import_pos] + "import time\n" + content[import_pos:]
                fixes_applied.append("Added missing time import")
        
        # Write the fixed content back
        with open("package_recorder.py", "w") as f:
            f.write(content)
        
        print("✅ Fixes applied successfully:")
        for fix in fixes_applied:
            print(f"   • {fix}")
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to apply fixes: {e}")
        
        # Restore backup
        try:
            shutil.copy2(backup_file, "package_recorder.py")
            print(f"✅ Restored original file from backup")
        except Exception as restore_error:
            print(f"❌ Failed to restore backup: {restore_error}")
        
        return False

def main():
    """Main function"""
    print("🔧 Recording Fix Application Tool")
    print("=" * 35)
    
    if not os.path.exists("package_recorder.py"):
        print("❌ package_recorder.py not found in current directory")
        return False
    
    print("📋 This will apply the following fixes:")
    print("   • Enhanced start_recording function with comprehensive error checking")
    print("   • Better frame writing error handling")
    print("   • Progress logging during recording")
    print("   • Missing import fixes")
    
    response = input("\nDo you want to apply these fixes? (y/N): ")
    if response.lower() not in ['y', 'yes']:
        print("🚫 Fix application cancelled")
        return False
    
    success = apply_recording_fixes()
    
    if success:
        print("\n🎉 Recording fixes applied successfully!")
        print("\n💡 Next steps:")
        print("   1. Run your recording application")
        print("   2. Test recording with a QR code")
        print("   3. Check that video files are larger than 257 bytes")
        print("   4. Use the cleanup script to remove old corrupted files")
        print("\n🧹 To clean up corrupted files, run:")
        print("   python cleanup_corrupted_recordings.py")
    else:
        print("\n❌ Failed to apply fixes. Check the error messages above.")
    
    return success

if __name__ == "__main__":
    try:
        success = main()
        exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n👋 Cancelled by user")
        exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        exit(1)


