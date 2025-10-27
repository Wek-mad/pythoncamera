#!/usr/bin/env python3
"""
Enhanced Packet Loss Handler for RTSP Streams
Provides advanced packet loss detection and recovery mechanisms
"""

import cv2
import time
import numpy as np
import threading
from collections import deque
import statistics

class PacketLossHandler:
    """
    Advanced packet loss detection and recovery for RTSP streams
    """
    
    def __init__(self, stream_url, transport='udp'):
        self.stream_url = stream_url
        self.transport = transport.lower()
        
        # Connection management
        self.cap = None
        self.is_connected = False
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 5
        
        # Packet loss detection
        self.frame_timestamps = deque(maxlen=30)  # Last 30 frame timestamps
        self.failed_reads = 0
        self.consecutive_failures = 0
        self.total_frames = 0
        self.successful_frames = 0
        
        # Frame caching for packet loss recovery
        self.frame_cache = deque(maxlen=5)  # Cache last 5 good frames
        self.last_good_frame = None
        self.last_good_time = 0
        
        # Adaptive parameters
        self.current_timeout = 3000  # Start with 3 seconds
        self.min_timeout = 1000      # Minimum 1 second
        self.max_timeout = 8000      # Maximum 8 seconds
        self.buffer_size = 2         # Start with small buffer
        
        # Performance monitoring
        self.fps_history = deque(maxlen=20)
        self.packet_loss_rate = 0.0
        self.connection_quality = 1.0  # 0.0 = poor, 1.0 = excellent
        
        # Threading
        self.lock = threading.Lock()
        
    def connect(self):
        """Connect to RTSP stream with enhanced error handling"""
        try:
            print(f"🔗 Connecting to RTSP stream: {self.stream_url}")
            print(f"🌐 Transport: {self.transport.upper()}")
            
            # Create VideoCapture with optimized settings
            if self.transport == 'tcp':
                self.cap = cv2.VideoCapture(self.stream_url, cv2.CAP_FFMPEG)
                # TCP is more reliable but has higher latency
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 3)  # Slightly larger buffer for TCP
                self.cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 8000)  # Longer timeout for TCP
                self.cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000)
            else:  # UDP
                self.cap = cv2.VideoCapture(self.stream_url, cv2.CAP_FFMPEG)
                # UDP is faster but less reliable
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, self.buffer_size)
                self.cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, self.current_timeout)
                self.cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, self.current_timeout // 2)
            
            # Set codec preferences for better packet loss handling
            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('H', '2', '6', '4'))
            self.cap.set(cv2.CAP_PROP_FPS, 15)  # Conservative FPS for stability
            
            # Test connection
            if self.cap and self.cap.isOpened():
                # Try to read a test frame
                ret, frame = self.cap.read()
                if ret and frame is not None:
                    self.is_connected = True
                    self.reconnect_attempts = 0
                    self.last_good_frame = frame.copy()
                    self.last_good_time = time.time()
                    self.frame_cache.append(frame.copy())
                    print(f"✅ RTSP connection established successfully")
                    print(f"   📊 Frame shape: {frame.shape}")
                    print(f"   ⚙️ Buffer size: {self.buffer_size}")
                    print(f"   ⏱️ Timeout: {self.current_timeout}ms")
                    return True
                else:
                    print("❌ Failed to read test frame")
                    self.cap.release()
                    self.cap = None
            else:
                print("❌ Failed to open RTSP stream")
                
        except Exception as e:
            print(f"❌ Connection error: {e}")
            
        self.is_connected = False
        return False
    
    def read_frame_with_recovery(self):
        """
        Read frame with advanced packet loss recovery
        Returns: (success, frame, quality_info)
        """
        if not self.is_connected or not self.cap:
            return False, None, {"error": "Not connected"}
        
        start_time = time.time()
        ret = False
        frame = None
        
        try:
            # Attempt to read frame with retry mechanism
            for attempt in range(3):  # Try up to 3 times
                ret, frame = self.cap.read()
                
                if ret and frame is not None:
                    # Successful read
                    self._handle_successful_read(frame, start_time)
                    break
                else:
                    # Failed read - try frame recovery
                    if attempt < 2:  # Don't sleep on last attempt
                        time.sleep(0.01)  # Brief pause before retry
                    
            if not ret or frame is None:
                # All attempts failed - use recovery mechanisms
                return self._handle_failed_read(start_time)
                
        except Exception as e:
            print(f"⚠️ Frame read exception: {e}")
            return self._handle_failed_read(start_time)
        
        # Calculate quality metrics
        quality_info = self._calculate_quality_metrics(start_time)
        
        return True, frame, quality_info
    
    def _handle_successful_read(self, frame, start_time):
        """Handle successful frame read"""
        with self.lock:
            self.successful_frames += 1
            self.total_frames += 1
            self.consecutive_failures = 0
            
            # Update frame cache
            self.frame_cache.append(frame.copy())
            self.last_good_frame = frame.copy()
            self.last_good_time = time.time()
            
            # Update timing
            frame_time = time.time() - start_time
            self.frame_timestamps.append(time.time())
            
            # Calculate FPS
            if len(self.frame_timestamps) >= 2:
                time_diff = self.frame_timestamps[-1] - self.frame_timestamps[0]
                if time_diff > 0:
                    current_fps = len(self.frame_timestamps) / time_diff
                    self.fps_history.append(current_fps)
            
            # Adapt parameters based on performance
            self._adapt_parameters()
    
    def _handle_failed_read(self, start_time):
        """Handle failed frame read with recovery"""
        with self.lock:
            self.failed_reads += 1
            self.consecutive_failures += 1
            self.total_frames += 1
            
            # Update packet loss rate
            if self.total_frames > 0:
                self.packet_loss_rate = self.failed_reads / self.total_frames
            
            print(f"⚠️ Frame read failed (consecutive: {self.consecutive_failures})")
            
            # Try recovery strategies
            recovery_frame = None
            recovery_method = "none"
            
            # Strategy 1: Use cached frame if recent enough
            if self.last_good_frame is not None:
                cache_age = time.time() - self.last_good_time
                if cache_age < 1.0:  # Use cache if less than 1 second old
                    recovery_frame = self.last_good_frame.copy()
                    recovery_method = "cache"
                elif len(self.frame_cache) > 0:
                    # Use most recent cached frame
                    recovery_frame = self.frame_cache[-1].copy()
                    recovery_method = "recent_cache"
            
            # Strategy 2: If too many consecutive failures, try reconnection
            if self.consecutive_failures >= 10:
                print(f"🔄 Too many consecutive failures ({self.consecutive_failures}), attempting reconnection...")
                if self._attempt_reconnection():
                    # Try reading again after reconnection
                    try:
                        ret, frame = self.cap.read()
                        if ret and frame is not None:
                            self._handle_successful_read(frame, start_time)
                            recovery_method = "reconnect"
                            return True, frame, {"recovery": recovery_method, "consecutive_failures": self.consecutive_failures}
                    except:
                        pass
            
            # Calculate quality info
            quality_info = {
                "recovery": recovery_method,
                "consecutive_failures": self.consecutive_failures,
                "packet_loss_rate": self.packet_loss_rate,
                "connection_quality": self.connection_quality
            }
            
            if recovery_frame is not None:
                return True, recovery_frame, quality_info
            else:
                return False, None, quality_info
    
    def _attempt_reconnection(self):
        """Attempt to reconnect to the stream"""
        if self.reconnect_attempts >= self.max_reconnect_attempts:
            print(f"❌ Max reconnection attempts ({self.max_reconnect_attempts}) reached")
            return False
        
        self.reconnect_attempts += 1
        print(f"🔄 Reconnection attempt {self.reconnect_attempts}/{self.max_reconnect_attempts}")
        
        # Close current connection
        if self.cap:
            self.cap.release()
            self.cap = None
        
        # Wait before reconnecting
        time.sleep(min(2.0 * self.reconnect_attempts, 10.0))  # Exponential backoff, max 10s
        
        # Try to reconnect
        return self.connect()
    
    def _adapt_parameters(self):
        """Adapt connection parameters based on performance"""
        # Calculate connection quality
        if self.total_frames > 10:
            success_rate = self.successful_frames / self.total_frames
            self.connection_quality = success_rate
            
            # Adapt timeout based on performance
            if success_rate > 0.95:  # Excellent connection
                self.current_timeout = max(self.min_timeout, self.current_timeout * 0.9)
                self.buffer_size = max(1, self.buffer_size - 1)
            elif success_rate < 0.8:  # Poor connection
                self.current_timeout = min(self.max_timeout, self.current_timeout * 1.2)
                self.buffer_size = min(5, self.buffer_size + 1)
            
            # Apply new settings if significant change
            if self.cap and abs(self.current_timeout - self.cap.get(cv2.CAP_PROP_READ_TIMEOUT_MSEC)) > 500:
                try:
                    self.cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, self.current_timeout)
                    self.cap.set(cv2.CAP_PROP_BUFFERSIZE, self.buffer_size)
                except:
                    pass  # Ignore setting errors
    
    def _calculate_quality_metrics(self, start_time):
        """Calculate current quality metrics"""
        read_time = time.time() - start_time
        avg_fps = statistics.mean(self.fps_history) if self.fps_history else 0
        
        return {
            "read_time": read_time,
            "avg_fps": avg_fps,
            "packet_loss_rate": self.packet_loss_rate,
            "connection_quality": self.connection_quality,
            "consecutive_failures": self.consecutive_failures,
            "buffer_size": self.buffer_size,
            "timeout": self.current_timeout
        }
    
    def get_stats(self):
        """Get comprehensive statistics"""
        with self.lock:
            avg_fps = statistics.mean(self.fps_history) if self.fps_history else 0
            
            return {
                "total_frames": self.total_frames,
                "successful_frames": self.successful_frames,
                "failed_reads": self.failed_reads,
                "packet_loss_rate": self.packet_loss_rate,
                "connection_quality": self.connection_quality,
                "consecutive_failures": self.consecutive_failures,
                "avg_fps": avg_fps,
                "current_timeout": self.current_timeout,
                "buffer_size": self.buffer_size,
                "cache_size": len(self.frame_cache),
                "reconnect_attempts": self.reconnect_attempts
            }
    
    def switch_transport(self):
        """Switch between UDP and TCP transport"""
        old_transport = self.transport
        self.transport = 'tcp' if self.transport == 'udp' else 'udp'
        
        print(f"🔄 Switching transport: {old_transport.upper()} → {self.transport.upper()}")
        
        # Reconnect with new transport
        if self.is_connected:
            self.disconnect()
            return self.connect()
        
        return False
    
    def disconnect(self):
        """Disconnect from stream"""
        if self.cap:
            self.cap.release()
            self.cap = None
        self.is_connected = False
        print("🔌 RTSP stream disconnected")
    
    def __del__(self):
        """Cleanup"""
        self.disconnect()


def test_packet_loss_handler():
    """Test the packet loss handler"""
    print("🧪 TESTING ENHANCED PACKET LOSS HANDLER")
    print("=" * 60)
    
    # You can test with your RTSP URL
    test_url = "rtsp://loroqua123:Khang2611@10.10.10.122:554/stream2"
    
    print(f"🎥 Testing with: {test_url}")
    
    # Test with UDP first
    handler = PacketLossHandler(test_url, transport='udp')
    
    if handler.connect():
        print("\n📊 PERFORMANCE TEST (30 seconds)")
        print("-" * 40)
        
        start_time = time.time()
        frame_count = 0
        
        while time.time() - start_time < 30:  # Test for 30 seconds
            success, frame, quality_info = handler.read_frame_with_recovery()
            
            if success and frame is not None:
                frame_count += 1
                
                # Print stats every 100 frames
                if frame_count % 100 == 0:
                    stats = handler.get_stats()
                    print(f"Frame {frame_count}: FPS={stats['avg_fps']:.1f}, "
                          f"Loss={stats['packet_loss_rate']*100:.1f}%, "
                          f"Quality={stats['connection_quality']*100:.0f}%")
            
            time.sleep(0.033)  # ~30 FPS target
        
        # Final stats
        final_stats = handler.get_stats()
        print(f"\n📈 FINAL RESULTS:")
        print(f"   Total Frames: {final_stats['total_frames']}")
        print(f"   Successful: {final_stats['successful_frames']}")
        print(f"   Failed: {final_stats['failed_reads']}")
        print(f"   Packet Loss Rate: {final_stats['packet_loss_rate']*100:.2f}%")
        print(f"   Connection Quality: {final_stats['connection_quality']*100:.1f}%")
        print(f"   Average FPS: {final_stats['avg_fps']:.2f}")
        print(f"   Reconnections: {final_stats['reconnect_attempts']}")
        
        handler.disconnect()
    else:
        print("❌ Failed to connect to RTSP stream")


if __name__ == "__main__":
    test_packet_loss_handler()


