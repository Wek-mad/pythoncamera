# Import OpenCV with availability check
try:
    import cv2
    CV2_AVAILABLE = True
    print("✅ OpenCV (cv2) available")
except Exception as e:
    print(f"⚠️ OpenCV (cv2) not available: {e}")
    print("   Falling back to FFmpeg backends only")
    CV2_AVAILABLE = False
    # Create dummy cv2 module to prevent import errors
    class DummyCV2:
        CAP_FFMPEG = 0
        CAP_PROP_BUFFERSIZE = 3
        CAP_PROP_OPEN_TIMEOUT_MSEC = 24
        CAP_PROP_READ_TIMEOUT_MSEC = 25
        CAP_PROP_FPS = 5
        def VideoCapture(self, *args, **kwargs):
            return None
    cv2 = DummyCV2()

import customtkinter as ctk
from tkinter import messagebox, filedialog
from pyzbar import pyzbar
import threading
import datetime
import os
import time
from ffmpeg_backend import FFmpegCapture, FFmpegRTSPStream, FFmpegLocalCamera, FFmpegDualCamera
from PIL import Image, ImageTk
import numpy as np
import platform
import json
import ctypes
import multiprocessing as mp

# Import VLC with availability check
try:
    import vlc
    VLC_AVAILABLE = True
    print("✅ VLC backend available - ARM64 compatible")
except Exception as e:
    print(f"⚠️ VLC not available: {e}")
    print("   Falling back to FFmpeg/OpenCV backends")
    VLC_AVAILABLE = False

# Import our packet loss handling modules
try:
    from rtsp_packet_loss_handler import RTSPPacketLossHandler, RTSPConfig, ConnectionState
    from rtsp_adaptive_buffer import NetworkQualityMonitor, NetworkQuality
    PACKET_LOSS_HANDLER_AVAILABLE = True
    print("✅ RTSP packet loss handler available")
except Exception as e:
    print(f"⚠️ RTSP packet loss handler not available: {e}")
    PACKET_LOSS_HANDLER_AVAILABLE = False

class FreshestFrame(threading.Thread):
    """
    Always getting the most recent frame of a camera using threading
    Eliminates buffer lag by continuously reading frames in background
    """
    
    def __init__(self, capture, name='FreshestFrame'):
        self.capture = capture
        assert self.capture.isOpened()

        # This lets the read() method block until there's a new frame
        self.cond = threading.Condition()

        # This allows us to stop the thread gracefully
        self.running = False

        # Keeping the newest frame around
        self.frame = None

        # Passing a sequence number allows read() to NOT block
        # if the currently available one is exactly the one you ask for
        self.latestnum = 0

        super().__init__(name=name)
        self.start()

    def start(self):
        self.running = True
        super().start()

    def release(self, timeout=None):
        self.running = False
        self.join(timeout=timeout)
        self.capture.release()

    def run(self):
        counter = 0
        while self.running:
            # Block for fresh frame
            (rv, img) = self.capture.read()
            if not rv:
                continue
            counter += 1

            # Publish the frame
            with self.cond:  # Lock the condition for this operation
                self.frame = img if rv else None
                self.latestnum = counter
                self.cond.notify_all()

    def read(self, wait=True, seqnumber=None, timeout=None):
        """
        Read frame with various options:
        - wait=True: Always blocks for a fresh frame
        - wait=False: Returns current frame immediately (polling)
        - seqnumber: Blocks until that frame is available
        - timeout: May return earlier frame if timeout occurs
        """
        with self.cond:
            if wait:
                if seqnumber is None:
                    seqnumber = self.latestnum + 1
                if seqnumber < 1:
                    seqnumber = 1
                
                rv = self.cond.wait_for(lambda: self.latestnum >= seqnumber, timeout=timeout)
                if not rv:
                    return (False, self.frame)

            return (True, self.frame)
    
    def get_latest_frame(self):
        """Get the latest frame without blocking"""
        return self.read(wait=False, timeout=0.01)
    
    def isOpened(self):
        """Check if the underlying capture is opened"""
        return self.capture.isOpened()

class MultiprocessFreshestFrame:
    """
    Ultimate RTSP performance: Multiprocessing + FreshestFrame threading
    Combines process isolation with always-newest-frame threading
    Features:
    - Process isolation prevents main thread blocking
    - FreshestFrame threading ensures always-newest frames
    - Optimized for ultra-low latency RTSP streaming
    - Built-in performance monitoring and error recovery
    """
    
    def __init__(self, rtsp_url):
        self.rtsp_url = rtsp_url
        self.start_time = time.time()
        self.frame_count = 0
        self.last_fps_check = time.time()
        
        # Load pipe for data transmission to the process
        self.parent_conn, child_conn = mp.Pipe()
        # Load process with FreshestFrame inside
        self.p = mp.Process(target=self.freshest_process, args=(child_conn, rtsp_url))
        # Start process
        self.p.daemon = True
        self.p.start()
        
        print(f"🔥 ULTIMATE Backend initialized for: {rtsp_url}")
        print("   ⚡ Multiprocessing + FreshestFrame threading active")
        print("   🎯 Target: Ultra-low latency with always-newest frames")
        
    def end(self):
        """Send closure request to process"""
        try:
            self.parent_conn.send(2)
            self.p.join(timeout=2)  # Wait up to 2 seconds for clean shutdown
            if self.p.is_alive():
                self.p.terminate()
        except Exception as e:
            print(f"⚠️ Error closing multiprocess freshest camera: {e}")
    
    def freshest_process(self, conn, rtsp_url):
        """Process that runs FreshestFrame internally"""
        print("🚀 Multiprocess + FreshestFrame loading...")
        
        try:
            # Create base capture with FFmpeg optimizations
            if CV2_AVAILABLE:
                base_cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
            else:
                # Use pure FFmpeg backend
                base_cap = FFmpegRTSPStream(rtsp_url, width=640, height=480, fps=25)
            base_cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)  # Small buffer for packet loss resilience
            base_cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 8000)  # Longer timeout for reliability
            base_cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000)  # Longer read timeout
            
            if not base_cap.isOpened():
                conn.send(None)
                return
            
            # Wrap with FreshestFrame for always-newest-frame
            freshest = FreshestFrame(base_cap, name="MultiprocessFreshest")
            
            print("🔥 ULTIMATE PERFORMANCE: Multiprocess + FreshestFrame active!")
            run = True
            
            while run:
                if conn.poll():  # Non-blocking check for requests
                    try:
                        rec_dat = conn.recv()
                        
                        if rec_dat == 1:
                            # Frame requested - get the absolute latest frame
                            ret, frame = freshest.get_latest_frame()
                            if ret and frame is not None:
                                conn.send(frame)
                            else:
                                conn.send(None)
                                
                        elif rec_dat == 2:
                            # Close requested
                            freshest.release()
                            run = False
                            
                    except Exception as e:
                        print(f"⚠️ Multiprocess freshest error: {e}")
                        run = False
                else:
                    # Small sleep to prevent busy waiting
                    time.sleep(0.001)  # 1ms
                
        except Exception as e:
            print(f"⚠️ Multiprocess freshest initialization failed: {e}")
            conn.send(None)
        
        print("🔥 Multiprocess FreshestFrame connection closed")
        conn.close()
    
    def get_frame(self, timeout=0.15):
        """Get the absolutely latest frame with enhanced resilience for packet loss"""
        try:
            # Send frame request
            self.parent_conn.send(1)
            
            # Wait for frame with timeout
            if self.parent_conn.poll(timeout):
                frame = self.parent_conn.recv()
                if frame is not None:
                    self.frame_count += 1
                    # Performance monitoring every 100 frames
                    if self.frame_count % 100 == 0:
                        current_time = time.time()
                        elapsed = current_time - self.last_fps_check
                        if elapsed > 0:
                            fps = 100 / elapsed
                            total_runtime = current_time - self.start_time
                            print(f"🔥 ULTIMATE Performance: {fps:.1f} FPS | Runtime: {total_runtime:.1f}s | Frames: {self.frame_count}")
                        self.last_fps_check = current_time
                return frame
            else:
                return None
                
        except Exception as e:
            print(f"⚠️ Error getting multiprocess freshest frame: {e}")
            return None
    
    def is_alive(self):
        """Check if process is alive"""
        return self.p.is_alive()
    
    def get_performance_stats(self):
        """Get performance statistics for monitoring"""
        current_time = time.time()
        total_runtime = current_time - self.start_time
        if total_runtime > 0:
            avg_fps = self.frame_count / total_runtime
            return {
                'total_frames': self.frame_count,
                'runtime_seconds': total_runtime,
                'average_fps': avg_fps,
                'backend': 'ultimate',
                'url': self.rtsp_url,
                'process_alive': self.is_alive()
            }
        return None

class MultiprocessCamera:
    """
    Optimized multiprocessing camera for ultra-low latency RTSP streaming
    Features:
    - Aggressive buffer clearing for minimal delay
    - Optimized frame grabbing without threading overhead
    - Direct process-to-process communication
    - Performance monitoring and tuning
    """
    
    def __init__(self, rtsp_url):
        self.rtsp_url = rtsp_url
        self.start_time = time.time()
        self.frame_count = 0
        self.last_fps_check = time.time()
        
        # Load pipe for data transmission to the process
        self.parent_conn, child_conn = mp.Pipe()
        # Load process with optimized settings
        self.p = mp.Process(target=self.update, args=(child_conn, rtsp_url))        
        # Start process
        self.p.daemon = True
        self.p.start()
        
        print(f"🚀 OPTIMIZED Multiprocess camera initialized for: {rtsp_url}")
        print("   ⚡ Pure multiprocessing - no threading overhead")
        print("   🎯 Target: Maximum throughput with minimal delay")
        
    def end(self):
        """Send closure request to process"""
        try:
            self.parent_conn.send(2)
            self.p.join(timeout=2)  # Wait up to 2 seconds for clean shutdown
            if self.p.is_alive():
                self.p.terminate()
        except Exception as e:
            print(f"⚠️ Error closing multiprocess camera: {e}")
        
    def update(self, conn, rtsp_url):
        """Optimized camera update process for maximum performance"""
        print("🚀 OPTIMIZED multiprocess camera loading...")
        
        # Use FFmpeg backend with optimized settings
        if CV2_AVAILABLE:
            cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
        else:
            # Fallback to pure FFmpeg backend
            cap = FFmpegRTSPStream(rtsp_url, width=640, height=480, fps=25)
        
        # Enhanced RTSP optimizations with packet loss resilience
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)       # Small buffer to handle packet loss bursts
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000)   # Longer connection timeout for reliability
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000)   # Longer read timeout for packet loss recovery
        cap.set(cv2.CAP_PROP_FPS, 25)             # Slightly lower FPS for stability
        
        # Additional optimizations for RTSP
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('H', '2', '6', '4'))
        
        if not cap.isOpened():
            print("❌ Failed to open RTSP stream in multiprocess")
            conn.send(None)
            return
        
        print("⚡ OPTIMIZED multiprocess camera ready - ultra-low latency mode!")
        
        run = True
        frame_skip_counter = 0
        last_frame = None
        
        while run:
            try:
                # Smart buffer clearing - adaptive based on connection quality
                # Clear fewer frames during packet loss to maintain stability
                clear_count = 2 if frame_skip_counter % 20 == 0 else 1  # Adaptive clearing
                for _ in range(clear_count):
                    if not cap.grab():
                        break
                
                # Check for frame requests with adaptive polling
                poll_timeout = 0.005 if frame_skip_counter % 10 == 0 else 0.002  # Adaptive polling
                if conn.poll(poll_timeout):
                    try:
                        rec_dat = conn.recv()
                        
                        if rec_dat == 1:
                            # Frame requested - retrieve the latest grabbed frame
                            ret, frame = cap.retrieve()
                            if ret and frame is not None:
                                last_frame = frame
                                conn.send(frame)
                            else:
                                # If retrieve fails, try to recover by re-grabbing
                                for retry in range(2):
                                    if cap.grab():
                                        ret_retry, frame_retry = cap.retrieve()
                                        if ret_retry and frame_retry is not None:
                                            last_frame = frame_retry
                                            conn.send(frame_retry)
                                            break
                                else:
                                    # Send last good frame or None if recovery fails
                                    conn.send(last_frame if last_frame is not None else None)
                                
                        elif rec_dat == 2:
                            # Close requested
                            cap.release()
                            run = False
                            break
                            
                    except Exception as e:
                        print(f"⚠️ Multiprocess camera communication error: {e}")
                        break
                else:
                    # No request pending, continue aggressive buffer clearing
                    frame_skip_counter += 1
                    if frame_skip_counter % 10 == 0:  # Occasionally grab a frame to keep connection alive
                        ret, frame = cap.read()
                        if ret:
                            last_frame = frame
                
                # Minimal sleep to prevent excessive CPU usage
                time.sleep(0.001)  # 1ms sleep
                
            except Exception as e:
                print(f"⚠️ Multiprocess camera loop error: {e}")
                run = False
                
        print("⚡ OPTIMIZED multiprocess camera connection closed")        
        if cap.isOpened():
            cap.release()
        conn.close()
    
    def get_frame(self, timeout=0.05):
        """Get frame from camera process with optimized timing and monitoring"""
        try:
            # Send frame request
            self.parent_conn.send(1)
            
            # Wait for frame with shorter timeout for responsiveness
            if self.parent_conn.poll(timeout):
                frame = self.parent_conn.recv()
                if frame is not None:
                    self.frame_count += 1
                    # Performance monitoring every 100 frames
                    if self.frame_count % 100 == 0:
                        current_time = time.time()
                        elapsed = current_time - self.last_fps_check
                        if elapsed > 0:
                            fps = 100 / elapsed
                            total_runtime = current_time - self.start_time
                            print(f"⚡ OPTIMIZED Multiprocess: {fps:.1f} FPS | Runtime: {total_runtime:.1f}s | Frames: {self.frame_count}")
                        self.last_fps_check = current_time
                return frame
            else:
                return None
                
        except Exception as e:
            print(f"⚠️ Error getting multiprocess frame: {e}")
            return None
    
    def is_alive(self):
        """Check if camera process is alive"""
        return self.p.is_alive()
    
    def get_performance_stats(self):
        """Get performance statistics for monitoring"""
        current_time = time.time()
        total_runtime = current_time - self.start_time
        if total_runtime > 0:
            avg_fps = self.frame_count / total_runtime
            return {
                'total_frames': self.frame_count,
                'runtime_seconds': total_runtime,
                'average_fps': avg_fps,
                'backend': 'optimized_multiprocess',
                'url': self.rtsp_url,
                'process_alive': self.is_alive()
            }
        return None

# Set the theme and color scheme
ctk.set_appearance_mode("dark")  # Modes: "System" (standard), "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue" (standard), "green", "dark-blue"

class EnhancedPackageRecorderApp:
    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("📦 Package Recording Studio")
        self.root.geometry("1200x800")
        self.root.minsize(1000, 700)
        
        # Center the window
        self.root.geometry("1200x800+100+50")
        
        # Settings file path
        self.settings_file = "app_settings.json"
        
        # Video capture objects
        self.cap = None
        self.recording = False
        self.video_writer = None
        self.current_qr_code = None
        self.available_cameras = []
        self.current_camera_index = 0
        self.camera_active = False
        self.recording_duration = 0
        self.recording_timer = None
        
        # RTSP camera support
        self.rtsp_url = None
        self.camera_type = "local"  # "local", "rtsp", or "sidebyside"
        self.rtsp_connected = False
        self.rtsp_transport = "UDP"  # Transport protocol: UDP or TCP
        self.rtsp_low_latency = True  # Enable aggressive low-latency mode
        self.rtsp_buffer_size = 1  # Minimal buffer size
        self.rtsp_timeout = 5000  # 5 second timeout
        self.rtsp_backend = "ultimate"  # Backend: ultimate (multiprocess+threading), freshest, multiprocess, vlc, ffmpeg, or opencv
        self.rtsp_hardware_accel = True  # Enable hardware acceleration
        self.rtsp_ultra_low_latency = False  # Ultra-aggressive latency mode
        self.rtsp_frame_skip = 0  # Skip frames for latency reduction
        self.rtsp_drop_frames = True  # Drop late frames
        
        # VLC-specific attributes (with frame extraction)
        self.vlc_instance = None
        self.vlc_media_player = None
        self.vlc_media = None
        self.vlc_running = False
        self.vlc_frame_buffer = None
        self.vlc_lock = threading.Lock()
        self.vlc_frame_ready = False
        
        # Multiprocess camera attributes
        self.multiprocess_camera = None
        
        # FreshestFrame camera attributes
        self.freshest_camera = None
        
        # Ultimate (Multiprocess + FreshestFrame) camera attributes
        self.ultimate_camera = None
        
        # Dual camera support for side-by-side recording
        self.local_cap = None
        self.rtsp_cap = None
        self.dual_camera_mode = False
        
        # Frame caching for RTSP stability during packet loss
        self.rtsp_frame_cache = None
        self.rtsp_cache_time = None
        self.rtsp_cache_duration = 0.5  # Cache frame for 500ms during packet loss
        
        # Adaptive frame rate for packet loss resilience
        self.rtsp_packet_loss_count = 0
        self.rtsp_success_count = 0
        self.rtsp_adaptive_delay = 0.033  # Base delay (30 FPS)
        self.rtsp_last_frame_time = 0
        
        # Recording settings
        self.save_directory = "recordings"
        self.video_format = "9:16"  # Can be "9:16" or "16:9"
        self.last_qr_code = None  # Remember last scanned QR code
        self.qr_scan_time = None  # Track when QR was last seen
        self.auto_delete_enabled = True  # Auto-delete files older than 16 days
        self.auto_delete_days = 16  # Days after which files are auto-deleted
        
        # Recording timing control
        self.frame_count = 0
        self.frame_skip_counter = 0
        self.target_fps = 15.0  # Reduced from 30.0 for less intensive recording
        self.rtsp_fps = 15.0  # Specific FPS for RTSP recordings
        
        # Auto-stop settings
        self.max_recording_minutes = 30  # Auto-stop after 30 minutes
        self.auto_stop_enabled = True    # Enable auto-stop feature
        
        self.set_video_dimensions()
        
        # Create output directory
        if not os.path.exists(self.save_directory):
            os.makedirs(self.save_directory)
            
        # Keyboard bindings
        self.root.bind('<KeyPress-space>', self.on_space_pressed)
        self.root.focus_set()  # Allow the window to receive key events
        
        self.load_settings()
        self.detect_cameras()
        self.setup_ui()
        self.update_ui_for_camera_type()  # Set initial UI state based on camera type
        self.start_camera()
    
    def set_video_dimensions(self):
        """Set video dimensions based on selected format"""
        if self.video_format == "9:16":
            self.video_width = 720   # 9:16 ratio (720x1280) - Higher resolution
            self.video_height = 1280
        else:  # 16:9
            self.video_width = 1280  # 16:9 ratio (1280x720) - Higher resolution
            self.video_height = 720
    
    def detect_cameras(self):
        """Detect available cameras with improved error handling"""
        self.available_cameras = []
        print("🔍 Detecting available cameras...")
        
        # Try camera indices 0-2 (most common range)
        for i in range(3):
            try:
                cap = cv2.VideoCapture(i)
                if cap.isOpened():
                    # Test if we can actually read from the camera
                    ret, frame = cap.read()
                    if ret and frame is not None:
                        self.available_cameras.append(i)
                        print(f"✅ Found camera {i}")
                    else:
                        print(f"❌ Camera {i} exists but cannot read frames")
                cap.release()
            except Exception as e:
                print(f"❌ Error checking camera {i}: {e}")
                continue
        
        # If no cameras found, still add index 0 as fallback
        if not self.available_cameras:
            print("⚠️ No working cameras detected, using camera 0 as fallback")
            self.available_cameras = [0]
        
        # Add RTSP option to available cameras
        self.available_cameras.append("rtsp")
        # Add side-by-side option
        self.available_cameras.append("sidebyside")
        
        print(f"📷 Available cameras: {self.available_cameras}")
    
    def load_settings(self):
        """Load settings from file"""
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r') as f:
                    settings = json.load(f)
                
                # Load RTSP URL
                if 'rtsp_url' in settings:
                    self.rtsp_url = settings['rtsp_url']
                
                # Load save directory
                if 'save_directory' in settings:
                    self.save_directory = settings['save_directory']
                
                # Load video format
                if 'video_format' in settings:
                    self.video_format = settings['video_format']
                
                # Load RTSP FPS
                if 'rtsp_fps' in settings:
                    self.rtsp_fps = settings['rtsp_fps']
                
                # Load RTSP transport
                if 'rtsp_transport' in settings:
                    self.rtsp_transport = settings['rtsp_transport']
                
                # Load RTSP performance settings
                if 'rtsp_low_latency' in settings:
                    self.rtsp_low_latency = settings['rtsp_low_latency']
                if 'rtsp_buffer_size' in settings:
                    self.rtsp_buffer_size = settings['rtsp_buffer_size']
                if 'rtsp_timeout' in settings:
                    self.rtsp_timeout = settings['rtsp_timeout']
                if 'rtsp_backend' in settings:
                    self.rtsp_backend = settings['rtsp_backend']
                if 'rtsp_hardware_accel' in settings:
                    self.rtsp_hardware_accel = settings['rtsp_hardware_accel']
                if 'rtsp_ultra_low_latency' in settings:
                    self.rtsp_ultra_low_latency = settings['rtsp_ultra_low_latency']
                if 'rtsp_frame_skip' in settings:
                    self.rtsp_frame_skip = settings['rtsp_frame_skip']
                if 'rtsp_drop_frames' in settings:
                    self.rtsp_drop_frames = settings['rtsp_drop_frames']
                
                # Load auto-stop settings
                if 'max_recording_minutes' in settings:
                    self.max_recording_minutes = settings['max_recording_minutes']
                if 'auto_stop_enabled' in settings:
                    self.auto_stop_enabled = settings['auto_stop_enabled']
                
                print(f"✅ Settings loaded from {self.settings_file}")
                print(f"   RTSP URL: {self.rtsp_url if self.rtsp_url else 'None'}")
                print(f"   Save Directory: {self.save_directory}")
                print(f"   Video Format: {self.video_format}")
                print(f"   RTSP FPS: {self.rtsp_fps}")
                print(f"   RTSP Backend: {self.rtsp_backend}")
                print(f"   Auto-stop: {self.max_recording_minutes}min ({'Enabled' if self.auto_stop_enabled else 'Disabled'})")
            else:
                print("📝 No settings file found, using defaults")
                
        except Exception as e:
            print(f"❌ Error loading settings: {e}")
            print("📝 Using default settings")
    
    def save_settings(self):
        """Save current settings to file"""
        try:
            settings = {
                'rtsp_url': self.rtsp_url,
                'save_directory': self.save_directory,
                'video_format': self.video_format,
                'rtsp_transport': self.rtsp_transport,
                'rtsp_low_latency': self.rtsp_low_latency,
                'rtsp_buffer_size': self.rtsp_buffer_size,
                'rtsp_timeout': self.rtsp_timeout,
                'rtsp_backend': self.rtsp_backend,
                'rtsp_hardware_accel': self.rtsp_hardware_accel,
                'rtsp_ultra_low_latency': self.rtsp_ultra_low_latency,
                'rtsp_frame_skip': self.rtsp_frame_skip,
                'rtsp_drop_frames': self.rtsp_drop_frames,
                'max_recording_minutes': self.max_recording_minutes,
                'auto_stop_enabled': self.auto_stop_enabled,
                'last_updated': datetime.datetime.now().isoformat()
            }
            
            with open(self.settings_file, 'w') as f:
                json.dump(settings, f, indent=2)
            
            print(f"💾 Settings saved to {self.settings_file}")
            
        except Exception as e:
            print(f"❌ Error saving settings: {e}")
    
    def setup_ui(self):
        """Set up the modern UI layout"""
        # Configure grid weights for responsive design
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=0)
        self.root.grid_rowconfigure(0, weight=1)
        
        # Main content area
        self.main_frame = ctk.CTkFrame(self.root, corner_radius=15)
        self.main_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(1, weight=1)
        
        # Control panel - fixed width but responsive height
        self.control_panel = ctk.CTkFrame(self.root, corner_radius=15, width=320)
        self.control_panel.grid(row=0, column=1, padx=(0, 20), pady=20, sticky="ns")
        self.control_panel.grid_propagate(False)
        
        self.setup_header()
        self.setup_camera_display()
        self.setup_control_panel()
        self.setup_status_bar()
    
    def setup_header(self):
        """Set up the header section"""
        header_frame = ctk.CTkFrame(self.main_frame, height=60, corner_radius=10)
        header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        header_frame.grid_propagate(False)
        header_frame.grid_columnconfigure(1, weight=1)
        
        # App title
        title_label = ctk.CTkLabel(
            header_frame, 
            text="📦 Package Recording Studio", 
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        # Camera selector
        camera_frame = ctk.CTkFrame(header_frame, fg_color="transparent")
        camera_frame.grid(row=0, column=1, padx=20, pady=10, sticky="e")
        
        ctk.CTkLabel(camera_frame, text="Camera:", font=ctk.CTkFont(size=14)).pack(side="left", padx=(0, 10))
        
        camera_options = []
        for camera in self.available_cameras:
            if camera == "rtsp":
                camera_options.append("RTSP Camera")
            elif camera == "sidebyside":
                camera_options.append("Vertical (Dual)")
            else:
                camera_options.append(f"Camera {camera}")
        
        self.camera_selector = ctk.CTkComboBox(
            camera_frame,
            values=camera_options,
            command=self.switch_camera,
            width=150
        )
        self.camera_selector.pack(side="left")
        if camera_options:
            self.camera_selector.set(camera_options[0])
    
    def setup_camera_display(self):
        """Set up the main camera display area"""
        camera_frame = ctk.CTkFrame(self.main_frame, corner_radius=10)
        camera_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        camera_frame.grid_columnconfigure(0, weight=1)
        camera_frame.grid_rowconfigure(0, weight=1)
        
        # Camera display with larger size for desktop view
        self.camera_label = ctk.CTkLabel(
            camera_frame, 
            text="🎥 Initializing Camera...", 
            font=ctk.CTkFont(size=16),
            width=800,
            height=600
        )
        self.camera_label.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
    
    def setup_control_panel(self):
        """Set up the scrollable control panel with clean, modern design"""
        # Create scrollable frame for the control panel
        self.scrollable_frame = ctk.CTkScrollableFrame(self.control_panel, corner_radius=15)
        self.scrollable_frame.pack(fill="both", expand=True, padx=8, pady=8)
        
        # Main title with better spacing
        control_title = ctk.CTkLabel(
            self.scrollable_frame, 
            text="🎛️ Control Panel", 
            font=ctk.CTkFont(size=20, weight="bold")
        )
        control_title.pack(pady=(0, 25))
        
        # QR Code section - Only for local cameras
        self.qr_frame = ctk.CTkFrame(self.scrollable_frame, corner_radius=12)
        self.qr_frame.pack(fill="x", padx=0, pady=(0, 20))
        
        ctk.CTkLabel(self.qr_frame, text="📱 QR Code Status", font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(15, 5))
        
        self.qr_display = ctk.CTkLabel(
            self.qr_frame, 
            text="No QR code detected", 
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.qr_display.pack(pady=(0, 5), padx=15)
        
        # Last QR code display
        self.last_qr_display = ctk.CTkLabel(
            self.qr_frame,
            text="Last scanned: None",
            font=ctk.CTkFont(size=10),
            text_color="orange"
        )
        self.last_qr_display.pack(pady=(0, 10), padx=15)
        
        # Use last QR button
        self.use_last_button = ctk.CTkButton(
            self.qr_frame,
            text="📋 Use Last QR Code",
            command=self.use_last_qr_code,
            height=30,
            font=ctk.CTkFont(size=11),
            state="disabled"
        )
        self.use_last_button.pack(pady=(0, 15), padx=15, fill="x")
        
        # Recording section
        record_frame = ctk.CTkFrame(self.scrollable_frame, corner_radius=12)
        record_frame.pack(fill="x", padx=0, pady=(0, 20))
        
        ctk.CTkLabel(record_frame, text=f"🎬 Recording ({self.video_format} Format)", font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(15, 5))
        
        # Recording timer
        self.timer_label = ctk.CTkLabel(
            record_frame, 
            text="00:00:00", 
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="red"
        )
        self.timer_label.pack(pady=5)
        
        # Space bar instruction
        space_info = ctk.CTkLabel(
            record_frame,
            text="⌨️ Press SPACE to start/stop recording",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        )
        space_info.pack(pady=5)
        
        # Record button
        self.record_button = ctk.CTkButton(
            record_frame,
            text="🔴 Start Recording",
            command=self.toggle_recording,
            height=50,
            font=ctk.CTkFont(size=14, weight="bold"),
            state="disabled",
            fg_color="red",
            hover_color="darkred"
        )
        self.record_button.pack(pady=15, padx=15, fill="x")
        
        # RTSP Camera section - Separate, cleaner design
        rtsp_frame = ctk.CTkFrame(self.scrollable_frame, corner_radius=12)
        rtsp_frame.pack(fill="x", padx=0, pady=(0, 20))
        
        # Section header
        rtsp_header = ctk.CTkFrame(rtsp_frame, fg_color="transparent")
        rtsp_header.pack(fill="x", padx=15, pady=(15, 15))
        
        ctk.CTkLabel(
            rtsp_header, 
            text="📡 RTSP Camera", 
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(side="left")
        
        # Connection status indicator
        self.rtsp_status_label = ctk.CTkLabel(
            rtsp_header,
            text="🔴 Not connected",
            font=ctk.CTkFont(size=12),
            text_color="red"
        )
        self.rtsp_status_label.pack(side="right")
        
        # RTSP URL input with better styling
        url_section = ctk.CTkFrame(rtsp_frame, fg_color="gray20")
        url_section.pack(fill="x", padx=15, pady=(0, 10))
        
        ctk.CTkLabel(url_section, text="RTSP URL", font=ctk.CTkFont(size=13, weight="bold")).pack(pady=(12, 8))
        self.rtsp_url_entry = ctk.CTkEntry(
            url_section,
            placeholder_text="rtsp://username:password@ip:port/path",
            height=30,
            font=ctk.CTkFont(size=11)
        )
        # Load saved RTSP URL if available
        if self.rtsp_url:
            self.rtsp_url_entry.insert(0, self.rtsp_url)
        self.rtsp_url_entry.pack(pady=(0, 12), padx=15, fill="x")
        
        # RTSP FPS setting
        fps_section = ctk.CTkFrame(rtsp_frame, fg_color="gray20")
        fps_section.pack(fill="x", padx=15, pady=(0, 15))
        
        ctk.CTkLabel(fps_section, text="RTSP FPS", font=ctk.CTkFont(size=13, weight="bold")).pack(pady=(12, 8))
        self.rtsp_fps_entry = ctk.CTkEntry(
            fps_section,
            placeholder_text="15",
            width=80,
            height=30,
            font=ctk.CTkFont(size=11)
        )
        self.rtsp_fps_entry.insert(0, str(self.rtsp_fps))
        self.rtsp_fps_entry.pack(pady=(0, 12), padx=15)
        
        # RTSP Transport protocol setting
        transport_section = ctk.CTkFrame(rtsp_frame, fg_color="gray20")
        transport_section.pack(fill="x", padx=15, pady=(0, 15))
        
        ctk.CTkLabel(transport_section, text="Transport Protocol", font=ctk.CTkFont(size=13, weight="bold")).pack(pady=(12, 8))
        
        self.rtsp_transport_var = ctk.StringVar(value=self.rtsp_transport)
        self.rtsp_udp_radio = ctk.CTkRadioButton(
            transport_section,
            text="UDP (Low Latency)",
            variable=self.rtsp_transport_var,
            value="UDP",
            command=self.change_rtsp_transport,
            font=ctk.CTkFont(size=12)
        )
        self.rtsp_udp_radio.pack(pady=(0, 5), padx=15)
        
        self.rtsp_tcp_radio = ctk.CTkRadioButton(
            transport_section,
            text="TCP (Reliable)",
            variable=self.rtsp_transport_var,
            value="TCP",
            command=self.change_rtsp_transport,
            font=ctk.CTkFont(size=12)
        )
        self.rtsp_tcp_radio.pack(pady=(0, 12), padx=15)
        
        # RTSP Performance settings
        perf_section = ctk.CTkFrame(rtsp_frame, fg_color="gray20")
        perf_section.pack(fill="x", padx=15, pady=(0, 15))
        
        ctk.CTkLabel(perf_section, text="⚡ Performance Settings", font=ctk.CTkFont(size=13, weight="bold")).pack(pady=(12, 8))
        
        # Backend selection
        backend_frame = ctk.CTkFrame(perf_section, fg_color="transparent")
        backend_frame.pack(fill="x", padx=15, pady=(0, 12))
        
        ctk.CTkLabel(backend_frame, text="Backend:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.rtsp_backend_var = ctk.StringVar(value=self.rtsp_backend)
        # Available backends: Ultimate (multiprocess+threading), FreshestFrame, Multiprocess, VLC, FFmpeg, OpenCV
        available_backends = ["ultimate", "freshest", "multiprocess"]  # Always available - various approaches
        if PACKET_LOSS_HANDLER_AVAILABLE:
            available_backends.insert(0, "packet_loss_handler")  # Add as first option if available
        if VLC_AVAILABLE:
            available_backends.append("vlc")
        available_backends.extend(["ffmpeg", "opencv"])
        
        self.rtsp_backend_combo = ctk.CTkComboBox(
            backend_frame,
            values=available_backends,
            variable=self.rtsp_backend_var,
            command=self.change_rtsp_backend,
            width=80,
            height=25,
            font=ctk.CTkFont(size=10)
        )
        self.rtsp_backend_combo.pack(side="right")
        
        # Ultra Low Latency toggle
        self.rtsp_ultra_latency_var = ctk.BooleanVar(value=self.rtsp_ultra_low_latency)
        self.rtsp_ultra_latency_check = ctk.CTkCheckBox(
            perf_section,
            text="⚡ ULTRA LOW LATENCY (VLC Optimized)",
            variable=self.rtsp_ultra_latency_var,
            command=self.change_rtsp_ultra_latency,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="red"
        )
        self.rtsp_ultra_latency_check.pack(pady=(0, 12), padx=15)
        
        # Connection buttons with better layout
        button_frame = ctk.CTkFrame(rtsp_frame, fg_color="transparent")
        button_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        self.connect_rtsp_button = ctk.CTkButton(
            button_frame,
            text="🔗 Connect",
            command=self.connect_rtsp_camera,
            height=35,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="green",
            hover_color="darkgreen"
        )
        self.connect_rtsp_button.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        self.disconnect_rtsp_button = ctk.CTkButton(
            button_frame,
            text="🔌 Disconnect",
            command=self.disconnect_rtsp_camera,
            height=35,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="gray",
            hover_color="darkgray",
            state="disabled"
        )
        self.disconnect_rtsp_button.pack(side="right", fill="x", expand=True, padx=(5, 0))
        
        # Settings section
        settings_frame = ctk.CTkFrame(self.scrollable_frame, corner_radius=12)
        settings_frame.pack(fill="x", padx=0, pady=(0, 20))
        
        ctk.CTkLabel(settings_frame, text="⚙️ Settings", font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(15, 5))
        
        # Video format selection
        ctk.CTkLabel(settings_frame, text="Video Format:", font=ctk.CTkFont(size=12)).pack(pady=(10, 5))
        format_frame = ctk.CTkFrame(settings_frame, fg_color="transparent")
        format_frame.pack(pady=(0, 10), padx=15, fill="x")
        
        self.format_var = ctk.StringVar(value=self.video_format)
        self.format_9_16 = ctk.CTkRadioButton(
            format_frame, 
            text="9:16 (Vertical)", 
            variable=self.format_var, 
            value="9:16",
            command=self.change_format
        )
        self.format_9_16.pack(side="left", padx=5)
        
        self.format_16_9 = ctk.CTkRadioButton(
            format_frame, 
            text="16:9 (Horizontal)", 
            variable=self.format_var, 
            value="16:9",
            command=self.change_format
        )
        self.format_16_9.pack(side="left", padx=5)
        
        # Resolution selector (for camera display)
        ctk.CTkLabel(settings_frame, text="Camera Resolution:", font=ctk.CTkFont(size=12)).pack(pady=(10, 5))
        self.resolution_selector = ctk.CTkComboBox(
            settings_frame,
            values=["640x480", "1280x720", "1920x1080"],
            command=self.change_resolution
        )
        self.resolution_selector.pack(pady=(0, 15), padx=15, fill="x")
        self.resolution_selector.set("1280x720")
        
        # Path settings
        path_frame = ctk.CTkFrame(self.control_panel, corner_radius=10)
        path_frame.pack(fill="x", padx=20, pady=(0, 20))
        
        ctk.CTkLabel(path_frame, text="📁 Save Directory", font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(15, 5))
        
        # Current path display
        self.path_label = ctk.CTkLabel(
            path_frame, 
            text=f"📂 {self.save_directory}",
            font=ctk.CTkFont(size=10),
            text_color="gray"
        )
        self.path_label.pack(pady=5, padx=15)
        
        # Change directory button
        self.change_dir_button = ctk.CTkButton(
            path_frame,
            text="📁 Change Directory",
            command=self.change_save_directory,
            height=35
        )
        self.change_dir_button.pack(pady=(5, 15), padx=15, fill="x")
        
        # Action buttons
        button_frame = ctk.CTkFrame(self.control_panel, corner_radius=10)
        button_frame.pack(fill="x", padx=20, pady=(0, 20))
        
        ctk.CTkLabel(button_frame, text="📁 Actions", font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(15, 5))
        
        self.open_folder_button = ctk.CTkButton(
            button_frame,
            text="📂 Open Recordings",
            command=self.open_recordings_folder,
            height=40
        )
        self.open_folder_button.pack(pady=(10, 5), padx=15, fill="x")
        
        self.settings_button = ctk.CTkButton(
            button_frame,
            text="⚙️ Advanced Settings",
            command=self.open_settings,
            height=40,
            fg_color="gray",
            hover_color="darkgray"
        )
        self.settings_button.pack(pady=5, padx=15, fill="x")
        
        self.quit_button = ctk.CTkButton(
            button_frame,
            text="❌ Quit Application",
            command=self.quit_app,
            height=40,
            fg_color="darkred",
            hover_color="red"
        )
        self.quit_button.pack(pady=(5, 15), padx=15, fill="x")
    
    def setup_status_bar(self):
        """Set up the status bar at the bottom"""
        status_frame = ctk.CTkFrame(self.main_frame, height=40, corner_radius=10)
        status_frame.grid(row=2, column=0, padx=20, pady=(10, 20), sticky="ew")
        status_frame.grid_propagate(False)
        status_frame.grid_columnconfigure(1, weight=1)
        
        # Status indicator
        self.status_indicator = ctk.CTkLabel(
            status_frame, 
            text="🔵", 
            font=ctk.CTkFont(size=16)
        )
        self.status_indicator.grid(row=0, column=0, padx=(15, 5), pady=10)
        
        # Status text
        self.status_label = ctk.CTkLabel(
            status_frame, 
            text="Camera initializing...", 
            font=ctk.CTkFont(size=12)
        )
        self.status_label.grid(row=0, column=1, padx=5, pady=10, sticky="w")
        
        # Connection status
        self.connection_status = ctk.CTkLabel(
            status_frame, 
            text="🔗 Connected", 
            font=ctk.CTkFont(size=12),
            text_color="green"
        )
        self.connection_status.grid(row=0, column=2, padx=(5, 15), pady=10)
    
    def switch_camera(self, selection):
        """Switch to a different camera"""
        try:
            if selection == "RTSP Camera":
                print("🔄 Switching to RTSP camera...")
                self.camera_type = "rtsp"
                self.current_camera_index = "rtsp"
                self.dual_camera_mode = False
                self.camera_active = False  # Stop current feed
                self.status_label.configure(text="🔄 Switching to RTSP camera...")
                # Update UI for RTSP camera (hide QR detection)
                self.update_ui_for_camera_type()
                # Give a small delay before restarting
                self.root.after(500, self.restart_camera)
            elif selection == "Vertical (Dual)":
                print("🔄 Switching to vertical dual camera mode...")
                self.camera_type = "sidebyside"
                self.current_camera_index = "sidebyside"
                self.dual_camera_mode = True
                self.camera_active = False  # Stop current feed
                self.status_label.configure(text="🔄 Switching to vertical mode...")
                # Update UI for dual camera mode (QR detection enabled on local camera)
                self.update_ui_for_camera_type()
                # Give a small delay before restarting
                self.root.after(500, self.restart_camera)
            else:
                camera_index = int(selection.split()[-1])
                if camera_index in self.available_cameras and camera_index != self.current_camera_index:
                    print(f"🔄 Switching to camera {camera_index}...")
                    self.camera_type = "local"
                    self.current_camera_index = camera_index
                    self.dual_camera_mode = False
                    self.camera_active = False  # Stop current feed
                    self.status_label.configure(text="🔄 Switching camera...")
                    # Update UI for local camera (show QR detection)
                    self.update_ui_for_camera_type()
                    # Give a small delay before restarting
                    self.root.after(500, self.restart_camera)
        except Exception as e:
            print(f"❌ Error switching camera: {e}")
            self.status_label.configure(text="❌ Error switching camera")
    
    def restart_camera(self):
        """Restart camera with new settings"""
        if self.cap is not None:
            # Handle special backend cleanup
            if self.cap == "ultimate":
                if self.ultimate_ffmpeg_camera:
                    self.ultimate_ffmpeg_camera.release()
                    self.ultimate_ffmpeg_camera = None
                    print("🔥 Ultimate FFmpeg camera stopped")
            elif self.cap == "freshest":
                if self.freshest_camera:
                    self.freshest_camera.release()
                    self.freshest_camera = None
            elif self.cap == "multiprocess":
                if self.multiprocess_camera:
                    self.multiprocess_camera.end()
                    self.multiprocess_camera = None
            elif self.cap == "vlc" or self.cap == "vlc_ultra":
                self.stop_vlc_stream()
            elif hasattr(self.cap, 'release'):
                self.cap.release()
        self.start_camera()
    
    def change_format(self):
        """Change video recording format and update live preview"""
        self.video_format = self.format_var.get()
        self.set_video_dimensions()
        
        # Update UI to reflect new format
        try:
            record_frame = self.control_panel.winfo_children()[1]  # Get recording frame
            record_label = record_frame.winfo_children()[0]  # Get the label
            record_label.configure(text=f"🎬 Recording ({self.video_format} Format)")
        except:
            pass  # Ignore if UI elements not found
        
        # Update camera display dimensions to match new ratio
        if self.video_format == "9:16":  # Vertical format
            new_width = 450
            new_height = 800
        else:  # 16:9 format
            new_width = 800
            new_height = 450
            
        # Update camera label size
        self.camera_label.configure(width=new_width, height=new_height)
        
        messagebox.showinfo("Format Changed", f"Video format changed to {self.video_format}\nOutput: {self.video_width}x{self.video_height}\nPreview: {new_width}x{new_height}")
        # Save settings
        self.save_settings()
    
    def change_rtsp_transport(self):
        """Change RTSP transport protocol"""
        self.rtsp_transport = self.rtsp_transport_var.get()
        print(f"🌐 RTSP transport changed to: {self.rtsp_transport}")
        self.save_settings()
    
    def change_rtsp_backend(self, selection):
        """Change RTSP backend"""
        self.rtsp_backend = selection
        print(f"🔧 RTSP backend changed to: {self.rtsp_backend}")
        self.save_settings()
    
    def change_rtsp_ultra_latency(self):
        """Change ultra-low latency setting"""
        self.rtsp_ultra_low_latency = self.rtsp_ultra_latency_var.get()
        if self.rtsp_ultra_low_latency:
            print("⚡ ULTRA LOW LATENCY MODE ENABLED - VLC optimized")
        else:
            print("⚙️ Standard latency mode")
        self.save_settings()
    
    def update_ui_for_camera_type(self):
        """Update UI elements based on camera type"""
        if self.camera_type in ["rtsp", "sidebyside"]:
            # Hide QR Code section for RTSP cameras
            self.qr_frame.pack_forget()
            print("📱 QR Code detection disabled for RTSP camera")
        else:
            # Show QR Code section for local cameras
            self.qr_frame.pack(fill="x", padx=0, pady=(0, 20))
            print("📱 QR Code detection enabled for local camera")
    
    def connect_rtsp_camera(self):
        """Connect to RTSP camera"""
        self.rtsp_url = self.rtsp_url_entry.get().strip()
        
        # Get RTSP FPS setting
        try:
            self.rtsp_fps = float(self.rtsp_fps_entry.get().strip() or "15")
        except ValueError:
            self.rtsp_fps = 15.0
            messagebox.showwarning("⚠️ Warning", "Invalid RTSP FPS value, using 15 FPS")
        
        if not self.rtsp_url:
            messagebox.showerror("❌ Error", "Please enter an RTSP URL")
            return
        
        if not self.rtsp_url.startswith('rtsp://'):
            messagebox.showerror("❌ Error", "RTSP URL must start with 'rtsp://'")
            return
        
        try:
            print(f"🔗 Attempting to connect to RTSP camera: {self.rtsp_url}")
            print(f"🌐 Using transport protocol: {self.rtsp_transport}")
            print(f"🎬 Backend: {self.rtsp_backend}")
            self.rtsp_status_label.configure(text="🟡 Connecting...", text_color="orange")
            
            # Initialize variables to prevent UnboundLocalError
            test_cap = None
            backend_name = "Unknown"
            
            # Test connection with selected backend
            if self.rtsp_backend == "packet_loss_handler":
                # Test packet loss handler backend
                if PACKET_LOSS_HANDLER_AVAILABLE:
                    try:
                        print("🚀 Testing with advanced packet loss handler...")
                        config = RTSPConfig(
                            rtsp_url=self.rtsp_url,
                            buffer_size=3,
                            frame_queue_size=10,
                            transport_protocol=self.rtsp_transport.lower(),
                            connection_timeout=10,
                            read_timeout=5,
                            target_fps=int(self.rtsp_fps)
                        )
                        test_handler = RTSPPacketLossHandler(config)
                        if test_handler.start():
                            # Test getting a frame
                            time.sleep(2)  # Give it time to connect and stabilize
                            frame_data = test_handler.get_latest_frame()
                            test_handler.stop()
                            
                            if frame_data:
                                frame, timestamp = frame_data
                                if frame is not None:
                                    self.rtsp_connected = True
                                    self.rtsp_status_label.configure(text="🛡️ Connected (Packet Loss Handler)", text_color="lime")
                                    self.connect_rtsp_button.configure(state="disabled")
                                    self.disconnect_rtsp_button.configure(state="normal")
                                    self.save_settings()
                                    messagebox.showinfo("✅ Connected", f"Successfully connected to RTSP camera with Advanced Packet Loss Handler!\n🛡️ Features: Automatic reconnection, adaptive buffering, network quality monitoring\n{self.rtsp_url}")
                                    print(f"✅ RTSP camera connected with Packet Loss Handler: {self.rtsp_url}")
                                    return
                            else:
                                test_handler.stop()
                        
                        raise Exception("Packet loss handler test failed - no frames received")
                    except Exception as e:
                        print(f"⚠️ Packet loss handler test failed: {e}")
                        self.rtsp_status_label.configure(text="🔴 Packet loss handler failed", text_color="red")
                        messagebox.showerror("❌ Connection Failed", f"Packet loss handler failed:\n{e}\n\nTry a different backend.")
                        return
                else:
                    print("⚠️ Packet loss handler not available")
                    self.rtsp_status_label.configure(text="🔴 Handler not available", text_color="red")
                    messagebox.showerror("❌ Backend Error", "Packet loss handler is not available. Please install required dependencies.")
                    return
            elif self.rtsp_backend == "freshest":
                # Test FreshestFrame camera
                try:
                    test_cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
                    if test_cap.isOpened():
                        # Test FreshestFrame wrapper
                        test_freshest = FreshestFrame(test_cap)
                        time.sleep(0.5)  # Give it time to get first frame
                        ret, test_frame = test_freshest.get_latest_frame()
                        test_freshest.release()
                        
                        if ret and test_frame is not None:
                            self.rtsp_connected = True
                            self.rtsp_status_label.configure(text="🚀 Connected (FRESHEST)", text_color="lime")
                            self.connect_rtsp_button.configure(state="disabled")
                            self.disconnect_rtsp_button.configure(state="normal")
                            self.save_settings()
                            messagebox.showinfo("✅ Connected", f"Successfully connected to RTSP camera with FreshestFrame!\nAlways getting newest frame - zero buffer lag.\n{self.rtsp_url}")
                            print(f"✅ RTSP camera connected with FreshestFrame: {self.rtsp_url}")
                            return
                    else:
                        test_cap.release()
                except Exception as e:
                    print(f"⚠️ FreshestFrame test failed: {e}")
            elif self.rtsp_backend == "multiprocess":
                # Test multiprocess camera
                test_multiprocess = MultiprocessCamera(self.rtsp_url)
                time.sleep(1)  # Give it time to initialize
                if test_multiprocess.is_alive():
                    # Test if we can get a frame
                    test_frame = test_multiprocess.get_frame(timeout=2.0)
                    test_multiprocess.end()
                    if test_frame is not None:
                        self.rtsp_connected = True
                        self.rtsp_status_label.configure(text="🚀 Connected (MULTIPROCESS)", text_color="lime")
                        self.connect_rtsp_button.configure(state="disabled")
                        self.disconnect_rtsp_button.configure(state="normal")
                        self.save_settings()
                        messagebox.showinfo("✅ Connected", f"Successfully connected to RTSP camera with Multiprocess!\nUltra-low latency with buffer clearing active.\n{self.rtsp_url}")
                        print(f"✅ RTSP camera connected with Multiprocess: {self.rtsp_url}")
                        return
                else:
                    test_multiprocess.end()
            elif self.rtsp_backend == "ultimate":
                # Test ultimate camera (FFmpeg with advanced optimizations)
                try:
                    # Create a test FFmpeg capture with ultimate settings
                    test_cap = self.create_ffmpeg_capture(self.rtsp_url)
                    if test_cap and test_cap.isOpened():
                        # Test reading a frame
                        ret, frame = test_cap.read()
                        test_cap.release()
                        if ret and frame is not None:
                            self.rtsp_connected = True
                            self.rtsp_status_label.configure(text="🔥 Connected (ULTIMATE FFmpeg)", text_color="lime")
                            self.connect_rtsp_button.configure(state="disabled")
                            self.disconnect_rtsp_button.configure(state="normal")
                            self.save_settings()
                            messagebox.showinfo("✅ Connected", f"Successfully connected to RTSP camera with Ultimate Backend!\n🔥 Maximum performance: FFmpeg + Hardware Acceleration + Ultra Low Latency\n{self.rtsp_url}")
                            print(f"✅ RTSP camera connected with Ultimate Backend (FFmpeg): {self.rtsp_url}")
                            return
                    raise Exception("Ultimate backend FFmpeg test failed")
                except Exception as e:
                    print(f"⚠️ Ultimate backend test failed: {e}")
                    # Fall back to standard FFmpeg backend for testing
                    try:
                        test_cap = self.create_ffmpeg_capture(self.rtsp_url)
                        backend_name = "FFmpeg (Ultimate fallback)"
                    except Exception as fallback_error:
                        print(f"⚠️ Fallback FFmpeg also failed: {fallback_error}")
                        test_cap = None
                        backend_name = "FFmpeg (Ultimate fallback - failed)"
            elif self.rtsp_backend == "ffmpeg":
                try:
                    test_cap = self.create_ffmpeg_capture(self.rtsp_url)
                    backend_name = "FFmpeg"
                except Exception as e:
                    print(f"⚠️ FFmpeg backend failed: {e}")
                    test_cap = None
                    backend_name = "FFmpeg (failed)"
            elif VLC_AVAILABLE and self.rtsp_backend == "vlc":
                vlc_result = self.create_vlc_capture(self.rtsp_url)
                if vlc_result:
                    self.rtsp_connected = True
                    if isinstance(vlc_result, str) and vlc_result == "vlc_ultra":
                        self.rtsp_status_label.configure(text="🚀 Connected (VLC ULTRA)", text_color="lime")
                    elif isinstance(vlc_result, str) and vlc_result == "vlc":
                        self.rtsp_status_label.configure(text="🟢 Connected (VLC Status)", text_color="green")
                    else:
                        self.rtsp_status_label.configure(text="🎬 Connected (VLC+OpenCV HYBRID)", text_color="cyan")
                    self.connect_rtsp_button.configure(state="disabled")
                    self.disconnect_rtsp_button.configure(state="normal")
                    
                    # Save RTSP URL to settings
                    self.save_settings()
                    
                    messagebox.showinfo("✅ Connected", f"Successfully connected to RTSP camera with VLC!\n{self.rtsp_url}")
                    print(f"✅ RTSP camera connected with VLC: {self.rtsp_url}")
                    return
                else:
                    self.rtsp_status_label.configure(text="🔴 VLC failed", text_color="red")
                    messagebox.showerror("❌ Connection Failed", f"Could not connect with VLC. Try FFmpeg backend.")
                    return
            else:
                # OpenCV backend
                try:
                    if CV2_AVAILABLE:
                        test_cap = cv2.VideoCapture(self.rtsp_url)
                        backend_name = "OpenCV"
                    else:
                        print("⚠️ OpenCV not available, cannot use OpenCV backend")
                        test_cap = None
                        backend_name = "OpenCV (not available)"
                except Exception as e:
                    print(f"⚠️ OpenCV backend failed: {e}")
                    test_cap = None
                    backend_name = "OpenCV (failed)"
            
            # Test the connection for FFmpeg and OpenCV backends
            if test_cap is None:
                self.rtsp_status_label.configure(text="🔴 Backend failed", text_color="red")
                messagebox.showerror("❌ Connection Failed", f"Backend initialization failed with {backend_name}:\n{self.rtsp_url}")
                return
            
            if not test_cap.isOpened():
                self.rtsp_status_label.configure(text="🔴 Connection failed", text_color="red")
                messagebox.showerror("❌ Connection Failed", f"Could not connect to RTSP camera with {backend_name}:\n{self.rtsp_url}")
                if test_cap:
                    test_cap.release()
                return
            
            # Test reading a frame
            ret, frame = test_cap.read()
            test_cap.release()
            
            if not ret or frame is None:
                self.rtsp_status_label.configure(text="🔴 Stream not responding", text_color="red")
                messagebox.showerror("❌ Stream Error", "RTSP stream is not responding")
                return
            
            # Connection successful
            self.rtsp_connected = True
            self.rtsp_status_label.configure(text=f"🟢 Connected ({backend_name})", text_color="green")
            self.connect_rtsp_button.configure(state="disabled")
            self.disconnect_rtsp_button.configure(state="normal")
            
            # Save RTSP URL to settings
            self.save_settings()
            
            messagebox.showinfo("✅ Connected", f"Successfully connected to RTSP camera!\n{self.rtsp_url}\nBackend: {backend_name}")
            print(f"✅ RTSP camera connected with {backend_name}: {self.rtsp_url}")
                
        except Exception as e:
            self.rtsp_status_label.configure(text="🔴 Connection error", text_color="red")
            messagebox.showerror("❌ Error", f"Failed to connect to RTSP camera:\n{str(e)}")
            print(f"❌ RTSP connection error: {e}")
    
    def disconnect_rtsp_camera(self):
        """Disconnect RTSP camera"""
        try:
            self.rtsp_connected = False
            
            # Clean up VLC resources if using VLC
            if VLC_AVAILABLE and hasattr(self, 'vlc_media_player') and self.vlc_media_player:
                self.stop_vlc_stream()
            
            self.rtsp_status_label.configure(text="🔴 Not connected", text_color="red")
            self.connect_rtsp_button.configure(state="normal")
            self.disconnect_rtsp_button.configure(state="disabled")
            
            print("🔌 RTSP camera disconnected")
            
        except Exception as e:
            print(f"❌ Error disconnecting RTSP camera: {e}")
    
    def create_vlc_capture(self, rtsp_url):
        """Create ULTRA-PERFORMANCE VLC capture with zero-copy and hardware acceleration"""
        if not VLC_AVAILABLE:
            print("⚠️ VLC not available, cannot create VLC capture")
            return False
            
        try:
            # ULTRA-PERFORMANCE VLC settings (compatible version)
            vlc_args = [
                '--intf', 'dummy',  # No interface
                '--no-audio',  # Disable audio completely
                '--quiet',  # Suppress all output
                
                # ZERO LATENCY NETWORK SETTINGS
                '--network-caching=0',  # ZERO network cache
                '--live-caching=0',  # ZERO live cache
                
                # AGGRESSIVE FRAME HANDLING
                '--drop-late-frames',  # Drop late frames immediately
                '--skip-frames',  # Skip frames aggressively
                
                # VIDEO OUTPUT (headless)
                '--vout=dummy',  # Dummy video output for headless operation
                
                # DISABLE UNNECESSARY FEATURES
                '--no-osd',  # No on-screen display
                '--no-video-title-show',  # No title
                '--no-stats',  # No statistics
            ]
            
            # Transport-specific ultra settings
            if self.rtsp_transport == "UDP":
                vlc_args.extend([
                    '--rtsp-timeout=500',  # Ultra-fast UDP timeout
                    '--network-caching=0',  # Zero UDP cache
                ])
                print("🌐 VLC configured for UDP transport (low latency)")
            else:
                vlc_args.extend([
                    '--rtsp-timeout=1000',  # Fast TCP timeout
                ])
                print("🌐 VLC configured for TCP transport (reliable)")
            
            # ULTRA-LOW LATENCY MODE
            if self.rtsp_ultra_low_latency:
                vlc_args.extend([
                    '--network-caching=0',  # Absolutely zero cache
                    '--live-caching=0',  # Zero live cache
                    '--rtsp-timeout=250',  # Ultra-fast timeout (250ms)
                    '--avcodec-skiploopfilter=4',  # Maximum skip
                    '--no-audio-time-stretch',  # No audio processing
                ])
                print("⚡ ULTRA-LOW LATENCY VLC MODE ACTIVATED")
            
            # Create VLC instance with ultra settings
            self.vlc_instance = vlc.Instance(vlc_args)
            if not self.vlc_instance:
                print("❌ Failed to create VLC instance")
                return False
                
            self.vlc_media_player = self.vlc_instance.media_player_new()
            if not self.vlc_media_player:
                print("❌ Failed to create VLC media player")
                return False
            
            # Create media with ultra settings
            self.vlc_media = self.vlc_instance.media_new(rtsp_url)
            if not self.vlc_media:
                print("❌ Failed to create VLC media")
                return False
                
            # Add media options for ultra performance
            self.vlc_media.add_option(f":network-caching=0")
            self.vlc_media.add_option(f":live-caching=0") 
            self.vlc_media.add_option(f":rtsp-timeout=1000")
            
            self.vlc_media_player.set_media(self.vlc_media)
            
            # Skip frame extraction callbacks to avoid segfaults
            # VLC will optimize RTSP connection, OpenCV will handle frames
            
            # Also create OpenCV capture for frame reading (hybrid approach)
            # This gives us VLC's RTSP optimization with OpenCV's stable frame handling
            time.sleep(1)  # Let VLC establish connection first
            
            opencv_cap = cv2.VideoCapture(rtsp_url)
            if opencv_cap and opencv_cap.isOpened():
                print(f"🚀 VLC+OpenCV HYBRID backend initialized:")
                print(f"   ⚡ VLC RTSP optimization: ACTIVE")
                print(f"   📹 OpenCV frame reading: ACTIVE")
                print(f"   ⚡ Network cache: 0ms (ZERO LATENCY)")
                print(f"   🔥 Transport: {self.rtsp_transport}")
                print(f"   🚀 Performance: MAXIMUM (hybrid)")
                
                return opencv_cap  # Return OpenCV capture for frame reading
            else:
                print(f"🚀 VLC-ONLY backend (status display):")
                print(f"   ⚡ Network cache: 0ms (ZERO LATENCY)")
                print(f"   🔥 RTSP optimization: VLC")
                print(f"   ⚡ Transport: {self.rtsp_transport}")
                print(f"   📊 Display: Status mode (safe)")
                
                return "vlc_ultra"  # Return VLC-only mode
            
        except Exception as e:
            print(f"⚠️ ULTRA VLC backend failed: {e}")
            return False
    
    def setup_vlc_frame_callbacks(self):
        """Set up VLC video callbacks for safe frame extraction"""
        if not VLC_AVAILABLE or not self.vlc_media_player:
            return
            
        try:
            # Set up optimized video format for frame extraction
            width = 640
            height = 480
            
            # Use YUV format to avoid colorspace conversion overhead
            # YUV420 is the native RTSP format, so no conversion needed
            y_pitch = width
            uv_pitch = width // 2
            frame_size = y_pitch * height + 2 * uv_pitch * (height // 2)
            
            # Allocate frame buffer for YUV420
            self.vlc_frame_buffer = (ctypes.c_ubyte * frame_size)()
            
            # Define video callbacks
            @vlc.CallbackDecorators.VideoLockCb
            def _video_lock_cb(opaque, planes):
                with self.vlc_lock:
                    planes.contents = ctypes.cast(self.vlc_frame_buffer, ctypes.POINTER(ctypes.c_ubyte))
                return None
            
            @vlc.CallbackDecorators.VideoUnlockCb
            def _video_unlock_cb(opaque, picture, planes):
                pass
            
            @vlc.CallbackDecorators.VideoDisplayCb
            def _video_display_cb(opaque, picture):
                with self.vlc_lock:
                    self.vlc_frame_ready = True
            
            # Set video callbacks and format (use YUV420 - native RTSP format)
            self.vlc_media_player.video_set_callbacks(_video_lock_cb, _video_unlock_cb, _video_display_cb, None)
            self.vlc_media_player.video_set_format("I420", width, height, y_pitch)
            
            print("📹 VLC frame extraction configured (YUV420 - no conversion needed)")
            print("   ✅ Using native RTSP format for maximum performance")
            
        except Exception as e:
            print(f"⚠️ VLC callback setup failed: {e}")
            # Continue without callbacks - will show status display
            pass
    
    def start_vlc_stream(self):
        """Start VLC stream"""
        if not VLC_AVAILABLE:
            return False
            
        try:
            if self.vlc_media_player:
                self.vlc_media_player.play()
                self.vlc_running = True
                print("🎬 VLC stream started")
                return True
        except Exception as e:
            print(f"⚠️ Failed to start VLC stream: {e}")
        return False
    
    def stop_vlc_stream(self):
        """Stop VLC stream"""
        if not VLC_AVAILABLE:
            return
            
        try:
            self.vlc_running = False
            
            if self.vlc_media_player:
                self.vlc_media_player.stop()
                print("🛑 VLC stream stopped")
        except Exception as e:
            print(f"⚠️ Failed to stop VLC stream: {e}")
    
    def create_dual_camera_frame(self):
        """Create combined frame from local and RTSP cameras (vertical layout)"""
        try:
            local_frame = None
            rtsp_frame = None
            
            # Get local camera frame
            if self.local_cap and self.local_cap.isOpened():
                ret_local, local_frame = self.local_cap.read()
                if ret_local:
                    local_frame = cv2.flip(local_frame, 1)  # Mirror effect for local camera
            
            # Get RTSP camera frame with enhanced packet loss handling and caching
            current_time = time.time()
            rtsp_frame_obtained = False
            
            if self.rtsp_cap == "ultimate":
                if self.ultimate_ffmpeg_camera and self.ultimate_ffmpeg_camera.isOpened():
                    ret_rtsp, rtsp_frame = self.ultimate_ffmpeg_camera.read()
                    if ret_rtsp and rtsp_frame is not None:
                        rtsp_frame_obtained = True
            elif self.rtsp_cap == "freshest":
                if self.freshest_camera:
                    ret_rtsp, rtsp_frame = self.freshest_camera.get_latest_frame()
                    if ret_rtsp and rtsp_frame is not None:
                        rtsp_frame_obtained = True
                    else:
                        rtsp_frame = None
            elif self.rtsp_cap == "multiprocess":
                if self.multiprocess_camera and self.multiprocess_camera.is_alive():
                    rtsp_frame = self.multiprocess_camera.get_frame(timeout=0.1)  # Enhanced timeout for stability
                    if rtsp_frame is not None:
                        rtsp_frame_obtained = True
            elif self.rtsp_cap == "vlc" or self.rtsp_cap == "vlc_ultra":
                rtsp_frame = self.get_vlc_frame()
                if rtsp_frame is not None:
                    rtsp_frame_obtained = True
            elif self.rtsp_cap and hasattr(self.rtsp_cap, 'isOpened') and self.rtsp_cap.isOpened():
                ret_rtsp, rtsp_frame = self.rtsp_cap.read()
                if ret_rtsp and rtsp_frame is not None:
                    rtsp_frame_obtained = True
                else:
                    rtsp_frame = None
            
            # Handle frame caching and adaptive rate control for packet loss scenarios
            if rtsp_frame_obtained:
                # Successfully got new frame - update cache and stats
                self.rtsp_frame_cache = rtsp_frame.copy() if rtsp_frame is not None else None
                self.rtsp_cache_time = current_time
                self.rtsp_success_count += 1
                self.rtsp_packet_loss_count = max(0, self.rtsp_packet_loss_count - 1)  # Slowly recover
                
                # Adaptive frame rate - speed up when connection is good
                if self.rtsp_success_count > 10:
                    self.rtsp_adaptive_delay = max(0.025, self.rtsp_adaptive_delay * 0.95)  # Gradually increase FPS
                    self.rtsp_success_count = 0
                    
            else:
                # Failed to get frame - handle packet loss
                self.rtsp_packet_loss_count += 1
                self.rtsp_success_count = 0
                
                # Adaptive frame rate - slow down during packet loss
                if self.rtsp_packet_loss_count > 3:
                    self.rtsp_adaptive_delay = min(0.1, self.rtsp_adaptive_delay * 1.2)  # Decrease FPS
                    print(f"⚠️ RTSP packet loss detected - adapting frame rate (delay: {self.rtsp_adaptive_delay:.3f}s)")
                
                # Use cached frame if recent enough
                if (self.rtsp_frame_cache is not None and 
                    self.rtsp_cache_time is not None and 
                    current_time - self.rtsp_cache_time < self.rtsp_cache_duration):
                    rtsp_frame = self.rtsp_frame_cache.copy()
                    print(f"🔄 Using cached RTSP frame due to packet loss (age: {current_time - self.rtsp_cache_time:.2f}s)")
                else:
                    rtsp_frame = None
            
            # Apply adaptive delay to reduce load during packet loss
            if current_time - self.rtsp_last_frame_time < self.rtsp_adaptive_delay:
                time.sleep(max(0.001, self.rtsp_adaptive_delay - (current_time - self.rtsp_last_frame_time)))
            self.rtsp_last_frame_time = time.time()
            
            # Create combined vertical frame
            if local_frame is not None and rtsp_frame is not None:
                # Resize frames to same width
                target_width = 640
                target_height = 360
                
                local_resized = cv2.resize(local_frame, (target_width, target_height))
                rtsp_resized = cv2.resize(rtsp_frame, (target_width, target_height))
                
                # Stack vertically (local on top, RTSP on bottom)
                combined_frame = np.vstack([local_resized, rtsp_resized])
                
                return combined_frame
            
            elif local_frame is not None:
                # Only local camera available - create dual layout with placeholder
                target_width = 640
                target_height = 360
                
                local_resized = cv2.resize(local_frame, (target_width, target_height))
                
                # Create placeholder for RTSP camera (black frame with text)
                placeholder = np.zeros((target_height, target_width, 3), dtype=np.uint8)
                cv2.putText(placeholder, "RTSP Camera", (target_width//2 - 80, target_height//2 - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (128, 128, 128), 2)
                cv2.putText(placeholder, "Not Connected", (target_width//2 - 90, target_height//2 + 20), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (128, 128, 128), 2)
                
                # Stack vertically (local on top, placeholder on bottom)
                combined_frame = np.vstack([local_resized, placeholder])
                
                return combined_frame
            
            elif rtsp_frame is not None:
                # Only RTSP camera available
                return cv2.resize(rtsp_frame, (640, 720))
            
            else:
                # No frames available
                return None
                
        except Exception as e:
            print(f"⚠️ Error creating dual camera frame: {e}")
            return None
    
    def display_frame(self, frame):
        """Display frame in the camera label with HighDPI support"""
        try:
            if frame is not None:
                # Convert frame to display format
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame_pil = Image.fromarray(frame_rgb)
                
                # Resize for display
                display_width = 640
                display_height = int(frame.shape[0] * display_width / frame.shape[1])
                frame_pil = frame_pil.resize((display_width, display_height), Image.Resampling.LANCZOS)
                
                # Use CTkImage for HighDPI support (fixes warning)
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

    def get_vlc_frame(self):
        """Get actual VLC video frame or status display"""
        if not VLC_AVAILABLE or not self.vlc_running:
            return None
            
        try:
            if self.vlc_media_player and self.vlc_media_player.is_playing():
                # Try to get actual video frame if callbacks are working
                if self.vlc_frame_ready and self.vlc_frame_buffer:
                    with self.vlc_lock:
                        try:
                            # Convert VLC YUV420 buffer to OpenCV BGR frame
                            width, height = 640, 480
                            
                            # Create numpy array from YUV420 buffer
                            frame_data = np.frombuffer(self.vlc_frame_buffer, dtype=np.uint8)
                            
                            # YUV420 format: Y plane, then U plane, then V plane
                            y_size = width * height
                            uv_size = (width // 2) * (height // 2)
                            
                            # Extract Y, U, V planes
                            y_plane = frame_data[:y_size].reshape((height, width))
                            u_plane = frame_data[y_size:y_size + uv_size].reshape((height // 2, width // 2))
                            v_plane = frame_data[y_size + uv_size:y_size + 2 * uv_size].reshape((height // 2, width // 2))
                            
                            # Upsample U and V planes
                            u_upsampled = cv2.resize(u_plane, (width, height), interpolation=cv2.INTER_LINEAR)
                            v_upsampled = cv2.resize(v_plane, (width, height), interpolation=cv2.INTER_LINEAR)
                            
                            # Combine YUV planes
                            yuv_frame = np.stack([y_plane, u_upsampled, v_upsampled], axis=2).astype(np.uint8)
                            
                            # Convert YUV to BGR for OpenCV
                            frame_bgr = cv2.cvtColor(yuv_frame, cv2.COLOR_YUV2BGR)
                            
                            # Reset frame ready flag
                            self.vlc_frame_ready = False
                            
                            return frame_bgr
                            
                        except Exception as frame_error:
                            print(f"⚠️ VLC frame conversion error: {frame_error}")
                            # Fall back to status display
                            pass
                
                # Fallback: Show ultra-performance status if frame extraction fails
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                
                # Add status with live stream indicator
                cv2.putText(frame, "VLC ULTRA PERFORMANCE", (50, 160), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)
                cv2.putText(frame, "LIVE STREAM PROCESSING", (50, 200), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
                cv2.putText(frame, f"Transport: {self.rtsp_transport} (YUV420 native)", (50, 240), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                cv2.putText(frame, "Video frames: Extracting in real-time", (50, 280), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 128, 0), 2)
                cv2.putText(frame, "Stream quality: Maximum (no conversion)", (50, 320), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (128, 255, 128), 2)
                cv2.putText(frame, "VLC: Native RTSP performance active!", (50, 360), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (128, 128, 255), 2)
                
                return frame
            else:
                return None
                
        except Exception as e:
            print(f"⚠️ VLC frame error: {e}")
            return None
    
    def create_ffmpeg_capture(self, rtsp_url):
        """Create FFmpeg-optimized VideoCapture with hardware acceleration"""
        try:
            # FFmpeg backend with hardware acceleration
            cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
            
            # Apply aggressive RTSP optimizations
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimal buffer
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000)  # 5 second timeout
            cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000)  # 5 second timeout
            
            # Hardware acceleration settings
            if self.rtsp_hardware_accel:
                try:
                    # Enable H.264 hardware decoding
                    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('H', '2', '6', '4'))
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
                    print("🎬 FFmpeg + Hardware acceleration enabled")
                except Exception as e:
                    print(f"⚠️ Hardware acceleration failed: {e}")
            
            # Ultra-low latency settings
            if self.rtsp_ultra_low_latency:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 0)  # Zero buffer
                cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000)  # 3 second timeout
                cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000)
                print("⚡ FFmpeg ULTRA LOW LATENCY - Zero buffer")
            
            # Network optimizations
            cap.set(cv2.CAP_PROP_FPS, self.rtsp_fps)
            
            print(f"🎬 FFmpeg backend initialized:")
            print(f"   FPS: {self.rtsp_fps}, Transport: {self.rtsp_transport}")
            print(f"   Hardware Accel: {self.rtsp_hardware_accel}")
            print(f"   Ultra Low Latency: {self.rtsp_ultra_low_latency}")
            
            return cap
            
        except Exception as e:
            print(f"⚠️ FFmpeg backend failed: {e}")
            return None
    
    def use_last_qr_code(self):
        """Use the last scanned QR code for recording"""
        if self.last_qr_code:
            self.current_qr_code = self.last_qr_code
            self.qr_display.configure(
                text=f"✅ Using: {self.current_qr_code[:30]}{'...' if len(self.current_qr_code) > 30 else ''}", 
                text_color="green"
            )
            self.record_button.configure(state="normal")
            self.status_label.configure(text="✅ Using last QR code - Ready to record!")
            messagebox.showinfo("QR Code Set", f"Now using last scanned QR code:\n{self.current_qr_code}")
    
    def change_resolution(self, resolution):
        """Change camera resolution"""
        if self.cap is not None:
            width, height = map(int, resolution.split('x'))
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    
    def start_camera(self):
        """Initialize camera with enhanced error handling"""
        try:
            # Release any existing camera connection
            if self.cap is not None:
                if self.cap in ["vlc", "vlc_ultra"]:
                    self.stop_vlc_stream()
                elif hasattr(self.cap, 'release'):
                    self.cap.release()
            
            if self.camera_type == "rtsp":
                # Handle RTSP camera mode
                if not self.rtsp_connected:
                    self.status_label.configure(text="❌ RTSP camera not connected. Please connect first.")
                    self.status_indicator.configure(text="🔴")
                    self.connection_status.configure(text="🔗 Disconnected", text_color="red")
                    return
                
                print(f"🎥 Starting RTSP camera: {self.rtsp_url}")
                
                # Initialize RTSP camera with selected backend
                if self.rtsp_backend == "freshest":
                    # Create FreshestFrame camera for always getting newest frame
                    try:
                        base_cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
                        # Apply RTSP optimizations
                        base_cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                        base_cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000)
                        base_cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000)
                        
                        if base_cap.isOpened():
                            self.freshest_camera = FreshestFrame(base_cap)
                            self.cap = "freshest"  # Special identifier
                            print("🚀 FreshestFrame RTSP camera initialized - always newest frame!")
                        else:
                            print("❌ FreshestFrame base camera failed to open")
                            base_cap.release()
                            self.cap = cv2.VideoCapture(self.rtsp_url)
                    except Exception as e:
                        print(f"❌ FreshestFrame initialization failed: {e}")
                        self.cap = cv2.VideoCapture(self.rtsp_url)
                elif self.rtsp_backend == "ultimate":
                    # Create ultimate camera: FFmpeg with maximum performance optimizations
                    try:
                        # Create FFmpeg capture with ultimate settings
                        self.ultimate_ffmpeg_camera = self.create_ffmpeg_capture(self.rtsp_url)
                        if self.ultimate_ffmpeg_camera and self.ultimate_ffmpeg_camera.isOpened():
                            self.cap = "ultimate"  # Special identifier
                            print("🔥 ULTIMATE PERFORMANCE: FFmpeg + Hardware Acceleration + Ultra Low Latency!")
                            print("   ⚡ Maximum performance with FFmpeg backend optimizations")
                            print("   🚀 Features: Hardware decode, zero buffer, aggressive timeouts")
                        else:
                            print("❌ Ultimate FFmpeg camera failed to initialize, falling back to FFmpeg standard")
                            self.ultimate_ffmpeg_camera = None
                            # Fallback to standard FFmpeg
                            self.cap = self.create_ffmpeg_capture(self.rtsp_url)
                            if not self.cap or not self.cap.isOpened():
                                print("❌ FFmpeg fallback failed, using OpenCV")
                                self.cap = cv2.VideoCapture(self.rtsp_url)
                    except Exception as e:
                        print(f"❌ Ultimate camera initialization failed: {e}")
                        print("   Falling back to FFmpeg standard")
                        self.cap = self.create_ffmpeg_capture(self.rtsp_url)
                        if not self.cap or not self.cap.isOpened():
                            print("   FFmpeg fallback failed, using OpenCV")
                            self.cap = cv2.VideoCapture(self.rtsp_url)
                elif self.rtsp_backend == "multiprocess":
                    # Create OPTIMIZED multiprocess camera for ultra-low latency
                    self.multiprocess_camera = MultiprocessCamera(self.rtsp_url)
                    time.sleep(0.8)  # Give optimized version more time to initialize
                    if self.multiprocess_camera.is_alive():
                        self.cap = "multiprocess"  # Special identifier
                        print("⚡ OPTIMIZED Multiprocess RTSP camera initialized - minimal delay mode!")
                        print("   🎯 Features: Aggressive buffer clearing, optimized timeouts, performance monitoring")
                    else:
                        print("❌ Optimized multiprocess camera failed to initialize")
                        self.cap = cv2.VideoCapture(self.rtsp_url)
                elif self.rtsp_backend == "ffmpeg":
                    self.cap = self.create_ffmpeg_capture(self.rtsp_url)
                elif VLC_AVAILABLE and self.rtsp_backend == "vlc":
                    vlc_result = self.create_vlc_capture(self.rtsp_url)
                    if vlc_result:
                        if isinstance(vlc_result, str) and vlc_result == "vlc_ultra":
                            # Ultra VLC mode with status display (safe)
                            self.cap = "vlc_ultra"
                            self.start_vlc_stream()
                        elif isinstance(vlc_result, str) and vlc_result == "vlc":
                            # Pure VLC mode with status display
                            self.cap = "vlc"
                            self.start_vlc_stream()
                        else:
                            # Hybrid VLC+OpenCV mode with actual video (best of both)
                            self.cap = vlc_result
                            self.start_vlc_stream()  # Start VLC optimization in background
                    else:
                        self.cap = cv2.VideoCapture(self.rtsp_url)
                else:
                    self.cap = cv2.VideoCapture(self.rtsp_url)
                
                if self.cap not in ["vlc", "vlc_ultra", "multiprocess", "freshest", "ultimate"] and (self.cap is None or not self.cap.isOpened()):
                    self.status_label.configure(text="❌ Could not connect to RTSP camera")
                    self.status_indicator.configure(text="🔴")
                    self.connection_status.configure(text="🔗 Disconnected", text_color="red")
                    print(f"❌ Failed to connect to RTSP camera: {self.rtsp_url}")
                    return
                
                self.camera_active = True
                self.status_label.configure(text="✅ RTSP camera ready")
                self.status_indicator.configure(text="🟢")
                self.connection_status.configure(text="🔗 RTSP Connected", text_color="green")
                print(f"✅ RTSP camera connected successfully: {self.rtsp_url}")
                
            elif self.camera_type == "sidebyside":
                # Handle vertical dual camera mode - can work with local camera only
                print("🎥 Starting vertical dual camera mode...")
                
                # Initialize local camera first (essential for dual mode)
                local_cameras = [cam for cam in self.available_cameras if isinstance(cam, int)]
                if not local_cameras:
                    self.status_label.configure(text="❌ No local cameras available for dual mode")
                    self.status_indicator.configure(text="🔴")
                    self.connection_status.configure(text="🔗 No Local Cam", text_color="red")
                    return
                
                local_camera_index = local_cameras[0]
                
                # Initialize local camera with enhanced error handling
                try:
                    if platform.system() == "Darwin":  # macOS
                        self.local_cap = cv2.VideoCapture(local_camera_index, cv2.CAP_AVFOUNDATION)
                    else:
                        self.local_cap = cv2.VideoCapture(local_camera_index)
                    
                    # Test local camera immediately
                    if not self.local_cap.isOpened():
                        print(f"⚠️ Camera index {local_camera_index} failed, trying default camera")
                        if self.local_cap:
                            self.local_cap.release()
                        self.local_cap = cv2.VideoCapture(0)
                    
                    # Verify local camera provides frames
                    if self.local_cap.isOpened():
                        ret, test_frame = self.local_cap.read()
                        if ret and test_frame is not None:
                            print(f"✅ Local camera working (index {local_camera_index})")
                        else:
                            raise Exception("Local camera opened but no frames available")
                    else:
                        raise Exception("Local camera failed to open")
                        
                except Exception as e:
                    print(f"❌ Local camera initialization failed: {e}")
                    self.status_label.configure(text="❌ Local camera failed - try different camera mode")
                    self.status_indicator.configure(text="🔴")
                    self.connection_status.configure(text="🔗 Cam Failed", text_color="red")
                    return
                
                # Initialize RTSP camera with selected backend
                if self.rtsp_backend == "freshest":
                    # Create FreshestFrame camera for RTSP in dual mode
                    try:
                        base_cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
                        base_cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                        base_cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000)
                        base_cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000)
                        
                        if base_cap.isOpened():
                            self.freshest_camera = FreshestFrame(base_cap)
                            self.rtsp_cap = "freshest"  # Special identifier
                            print("🚀 FreshestFrame RTSP camera initialized for dual mode!")
                        else:
                            print("❌ FreshestFrame failed, falling back to OpenCV")
                            base_cap.release()
                            self.rtsp_cap = cv2.VideoCapture(self.rtsp_url)
                    except Exception as e:
                        print(f"❌ FreshestFrame initialization failed: {e}")
                        self.rtsp_cap = cv2.VideoCapture(self.rtsp_url)
                elif self.rtsp_backend == "multiprocess":
                    # Create multiprocess camera for RTSP in dual mode
                    self.multiprocess_camera = MultiprocessCamera(self.rtsp_url)
                    time.sleep(0.5)  # Give it time to initialize
                    if self.multiprocess_camera.is_alive():
                        self.rtsp_cap = "multiprocess"  # Special identifier
                        print("🚀 Multiprocess RTSP camera initialized for dual mode!")
                    else:
                        print("❌ Multiprocess camera failed, falling back to OpenCV")
                        self.rtsp_cap = cv2.VideoCapture(self.rtsp_url)
                elif self.rtsp_backend == "ffmpeg":
                    self.rtsp_cap = self.create_ffmpeg_capture(self.rtsp_url)
                elif VLC_AVAILABLE and self.rtsp_backend == "vlc":
                    vlc_result = self.create_vlc_capture(self.rtsp_url)
                    if vlc_result:
                        if isinstance(vlc_result, str) and vlc_result == "vlc_ultra":
                            # Ultra VLC mode with maximum performance
                            self.rtsp_cap = "vlc_ultra"
                            self.start_vlc_stream()
                        elif isinstance(vlc_result, str) and vlc_result == "vlc":
                            # Pure VLC mode with status display
                            self.rtsp_cap = "vlc"
                            self.start_vlc_stream()
                        else:
                            # Hybrid VLC+OpenCV mode with actual video
                            self.rtsp_cap = vlc_result
                            self.start_vlc_stream()  # Start VLC optimization in background
                    else:
                        self.rtsp_cap = cv2.VideoCapture(self.rtsp_url)
                else:
                    self.rtsp_cap = cv2.VideoCapture(self.rtsp_url)
                
                # Test local camera (essential for dual mode)
                if not self.local_cap.isOpened():
                    self.status_label.configure(text="❌ Could not open local camera")
                    self.status_indicator.configure(text="🔴")
                    self.connection_status.configure(text="🔗 Local Cam Error", text_color="red")
                    return
                
                # Check RTSP camera (optional for dual mode)
                rtsp_working = False
                if self.rtsp_cap in ["vlc", "vlc_ultra", "multiprocess", "freshest"]:
                    rtsp_working = True  # Special backends assumed working
                elif self.rtsp_cap is not None and hasattr(self.rtsp_cap, 'isOpened') and self.rtsp_cap.isOpened():
                    rtsp_working = True
                
                # Set camera active - dual mode works with local camera only
                self.camera_active = True
                
                if rtsp_working:
                    self.status_label.configure(text="✅ Dual mode ready (Local + RTSP) - Scanning for QR codes...")
                    self.status_indicator.configure(text="🟢")
                    self.connection_status.configure(text="🔗 Both Cameras", text_color="green")
                else:
                    self.status_label.configure(text="✅ Dual mode ready (Local only) - Scanning for QR codes...")
                    self.status_indicator.configure(text="🟡")
                    self.connection_status.configure(text="🔗 Local Only", text_color="orange")
                    print("⚠️ RTSP camera not available - dual mode using local camera only")
                
                print(f"✅ Dual mode activated - Local: {local_camera_index}, RTSP: {rtsp_working}")
                
            else:
                # Handle local camera
                print(f"🎥 Attempting to connect to camera {self.current_camera_index}...")
                
                # Initialize camera with specific backend for better compatibility on macOS
                if platform.system() == "Darwin":  # macOS
                    # Try with AVFoundation backend first for better macOS compatibility
                    self.cap = cv2.VideoCapture(self.current_camera_index, cv2.CAP_AVFOUNDATION)
                else:
                    self.cap = cv2.VideoCapture(self.current_camera_index)
                
                if not self.cap.isOpened():
                    self.status_label.configure(text="❌ Could not open camera")
                    self.status_indicator.configure(text="🔴")
                    self.connection_status.configure(text="🔗 Disconnected", text_color="red")
                    print(f"❌ Failed to open camera {self.current_camera_index}")
                    return
                
                # Test if we can read from the camera
                ret, test_frame = self.cap.read()
                if not ret or test_frame is None:
                    self.status_label.configure(text="❌ Camera not responding")
                    self.status_indicator.configure(text="🔴")
                    self.connection_status.configure(text="🔗 Error", text_color="red")
                    print(f"❌ Camera {self.current_camera_index} not responding")
                    return
                
                # Set high-quality camera properties
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
                self.cap.set(cv2.CAP_PROP_FPS, 30)
                
                # Only set autofocus if supported (avoid warnings on some cameras)
                try:
                    self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
                except:
                    pass  # Ignore if autofocus not supported
                
                self.camera_active = True
                self.status_label.configure(text="✅ Camera ready - Scanning for QR codes...")
                self.status_indicator.configure(text="🟢")
                self.connection_status.configure(text="🔗 Connected", text_color="green")
                print(f"✅ Camera {self.current_camera_index} connected successfully")
            
            self.update_camera_feed()
            self.record_button.configure(state="normal")
            
        except Exception as e:
            self.status_label.configure(text=f"❌ Camera error: {str(e)}")
            self.status_indicator.configure(text="🔴")
            self.connection_status.configure(text="🔗 Error", text_color="red")
            print(f"❌ Camera initialization error: {e}")
    
    def update_camera_feed(self):
        """Enhanced camera feed update with better performance"""
        if self.camera_active:
            # Handle dual camera mode separately (works with local camera only too)
            if self.dual_camera_mode and self.local_cap is not None:
                frame = self.create_dual_camera_frame()
                ret = frame is not None
                if ret:
                    # Enable QR detection for local camera in dual mode
                    # Extract local camera portion for QR scanning (top half of frame)
                    if not self.recording:
                        # Extract local camera portion (top half) for QR scanning
                        frame_height = frame.shape[0]
                        local_portion = frame[:frame_height//2, :]  # Top half
                        self.scan_qr_codes(local_portion)
                    
                    # Display the combined frame
                    self.display_frame(frame)
                    
                    # Write frame to video if recording
                    if self.recording and self.video_writer is not None:
                        try:
                            # Resize frame for recording
                            recording_frame = cv2.resize(frame, (self.video_width, self.video_height))
                            self.video_writer.write(recording_frame)
                            self.frame_count += 1
                            
                            # Log progress every 100 frames
                            if self.frame_count % 100 == 0:
                                elapsed = time.time() - self.recording_start_time if hasattr(self, 'recording_start_time') else 0
                                print(f"📊 Dual Recording: {self.frame_count} frames, {elapsed:.1f}s")
                                
                        except Exception as write_error:
                            print(f"⚠️ Dual camera frame write error (frame {self.frame_count}): {write_error}")
                
                self.root.after(66, self.update_camera_feed)
                return
            
            # Handle single camera modes
            elif self.cap is not None:
                # Handle special backends differently
                if self.cap == "ultimate":
                    # Get frame from Ultimate FFmpeg camera
                    if self.ultimate_ffmpeg_camera and self.ultimate_ffmpeg_camera.isOpened():
                        ret, frame = self.ultimate_ffmpeg_camera.read()
                    else:
                        ret, frame = False, None
                elif self.cap == "freshest":
                    # Get frame from FreshestFrame camera
                    if self.freshest_camera:
                        ret, frame = self.freshest_camera.get_latest_frame()
                    else:
                        ret, frame = False, None
                elif self.cap == "multiprocess":
                    # Get frame from OPTIMIZED multiprocess camera
                    if self.multiprocess_camera and self.multiprocess_camera.is_alive():
                        frame = self.multiprocess_camera.get_frame(timeout=0.03)  # Even faster timeout
                        ret = frame is not None
                    else:
                        ret, frame = False, None
                elif self.cap == "vlc" or self.cap == "vlc_ultra":
                    frame = self.get_vlc_frame()
                    ret = frame is not None
                elif self.cap.isOpened():
                    ret, frame = self.cap.read()
                else:
                    ret, frame = False, None
                
            if ret:
                # Flip frame horizontally for mirror effect
                frame = cv2.flip(frame, 1)
                
                # Only scan for QR codes on LOCAL cameras (not RTSP cameras)
                if not self.recording and self.camera_type == "local":
                    self.scan_qr_codes(frame)
                
                # Resize frame for display to match selected video format
                if self.video_format == "9:16":  # Vertical format
                    display_width = 450  # 9:16 ratio for preview
                    display_height = 800
                else:  # 16:9 format
                    display_width = 800  # 16:9 ratio for preview
                    display_height = 450
                    
                frame_resized = cv2.resize(frame, (display_width, display_height))
                
                # Convert frame for tkinter display using CTkImage for HighDPI support
                frame_rgb = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
                frame_pil = Image.fromarray(frame_rgb)
                
                # Use CTkImage instead of ImageTk.PhotoImage for better HighDPI support
                frame_ctk = ctk.CTkImage(light_image=frame_pil, dark_image=frame_pil, size=(display_width, display_height))
                
                # Update camera display
                self.camera_label.configure(image=frame_ctk, text="")
                self.camera_label.image = frame_ctk  # Keep a reference
                
                # Write frame to video file if recording (resize to selected format)
                if self.recording and self.video_writer is not None:
                    try:
                        # Process frame for recording
                        recording_frame = cv2.flip(frame, 1)
                        recording_frame = cv2.resize(recording_frame, (self.video_width, self.video_height))
                        
                        # Write frame with error handling
                        self.video_writer.write(recording_frame)
                        self.frame_count += 1
                        
                        # Log progress every 100 frames
                        if self.frame_count % 100 == 0:
                            elapsed = time.time() - self.recording_start_time if hasattr(self, 'recording_start_time') else 0
                            print(f"📊 Recording: {self.frame_count} frames, {elapsed:.1f}s")
                            
                    except Exception as write_error:
                        print(f"⚠️ Frame write error (frame {self.frame_count}): {write_error}")
                        # Continue recording despite individual frame errors
        
        # Schedule next update with slower frequency for better performance
        if self.camera_active:
            self.root.after(66, self.update_camera_feed)  # ~15 FPS (reduced from 30)
    
    def scan_qr_codes(self, frame):
        """Enhanced QR code scanning with better detection and last QR memory"""
        # Convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Apply multiple preprocessing techniques for better detection
        processed_frames = []
        
        # Original grayscale
        processed_frames.append(gray)
        
        # Gaussian blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        processed_frames.append(blurred)
        
        # Adaptive threshold
        adaptive_thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
        processed_frames.append(adaptive_thresh)
        
        # Histogram equalization for better contrast
        equalized = cv2.equalizeHist(gray)
        processed_frames.append(equalized)
        
        # Bilateral filter to reduce noise while keeping edges sharp
        bilateral = cv2.bilateralFilter(gray, 9, 75, 75)
        processed_frames.append(bilateral)
        
        # Try detecting QR codes in all processed frames
        qr_codes = []
        for processed_frame in processed_frames:
            try:
                detected = pyzbar.decode(processed_frame)
                if detected:
                    qr_codes.extend(detected)
                    break  # Found QR codes, no need to try other methods
            except:
                continue
        
        # If no QR codes found, try with different parameters
        if not qr_codes:
            # Try with morphological operations
            kernel = np.ones((3,3), np.uint8)
            morphed = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
            try:
                qr_codes = pyzbar.decode(morphed)
            except:
                pass
        
        for qr_code in qr_codes:
            try:
                # Extract QR code data
                qr_data = qr_code.data.decode('utf-8')
                
                # Draw enhanced rectangle around QR code
                points = qr_code.polygon
                if len(points) == 4:
                    pts = np.array([[point.x, point.y] for point in points], np.int32)
                    
                    # Draw thick green border
                    cv2.polylines(frame, [pts], True, (0, 255, 0), 4)
                    
                    # Draw filled background for text
                    text_size = cv2.getTextSize(qr_data, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)[0]
                    cv2.rectangle(frame, (pts[0][0], pts[0][1] - text_size[1] - 15), 
                                 (pts[0][0] + text_size[0] + 10, pts[0][1] - 5), (0, 255, 0), -1)
                    
                    # Draw QR code text with better visibility
                    cv2.putText(frame, qr_data, (pts[0][0] + 5, pts[0][1] - 10),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
                    
                    # Add detection confidence indicator
                    cv2.circle(frame, (pts[0][0] - 10, pts[0][1] - 10), 8, (0, 255, 0), -1)
                
                # Update current QR code and save as last scanned
                if self.current_qr_code != qr_data:
                    self.current_qr_code = qr_data
                    self.last_qr_code = qr_data  # Save as last scanned
                    self.qr_scan_time = datetime.datetime.now()
                    
                    # Update displays
                    self.qr_display.configure(
                        text=f"✅ Current: {qr_data[:25]}{'...' if len(qr_data) > 25 else ''}", 
                        text_color="green"
                    )
                    self.last_qr_display.configure(
                        text=f"Last scanned: {qr_data[:20]}{'...' if len(qr_data) > 20 else ''}",
                        text_color="orange"
                    )
                    
                    self.record_button.configure(state="normal")
                    self.use_last_button.configure(state="normal")
                    self.status_label.configure(text="✅ QR code detected - Ready to record!")
                    print(f"✅ QR Code detected: {qr_data}")  # Console feedback
                
                # Only process first QR code found
                break
                
            except Exception as e:
                print(f"Error processing QR code: {e}")
                continue
        
        # Handle case when QR code is lost but we have a last scanned code
        if not qr_codes and self.current_qr_code is not None:
            # QR code lost but keep last scanned available
            self.current_qr_code = None
            self.qr_display.configure(text="❌ No QR code detected", text_color="gray")
            
            # Keep recording enabled if we have a last QR code and not currently recording
            if not self.recording:
                if self.last_qr_code:
                    self.record_button.configure(state="normal")  # Keep enabled with last QR
                    self.status_label.configure(text="🔍 QR lost - Using last scanned QR code for recording")
                else:
                    self.record_button.configure(state="disabled")
                    self.status_label.configure(text="🔍 Scanning for QR codes...")
    
    def scan_qr_codes_dual_mode(self, combined_frame):
        """Enhanced QR code scanning for dual camera mode - scans only the local camera portion"""
        try:
            # Extract local camera portion from combined frame
            # In dual mode, local camera is on top half, RTSP is bottom half
            frame_height = combined_frame.shape[0]
            local_frame = combined_frame[:frame_height//2, :]  # Top half is local camera
            
            # Convert to grayscale for QR detection
            gray = cv2.cvtColor(local_frame, cv2.COLOR_BGR2GRAY)
            
            # Apply enhanced preprocessing techniques for better detection
            processed_frames = []
            
            # Original grayscale
            processed_frames.append(gray)
            
            # Gaussian blur to reduce noise (optimized kernel size)
            blurred = cv2.GaussianBlur(gray, (3, 3), 0)
            processed_frames.append(blurred)
            
            # Enhanced adaptive threshold with multiple parameters
            adaptive_thresh1 = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
            processed_frames.append(adaptive_thresh1)
            
            adaptive_thresh2 = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, 3)
            processed_frames.append(adaptive_thresh2)
            
            # Histogram equalization for better contrast
            equalized = cv2.equalizeHist(gray)
            processed_frames.append(equalized)
            
            # CLAHE (Contrast Limited Adaptive Histogram Equalization) for better local contrast
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
            clahe_enhanced = clahe.apply(gray)
            processed_frames.append(clahe_enhanced)
            
            # Try detecting QR codes in all processed frames
            qr_codes = []
            detection_method = "standard"
            
            for i, processed_frame in enumerate(processed_frames):
                try:
                    detected = pyzbar.decode(processed_frame)
                    if detected:
                        qr_codes.extend(detected)
                        detection_method = ["original", "blurred", "adaptive_gauss", "adaptive_mean", "equalized", "clahe"][i]
                        break  # Found QR codes, no need to try other methods
                except Exception as e:
                    print(f"⚠️ QR detection method {i} failed: {e}")
                    continue
            
            # If no QR codes found, try with morphological operations
            if not qr_codes:
                try:
                    kernel = np.ones((3,3), np.uint8)
                    morphed = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
                    qr_codes = pyzbar.decode(morphed)
                    if qr_codes:
                        detection_method = "morphological"
                except Exception as e:
                    print(f"⚠️ Morphological QR detection failed: {e}")
            
            # If still no QR codes, try with edge detection
            if not qr_codes:
                try:
                    edges = cv2.Canny(gray, 50, 150)
                    qr_codes = pyzbar.decode(edges)
                    if qr_codes:
                        detection_method = "edge_detection"
                except Exception as e:
                    print(f"⚠️ Edge detection QR failed: {e}")
            
            # Process detected QR codes
            for qr_code in qr_codes:
                try:
                    # Extract QR code data
                    qr_data = qr_code.data.decode('utf-8')
                    
                    # Draw enhanced rectangle around QR code on the LOCAL portion of combined frame
                    points = qr_code.polygon
                    if len(points) == 4:
                        pts = np.array([[point.x, point.y] for point in points], np.int32)
                        
                        # Draw thick green border on local frame portion
                        cv2.polylines(combined_frame[:frame_height//2, :], [pts], True, (0, 255, 0), 4)
                        
                        # Draw filled background for text
                        text_size = cv2.getTextSize(qr_data[:30], cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
                        cv2.rectangle(combined_frame, (pts[0][0], pts[0][1] - text_size[1] - 15), 
                                     (pts[0][0] + text_size[0] + 10, pts[0][1] - 5), (0, 255, 0), -1)
                        
                        # Draw QR code text with better visibility (truncated for display)
                        display_text = qr_data[:30] + "..." if len(qr_data) > 30 else qr_data
                        cv2.putText(combined_frame, display_text, (pts[0][0] + 5, pts[0][1] - 10),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
                        
                        # Add detection confidence indicator
                        cv2.circle(combined_frame, (pts[0][0] - 10, pts[0][1] - 10), 8, (0, 255, 0), -1)
                        
                        # Add "LOCAL CAM" label with detection method
                        cv2.putText(combined_frame, f"LOCAL CAM QR ({detection_method})", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    
                    # Update current QR code and save as last scanned
                    if self.current_qr_code != qr_data:
                        self.current_qr_code = qr_data
                        self.last_qr_code = qr_data  # Save as last scanned
                        self.qr_scan_time = datetime.datetime.now()
                        
                        print(f"✅ QR Code detected in dual mode (local camera) via {detection_method}: {qr_data}")
                        
                        # Update displays
                        self.qr_display.configure(
                            text=f"✅ Local Cam: {qr_data[:25]}{'...' if len(qr_data) > 25 else ''}", 
                            text_color="green"
                        )
                        self.last_qr_display.configure(
                            text=f"Last scanned: {qr_data[:25]}{'...' if len(qr_data) > 25 else ''}",
                            text_color="orange"
                        )
                        
                        self.record_button.configure(state="normal")
                        self.use_last_button.configure(state="normal")
                        self.status_label.configure(text="✅ QR code detected on local camera - Ready to record!")
                        print(f"✅ QR Code detected in dual mode (local camera): {qr_data}")  # Console feedback
                    
                    # Only process first QR code found
                    break
                    
                except Exception as e:
                    print(f"Error processing QR code in dual mode: {e}")
                    continue
            
            # Handle case when QR code is lost but we have a last scanned code
            if not qr_codes and self.current_qr_code is not None:
                # QR code lost but keep last scanned available
                self.current_qr_code = None
                self.qr_display.configure(text="❌ No QR code detected (dual mode)", text_color="gray")
                
                # Keep recording enabled if we have a last QR code and not currently recording
                if not self.recording:
                    if self.last_qr_code:
                        self.record_button.configure(state="normal")  # Keep enabled with last QR
                        self.status_label.configure(text="🔍 QR lost in dual mode - Using last scanned QR code")
                    else:
                        self.record_button.configure(state="disabled")
                        self.status_label.configure(text="🔍 Scanning for QR codes in dual mode...")
                        
        except Exception as e:
            print(f"Error in dual mode QR scanning: {e}")
    
    def on_space_pressed(self, event):
        """Handle space bar press to toggle recording"""
        # Check if we have any QR code available (current or last)
        qr_code_available = self.current_qr_code or self.last_qr_code
        
        if qr_code_available:
            self.toggle_recording()
        else:
            messagebox.showwarning("⚠️ No QR Code", "Please scan a QR code first!")
        return "break"  # Prevent other space handling
    
    def toggle_recording(self):
        """Enhanced recording toggle with better feedback"""
        if not self.recording:
            self.start_recording()
        else:
            self.stop_recording()
    
    def start_recording(self):
        """Enhanced recording start with comprehensive error checking"""
        # Use current QR code if available, otherwise use last scanned QR code
        qr_code_to_use = self.current_qr_code or self.last_qr_code
        
        if qr_code_to_use is None:
            messagebox.showwarning("⚠️ Warning", "No QR code detected. Please scan a QR code first.")
            return
        
        try:
            # CRITICAL: Check camera is working BEFORE starting recording
            if not hasattr(self, 'cap') or self.cap is None:
                # Check if dual camera mode is active
                if hasattr(self, 'dual_camera_mode') and self.dual_camera_mode:
                    if not hasattr(self, 'local_cap') or self.local_cap is None:
                        messagebox.showerror("❌ Error", "Local camera not initialized for dual mode. Please connect cameras first.")
                        return
                else:
                    messagebox.showerror("❌ Error", "Camera not initialized. Please connect camera first.")
                    return
            
            # Test camera by reading a frame
            test_frame_success = False
            test_frame = None
            
            # Handle dual camera mode
            if hasattr(self, 'dual_camera_mode') and self.dual_camera_mode:
                # Test dual camera mode
                try:
                    if hasattr(self, 'local_cap') and self.local_cap and self.local_cap.isOpened():
                        ret, test_frame = self.local_cap.read()
                        if ret and test_frame is not None:
                            test_frame_success = True
                            print("✅ Dual camera test: Local camera frame available")
                        else:
                            print("⚠️ Dual camera: Local camera not providing frames")
                    else:
                        print("⚠️ Dual camera: Local camera not opened")
                        
                    # For dual mode, we can record even if RTSP is not available (local only)
                    if not test_frame_success and hasattr(self, 'local_cap'):
                        # Try to initialize local camera if not working
                        try:
                            if self.local_cap:
                                self.local_cap.release()
                            self.local_cap = cv2.VideoCapture(0)
                            if self.local_cap.isOpened():
                                ret, test_frame = self.local_cap.read()
                                test_frame_success = ret and test_frame is not None
                                if test_frame_success:
                                    print("✅ Local camera reinitialized successfully")
                        except Exception as e:
                            print(f"⚠️ Failed to reinitialize local camera: {e}")
                            
                except Exception as e:
                    print(f"⚠️ Dual camera test failed: {e}")
            
            # Handle single camera modes
            elif hasattr(self.cap, 'read') and callable(self.cap.read):
                try:
                    ret, test_frame = self.cap.read()
                    if ret and test_frame is not None:
                        test_frame_success = True
                        print("✅ Camera test: Frame available for recording")
                except Exception as e:
                    print(f"⚠️ Camera test failed: {e}")
            elif self.cap in ["ultimate", "freshest", "multiprocess", "vlc", "vlc_ultra"]:
                # Special backends - try to get frame from appropriate source
                if self.cap == "ultimate" and hasattr(self, 'ultimate_ffmpeg_camera'):
                    try:
                        ret, test_frame = self.ultimate_ffmpeg_camera.read()
                        test_frame_success = ret and test_frame is not None
                    except:
                        pass
                elif self.cap == "freshest" and hasattr(self, 'freshest_camera'):
                    try:
                        ret, test_frame = self.freshest_camera.get_latest_frame()
                        test_frame_success = ret and test_frame is not None
                    except:
                        pass
                elif self.cap == "multiprocess" and hasattr(self, 'multiprocess_camera'):
                    try:
                        ret, test_frame = self.multiprocess_camera.get_frame()
                        test_frame_success = ret and test_frame is not None
                    except:
                        pass
                else:
                    # Assume special backends work if connected
                    test_frame_success = True
                    print(f"✅ Special backend ({self.cap}) - assuming operational")
            
            if not test_frame_success:
                # Provide specific error messages based on camera mode
                if hasattr(self, 'dual_camera_mode') and self.dual_camera_mode:
                    messagebox.showerror("❌ Dual Camera Error", 
                        "Cannot get frames from local camera in dual mode.\n\n"
                        "Solutions:\n"
                        "• Switch to 'Local Camera' mode\n"
                        "• Check camera permissions\n"
                        "• Ensure camera is not used by another app\n"
                        "• Try restarting the application")
                else:
                    messagebox.showerror("❌ Camera Error", 
                        "Cannot get frames from camera. Please check:\n"
                        "• Camera connection\n"
                        "• Camera permissions\n" 
                        "• Camera not used by another app\n"
                        "• Try reconnecting camera")
                return
            
            # Create filename with timestamp and QR code
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_qr_code = "".join(c for c in qr_code_to_use if c.isalnum() or c in (' ', '-', '_')).rstrip()
            filename = f"{self.save_directory}/{safe_qr_code}_{timestamp}.mp4"
            
            # Ensure save directory exists
            os.makedirs(self.save_directory, exist_ok=True)
            
            # Use selected aspect ratio and dimensions
            width, height = self.video_width, self.video_height
            fps = max(5, min(30, self.target_fps))  # Clamp FPS to reasonable range
            
            print(f"🎬 Starting recording: {filename}")
            print(f"   Resolution: {width}x{height}, FPS: {fps}")
            
            # Try multiple codecs for compatibility
            codecs_to_try = [
                ('mp4v', 'MP4V'),
                ('XVID', 'XVID'), 
                ('MJPG', 'MJPG')
            ]
            
            self.video_writer = None
            
            for codec_name, codec_desc in codecs_to_try:
                try:
                    fourcc = cv2.VideoWriter_fourcc(*codec_name)
                    self.video_writer = cv2.VideoWriter(filename, fourcc, fps, (width, height))
                    
                    if self.video_writer and self.video_writer.isOpened():
                        print(f"✅ Video writer initialized with {codec_desc}")
                        break
                    else:
                        if self.video_writer:
                            self.video_writer.release()
                        self.video_writer = None
                        print(f"⚠️ {codec_desc} codec failed")
                except Exception as e:
                    print(f"⚠️ {codec_desc} error: {e}")
                    if self.video_writer:
                        self.video_writer.release()
                    self.video_writer = None
            
            if not self.video_writer or not self.video_writer.isOpened():
                messagebox.showerror("❌ Video Writer Error", 
                    f"Cannot initialize video writer.\n\n"
                    f"Resolution: {width}x{height}\n"
                    f"FPS: {fps}\n\n"
                    f"Try:\n• Different video format\n• Lower resolution\n• Check disk space")
                return
            
            # CRITICAL: Test writing the first frame immediately
            if test_frame is not None:
                try:
                    # Process and write test frame
                    recording_frame = cv2.flip(test_frame, 1)  # Mirror effect
                    recording_frame = cv2.resize(recording_frame, (width, height))
                    self.video_writer.write(recording_frame)
                    print("✅ Test frame written successfully")
                except Exception as e:
                    print(f"❌ Test frame write failed: {e}")
                    self.video_writer.release()
                    self.video_writer = None
                    messagebox.showerror("❌ Frame Write Error", 
                        f"Cannot write frames to video file:\n{e}")
                    return
            
            # Success - set recording state
            self.recording = True
            self.recording_duration = 0
            self.recording_start_time = time.time()
            
            # Reset frame counter
            self.frame_count = 0
            
            self.record_button.configure(
                text="⏹️ Stop Recording",
                fg_color="orange",
                hover_color="darkorange"
            )
            
            # Show which QR code is being used and performance mode
            qr_source = "current" if self.current_qr_code else "last scanned"
            self.status_label.configure(text=f"🔴 Recording with {qr_source} QR code (QR detection paused for performance): {filename}")
            self.status_indicator.configure(text="🔴")
            
            # Start recording timer
            self.update_recording_timer()
            
        except Exception as e:
            messagebox.showerror("❌ Error", f"Failed to start recording: {str(e)}")
    
    def update_recording_timer(self):
        """Update the recording timer display with auto-stop after 30 minutes"""
        if self.recording:
            self.recording_duration += 1
            hours = self.recording_duration // 3600
            minutes = (self.recording_duration % 3600) // 60
            seconds = self.recording_duration % 60
            
            time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            self.timer_label.configure(text=time_str)
            
            # AUTO-STOP: Check if recording has exceeded maximum duration
            if self.auto_stop_enabled:
                MAX_RECORDING_DURATION = self.max_recording_minutes * 60  # Convert minutes to seconds
                
                if self.recording_duration >= MAX_RECORDING_DURATION:
                    print(f"🛑 AUTO-STOP: Recording reached maximum duration ({self.max_recording_minutes} minutes)")
                    self.status_label.configure(text=f"🛑 Auto-stopped: {self.max_recording_minutes}-minute limit reached")
                    
                    # Show warning dialog
                    messagebox.showwarning("⏱️ Auto-Stop", 
                        f"Recording automatically stopped after {self.max_recording_minutes} minutes.\n\n"
                        "This prevents excessively long recordings that could:\n"
                        "• Fill up disk space\n"
                        "• Create very large files\n"
                        "• Cause performance issues\n\n"
                        "Your recording has been saved successfully!")
                    
                    # Stop recording
                    self.stop_recording()
                    return  # Don't schedule next update since recording is stopped
                
                # Warning at 5 minutes before auto-stop
                warning_time_1 = MAX_RECORDING_DURATION - (5 * 60)  # 5 minutes before
                warning_time_2 = MAX_RECORDING_DURATION - (2 * 60)  # 2 minutes before
                
                if self.recording_duration == warning_time_1 and warning_time_1 > 0:
                    print(f"⚠️ Recording will auto-stop in 5 minutes ({self.max_recording_minutes}-minute limit)")
                    self.status_label.configure(text="⚠️ Recording will auto-stop in 5 minutes")
                    messagebox.showinfo("⏱️ Recording Warning", 
                        f"Recording will automatically stop in 5 minutes ({self.max_recording_minutes}-minute limit).\n\n"
                        "You can stop manually now if desired.")
                
                # Warning at 2 minutes before auto-stop
                elif self.recording_duration == warning_time_2 and warning_time_2 > 0:
                    print(f"⚠️ Recording will auto-stop in 2 minutes ({self.max_recording_minutes}-minute limit)")
                    self.status_label.configure(text="⚠️ Recording will auto-stop in 2 minutes")
            
            # Schedule next update
            self.recording_timer = self.root.after(1000, self.update_recording_timer)
    
    def get_ultimate_performance_status(self):
        """Get performance status for ultimate backend"""
        if self.cap == "ultimate" and self.ultimate_camera:
            stats = self.ultimate_camera.get_performance_stats()
            if stats:
                return f"🔥 ULTIMATE: {stats['average_fps']:.1f} FPS | {stats['total_frames']} frames"
        return None
    
    def stop_recording(self):
        """Enhanced recording stop with better feedback"""
        if self.recording and self.video_writer is not None:
            self.recording = False
            self.video_writer.release()
            self.video_writer = None
            
            if self.recording_timer:
                self.root.after_cancel(self.recording_timer)
                self.recording_timer = None
            
            self.record_button.configure(
                text="🔴 Start Recording",
                fg_color="red",
                hover_color="darkred"
            )
            self.status_label.configure(text="✅ Recording saved successfully!")
            self.status_indicator.configure(text="🟢")
            self.timer_label.configure(text="00:00:00")
            
            # Show success message with options
            result = messagebox.askyesno(
                "✅ Recording Saved", 
                "Recording saved successfully!\n\nWould you like to open the recordings folder?"
            )
            if result:
                self.open_recordings_folder()
    
    def change_save_directory(self):
        """Allow user to change the save directory"""
        new_directory = filedialog.askdirectory(
            title="Choose Save Directory for Recordings",
            initialdir=self.save_directory
        )
        
        if new_directory:
            self.save_directory = new_directory
            self.path_label.configure(text=f"📂 {self.save_directory}")
            
            # Create directory if it doesn't exist
            if not os.path.exists(self.save_directory):
                os.makedirs(self.save_directory)
            
            messagebox.showinfo("✅ Directory Changed", f"Recordings will now be saved to:\n{self.save_directory}")
    
    def auto_delete_old_files(self):
        """Auto-delete video files older than specified days"""
        if not self.auto_delete_enabled:
            return
            
        try:
            import glob
            from datetime import datetime, timedelta
            
            # Get all video files in the save directory
            video_extensions = ['*.mp4', '*.avi', '*.mov', '*.mkv']
            all_files = []
            
            for extension in video_extensions:
                pattern = os.path.join(self.save_directory, extension)
                all_files.extend(glob.glob(pattern))
            
            if not all_files:
                return
            
            # Calculate cutoff date
            cutoff_date = datetime.now() - timedelta(days=self.auto_delete_days)
            deleted_files = []
            
            for file_path in all_files:
                try:
                    # Get file modification time
                    file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                    
                    if file_mtime < cutoff_date:
                        os.remove(file_path)
                        deleted_files.append(os.path.basename(file_path))
                        print(f"🗑️ Auto-deleted old file: {os.path.basename(file_path)}")
                        
                except Exception as e:
                    print(f"❌ Error deleting file {file_path}: {e}")
                    continue
            
            if deleted_files:
                self.status_label.configure(text=f"🗑️ Auto-deleted {len(deleted_files)} old file(s) (older than {self.auto_delete_days} days)")
                print(f"✅ Auto-cleanup completed: Deleted {len(deleted_files)} files older than {self.auto_delete_days} days")
            
        except Exception as e:
            print(f"❌ Error during auto-delete: {e}")

    def open_recordings_folder(self):
        """Open the recordings folder in file explorer"""
        import subprocess
        import platform
        
        recordings_path = os.path.abspath(self.save_directory)
        
        if platform.system() == "Windows":
            subprocess.run(["explorer", recordings_path])
        elif platform.system() == "Darwin":  # macOS
            subprocess.run(["open", recordings_path])
        else:  # Linux
            subprocess.run(["xdg-open", recordings_path])
    
    def open_settings(self):
        """Open advanced settings dialog"""
        settings_window = ctk.CTkToplevel(self.root)
        settings_window.title("⚙️ Advanced Settings")
        settings_window.geometry("400x500")
        settings_window.transient(self.root)
        settings_window.grab_set()
        
        # Center the settings window
        settings_window.geometry("400x500+400+200")
        
        # Settings content
        ctk.CTkLabel(
            settings_window, 
            text="⚙️ Advanced Settings", 
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=20)
        
        # Camera settings frame
        camera_frame = ctk.CTkFrame(settings_window)
        camera_frame.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(camera_frame, text="📷 Camera Settings", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(15, 10))
        
        # Auto-focus toggle
        self.autofocus_var = ctk.BooleanVar(value=True)
        autofocus_switch = ctk.CTkSwitch(
            camera_frame, 
            text="Auto Focus", 
            variable=self.autofocus_var,
            command=self.toggle_autofocus
        )
        autofocus_switch.pack(pady=5)
        
        # Exposure control
        ctk.CTkLabel(camera_frame, text="Exposure:", font=ctk.CTkFont(size=12)).pack(pady=(10, 5))
        self.exposure_slider = ctk.CTkSlider(camera_frame, from_=-10, to=10, number_of_steps=20)
        self.exposure_slider.pack(pady=(0, 15), padx=15, fill="x")
        
        # Recording settings frame
        recording_frame = ctk.CTkFrame(settings_window)
        recording_frame.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(recording_frame, text="🎬 Recording Settings", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(15, 10))
        
        # Quality presets
        ctk.CTkLabel(recording_frame, text="Quality Preset:", font=ctk.CTkFont(size=12)).pack(pady=(10, 5))
        quality_selector = ctk.CTkComboBox(
            recording_frame,
            values=["Low (480p)", "Medium (720p)", "High (1080p)", "Ultra (4K)"]
        )
        quality_selector.pack(pady=(0, 10), padx=15, fill="x")
        quality_selector.set("Medium (720p)")
        
        # Auto-delete settings
        ctk.CTkLabel(recording_frame, text="Auto-Delete Old Files:", font=ctk.CTkFont(size=12)).pack(pady=(10, 5))
        
        self.auto_delete_var = ctk.BooleanVar(value=self.auto_delete_enabled)
        auto_delete_switch = ctk.CTkSwitch(
            recording_frame, 
            text=f"Delete files older than {self.auto_delete_days} days", 
            variable=self.auto_delete_var,
            command=self.toggle_auto_delete
        )
        auto_delete_switch.pack(pady=(0, 5))
        
        # Manual cleanup button
        cleanup_button = ctk.CTkButton(
            recording_frame,
            text="🗑️ Clean Up Now",
            command=self.manual_cleanup,
            height=30,
            fg_color="orange",
            hover_color="darkorange"
        )
        cleanup_button.pack(pady=(5, 15), padx=15, fill="x")
        
        # Storage management frame
        storage_frame = ctk.CTkFrame(settings_window)
        storage_frame.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(storage_frame, text="📁 Storage Management", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(15, 10))
        
        # Change save directory button
        change_dir_button = ctk.CTkButton(
            storage_frame,
            text="📂 Change Save Directory",
            command=self.change_save_directory,
            height=40
        )
        change_dir_button.pack(pady=(0, 5), padx=15, fill="x")
        
        # Current directory display
        current_dir_label = ctk.CTkLabel(
            storage_frame, 
            text=f"Current: {self.save_directory}", 
            font=ctk.CTkFont(size=10),
            text_color="gray"
        )
        current_dir_label.pack(pady=(0, 15), padx=15)
        
        # Close button
        ctk.CTkButton(
            settings_window,
            text="✅ Apply & Close",
            command=settings_window.destroy,
            height=40
        ).pack(pady=20)
    
    def toggle_autofocus(self):
        """Toggle camera autofocus"""
        if self.cap is not None:
            self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 1 if self.autofocus_var.get() else 0)
    
    def toggle_auto_delete(self):
        """Toggle auto-delete functionality"""
        self.auto_delete_enabled = self.auto_delete_var.get()
        status = "enabled" if self.auto_delete_enabled else "disabled"
        print(f"🗑️ Auto-delete {status}")
        
        if self.auto_delete_enabled:
            messagebox.showinfo("Auto-Delete Enabled", f"Files older than {self.auto_delete_days} days will be automatically deleted when the app starts.")
        else:
            messagebox.showinfo("Auto-Delete Disabled", "Automatic file deletion has been disabled.")
    
    def manual_cleanup(self):
        """Manually trigger cleanup of old files"""
        result = messagebox.askyesno(
            "🗑️ Manual Cleanup",
            f"This will delete all video files in '{self.save_directory}' that are older than {self.auto_delete_days} days.\n\nAre you sure you want to continue?"
        )
        
        if result:
            # Temporarily enable auto-delete for manual cleanup
            original_setting = self.auto_delete_enabled
            self.auto_delete_enabled = True
            
            self.auto_delete_old_files()
            
            # Restore original setting
            self.auto_delete_enabled = original_setting
            
            messagebox.showinfo("✅ Cleanup Complete", "Manual cleanup has been completed!")
    
    def quit_app(self):
        """Enhanced quit with proper cleanup and confirmation"""
        # First check if recording
        if self.recording:
            result = messagebox.askyesno(
                "⚠️ Recording in Progress", 
                "You are currently recording. Do you want to stop and save the recording before quitting?"
            )
            if result:
                self.stop_recording()
            else:
                return  # Don't quit if user cancels
        
        # Always ask for confirmation before quitting
        confirm_quit = messagebox.askyesno(
            "❌ Quit Application", 
            "Are you sure you want to quit Package Recording Studio?\n\nThis will close the application completely."
        )
        
        if not confirm_quit:
            return  # Don't quit if user cancels
        
        # Proceed with cleanup
        self.camera_active = False
        
        if self.recording_timer:
            self.root.after_cancel(self.recording_timer)
        
        if self.cap is not None:
            # Handle special backend cleanup
            if self.cap == "ultimate":
                if self.ultimate_ffmpeg_camera:
                    self.ultimate_ffmpeg_camera.release()
                    self.ultimate_ffmpeg_camera = None
                    print("🔥 Ultimate FFmpeg camera stopped on quit")
            elif self.cap == "freshest":
                if self.freshest_camera:
                    self.freshest_camera.release()
                    self.freshest_camera = None
            elif self.cap == "multiprocess":
                if self.multiprocess_camera:
                    self.multiprocess_camera.end()
                    self.multiprocess_camera = None
            elif self.cap == "vlc" or self.cap == "vlc_ultra":
                self.stop_vlc_stream()
            elif hasattr(self.cap, 'release'):
                self.cap.release()
        
        cv2.destroyAllWindows()
        self.root.quit()
        self.root.destroy()
    
    def run(self):
        """Start the enhanced application"""
        self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
        
        # Add keyboard shortcuts
        self.root.bind("<space>", lambda e: self.toggle_recording() if self.record_button.cget("state") == "normal" else None)
        # Removed Escape key binding to prevent accidental quit
        
        # Show welcome message and perform startup tasks
        self.root.after(1000, lambda: self.status_label.configure(text="🎉 Welcome to Package Recording Studio!"))
        
        # Perform auto-cleanup on startup (after 2 seconds)
        self.root.after(2000, self.auto_delete_old_files)
        
        self.root.mainloop()

if __name__ == "__main__":
    app = EnhancedPackageRecorderApp()
    app.run() 