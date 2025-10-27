#!/usr/bin/env python3
"""
FFmpeg Backend for Package Recorder
Pure FFmpeg implementation without OpenCV for better performance
"""

import subprocess
import threading
import time
import numpy as np
from PIL import Image
import io
import queue
import json
import os
import signal

class FFmpegCapture:
    """
    Pure FFmpeg-based video capture for RTSP streams and local cameras
    Provides better performance than OpenCV VideoCapture
    """
    
    def __init__(self, source, width=640, height=480, fps=25, format='bgr24'):
        self.source = source
        self.width = width
        self.height = height
        self.fps = fps
        self.format = format
        self.is_rtsp = source.startswith(('rtsp://', 'http://', 'https://'))
        
        # Frame management
        self.frame_queue = queue.Queue(maxsize=5)  # Small buffer
        self.latest_frame = None
        self.frame_lock = threading.Lock()
        self.is_running = False
        self.process = None
        self.read_thread = None
        
        # Performance tracking
        self.frame_count = 0
        self.start_time = time.time()
        self.last_frame_time = 0
        
        # Error handling
        self.consecutive_errors = 0
        self.max_errors = 10
        
        self._initialize_ffmpeg()
    
    def _build_ffmpeg_command(self):
        """Build FFmpeg command for optimal performance"""
        cmd = ['ffmpeg']
        
        # Input options
        if self.is_rtsp:
            # RTSP-specific optimizations
            cmd.extend([
                '-rtsp_transport', 'tcp',  # More reliable than UDP
                '-allowed_media_types', 'video',
                '-rtsp_flags', '+prefer_tcp',
                '-stimeout', '5000000',  # 5 second timeout
                '-max_delay', '500000',  # 0.5 second max delay
                '-fflags', '+genpts+igndts',
                '-avoid_negative_ts', 'make_zero',
                '-use_wallclock_as_timestamps', '1',
            ])
        else:
            # Local camera options
            if os.name == 'nt':  # Windows
                cmd.extend(['-f', 'dshow'])
            elif os.name == 'posix':  # macOS/Linux
                if 'darwin' in os.uname().sysname.lower():  # macOS
                    cmd.extend(['-f', 'avfoundation'])
                else:  # Linux
                    cmd.extend(['-f', 'v4l2'])
        
        # Source
        cmd.extend(['-i', str(self.source)])
        
        # Processing options
        cmd.extend([
            '-vf', f'scale={self.width}:{self.height}',  # Resize
            '-r', str(self.fps),  # Frame rate
            '-pix_fmt', self.format,  # Pixel format
            '-f', 'rawvideo',  # Raw output
            '-an',  # No audio
            '-sn',  # No subtitles
            '-dn',  # No data streams
            '-'  # Output to stdout
        ])
        
        # Additional optimizations for RTSP
        if self.is_rtsp:
            cmd.extend([
                '-threads', '2',  # Limit threads
                '-thread_type', 'slice',
            ])
        
        return cmd
    
    def _initialize_ffmpeg(self):
        """Initialize FFmpeg process"""
        try:
            cmd = self._build_ffmpeg_command()
            print(f"🎬 Starting FFmpeg: {' '.join(cmd[:8])}...")
            
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0  # Unbuffered
            )
            
            # Start frame reading thread
            self.is_running = True
            self.read_thread = threading.Thread(target=self._read_frames, daemon=True)
            self.read_thread.start()
            
            print(f"✅ FFmpeg initialized for: {self.source}")
            
        except Exception as e:
            print(f"❌ FFmpeg initialization failed: {e}")
            self.is_running = False
    
    def _read_frames(self):
        """Background thread to read frames from FFmpeg"""
        frame_size = self.width * self.height * 3  # BGR24 = 3 bytes per pixel
        
        while self.is_running and self.process:
            try:
                # Read raw frame data
                raw_frame = self.process.stdout.read(frame_size)
                
                if len(raw_frame) != frame_size:
                    self.consecutive_errors += 1
                    if self.consecutive_errors > self.max_errors:
                        print(f"⚠️ Too many FFmpeg read errors, stopping")
                        break
                    continue
                
                # Convert to numpy array
                frame = np.frombuffer(raw_frame, dtype=np.uint8)
                frame = frame.reshape((self.height, self.width, 3))
                
                # Update latest frame
                with self.frame_lock:
                    self.latest_frame = frame.copy()
                    self.frame_count += 1
                    self.last_frame_time = time.time()
                
                # Add to queue (non-blocking)
                try:
                    self.frame_queue.put(frame, block=False)
                except queue.Full:
                    # Remove oldest frame and add new one
                    try:
                        self.frame_queue.get_nowait()
                        self.frame_queue.put(frame, block=False)
                    except queue.Empty:
                        pass
                
                self.consecutive_errors = 0
                
            except Exception as e:
                print(f"⚠️ FFmpeg frame read error: {e}")
                self.consecutive_errors += 1
                if self.consecutive_errors > self.max_errors:
                    break
                time.sleep(0.01)  # Brief pause on error
    
    def read(self):
        """Read the latest frame (OpenCV-compatible interface)"""
        with self.frame_lock:
            if self.latest_frame is not None:
                return True, self.latest_frame.copy()
            return False, None
    
    def get_latest_frame(self):
        """Get the absolute latest frame"""
        return self.read()
    
    def isOpened(self):
        """Check if capture is opened"""
        return self.is_running and self.process and self.process.poll() is None
    
    def release(self):
        """Release the capture"""
        self.is_running = False
        
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process = None
        
        if self.read_thread and self.read_thread.is_alive():
            self.read_thread.join(timeout=1)
    
    def get_fps(self):
        """Get current FPS"""
        if self.frame_count > 0:
            elapsed = time.time() - self.start_time
            return self.frame_count / elapsed if elapsed > 0 else 0
        return 0
    
    def get_stats(self):
        """Get performance statistics"""
        return {
            'fps': self.get_fps(),
            'frame_count': self.frame_count,
            'is_running': self.is_running,
            'consecutive_errors': self.consecutive_errors,
            'source': self.source,
            'backend': 'ffmpeg'
        }

class FFmpegRTSPStream:
    """
    Optimized FFmpeg RTSP stream handler with packet loss resilience
    """
    
    def __init__(self, rtsp_url, width=640, height=360, fps=25):
        self.rtsp_url = rtsp_url
        self.width = width
        self.height = height
        self.fps = fps
        
        # Frame caching for packet loss
        self.frame_cache = None
        self.cache_time = None
        self.cache_duration = 0.5
        
        # Adaptive rate control
        self.packet_loss_count = 0
        self.success_count = 0
        self.adaptive_delay = 1.0 / fps
        self.last_frame_time = 0
        
        # Initialize capture
        self.capture = FFmpegCapture(
            rtsp_url, 
            width=width, 
            height=height, 
            fps=fps
        )
        
        print(f"🌐 FFmpeg RTSP stream initialized: {rtsp_url}")
    
    def get_frame(self, timeout=0.1):
        """Get frame with packet loss handling"""
        current_time = time.time()
        
        # Apply adaptive delay
        if current_time - self.last_frame_time < self.adaptive_delay:
            time.sleep(max(0.001, self.adaptive_delay - (current_time - self.last_frame_time)))
        
        ret, frame = self.capture.read()
        
        if ret and frame is not None:
            # Successfully got new frame
            self.frame_cache = frame.copy()
            self.cache_time = current_time
            self.success_count += 1
            self.packet_loss_count = max(0, self.packet_loss_count - 1)
            
            # Speed up when connection is good
            if self.success_count > 10:
                self.adaptive_delay = max(1.0/40, self.adaptive_delay * 0.95)
                self.success_count = 0
            
            self.last_frame_time = time.time()
            return frame
            
        else:
            # Failed to get frame - packet loss handling
            self.packet_loss_count += 1
            self.success_count = 0
            
            # Slow down during packet loss
            if self.packet_loss_count > 3:
                self.adaptive_delay = min(1.0/10, self.adaptive_delay * 1.2)
                print(f"⚠️ RTSP packet loss - adapting rate (delay: {self.adaptive_delay:.3f}s)")
            
            # Use cached frame if recent enough
            if (self.frame_cache is not None and 
                self.cache_time is not None and 
                current_time - self.cache_time < self.cache_duration):
                print(f"🔄 Using cached frame (age: {current_time - self.cache_time:.2f}s)")
                return self.frame_cache.copy()
            
            return None
    
    def isOpened(self):
        """Check if stream is open"""
        return self.capture.isOpened()
    
    def release(self):
        """Release the stream"""
        self.capture.release()
    
    def get_stats(self):
        """Get stream statistics"""
        base_stats = self.capture.get_stats()
        base_stats.update({
            'packet_loss_count': self.packet_loss_count,
            'success_count': self.success_count,
            'adaptive_delay': self.adaptive_delay,
            'has_cache': self.frame_cache is not None
        })
        return base_stats

class FFmpegLocalCamera:
    """
    FFmpeg-based local camera capture
    """
    
    def __init__(self, camera_index=0, width=640, height=480, fps=30):
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.fps = fps
        
        # Build camera source string
        if os.name == 'nt':  # Windows
            source = f"video=\"USB Video Device\":{camera_index}"
        elif 'darwin' in os.uname().sysname.lower():  # macOS
            source = str(camera_index)
        else:  # Linux
            source = f"/dev/video{camera_index}"
        
        self.capture = FFmpegCapture(
            source,
            width=width,
            height=height,
            fps=fps
        )
        
        print(f"📹 FFmpeg local camera initialized: {camera_index}")
    
    def read(self):
        """Read frame from local camera"""
        ret, frame = self.capture.read()
        if ret and frame is not None:
            # Mirror effect for local camera
            frame = np.flip(frame, axis=1)
        return ret, frame
    
    def isOpened(self):
        """Check if camera is open"""
        return self.capture.isOpened()
    
    def release(self):
        """Release the camera"""
        self.capture.release()
    
    def get_stats(self):
        """Get camera statistics"""
        return self.capture.get_stats()

class FFmpegDualCamera:
    """
    FFmpeg-based dual camera system (local + RTSP)
    """
    
    def __init__(self, rtsp_url, local_camera_index=0):
        self.rtsp_url = rtsp_url
        self.local_camera_index = local_camera_index
        
        # Initialize cameras
        self.local_camera = FFmpegLocalCamera(local_camera_index, width=640, height=360, fps=30)
        self.rtsp_stream = FFmpegRTSPStream(rtsp_url, width=640, height=360, fps=25)
        
        print(f"🎬 FFmpeg dual camera initialized: local={local_camera_index}, rtsp={rtsp_url}")
    
    def get_combined_frame(self):
        """Get combined vertical frame (local on top, RTSP on bottom)"""
        try:
            # Get local frame
            ret_local, local_frame = self.local_camera.read()
            if not ret_local:
                local_frame = None
            
            # Get RTSP frame
            rtsp_frame = self.rtsp_stream.get_frame()
            
            # Create combined frame
            if local_frame is not None and rtsp_frame is not None:
                # Stack vertically (local on top, RTSP on bottom)
                combined_frame = np.vstack([local_frame, rtsp_frame])
                return combined_frame
            elif local_frame is not None:
                # Only local camera available
                return np.vstack([local_frame, np.zeros((360, 640, 3), dtype=np.uint8)])
            elif rtsp_frame is not None:
                # Only RTSP camera available
                return np.vstack([np.zeros((360, 640, 3), dtype=np.uint8), rtsp_frame])
            else:
                # No frames available
                return None
                
        except Exception as e:
            print(f"⚠️ Error creating dual camera frame: {e}")
            return None
    
    def isOpened(self):
        """Check if both cameras are open"""
        return self.local_camera.isOpened() and self.rtsp_stream.isOpened()
    
    def release(self):
        """Release both cameras"""
        self.local_camera.release()
        self.rtsp_stream.release()
    
    def get_stats(self):
        """Get combined statistics"""
        return {
            'local_camera': self.local_camera.get_stats(),
            'rtsp_stream': self.rtsp_stream.get_stats()
        }

def test_ffmpeg_backend():
    """Test FFmpeg backend functionality"""
    print("🧪 Testing FFmpeg Backend")
    print("=" * 40)
    
    # Test local camera
    print("\n📹 Testing local camera...")
    local_cam = FFmpegLocalCamera(0)
    
    if local_cam.isOpened():
        print("✅ Local camera opened successfully")
        
        # Read a few frames
        for i in range(5):
            ret, frame = local_cam.read()
            if ret:
                print(f"   Frame {i+1}: {frame.shape}")
            else:
                print(f"   Frame {i+1}: Failed to read")
            time.sleep(0.1)
        
        stats = local_cam.get_stats()
        print(f"   Stats: {stats}")
        local_cam.release()
    else:
        print("❌ Local camera failed to open")
    
    print("\n🌐 FFmpeg backend test complete!")

if __name__ == "__main__":
    test_ffmpeg_backend()









