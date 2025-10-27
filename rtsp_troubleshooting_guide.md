# RTSP Packet Loss Troubleshooting Guide

## Overview

This guide provides comprehensive solutions for dealing with RTSP camera packet loss issues. The provided modules offer adaptive buffering, intelligent reconnection strategies, and network quality monitoring.

## Quick Start

### 1. Basic Integration

```python
from rtsp_packet_loss_handler import RTSPPacketLossHandler, RTSPConfig

# Create configuration
config = RTSPConfig(
    rtsp_url="rtsp://your_camera_ip:554/stream",
    buffer_size=3,
    frame_queue_size=10,
    transport_protocol="tcp"
)

# Create handler
handler = RTSPPacketLossHandler(config)

# Start capture
if handler.start():
    # Process frames
    while True:
        frame_data = handler.get_latest_frame()
        if frame_data:
            frame, timestamp = frame_data
            # Process your frame here
            cv2.imshow("RTSP Stream", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

handler.stop()
```

### 2. With Adaptive Network Monitoring

```python
from rtsp_adaptive_buffer import NetworkQualityMonitor

# Create monitor
monitor = NetworkQualityMonitor()

# Add callback for quality changes
def on_quality_change(old_quality, new_quality):
    print(f"Network quality: {old_quality.value} -> {new_quality.value}")

monitor.add_quality_change_callback(on_quality_change)
monitor.start_monitoring()

# Update metrics during frame processing
monitor.update_frame_metrics(timestamp, packet_loss_rate, latency)
```

## Common Packet Loss Scenarios and Solutions

### 1. High Packet Loss (>10%)

**Symptoms:**
- Frequent frame drops
- Choppy video playback
- Frequent reconnections

**Solutions:**
```python
config = RTSPConfig(
    rtsp_url="rtsp://your_camera",
    buffer_size=8,           # Higher buffer for resilience
    frame_queue_size=25,     # Larger queue
    transport_protocol="tcp", # TCP for reliability
    frame_drop_threshold=0.7, # Keep more frames
    reconnect_delay=10.0,    # Longer delays between reconnects
    exponential_backoff=True,
    max_reconnect_delay=120.0
)
```

### 2. Network Jitter/Unstable Connection

**Symptoms:**
- Variable frame rates
- Intermittent connection drops
- Inconsistent video quality

**Solutions:**
```python
config = RTSPConfig(
    rtsp_url="rtsp://your_camera",
    buffer_size=5,           # Moderate buffer
    frame_queue_size=15,     # Medium queue
    transport_protocol="tcp",
    reconnect_delay=3.0,
    exponential_backoff=True
)
```

### 3. Low Latency Requirements

**Symptoms:**
- Need real-time video
- Can tolerate some frame drops
- Gaming or interactive applications

**Solutions:**
```python
config = RTSPConfig(
    rtsp_url="rtsp://your_camera",
    buffer_size=1,           # Minimal buffer
    frame_queue_size=3,      # Small queue
    transport_protocol="udp", # UDP for speed
    frame_drop_threshold=0.1, # Drop frames aggressively
    target_fps=60
)
```

### 4. Mobile/Cellular Networks

**Symptoms:**
- High latency
- Variable bandwidth
- Frequent connection issues

**Solutions:**
```python
config = RTSPConfig(
    rtsp_url="rtsp://your_camera",
    buffer_size=8,
    frame_queue_size=20,
    transport_protocol="tcp",
    frame_drop_threshold=0.6,
    target_fps=15,           # Lower FPS for bandwidth
    reconnect_delay=10.0,
    exponential_backoff=True,
    max_reconnect_delay=300.0 # Very long max delay
)
```

## Configuration Parameters Explained

### Buffer Size (`buffer_size`)
- **1**: Minimal latency, suitable for real-time applications
- **3-5**: Balanced approach for most applications
- **8-10**: High resilience for poor network conditions

### Frame Queue Size (`frame_queue_size`)
- **3-5**: Low latency applications
- **10-15**: Standard applications
- **20-50**: Recording or high-reliability applications

### Transport Protocol (`transport_protocol`)
- **TCP**: Reliable, ordered delivery. Better for poor networks
- **UDP**: Faster, lower latency. Better for stable networks

### Frame Drop Threshold (`frame_drop_threshold`)
- **0.1-0.2**: Aggressive dropping for low latency
- **0.3-0.5**: Balanced approach
- **0.6-0.8**: Conservative dropping for reliability

## Network Quality Monitoring

The adaptive buffer system automatically adjusts based on network conditions:

```python
from rtsp_adaptive_buffer import NetworkQualityMonitor, NetworkQuality

monitor = NetworkQualityMonitor()
monitor.start_monitoring()

# Get current recommendations
recommendations = monitor.get_current_recommendations()
print(f"Recommended buffer size: {recommendations['buffer_size']}")
print(f"Network quality: {recommendations['network_quality'].value}")
```

### Network Quality Levels

1. **Excellent** (<1% loss, <50ms latency)
   - Buffer size: 1
   - Frame drop threshold: 0.1
   - Reconnect delay: 1.0s

2. **Good** (1-3% loss, 50-100ms latency)
   - Buffer size: 2
   - Frame drop threshold: 0.2
   - Reconnect delay: 2.0s

3. **Fair** (3-10% loss, 100-200ms latency)
   - Buffer size: 4
   - Frame drop threshold: 0.4
   - Reconnect delay: 5.0s

4. **Poor** (>10% loss, >200ms latency)
   - Buffer size: 8
   - Frame drop threshold: 0.7
   - Reconnect delay: 10.0s

## Troubleshooting Steps

### Step 1: Check Network Connectivity

```bash
# Ping camera
ping your_camera_ip

# Test RTSP stream with ffmpeg
ffmpeg -i rtsp://your_camera_ip:554/stream -t 10 -f null -

# Check network statistics
netstat -i
```

### Step 2: Test Different Configurations

```python
# Test with different transport protocols
configs = [
    RTSPConfig(rtsp_url="rtsp://camera", transport_protocol="tcp"),
    RTSPConfig(rtsp_url="rtsp://camera", transport_protocol="udp")
]

for config in configs:
    handler = RTSPPacketLossHandler(config)
    if handler.start():
        print(f"Success with {config.transport_protocol}")
        # Test for 10 seconds
        time.sleep(10)
        metrics = handler.get_metrics()
        print(f"FPS: {metrics.avg_fps}, Loss: {metrics.packet_loss_rate}")
        handler.stop()
```

### Step 3: Monitor Network Quality

```python
monitor = NetworkQualityMonitor(update_interval=1.0)
monitor.start_monitoring()

# Run for 60 seconds to collect metrics
time.sleep(60)

metrics = monitor.buffer_manager.get_metrics()
print(f"Average packet loss: {metrics.packet_loss_rate}")
print(f"Average latency: {metrics.avg_latency}ms")
print(f"Jitter: {metrics.jitter}ms")
```

### Step 4: Use Circuit Breaker Pattern

The reconnection manager includes a circuit breaker to prevent excessive reconnection attempts:

```python
from rtsp_adaptive_buffer import ReconnectionManager, AdaptiveBufferManager

buffer_manager = AdaptiveBufferManager()
reconnection_manager = ReconnectionManager(buffer_manager)

# Check if reconnection should be attempted
if reconnection_manager.should_attempt_reconnection():
    # Attempt reconnection
    if connection_successful:
        reconnection_manager.record_connection_success()
    else:
        reconnection_manager.record_connection_failure()
```

## Performance Optimization

### For CPU-Constrained Systems

```python
config = RTSPConfig(
    rtsp_url="rtsp://camera",
    target_fps=15,           # Lower FPS
    frame_queue_size=5,      # Smaller queue
    opencv_backend=cv2.CAP_GSTREAMER  # Try different backend
)
```

### For Memory-Constrained Systems

```python
config = RTSPConfig(
    rtsp_url="rtsp://camera",
    frame_queue_size=3,      # Minimal queue
    buffer_size=1,           # Minimal buffer
    frame_drop_threshold=0.2  # Drop frames early
)
```

### For Bandwidth-Constrained Networks

```python
config = RTSPConfig(
    rtsp_url="rtsp://camera",
    target_fps=10,           # Very low FPS
    transport_protocol="tcp",
    frame_drop_threshold=0.5,
    reconnect_delay=15.0     # Longer delays
)
```

## Integration with Existing Applications

### Replace OpenCV VideoCapture

```python
# Old code:
# cap = cv2.VideoCapture("rtsp://camera")
# ret, frame = cap.read()

# New code:
handler = RTSPPacketLossHandler(config)
handler.start()
frame_data = handler.get_latest_frame()
if frame_data:
    frame, timestamp = frame_data
```

### Integration with Threading

```python
import threading
import queue

class CameraThread(threading.Thread):
    def __init__(self, rtsp_url):
        super().__init__(daemon=True)
        self.handler = RTSPPacketLossHandler(RTSPConfig(rtsp_url=rtsp_url))
        self.frame_queue = queue.Queue(maxsize=10)
        self.stop_event = threading.Event()
    
    def run(self):
        self.handler.start()
        while not self.stop_event.is_set():
            frame_data = self.handler.get_latest_frame()
            if frame_data:
                try:
                    self.frame_queue.put_nowait(frame_data)
                except queue.Full:
                    # Drop oldest frame
                    try:
                        self.frame_queue.get_nowait()
                        self.frame_queue.put_nowait(frame_data)
                    except queue.Empty:
                        pass
        self.handler.stop()
    
    def get_frame(self):
        try:
            return self.frame_queue.get_nowait()
        except queue.Empty:
            return None
    
    def stop(self):
        self.stop_event.set()
```

## Common Issues and Solutions

### Issue: "Connection timeout"
**Solution:** Increase `connection_timeout` and check network connectivity

### Issue: "Too many reconnection attempts"
**Solution:** Adjust `max_reconnect_attempts` or use circuit breaker pattern

### Issue: "High CPU usage"
**Solution:** Reduce `target_fps` and `frame_queue_size`

### Issue: "Memory usage growing"
**Solution:** Reduce `frame_queue_size` and increase `frame_drop_threshold`

### Issue: "Choppy video playback"
**Solution:** Increase `buffer_size` and use TCP transport

### Issue: "High latency"
**Solution:** Reduce `buffer_size`, use UDP transport, increase `frame_drop_threshold`

## Best Practices

1. **Start with conservative settings** and gradually optimize
2. **Monitor network quality** continuously
3. **Use TCP for reliability**, UDP for speed
4. **Implement proper error handling** for all network operations
5. **Log metrics** for troubleshooting
6. **Test under various network conditions**
7. **Use circuit breaker pattern** to prevent resource exhaustion
8. **Implement graceful degradation** when network quality drops

## Example Complete Implementation

See `rtsp_integration_example.py` for a complete GUI application that demonstrates all these concepts in action.


