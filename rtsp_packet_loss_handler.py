"""
RTSP Packet Loss Mitigation Handler
==================================

This module provides comprehensive solutions for dealing with RTSP camera packet loss,
including adaptive buffering, reconnection strategies, and quality monitoring.
"""

import cv2
import time
import threading
import queue
import logging
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass
from enum import Enum
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ConnectionState(Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    ERROR = "error"

@dataclass
class StreamMetrics:
    """Metrics for monitoring stream quality"""
    frames_received: int = 0
    frames_dropped: int = 0
    reconnection_count: int = 0
    avg_fps: float = 0.0
    packet_loss_rate: float = 0.0
    connection_uptime: float = 0.0
    last_frame_time: float = 0.0

@dataclass
class RTSPConfig:
    """Configuration for RTSP stream handling"""
    # Connection settings
    rtsp_url: str
    connection_timeout: int = 10  # seconds
    read_timeout: int = 5  # seconds
    
    # Buffering settings
    buffer_size: int = 1  # OpenCV buffer size (1 = minimal latency)
    frame_queue_size: int = 10  # Internal frame queue size
    
    # Reconnection settings
    max_reconnect_attempts: int = -1  # -1 = infinite
    reconnect_delay: float = 2.0  # seconds
    exponential_backoff: bool = True
    max_reconnect_delay: float = 30.0  # seconds
    
    # Quality settings
    target_fps: int = 30
    frame_drop_threshold: float = 0.1  # Drop frames if queue is 10% full
    
    # OpenCV settings
    opencv_backend: int = cv2.CAP_FFMPEG
    transport_protocol: str = "tcp"  # "tcp" or "udp"

class RTSPPacketLossHandler:
    """
    Robust RTSP stream handler with packet loss mitigation
    """
    
    def __init__(self, config: RTSPConfig, frame_callback: Optional[Callable] = None):
        self.config = config
        self.frame_callback = frame_callback
        
        # State management
        self.state = ConnectionState.DISCONNECTED
        self.cap: Optional[cv2.VideoCapture] = None
        self.metrics = StreamMetrics()
        
        # Threading
        self.capture_thread: Optional[threading.Thread] = None
        self.frame_queue = queue.Queue(maxsize=config.frame_queue_size)
        self.stop_event = threading.Event()
        self.state_lock = threading.Lock()
        
        # Reconnection management
        self.reconnect_count = 0
        self.last_reconnect_time = 0
        self.current_reconnect_delay = config.reconnect_delay
        
        # Frame tracking
        self.last_successful_frame_time = time.time()
        self.frame_count = 0
        self.start_time = time.time()

    def _build_rtsp_url(self) -> str:
        """Build RTSP URL with transport protocol specification"""
        if "?" in self.config.rtsp_url:
            return f"{self.config.rtsp_url}&rtsp_transport={self.config.transport_protocol}"
        else:
            return f"{self.config.rtsp_url}?rtsp_transport={self.config.transport_protocol}"

    def _configure_capture(self, cap: cv2.VideoCapture) -> None:
        """Configure VideoCapture with optimal settings for packet loss mitigation"""
        # Set buffer size (lower = less latency, higher = more resilience)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, self.config.buffer_size)
        
        # Set timeouts
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, self.config.connection_timeout * 1000)
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, self.config.read_timeout * 1000)
        
        # TCP settings for reliability (if using TCP)
        if self.config.transport_protocol.lower() == "tcp":
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('H', '2', '6', '4'))
        
        # Frame rate settings
        cap.set(cv2.CAP_PROP_FPS, self.config.target_fps)

    def _create_connection(self) -> bool:
        """Create and configure RTSP connection"""
        try:
            rtsp_url = self._build_rtsp_url()
            logger.info(f"Connecting to RTSP stream: {rtsp_url}")
            
            self.cap = cv2.VideoCapture(rtsp_url, self.config.opencv_backend)
            
            if not self.cap.isOpened():
                logger.error("Failed to open RTSP stream")
                return False
            
            self._configure_capture(self.cap)
            
            # Test connection with first frame
            ret, frame = self.cap.read()
            if not ret or frame is None:
                logger.error("Failed to read test frame from RTSP stream")
                self.cap.release()
                self.cap = None
                return False
            
            logger.info("RTSP connection established successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error creating RTSP connection: {e}")
            if self.cap:
                self.cap.release()
                self.cap = None
            return False

    def _update_reconnect_delay(self) -> None:
        """Update reconnection delay with exponential backoff"""
        if self.config.exponential_backoff:
            self.current_reconnect_delay = min(
                self.current_reconnect_delay * 2,
                self.config.max_reconnect_delay
            )
        else:
            self.current_reconnect_delay = self.config.reconnect_delay

    def _reset_reconnect_delay(self) -> None:
        """Reset reconnection delay after successful connection"""
        self.current_reconnect_delay = self.config.reconnect_delay

    def _should_reconnect(self) -> bool:
        """Check if reconnection should be attempted"""
        if self.config.max_reconnect_attempts == -1:
            return True  # Infinite attempts
        return self.reconnect_count < self.config.max_reconnect_attempts

    def _reconnect(self) -> bool:
        """Attempt to reconnect to RTSP stream"""
        if not self._should_reconnect():
            logger.error("Max reconnection attempts reached")
            return False
        
        with self.state_lock:
            self.state = ConnectionState.RECONNECTING
        
        # Wait for reconnect delay
        if time.time() - self.last_reconnect_time < self.current_reconnect_delay:
            time.sleep(self.current_reconnect_delay)
        
        self.reconnect_count += 1
        self.last_reconnect_time = time.time()
        self.metrics.reconnection_count += 1
        
        logger.info(f"Reconnection attempt {self.reconnect_count}")
        
        # Clean up existing connection
        if self.cap:
            self.cap.release()
            self.cap = None
        
        # Attempt new connection
        if self._create_connection():
            with self.state_lock:
                self.state = ConnectionState.CONNECTED
            self._reset_reconnect_delay()
            self.reconnect_count = 0
            logger.info("Reconnection successful")
            return True
        else:
            self._update_reconnect_delay()
            logger.warning(f"Reconnection failed, next attempt in {self.current_reconnect_delay}s")
            return False

    def _capture_frames(self) -> None:
        """Main capture loop running in separate thread"""
        consecutive_failures = 0
        max_consecutive_failures = 5
        
        while not self.stop_event.is_set():
            if self.state != ConnectionState.CONNECTED or not self.cap:
                if not self._reconnect():
                    time.sleep(1)
                    continue
            
            try:
                ret, frame = self.cap.read()
                current_time = time.time()
                
                if ret and frame is not None:
                    # Frame successfully captured
                    consecutive_failures = 0
                    self.frame_count += 1
                    self.metrics.frames_received += 1
                    self.last_successful_frame_time = current_time
                    
                    # Update FPS metrics
                    elapsed_time = current_time - self.start_time
                    if elapsed_time > 0:
                        self.metrics.avg_fps = self.frame_count / elapsed_time
                    
                    # Queue management - drop old frames if queue is getting full
                    if self.frame_queue.qsize() > self.config.frame_queue_size * self.config.frame_drop_threshold:
                        try:
                            # Drop oldest frame
                            self.frame_queue.get_nowait()
                            self.metrics.frames_dropped += 1
                        except queue.Empty:
                            pass
                    
                    # Add new frame to queue
                    try:
                        self.frame_queue.put((frame, current_time), timeout=0.1)
                    except queue.Full:
                        self.metrics.frames_dropped += 1
                        logger.warning("Frame queue full, dropping frame")
                
                else:
                    # Frame capture failed
                    consecutive_failures += 1
                    logger.warning(f"Frame capture failed (consecutive failures: {consecutive_failures})")
                    
                    if consecutive_failures >= max_consecutive_failures:
                        logger.error("Too many consecutive frame failures, triggering reconnection")
                        with self.state_lock:
                            self.state = ConnectionState.ERROR
                        consecutive_failures = 0
                        continue
                
                # Check for timeout
                if current_time - self.last_successful_frame_time > self.config.read_timeout:
                    logger.warning("Frame timeout detected, triggering reconnection")
                    with self.state_lock:
                        self.state = ConnectionState.ERROR
                    continue
                
            except Exception as e:
                logger.error(f"Error in capture loop: {e}")
                consecutive_failures += 1
                if consecutive_failures >= max_consecutive_failures:
                    with self.state_lock:
                        self.state = ConnectionState.ERROR
                    consecutive_failures = 0
                time.sleep(0.1)

    def start(self) -> bool:
        """Start the RTSP stream capture"""
        if self.capture_thread and self.capture_thread.is_alive():
            logger.warning("Capture already running")
            return False
        
        logger.info("Starting RTSP capture")
        self.stop_event.clear()
        
        # Initial connection
        with self.state_lock:
            self.state = ConnectionState.CONNECTING
        
        if not self._create_connection():
            with self.state_lock:
                self.state = ConnectionState.ERROR
            return False
        
        with self.state_lock:
            self.state = ConnectionState.CONNECTED
        
        # Start capture thread
        self.capture_thread = threading.Thread(target=self._capture_frames, daemon=True)
        self.capture_thread.start()
        
        logger.info("RTSP capture started successfully")
        return True

    def stop(self) -> None:
        """Stop the RTSP stream capture"""
        logger.info("Stopping RTSP capture")
        self.stop_event.set()
        
        if self.capture_thread and self.capture_thread.is_alive():
            self.capture_thread.join(timeout=5)
        
        if self.cap:
            self.cap.release()
            self.cap = None
        
        with self.state_lock:
            self.state = ConnectionState.DISCONNECTED
        
        logger.info("RTSP capture stopped")

    def get_frame(self, timeout: float = 1.0) -> Optional[tuple]:
        """Get the latest frame from the stream"""
        try:
            return self.frame_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def get_latest_frame(self) -> Optional[tuple]:
        """Get the most recent frame, discarding older ones"""
        latest_frame = None
        
        # Get all frames from queue, keeping only the latest
        while True:
            try:
                frame_data = self.frame_queue.get_nowait()
                if latest_frame:
                    self.metrics.frames_dropped += 1  # Count discarded frames
                latest_frame = frame_data
            except queue.Empty:
                break
        
        return latest_frame

    def get_metrics(self) -> StreamMetrics:
        """Get current stream metrics"""
        current_time = time.time()
        self.metrics.connection_uptime = current_time - self.start_time
        self.metrics.last_frame_time = self.last_successful_frame_time
        
        # Calculate packet loss rate
        total_frames = self.metrics.frames_received + self.metrics.frames_dropped
        if total_frames > 0:
            self.metrics.packet_loss_rate = self.metrics.frames_dropped / total_frames
        
        return self.metrics

    def get_state(self) -> ConnectionState:
        """Get current connection state"""
        with self.state_lock:
            return self.state

    def is_connected(self) -> bool:
        """Check if stream is currently connected"""
        return self.get_state() == ConnectionState.CONNECTED

    def reset_metrics(self) -> None:
        """Reset stream metrics"""
        self.metrics = StreamMetrics()
        self.frame_count = 0
        self.start_time = time.time()


# Example usage and testing
if __name__ == "__main__":
    # Example configuration for different network conditions
    
    # High-quality network (low latency, reliable)
    high_quality_config = RTSPConfig(
        rtsp_url="rtsp://your_camera_ip:554/stream",
        buffer_size=1,
        frame_queue_size=5,
        transport_protocol="tcp",
        reconnect_delay=1.0,
        target_fps=30
    )
    
    # Poor network (high latency, packet loss)
    poor_network_config = RTSPConfig(
        rtsp_url="rtsp://your_camera_ip:554/stream",
        buffer_size=3,
        frame_queue_size=20,
        transport_protocol="tcp",
        reconnect_delay=5.0,
        exponential_backoff=True,
        max_reconnect_delay=60.0,
        target_fps=15,
        frame_drop_threshold=0.3
    )
    
    def frame_callback(frame, timestamp):
        """Example frame callback"""
        print(f"Received frame at {timestamp}, shape: {frame.shape}")
    
    # Create handler
    handler = RTSPPacketLossHandler(high_quality_config, frame_callback)
    
    try:
        # Start capture
        if handler.start():
            print("RTSP capture started")
            
            # Process frames
            for i in range(100):
                frame_data = handler.get_latest_frame()
                if frame_data:
                    frame, timestamp = frame_data
                    print(f"Processing frame {i}, timestamp: {timestamp}")
                    
                    # Your frame processing here
                    # cv2.imshow("RTSP Stream", frame)
                    # if cv2.waitKey(1) & 0xFF == ord('q'):
                    #     break
                
                time.sleep(0.033)  # ~30 FPS
                
                # Print metrics every 10 frames
                if i % 10 == 0:
                    metrics = handler.get_metrics()
                    print(f"Metrics - FPS: {metrics.avg_fps:.1f}, "
                          f"Dropped: {metrics.frames_dropped}, "
                          f"Reconnects: {metrics.reconnection_count}")
        
    except KeyboardInterrupt:
        print("Interrupted by user")
    finally:
        handler.stop()
        print("Handler stopped")


