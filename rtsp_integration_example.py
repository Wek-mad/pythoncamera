"""
RTSP Packet Loss Integration Example
==================================

Complete example showing how to integrate all packet loss mitigation components
with your existing camera application.
"""

import cv2
import time
import tkinter as tk
from tkinter import ttk
import threading
from typing import Optional
import logging

# Import our packet loss handling modules
from rtsp_packet_loss_handler import RTSPPacketLossHandler, RTSPConfig, ConnectionState
from rtsp_adaptive_buffer import NetworkQualityMonitor, NetworkQuality

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RTSPCameraApp:
    """
    Example application integrating RTSP packet loss handling
    """
    
    def __init__(self, rtsp_url: str):
        self.rtsp_url = rtsp_url
        
        # Create GUI
        self.root = tk.Tk()
        self.root.title("RTSP Camera with Packet Loss Mitigation")
        self.root.geometry("800x600")
        
        # RTSP handler and monitor
        self.rtsp_handler: Optional[RTSPPacketLossHandler] = None
        self.network_monitor: Optional[NetworkQualityMonitor] = None
        
        # GUI components
        self.setup_gui()
        
        # Current frame
        self.current_frame = None
        self.frame_lock = threading.Lock()
        
        # Display update timer
        self.update_display_timer = None
        
    def setup_gui(self):
        """Setup the GUI components"""
        # Control frame
        control_frame = ttk.Frame(self.root)
        control_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Connection controls
        ttk.Label(control_frame, text="RTSP URL:").pack(side=tk.LEFT)
        self.url_entry = ttk.Entry(control_frame, width=40)
        self.url_entry.insert(0, self.rtsp_url)
        self.url_entry.pack(side=tk.LEFT, padx=5)
        
        self.connect_button = ttk.Button(control_frame, text="Connect", command=self.connect_camera)
        self.connect_button.pack(side=tk.LEFT, padx=5)
        
        self.disconnect_button = ttk.Button(control_frame, text="Disconnect", command=self.disconnect_camera)
        self.disconnect_button.pack(side=tk.LEFT, padx=5)
        self.disconnect_button.config(state=tk.DISABLED)
        
        # Network quality frame
        quality_frame = ttk.LabelFrame(self.root, text="Network Quality")
        quality_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.quality_label = ttk.Label(quality_frame, text="Quality: Unknown")
        self.quality_label.pack(side=tk.LEFT, padx=5)
        
        self.fps_label = ttk.Label(quality_frame, text="FPS: 0.0")
        self.fps_label.pack(side=tk.LEFT, padx=5)
        
        self.packet_loss_label = ttk.Label(quality_frame, text="Packet Loss: 0.0%")
        self.packet_loss_label.pack(side=tk.LEFT, padx=5)
        
        # Configuration frame
        config_frame = ttk.LabelFrame(self.root, text="Configuration")
        config_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Network quality preset
        ttk.Label(config_frame, text="Network Preset:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.preset_var = tk.StringVar(value="auto")
        preset_combo = ttk.Combobox(config_frame, textvariable=self.preset_var, 
                                   values=["auto", "excellent", "good", "fair", "poor"])
        preset_combo.grid(row=0, column=1, padx=5)
        preset_combo.bind("<<ComboboxSelected>>", self.on_preset_change)
        
        # Transport protocol
        ttk.Label(config_frame, text="Transport:").grid(row=0, column=2, sticky=tk.W, padx=5)
        self.transport_var = tk.StringVar(value="tcp")
        transport_combo = ttk.Combobox(config_frame, textvariable=self.transport_var,
                                     values=["tcp", "udp"])
        transport_combo.grid(row=0, column=3, padx=5)
        
        # Buffer size
        ttk.Label(config_frame, text="Buffer Size:").grid(row=1, column=0, sticky=tk.W, padx=5)
        self.buffer_var = tk.StringVar(value="auto")
        self.buffer_entry = ttk.Entry(config_frame, textvariable=self.buffer_var, width=10)
        self.buffer_entry.grid(row=1, column=1, padx=5)
        
        # Frame queue size
        ttk.Label(config_frame, text="Queue Size:").grid(row=1, column=2, sticky=tk.W, padx=5)
        self.queue_var = tk.StringVar(value="10")
        self.queue_entry = ttk.Entry(config_frame, textvariable=self.queue_var, width=10)
        self.queue_entry.grid(row=1, column=3, padx=5)
        
        # Status frame
        status_frame = ttk.LabelFrame(self.root, text="Status")
        status_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.status_label = ttk.Label(status_frame, text="Status: Disconnected")
        self.status_label.pack(side=tk.LEFT, padx=5)
        
        self.reconnect_label = ttk.Label(status_frame, text="Reconnects: 0")
        self.reconnect_label.pack(side=tk.LEFT, padx=5)
        
        # Video frame
        self.video_label = ttk.Label(self.root, text="No video feed")
        self.video_label.pack(expand=True, fill=tk.BOTH, padx=10, pady=5)
        
        # Log frame
        log_frame = ttk.LabelFrame(self.root, text="Log")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        self.log_text = tk.Text(log_frame, height=8)
        log_scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scrollbar.set)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    def log_message(self, message: str):
        """Add message to log"""
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()
    
    def get_config_from_preset(self, preset: str) -> RTSPConfig:
        """Get RTSP configuration based on network preset"""
        url = self.url_entry.get()
        transport = self.transport_var.get()
        
        if preset == "excellent":
            return RTSPConfig(
                rtsp_url=url,
                buffer_size=1,
                frame_queue_size=5,
                transport_protocol=transport,
                reconnect_delay=1.0,
                target_fps=30,
                frame_drop_threshold=0.1
            )
        elif preset == "good":
            return RTSPConfig(
                rtsp_url=url,
                buffer_size=2,
                frame_queue_size=8,
                transport_protocol=transport,
                reconnect_delay=2.0,
                target_fps=25,
                frame_drop_threshold=0.2
            )
        elif preset == "fair":
            return RTSPConfig(
                rtsp_url=url,
                buffer_size=4,
                frame_queue_size=15,
                transport_protocol=transport,
                reconnect_delay=5.0,
                target_fps=20,
                frame_drop_threshold=0.4
            )
        elif preset == "poor":
            return RTSPConfig(
                rtsp_url=url,
                buffer_size=8,
                frame_queue_size=25,
                transport_protocol=transport,
                reconnect_delay=10.0,
                exponential_backoff=True,
                max_reconnect_delay=120.0,
                target_fps=15,
                frame_drop_threshold=0.7
            )
        else:  # auto
            # Start with good defaults, let adaptive system adjust
            return RTSPConfig(
                rtsp_url=url,
                buffer_size=3,
                frame_queue_size=10,
                transport_protocol=transport,
                reconnect_delay=3.0,
                exponential_backoff=True,
                target_fps=25,
                frame_drop_threshold=0.3
            )
    
    def on_preset_change(self, event=None):
        """Handle preset change"""
        preset = self.preset_var.get()
        self.log_message(f"Changed network preset to: {preset}")
        
        if preset != "auto":
            config = self.get_config_from_preset(preset)
            self.buffer_var.set(str(config.buffer_size))
            self.queue_var.set(str(config.frame_queue_size))
    
    def on_network_quality_change(self, old_quality: NetworkQuality, new_quality: NetworkQuality):
        """Handle network quality changes"""
        self.log_message(f"Network quality changed: {old_quality.value} -> {new_quality.value}")
        
        # Update GUI
        self.root.after(0, lambda: self.quality_label.config(text=f"Quality: {new_quality.value.title()}"))
        
        # Auto-adjust configuration if in auto mode
        if self.preset_var.get() == "auto" and self.rtsp_handler:
            recommendations = self.network_monitor.get_current_recommendations()
            
            # Update buffer size (this would require recreating the handler)
            self.log_message(f"Recommended buffer size: {recommendations['buffer_size']}")
    
    def connect_camera(self):
        """Connect to RTSP camera"""
        try:
            # Get configuration
            preset = self.preset_var.get()
            config = self.get_config_from_preset(preset)
            
            # Override with manual settings if not auto
            if self.buffer_var.get() != "auto":
                try:
                    config.buffer_size = int(self.buffer_var.get())
                except ValueError:
                    pass
            
            try:
                config.frame_queue_size = int(self.queue_var.get())
            except ValueError:
                pass
            
            self.log_message(f"Connecting to {config.rtsp_url}")
            self.log_message(f"Config: Buffer={config.buffer_size}, Queue={config.frame_queue_size}, Transport={config.transport_protocol}")
            
            # Create RTSP handler
            self.rtsp_handler = RTSPPacketLossHandler(config)
            
            # Create network monitor
            self.network_monitor = NetworkQualityMonitor(update_interval=3.0)
            self.network_monitor.add_quality_change_callback(self.on_network_quality_change)
            
            # Start connection
            if self.rtsp_handler.start():
                self.network_monitor.start_monitoring()
                
                self.log_message("Connected successfully")
                self.connect_button.config(state=tk.DISABLED)
                self.disconnect_button.config(state=tk.NORMAL)
                self.status_label.config(text="Status: Connected")
                
                # Start display updates
                self.start_display_updates()
            else:
                self.log_message("Failed to connect")
                self.rtsp_handler = None
                self.network_monitor = None
        
        except Exception as e:
            self.log_message(f"Connection error: {e}")
            logger.error(f"Connection error: {e}")
    
    def disconnect_camera(self):
        """Disconnect from RTSP camera"""
        if self.rtsp_handler:
            self.log_message("Disconnecting...")
            
            # Stop display updates
            if self.update_display_timer:
                self.root.after_cancel(self.update_display_timer)
                self.update_display_timer = None
            
            # Stop monitoring and handler
            if self.network_monitor:
                self.network_monitor.stop_monitoring()
                self.network_monitor = None
            
            self.rtsp_handler.stop()
            self.rtsp_handler = None
            
            # Update GUI
            self.connect_button.config(state=tk.NORMAL)
            self.disconnect_button.config(state=tk.DISABLED)
            self.status_label.config(text="Status: Disconnected")
            self.video_label.config(image="", text="No video feed")
            
            self.log_message("Disconnected")
    
    def start_display_updates(self):
        """Start periodic display updates"""
        self.update_display()
    
    def update_display(self):
        """Update video display and metrics"""
        if not self.rtsp_handler:
            return
        
        try:
            # Get latest frame
            frame_data = self.rtsp_handler.get_latest_frame()
            
            if frame_data:
                frame, timestamp = frame_data
                
                # Update network metrics
                if self.network_monitor:
                    metrics = self.rtsp_handler.get_metrics()
                    self.network_monitor.update_frame_metrics(
                        timestamp, 
                        metrics.packet_loss_rate
                    )
                
                # Convert frame for display (resize for GUI)
                display_frame = cv2.resize(frame, (640, 480))
                display_frame = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
                
                # Convert to PhotoImage
                from PIL import Image, ImageTk
                image = Image.fromarray(display_frame)
                photo = ImageTk.PhotoImage(image)
                
                # Update display
                self.video_label.config(image=photo, text="")
                self.video_label.image = photo  # Keep a reference
            
            # Update metrics display
            if self.rtsp_handler:
                metrics = self.rtsp_handler.get_metrics()
                state = self.rtsp_handler.get_state()
                
                self.fps_label.config(text=f"FPS: {metrics.avg_fps:.1f}")
                self.packet_loss_label.config(text=f"Packet Loss: {metrics.packet_loss_rate*100:.1f}%")
                self.reconnect_label.config(text=f"Reconnects: {metrics.reconnection_count}")
                self.status_label.config(text=f"Status: {state.value.title()}")
        
        except Exception as e:
            logger.error(f"Display update error: {e}")
        
        # Schedule next update
        self.update_display_timer = self.root.after(100, self.update_display)  # 10 FPS display
    
    def run(self):
        """Run the application"""
        self.log_message("Application started")
        self.log_message("Enter RTSP URL and click Connect")
        
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            pass
        finally:
            if self.rtsp_handler:
                self.disconnect_camera()


# Configuration presets for different scenarios
RTSP_PRESETS = {
    "local_camera": {
        "url": "rtsp://192.168.1.100:554/stream",
        "description": "Local network camera with good connection"
    },
    "remote_camera": {
        "url": "rtsp://remote.example.com:554/stream",
        "description": "Remote camera over internet"
    },
    "wifi_camera": {
        "url": "rtsp://192.168.1.200:554/stream", 
        "description": "WiFi camera with potential packet loss"
    },
    "mobile_hotspot": {
        "url": "rtsp://camera.mobile.com:554/stream",
        "description": "Camera over mobile connection"
    }
}


def create_rtsp_config_for_scenario(scenario: str, rtsp_url: str) -> RTSPConfig:
    """Create optimized RTSP configuration for specific scenarios"""
    
    base_config = RTSPConfig(rtsp_url=rtsp_url)
    
    if scenario == "low_latency":
        # Gaming/real-time applications
        base_config.buffer_size = 1
        base_config.frame_queue_size = 3
        base_config.frame_drop_threshold = 0.05
        base_config.target_fps = 60
        base_config.transport_protocol = "udp"
        
    elif scenario == "reliable_recording":
        # Recording applications where frame loss is critical
        base_config.buffer_size = 5
        base_config.frame_queue_size = 50
        base_config.frame_drop_threshold = 0.8
        base_config.target_fps = 30
        base_config.transport_protocol = "tcp"
        base_config.reconnect_delay = 1.0
        
    elif scenario == "mobile_network":
        # Mobile/cellular connections
        base_config.buffer_size = 8
        base_config.frame_queue_size = 20
        base_config.frame_drop_threshold = 0.6
        base_config.target_fps = 15
        base_config.transport_protocol = "tcp"
        base_config.exponential_backoff = True
        base_config.max_reconnect_delay = 120.0
        
    elif scenario == "wifi_unstable":
        # Unstable WiFi connections
        base_config.buffer_size = 6
        base_config.frame_queue_size = 25
        base_config.frame_drop_threshold = 0.4
        base_config.target_fps = 20
        base_config.transport_protocol = "tcp"
        base_config.reconnect_delay = 3.0
        
    return base_config


if __name__ == "__main__":
    # Example usage
    import sys
    
    # Default RTSP URL (replace with your camera's URL)
    default_url = "rtsp://192.168.1.100:554/stream"
    
    if len(sys.argv) > 1:
        rtsp_url = sys.argv[1]
    else:
        rtsp_url = default_url
    
    # Create and run application
    app = RTSPCameraApp(rtsp_url)
    
    try:
        app.run()
    except Exception as e:
        logger.error(f"Application error: {e}")
        print(f"Error: {e}")
        print("\nUsage: python rtsp_integration_example.py [rtsp_url]")
        print(f"Example: python rtsp_integration_example.py rtsp://192.168.1.100:554/stream")


