"""
RTSP Adaptive Buffering and Network Quality Manager
=================================================

This module provides adaptive buffering strategies that automatically adjust
based on network conditions and packet loss patterns.
"""

import time
import threading
import statistics
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import logging
from collections import deque

logger = logging.getLogger(__name__)

class NetworkQuality(Enum):
    EXCELLENT = "excellent"  # <1% packet loss, <50ms latency
    GOOD = "good"           # 1-3% packet loss, 50-100ms latency
    FAIR = "fair"           # 3-10% packet loss, 100-200ms latency
    POOR = "poor"           # >10% packet loss, >200ms latency

@dataclass
class NetworkMetrics:
    """Network quality metrics"""
    packet_loss_rate: float = 0.0
    avg_latency: float = 0.0
    jitter: float = 0.0
    bandwidth_utilization: float = 0.0
    frame_interval_variance: float = 0.0
    
class AdaptiveBufferManager:
    """
    Manages adaptive buffering based on network conditions
    """
    
    def __init__(self, initial_buffer_size: int = 3):
        self.current_buffer_size = initial_buffer_size
        self.min_buffer_size = 1
        self.max_buffer_size = 10
        
        # Metrics tracking
        self.frame_intervals: deque = deque(maxlen=100)
        self.packet_loss_history: deque = deque(maxlen=50)
        self.latency_history: deque = deque(maxlen=50)
        
        # Adaptation parameters
        self.adaptation_threshold = 0.05  # 5% change threshold
        self.stability_period = 10  # seconds before adaptation
        self.last_adaptation_time = time.time()
        
        self.lock = threading.Lock()
    
    def update_frame_timing(self, frame_timestamp: float) -> None:
        """Update frame timing metrics"""
        current_time = time.time()
        
        with self.lock:
            if self.frame_intervals:
                interval = current_time - self.frame_intervals[-1]
                self.frame_intervals.append(current_time)
            else:
                self.frame_intervals.append(current_time)
    
    def update_packet_loss(self, loss_rate: float) -> None:
        """Update packet loss metrics"""
        with self.lock:
            self.packet_loss_history.append(loss_rate)
    
    def update_latency(self, latency: float) -> None:
        """Update latency metrics"""
        with self.lock:
            self.latency_history.append(latency)
    
    def calculate_network_quality(self) -> NetworkQuality:
        """Calculate current network quality based on metrics"""
        with self.lock:
            if not self.packet_loss_history or not self.latency_history:
                return NetworkQuality.GOOD  # Default assumption
            
            avg_packet_loss = statistics.mean(self.packet_loss_history)
            avg_latency = statistics.mean(self.latency_history)
        
        # Classify network quality
        if avg_packet_loss < 0.01 and avg_latency < 50:
            return NetworkQuality.EXCELLENT
        elif avg_packet_loss < 0.03 and avg_latency < 100:
            return NetworkQuality.GOOD
        elif avg_packet_loss < 0.10 and avg_latency < 200:
            return NetworkQuality.FAIR
        else:
            return NetworkQuality.POOR
    
    def get_optimal_buffer_size(self) -> int:
        """Calculate optimal buffer size based on network conditions"""
        quality = self.calculate_network_quality()
        
        # Buffer size recommendations based on network quality
        buffer_recommendations = {
            NetworkQuality.EXCELLENT: 1,  # Minimal latency
            NetworkQuality.GOOD: 2,       # Low latency with some resilience
            NetworkQuality.FAIR: 4,       # Balanced approach
            NetworkQuality.POOR: 8        # High resilience
        }
        
        recommended_size = buffer_recommendations[quality]
        
        # Apply gradual adaptation to avoid oscillation
        current_time = time.time()
        if current_time - self.last_adaptation_time > self.stability_period:
            size_diff = abs(recommended_size - self.current_buffer_size)
            
            if size_diff > 0:
                # Gradual adaptation - move one step at a time
                if recommended_size > self.current_buffer_size:
                    self.current_buffer_size = min(
                        self.current_buffer_size + 1,
                        self.max_buffer_size
                    )
                else:
                    self.current_buffer_size = max(
                        self.current_buffer_size - 1,
                        self.min_buffer_size
                    )
                
                self.last_adaptation_time = current_time
                logger.info(f"Adapted buffer size to {self.current_buffer_size} "
                           f"for {quality.value} network quality")
        
        return self.current_buffer_size
    
    def get_frame_drop_threshold(self) -> float:
        """Get frame drop threshold based on network quality"""
        quality = self.calculate_network_quality()
        
        thresholds = {
            NetworkQuality.EXCELLENT: 0.1,  # Drop frames aggressively for low latency
            NetworkQuality.GOOD: 0.2,       # Moderate frame dropping
            NetworkQuality.FAIR: 0.4,       # More lenient frame dropping
            NetworkQuality.POOR: 0.7        # Keep most frames for stability
        }
        
        return thresholds[quality]
    
    def get_reconnection_strategy(self) -> Dict[str, float]:
        """Get reconnection parameters based on network quality"""
        quality = self.calculate_network_quality()
        
        strategies = {
            NetworkQuality.EXCELLENT: {
                "initial_delay": 1.0,
                "max_delay": 10.0,
                "backoff_multiplier": 1.5
            },
            NetworkQuality.GOOD: {
                "initial_delay": 2.0,
                "max_delay": 20.0,
                "backoff_multiplier": 2.0
            },
            NetworkQuality.FAIR: {
                "initial_delay": 5.0,
                "max_delay": 45.0,
                "backoff_multiplier": 2.0
            },
            NetworkQuality.POOR: {
                "initial_delay": 10.0,
                "max_delay": 120.0,
                "backoff_multiplier": 2.5
            }
        }
        
        return strategies[quality]
    
    def get_metrics(self) -> NetworkMetrics:
        """Get current network metrics"""
        with self.lock:
            metrics = NetworkMetrics()
            
            if self.packet_loss_history:
                metrics.packet_loss_rate = statistics.mean(self.packet_loss_history)
            
            if self.latency_history:
                metrics.avg_latency = statistics.mean(self.latency_history)
                if len(self.latency_history) > 1:
                    metrics.jitter = statistics.stdev(self.latency_history)
            
            if len(self.frame_intervals) > 1:
                intervals = [
                    self.frame_intervals[i] - self.frame_intervals[i-1]
                    for i in range(1, len(self.frame_intervals))
                ]
                if intervals:
                    metrics.frame_interval_variance = statistics.variance(intervals)
        
        return metrics


class ReconnectionManager:
    """
    Manages intelligent reconnection strategies with circuit breaker pattern
    """
    
    def __init__(self, buffer_manager: AdaptiveBufferManager):
        self.buffer_manager = buffer_manager
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = 0
        self.circuit_breaker_threshold = 5
        self.circuit_breaker_timeout = 60  # seconds
        self.is_circuit_open = False
        
        self.lock = threading.Lock()
    
    def should_attempt_reconnection(self) -> bool:
        """Determine if reconnection should be attempted based on circuit breaker"""
        with self.lock:
            current_time = time.time()
            
            # Check if circuit breaker is open
            if self.is_circuit_open:
                if current_time - self.last_failure_time > self.circuit_breaker_timeout:
                    # Try to close circuit breaker
                    self.is_circuit_open = False
                    self.failure_count = 0
                    logger.info("Circuit breaker reset - attempting reconnection")
                    return True
                else:
                    return False
            
            return True
    
    def record_connection_success(self) -> None:
        """Record successful connection"""
        with self.lock:
            self.success_count += 1
            self.failure_count = 0
            self.is_circuit_open = False
            logger.debug(f"Connection success recorded (total: {self.success_count})")
    
    def record_connection_failure(self) -> None:
        """Record connection failure and update circuit breaker state"""
        with self.lock:
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.circuit_breaker_threshold:
                self.is_circuit_open = True
                logger.warning(f"Circuit breaker opened after {self.failure_count} failures")
    
    def get_reconnection_delay(self) -> float:
        """Get appropriate reconnection delay based on network quality"""
        strategy = self.buffer_manager.get_reconnection_strategy()
        
        # Calculate delay with exponential backoff
        base_delay = strategy["initial_delay"]
        max_delay = strategy["max_delay"]
        multiplier = strategy["backoff_multiplier"]
        
        delay = min(base_delay * (multiplier ** min(self.failure_count, 10)), max_delay)
        
        return delay
    
    def reset(self) -> None:
        """Reset reconnection state"""
        with self.lock:
            self.failure_count = 0
            self.success_count = 0
            self.is_circuit_open = False


class NetworkQualityMonitor:
    """
    Monitors network quality and provides recommendations
    """
    
    def __init__(self, update_interval: float = 5.0):
        self.update_interval = update_interval
        self.buffer_manager = AdaptiveBufferManager()
        self.reconnection_manager = ReconnectionManager(self.buffer_manager)
        
        self.monitoring_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        self.callbacks: List[callable] = []
        
        self.last_quality = NetworkQuality.GOOD
    
    def add_quality_change_callback(self, callback: callable) -> None:
        """Add callback for network quality changes"""
        self.callbacks.append(callback)
    
    def _notify_quality_change(self, old_quality: NetworkQuality, new_quality: NetworkQuality) -> None:
        """Notify callbacks about quality changes"""
        for callback in self.callbacks:
            try:
                callback(old_quality, new_quality)
            except Exception as e:
                logger.error(f"Error in quality change callback: {e}")
    
    def _monitor_loop(self) -> None:
        """Main monitoring loop"""
        while not self.stop_event.is_set():
            try:
                current_quality = self.buffer_manager.calculate_network_quality()
                
                if current_quality != self.last_quality:
                    logger.info(f"Network quality changed: {self.last_quality.value} -> {current_quality.value}")
                    self._notify_quality_change(self.last_quality, current_quality)
                    self.last_quality = current_quality
                
                # Log current metrics
                metrics = self.buffer_manager.get_metrics()
                logger.debug(f"Network metrics - Loss: {metrics.packet_loss_rate:.3f}, "
                           f"Latency: {metrics.avg_latency:.1f}ms, "
                           f"Jitter: {metrics.jitter:.1f}ms")
                
                time.sleep(self.update_interval)
                
            except Exception as e:
                logger.error(f"Error in network monitoring loop: {e}")
                time.sleep(1)
    
    def start_monitoring(self) -> None:
        """Start network quality monitoring"""
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            return
        
        self.stop_event.clear()
        self.monitoring_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitoring_thread.start()
        logger.info("Network quality monitoring started")
    
    def stop_monitoring(self) -> None:
        """Stop network quality monitoring"""
        self.stop_event.set()
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            self.monitoring_thread.join(timeout=5)
        logger.info("Network quality monitoring stopped")
    
    def update_frame_metrics(self, timestamp: float, packet_loss: float, latency: float = None) -> None:
        """Update metrics from frame processing"""
        self.buffer_manager.update_frame_timing(timestamp)
        self.buffer_manager.update_packet_loss(packet_loss)
        
        if latency is not None:
            self.buffer_manager.update_latency(latency)
    
    def get_current_recommendations(self) -> Dict[str, any]:
        """Get current configuration recommendations"""
        return {
            "buffer_size": self.buffer_manager.get_optimal_buffer_size(),
            "frame_drop_threshold": self.buffer_manager.get_frame_drop_threshold(),
            "reconnection_strategy": self.buffer_manager.get_reconnection_strategy(),
            "network_quality": self.buffer_manager.calculate_network_quality(),
            "should_reconnect": self.reconnection_manager.should_attempt_reconnection(),
            "reconnection_delay": self.reconnection_manager.get_reconnection_delay()
        }


# Example usage
if __name__ == "__main__":
    # Create network quality monitor
    monitor = NetworkQualityMonitor(update_interval=2.0)
    
    # Add callback for quality changes
    def on_quality_change(old_quality, new_quality):
        print(f"Network quality changed: {old_quality.value} -> {new_quality.value}")
        recommendations = monitor.get_current_recommendations()
        print(f"New recommendations: {recommendations}")
    
    monitor.add_quality_change_callback(on_quality_change)
    
    try:
        # Start monitoring
        monitor.start_monitoring()
        
        # Simulate network conditions
        for i in range(20):
            # Simulate varying packet loss and latency
            packet_loss = 0.01 + (i % 10) * 0.02  # 1% to 20% packet loss
            latency = 50 + (i % 5) * 30  # 50ms to 200ms latency
            
            monitor.update_frame_metrics(time.time(), packet_loss, latency)
            
            if i % 5 == 0:
                recommendations = monitor.get_current_recommendations()
                print(f"Current recommendations: {recommendations}")
            
            time.sleep(1)
    
    except KeyboardInterrupt:
        print("Interrupted by user")
    finally:
        monitor.stop_monitoring()


