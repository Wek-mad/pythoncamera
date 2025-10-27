#!/usr/bin/env python3
"""
FFmpeg-based Package Recorder
Pure FFmpeg implementation for better performance
No OpenCV dependency - uses FFmpeg directly for video processing
"""

import numpy as np
from pyzbar import pyzbar
import datetime
import os
import threading
import json
from PIL import Image, ImageTk
import customtkinter as ctk
from tkinter import messagebox, filedialog
import qrcode
import subprocess
import sys
import platform
import time
from ffmpeg_backend import FFmpegCapture, FFmpegRTSPStream, FFmpegLocalCamera, FFmpegDualCamera

# Set appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class FFmpegPackageRecorderApp:
    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("📦 FFmpeg Package Recording Studio")
        self.root.geometry("800x900")
        
        # Camera attributes
        self.camera_type = "local"  # "local", "rtsp", or "sidebyside"
        self.available_cameras = []
        
        # FFmpeg cameras
        self.ffmpeg_local = None
        self.rtsp_stream = None
        self.ffmpeg_dual = None
        
        # RTSP settings
        self.rtsp_url = None
        self.rtsp_connected = False
        
        # Recording attributes
        self.is_recording = False
        self.video_writer = None
        self.recording_start_time = None
        self.recording_timer = None
        
        # QR code detection
        self.current_qr_code = None
        self.last_qr_code = None
        self.qr_scan_time = None
        
        # Frame caching for stability
        self.last_frame = None
        self.frame_count = 0
        
        # Settings
        self.save_directory = "recordings"
        self.video_format = "9:16"
        self.settings_file = "app_settings.json"
        
        # Ensure recordings directory exists
        os.makedirs(self.save_directory, exist_ok=True)
        
        # Load settings
        self.load_settings()
        
        # Detect available cameras
        self.detect_cameras()
        
        # Create UI
        self.create_ui()
        
        print("🚀 FFmpeg Package Recording Studio initialized!")
    
    def detect_cameras(self):
        """Detect available cameras"""
        print("🔍 Detecting available cameras...")
        self.available_cameras = []
        
        # Test local cameras 0-3
        for i in range(4):
            try:
                test_cam = FFmpegLocalCamera(i, width=320, height=240, fps=15)
                if test_cam.isOpened():
                    self.available_cameras.append(i)
                    print(f"✅ Camera {i} detected")
                test_cam.release()
            except:
                continue
        
        if not self.available_cameras:
            self.available_cameras = [0]  # Default fallback
            print("⚠️ No cameras detected, using default camera 0")
        
        # Add RTSP and dual mode options
        self.available_cameras.append("rtsp")
        self.available_cameras.append("sidebyside")
    
    def create_ui(self):
        """Create the user interface"""
        # Main title
        title_label = ctk.CTkLabel(
            self.root, 
            text="📦 FFmpeg Package Recording Studio",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(pady=20)
        
        # Camera selection frame
        camera_frame = ctk.CTkFrame(self.root)
        camera_frame.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(camera_frame, text="📹 Camera Selection", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        # Camera dropdown
        camera_options = []
        for cam in self.available_cameras:
            if cam == "rtsp":
                camera_options.append("🌐 RTSP Camera")
            elif cam == "sidebyside":
                camera_options.append("🎬 Dual Mode (Local + RTSP)")
            else:
                camera_options.append(f"📹 Local Camera {cam}")
        
        self.camera_var = ctk.StringVar(value=camera_options[0])
        self.camera_dropdown = ctk.CTkComboBox(
            camera_frame,
            variable=self.camera_var,
            values=camera_options,
            command=self.change_camera,
            width=300
        )
        self.camera_dropdown.pack(pady=10)
        
        # RTSP configuration frame
        self.rtsp_frame = ctk.CTkFrame(self.root)
        
        ctk.CTkLabel(self.rtsp_frame, text="🌐 RTSP Configuration", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        # RTSP URL input
        rtsp_url_frame = ctk.CTkFrame(self.rtsp_frame)
        rtsp_url_frame.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(rtsp_url_frame, text="RTSP URL:", width=100).pack(side="left", padx=5)
        self.rtsp_url_entry = ctk.CTkEntry(rtsp_url_frame, placeholder_text="rtsp://username:password@ip:port/stream", width=400)
        self.rtsp_url_entry.pack(side="left", fill="x", expand=True, padx=5)
        
        if self.rtsp_url:
            self.rtsp_url_entry.insert(0, self.rtsp_url)
        
        # RTSP buttons
        rtsp_button_frame = ctk.CTkFrame(self.rtsp_frame)
        rtsp_button_frame.pack(fill="x", padx=10, pady=10)
        
        self.connect_rtsp_button = ctk.CTkButton(
            rtsp_button_frame,
            text="🔌 Connect RTSP",
            command=self.connect_rtsp_camera,
            width=150
        )
        self.connect_rtsp_button.pack(side="left", padx=5)
        
        self.disconnect_rtsp_button = ctk.CTkButton(
            rtsp_button_frame,
            text="🔌 Disconnect RTSP",
            command=self.disconnect_rtsp_camera,
            state="disabled",
            width=150
        )
        self.disconnect_rtsp_button.pack(side="left", padx=5)
        
        # Camera preview
        self.camera_label = ctk.CTkLabel(self.root, text="📹 Camera Preview", width=640, height=480)
        self.camera_label.pack(pady=20)
        
        # QR Code detection frame
        self.qr_frame = ctk.CTkFrame(self.root)
        self.qr_frame.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(self.qr_frame, text="📱 QR Code Detection", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        self.qr_display = ctk.CTkLabel(self.qr_frame, text="🔍 No QR code detected", text_color="orange")
        self.qr_display.pack(pady=5)
        
        self.last_qr_display = ctk.CTkLabel(self.qr_frame, text="Last scanned: None", text_color="gray")
        self.last_qr_display.pack(pady=5)
        
        # Control buttons
        control_frame = ctk.CTkFrame(self.root)
        control_frame.pack(fill="x", padx=20, pady=20)
        
        self.start_button = ctk.CTkButton(
            control_frame,
            text="🎬 Start Camera",
            command=self.start_camera,
            width=150
        )
        self.start_button.pack(side="left", padx=10)
        
        self.record_button = ctk.CTkButton(
            control_frame,
            text="🔴 Start Recording",
            command=self.toggle_recording,
            state="disabled",
            width=150
        )
        self.record_button.pack(side="left", padx=10)
        
        self.use_last_button = ctk.CTkButton(
            control_frame,
            text="📱 Use Last QR",
            command=self.use_last_qr_code,
            state="disabled",
            width=150
        )
        self.use_last_button.pack(side="left", padx=10)
        
        # Status label
        self.status_label = ctk.CTkLabel(self.root, text="💡 Select camera and click 'Start Camera'", text_color="cyan")
        self.status_label.pack(pady=10)
        
        # Recording timer
        self.timer_label = ctk.CTkLabel(self.root, text="", font=ctk.CTkFont(size=18, weight="bold"))
        self.timer_label.pack(pady=5)
    
    def change_camera(self, selection):
        """Handle camera selection change"""
        selected_index = self.camera_dropdown.get()
        
        if "RTSP" in selected_index:
            self.camera_type = "rtsp"
            self.rtsp_frame.pack(fill="x", padx=20, pady=10, after=self.camera_dropdown.master)
        elif "Dual Mode" in selected_index:
            self.camera_type = "sidebyside"
            self.rtsp_frame.pack(fill="x", padx=20, pady=10, after=self.camera_dropdown.master)
        else:
            self.camera_type = "local"
            self.rtsp_frame.pack_forget()
        
        print(f"📹 Camera type changed to: {self.camera_type}")
    
    def connect_rtsp_camera(self):
        """Connect to RTSP camera"""
        self.rtsp_url = self.rtsp_url_entry.get().strip()
        
        if not self.rtsp_url:
            messagebox.showerror("❌ Error", "Please enter RTSP URL")
            return
        
        try:
            print(f"🌐 Testing RTSP connection: {self.rtsp_url}")
            
            # Test RTSP connection
            test_stream = FFmpegRTSPStream(self.rtsp_url, width=320, height=240, fps=15)
            
            if test_stream.isOpened():
                # Test if we can get a frame
                test_frame = test_stream.get_frame(timeout=3.0)
                test_stream.release()
                
                if test_frame is not None:
                    self.rtsp_connected = True
                    self.connect_rtsp_button.configure(state="disabled")
                    self.disconnect_rtsp_button.configure(state="normal")
                    self.save_settings()
                    messagebox.showinfo("✅ Connected", f"Successfully connected to RTSP camera!\n{self.rtsp_url}")
                    print(f"✅ RTSP camera connected: {self.rtsp_url}")
                else:
                    raise Exception("Could not retrieve test frame")
            else:
                raise Exception("Failed to open RTSP stream")
                
        except Exception as e:
            messagebox.showerror("❌ Error", f"Failed to connect to RTSP camera:\n{str(e)}")
            print(f"❌ RTSP connection error: {e}")
    
    def disconnect_rtsp_camera(self):
        """Disconnect RTSP camera"""
        try:
            self.rtsp_connected = False
            self.connect_rtsp_button.configure(state="normal")
            self.disconnect_rtsp_button.configure(state="disabled")
            
            # Cleanup RTSP resources
            if self.rtsp_stream:
                self.rtsp_stream.release()
                self.rtsp_stream = None
            
            if self.ffmpeg_dual:
                self.ffmpeg_dual.release()
                self.ffmpeg_dual = None
            
            print("🔌 RTSP camera disconnected")
            
        except Exception as e:
            print(f"❌ Error disconnecting RTSP camera: {e}")
    
    def start_camera(self):
        """Initialize camera with FFmpeg backend"""
        try:
            # Stop any existing cameras
            self.cleanup_cameras()
            
            if self.camera_type == "local":
                # Local camera with FFmpeg
                camera_index = 0
                selected_text = self.camera_dropdown.get()
                if "Local Camera" in selected_text:
                    try:
                        camera_index = int(selected_text.split()[-1])
                    except:
                        camera_index = 0
                
                print(f"📹 Starting FFmpeg local camera: {camera_index}")
                
                self.ffmpeg_local = FFmpegLocalCamera(
                    camera_index=camera_index,
                    width=640,
                    height=480,
                    fps=30
                )
                
                if not self.ffmpeg_local.isOpened():
                    raise Exception(f"Cannot open FFmpeg camera {camera_index}")
                
                print("✅ FFmpeg local camera started successfully")
                
            elif self.camera_type == "rtsp":
                # RTSP camera with FFmpeg
                if not self.rtsp_connected:
                    messagebox.showerror("❌ Error", "RTSP camera not connected!")
                    return
                
                print(f"🌐 Starting FFmpeg RTSP camera...")
                
                self.rtsp_stream = FFmpegRTSPStream(
                    rtsp_url=self.rtsp_url,
                    width=640,
                    height=480,
                    fps=25
                )
                
                if not self.rtsp_stream.isOpened():
                    raise Exception("FFmpeg RTSP stream failed to open")
                    
                print("✅ FFmpeg RTSP camera ready")
            
            elif self.camera_type == "sidebyside":
                # Dual camera mode with FFmpeg
                print("🎬 Starting FFmpeg dual camera mode...")
                
                if not self.rtsp_connected:
                    messagebox.showerror("❌ Error", "RTSP camera not connected for dual mode!")
                    return
                
                # Initialize FFmpeg dual camera
                self.ffmpeg_dual = FFmpegDualCamera(
                    rtsp_url=self.rtsp_url,
                    local_camera_index=0
                )
                
                if not self.ffmpeg_dual.isOpened():
                    raise Exception("FFmpeg dual camera failed to initialize")
                
                print("✅ FFmpeg dual camera mode initialized")
            
            # Update UI
            self.start_button.configure(text="🟢 Camera Active", state="disabled")
            self.status_label.configure(text="📹 Camera active - Point at QR code to enable recording")
            
            # Start video loop
            self.update_frame()
            
        except Exception as e:
            messagebox.showerror("❌ Camera Error", f"Failed to start FFmpeg camera:\n{str(e)}")
            print(f"❌ FFmpeg camera initialization error: {e}")
            self.cleanup_cameras()
    
    def cleanup_cameras(self):
        """Clean up all camera resources"""
        try:
            if self.ffmpeg_local:
                self.ffmpeg_local.release()
                self.ffmpeg_local = None
            
            if self.rtsp_stream:
                self.rtsp_stream.release()
                self.rtsp_stream = None
            
            if self.ffmpeg_dual:
                self.ffmpeg_dual.release()
                self.ffmpeg_dual = None
                
        except Exception as e:
            print(f"⚠️ Error cleaning up cameras: {e}")
    
    def update_frame(self):
        """Update camera frame and detect QR codes"""
        try:
            frame = None
            
            # Get frame from appropriate camera
            if self.camera_type == "local" and self.ffmpeg_local:
                ret, frame = self.ffmpeg_local.read()
                if ret and frame is not None:
                    self.scan_qr_codes(frame)
                    
            elif self.camera_type == "rtsp" and self.rtsp_stream:
                frame = self.rtsp_stream.get_frame()
                if frame is not None:
                    self.scan_qr_codes(frame)
                    
            elif self.camera_type == "sidebyside" and self.ffmpeg_dual:
                frame = self.ffmpeg_dual.get_combined_frame()
                if frame is not None:
                    self.scan_qr_codes_dual_mode(frame)
            
            # Display frame
            if frame is not None:
                self.display_frame(frame)
                self.last_frame = frame.copy()
                self.frame_count += 1
                
                # Write frame if recording
                if self.is_recording and self.video_writer:
                    self.write_frame_to_video(frame)
            
            # Schedule next update
            self.root.after(33, self.update_frame)  # ~30 FPS
            
        except Exception as e:
            print(f"⚠️ Frame update error: {e}")
            self.root.after(100, self.update_frame)  # Retry with longer delay
    
    def scan_qr_codes(self, frame):
        """Scan for QR codes in frame"""
        try:
            # Convert to grayscale for QR detection
            if len(frame.shape) == 3:
                # Convert BGR to RGB first, then to grayscale
                frame_rgb = frame[:, :, ::-1]  # BGR to RGB
                gray = np.dot(frame_rgb[...,:3], [0.2989, 0.5870, 0.1140]).astype(np.uint8)
            else:
                gray = frame
            
            # Enhanced preprocessing for better QR detection
            processed_frames = []
            
            # Original grayscale
            processed_frames.append(gray)
            
            # Histogram equalization
            equalized = self.histogram_equalize(gray)
            processed_frames.append(equalized)
            
            # Try detecting QR codes
            qr_codes = []
            detection_method = "standard"
            
            for i, processed_frame in enumerate(processed_frames):
                try:
                    detected = pyzbar.decode(processed_frame)
                    if detected:
                        qr_codes.extend(detected)
                        detection_method = ["original", "equalized"][i]
                        break
                except:
                    continue
            
            # Process detected QR codes
            for qr_code in qr_codes:
                try:
                    qr_data = qr_code.data.decode('utf-8')
                    
                    # Draw rectangle around QR code
                    points = qr_code.polygon
                    if len(points) == 4:
                        pts = np.array([[point.x, point.y] for point in points], np.int32)
                        
                        # Draw green border
                        self.draw_polygon(frame, pts, (0, 255, 0), thickness=3)
                        
                        # Draw QR code text
                        self.draw_text(frame, qr_data[:30], (pts[0][0], pts[0][1] - 10), (0, 255, 0))
                    
                    # Update QR code info
                    if self.current_qr_code != qr_data:
                        self.current_qr_code = qr_data
                        self.last_qr_code = qr_data
                        self.qr_scan_time = datetime.datetime.now()
                        
                        # Update displays
                        self.qr_display.configure(
                            text=f"✅ QR: {qr_data[:30]}{'...' if len(qr_data) > 30 else ''}", 
                            text_color="green"
                        )
                        self.last_qr_display.configure(
                            text=f"Last scanned: {qr_data[:30]}{'...' if len(qr_data) > 30 else ''}",
                            text_color="orange"
                        )
                        
                        self.record_button.configure(state="normal")
                        self.use_last_button.configure(state="normal")
                        self.status_label.configure(text="✅ QR code detected - Ready to record!")
                    
                    break  # Only process first QR code
                    
                except Exception as e:
                    print(f"⚠️ Error processing QR code: {e}")
            
            # Handle no QR code detected
            if not qr_codes:
                if self.last_qr_code:
                    self.qr_display.configure(text="🔍 QR lost - Can use last scanned QR", text_color="orange")
                    self.status_label.configure(text="🔍 QR lost - Using last scanned QR code for recording")
                else:
                    self.record_button.configure(state="disabled")
                    self.status_label.configure(text="🔍 Scanning for QR codes...")
                    
        except Exception as e:
            print(f"⚠️ QR scanning error: {e}")
    
    def scan_qr_codes_dual_mode(self, combined_frame):
        """Enhanced QR code scanning for dual camera mode - scans only the local camera portion"""
        try:
            # Extract local camera portion from combined frame
            frame_height = combined_frame.shape[0]
            local_frame = combined_frame[:frame_height//2, :]  # Top half is local camera
            
            # Use same QR detection as single camera mode
            self.scan_qr_codes(local_frame)
            
            # Add dual mode indicator
            if self.current_qr_code:
                self.draw_text(combined_frame, "LOCAL CAM QR", (10, 30), (0, 255, 0))
                
        except Exception as e:
            print(f"⚠️ Dual mode QR scanning error: {e}")
    
    def histogram_equalize(self, gray):
        """Simple histogram equalization"""
        # Calculate histogram
        hist, bins = np.histogram(gray.flatten(), 256, [0, 256])
        
        # Calculate cumulative distribution function
        cdf = hist.cumsum()
        cdf_normalized = cdf * 255 / cdf[-1]
        
        # Use linear interpolation to calculate new pixel values
        equalized = np.interp(gray.flatten(), bins[:-1], cdf_normalized)
        
        return equalized.reshape(gray.shape).astype(np.uint8)
    
    def draw_polygon(self, frame, points, color, thickness=2):
        """Draw polygon on frame (simple line drawing)"""
        try:
            for i in range(len(points)):
                start = tuple(points[i])
                end = tuple(points[(i + 1) % len(points)])
                self.draw_line(frame, start, end, color, thickness)
        except:
            pass
    
    def draw_line(self, frame, start, end, color, thickness=2):
        """Draw line on frame"""
        try:
            # Simple line drawing using numpy
            x1, y1 = start
            x2, y2 = end
            
            # Ensure coordinates are within frame bounds
            h, w = frame.shape[:2]
            x1, y1 = max(0, min(w-1, x1)), max(0, min(h-1, y1))
            x2, y2 = max(0, min(w-1, x2)), max(0, min(h-1, y2))
            
            # Simple thick line by drawing multiple parallel lines
            for offset in range(-thickness//2, thickness//2 + 1):
                try:
                    # Draw horizontal/vertical offsets
                    if abs(x2 - x1) > abs(y2 - y1):  # More horizontal
                        y1_off, y2_off = y1 + offset, y2 + offset
                        if 0 <= y1_off < h and 0 <= y2_off < h:
                            frame[y1_off:y2_off+1, min(x1,x2):max(x1,x2)+1] = color
                    else:  # More vertical
                        x1_off, x2_off = x1 + offset, x2 + offset
                        if 0 <= x1_off < w and 0 <= x2_off < w:
                            frame[min(y1,y2):max(y1,y2)+1, x1_off:x2_off+1] = color
                except:
                    pass
        except:
            pass
    
    def draw_text(self, frame, text, position, color):
        """Draw text on frame (placeholder - would need proper font rendering)"""
        try:
            # Simple text placeholder - just draw a rectangle
            x, y = position
            h, w = frame.shape[:2]
            
            # Draw text background rectangle
            text_width = min(len(text) * 8, w - x)
            text_height = 20
            
            if 0 <= x < w and 0 <= y < h:
                x2 = min(x + text_width, w)
                y2 = min(y + text_height, h)
                if x2 > x and y2 > y:
                    frame[y:y2, x:x2] = [c//3 for c in color]  # Darker background
        except:
            pass
    
    def display_frame(self, frame):
        """Display frame in the camera label"""
        try:
            if frame is not None:
                # Convert frame to display format
                if len(frame.shape) == 3:
                    frame_rgb = frame[:, :, ::-1]  # BGR to RGB
                else:
                    frame_rgb = frame
                
                frame_pil = Image.fromarray(frame_rgb)
                
                # Resize for display
                display_width = 640
                display_height = int(frame.shape[0] * display_width / frame.shape[1])
                frame_pil = frame_pil.resize((display_width, display_height), Image.Resampling.LANCZOS)
                
                # Use CTkImage for HighDPI support
                frame_ctk = ctk.CTkImage(
                    light_image=frame_pil, 
                    dark_image=frame_pil, 
                    size=(display_width, display_height)
                )
                
                # Update camera label
                self.camera_label.configure(image=frame_ctk, text="")
                self.camera_label.image = frame_ctk  # Keep reference
                
        except Exception as e:
            print(f"⚠️ Error displaying frame: {e}")
    
    def toggle_recording(self):
        """Toggle video recording"""
        if not self.is_recording:
            self.start_recording()
        else:
            self.stop_recording()
    
    def start_recording(self):
        """Start video recording"""
        try:
            if not self.current_qr_code and not self.last_qr_code:
                messagebox.showerror("❌ Error", "No QR code detected. Cannot start recording.")
                return
            
            qr_code_to_use = self.current_qr_code or self.last_qr_code
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{qr_code_to_use}_{timestamp}.mp4"
            filepath = os.path.join(self.save_directory, filename)
            
            # Get frame dimensions
            if self.last_frame is not None:
                height, width = self.last_frame.shape[:2]
            else:
                width, height = 640, 480
            
            # Start FFmpeg recording process
            self.start_ffmpeg_recording(filepath, width, height)
            
            self.is_recording = True
            self.recording_start_time = time.time()
            
            # Update UI
            self.record_button.configure(text="⏹️ Stop Recording", fg_color="red")
            self.status_label.configure(text=f"🔴 Recording: {filename}")
            
            # Start recording timer
            self.update_recording_timer()
            
            print(f"🔴 Started recording: {filepath}")
            
        except Exception as e:
            messagebox.showerror("❌ Recording Error", f"Failed to start recording:\n{str(e)}")
            print(f"❌ Recording start error: {e}")
    
    def start_ffmpeg_recording(self, filepath, width, height):
        """Start FFmpeg recording process"""
        try:
            cmd = [
                'ffmpeg',
                '-f', 'rawvideo',
                '-pix_fmt', 'bgr24',
                '-s', f'{width}x{height}',
                '-r', '30',
                '-i', '-',
                '-c:v', 'libx264',
                '-preset', 'fast',
                '-crf', '23',
                '-pix_fmt', 'yuv420p',
                '-y',  # Overwrite output file
                filepath
            ]
            
            self.video_writer = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            print(f"🎬 FFmpeg recording started: {filepath}")
            
        except Exception as e:
            print(f"❌ FFmpeg recording start failed: {e}")
            raise e
    
    def write_frame_to_video(self, frame):
        """Write frame to video using FFmpeg"""
        try:
            if self.video_writer and self.video_writer.stdin:
                frame_bytes = frame.tobytes()
                self.video_writer.stdin.write(frame_bytes)
        except Exception as e:
            print(f"⚠️ Error writing frame to video: {e}")
    
    def stop_recording(self):
        """Stop video recording"""
        try:
            self.is_recording = False
            
            # Stop FFmpeg process
            if self.video_writer:
                try:
                    self.video_writer.stdin.close()
                    self.video_writer.wait(timeout=5)
                except:
                    self.video_writer.terminate()
                self.video_writer = None
            
            # Update UI
            self.record_button.configure(text="🔴 Start Recording", fg_color=None)
            self.status_label.configure(text="✅ Recording stopped and saved!")
            self.timer_label.configure(text="")
            
            print("⏹️ Recording stopped")
            
        except Exception as e:
            print(f"❌ Recording stop error: {e}")
    
    def update_recording_timer(self):
        """Update recording timer display"""
        if self.is_recording and self.recording_start_time:
            elapsed = time.time() - self.recording_start_time
            minutes = int(elapsed // 60)
            seconds = int(elapsed % 60)
            self.timer_label.configure(text=f"⏱️ Recording: {minutes:02d}:{seconds:02d}")
            self.root.after(1000, self.update_recording_timer)
    
    def use_last_qr_code(self):
        """Use the last scanned QR code for recording"""
        if self.last_qr_code:
            self.current_qr_code = self.last_qr_code
            self.qr_display.configure(
                text=f"✅ Using Last QR: {self.last_qr_code[:30]}{'...' if len(self.last_qr_code) > 30 else ''}", 
                text_color="green"
            )
            self.record_button.configure(state="normal")
            self.status_label.configure(text="✅ Using last QR code - Ready to record!")
    
    def load_settings(self):
        """Load application settings"""
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r') as f:
                    settings = json.load(f)
                
                if 'rtsp_url' in settings:
                    self.rtsp_url = settings['rtsp_url']
                
                if 'save_directory' in settings:
                    self.save_directory = settings['save_directory']
                
                print(f"✅ Settings loaded from {self.settings_file}")
        except Exception as e:
            print(f"⚠️ Error loading settings: {e}")
    
    def save_settings(self):
        """Save application settings"""
        try:
            settings = {
                'rtsp_url': self.rtsp_url,
                'save_directory': self.save_directory,
            }
            
            with open(self.settings_file, 'w') as f:
                json.dump(settings, f, indent=2)
            
            print(f"✅ Settings saved to {self.settings_file}")
        except Exception as e:
            print(f"⚠️ Error saving settings: {e}")
    
    def on_closing(self):
        """Handle application closing"""
        try:
            # Stop recording if active
            if self.is_recording:
                self.stop_recording()
            
            # Cleanup cameras
            self.cleanup_cameras()
            
            # Save settings
            self.save_settings()
            
            print("👋 FFmpeg Package Recording Studio closed")
            
        except Exception as e:
            print(f"⚠️ Error during cleanup: {e}")
        finally:
            self.root.destroy()
    
    def run(self):
        """Run the application"""
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()

def main():
    """Main function"""
    print("🚀 Starting FFmpeg Package Recording Studio...")
    
    try:
        app = FFmpegPackageRecorderApp()
        app.run()
    except KeyboardInterrupt:
        print("\n👋 Application stopped by user")
    except Exception as e:
        print(f"❌ Application error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()









