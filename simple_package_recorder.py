import cv2
import tkinter as tk
from tkinter import messagebox, ttk, filedialog
from pyzbar import pyzbar
import threading
import datetime
import os
import time
from PIL import Image, ImageTk
import numpy as np

class PackageRecorderApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Package Recording App")
        self.root.geometry("800x700")
        
        # Video capture objects
        self.cap = None
        self.recording = False
        self.video_writer = None
        self.current_qr_code = None
        
        # Recording settings - Default to 9:16 aspect ratio
        self.save_directory = "recordings"
        self.video_format = "9:16"  # Can be "9:16" or "16:9"
        self.last_qr_code = None  # Remember last scanned QR code
        self.auto_delete_enabled = True  # Auto-delete files older than 16 days
        self.auto_delete_days = 16  # Days after which files are auto-deleted
        
        # Recording timing control  
        self.frame_count = 0
        self.target_fps = 15.0  # Reduced from 30.0 for less intensive recording
        
        self.set_video_dimensions()
        
        # Create output directory
        if not os.path.exists(self.save_directory):
            os.makedirs(self.save_directory)
        
        # Keyboard bindings
        self.root.bind('<KeyPress-space>', self.on_space_pressed)
        self.root.focus_set()  # Allow the window to receive key events
        
        self.setup_ui()
        self.start_camera()
    
    def set_video_dimensions(self):
        """Set video dimensions based on selected format"""
        if self.video_format == "9:16":
            self.video_width = 720   # 9:16 ratio (720x1280) - Higher resolution
            self.video_height = 1280
        else:  # 16:9
            self.video_width = 1280  # 16:9 ratio (1280x720) - Higher resolution
            self.video_height = 720
    
    def setup_ui(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Camera display
        self.camera_label = ttk.Label(main_frame, text="Camera Feed")
        self.camera_label.grid(row=0, column=0, columnspan=2, pady=10)
        
        # Status labels
        self.status_label = ttk.Label(main_frame, text="Status: Waiting for QR code...")
        self.status_label.grid(row=1, column=0, columnspan=2, pady=5)
        
        self.qr_label = ttk.Label(main_frame, text="QR Code: None detected")
        self.qr_label.grid(row=2, column=0, columnspan=2, pady=5)
        
        # Settings frame
        settings_frame = ttk.LabelFrame(main_frame, text="Recording Settings", padding="10")
        settings_frame.grid(row=3, column=0, columnspan=2, pady=10, sticky=(tk.W, tk.E))
        
        # Video format selection
        format_label = ttk.Label(settings_frame, text="Video Format:")
        format_label.grid(row=0, column=0, pady=5, sticky=tk.W)
        
        self.format_var = tk.StringVar(value=self.video_format)
        format_frame = ttk.Frame(settings_frame)
        format_frame.grid(row=0, column=1, pady=5, sticky=tk.W)
        
        ttk.Radiobutton(format_frame, text="9:16 (Vertical)", variable=self.format_var, 
                       value="9:16", command=self.change_format).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(format_frame, text="16:9 (Horizontal)", variable=self.format_var, 
                       value="16:9", command=self.change_format).pack(side=tk.LEFT, padx=5)
        
        # Save directory frame
        dir_frame = ttk.LabelFrame(main_frame, text="Save Directory", padding="10")
        dir_frame.grid(row=4, column=0, columnspan=2, pady=10, sticky=(tk.W, tk.E))
        
        self.dir_label = ttk.Label(dir_frame, text=f"Current: {self.save_directory}")
        self.dir_label.grid(row=0, column=0, pady=5, sticky=tk.W)
        
        ttk.Button(dir_frame, text="Change Directory", command=self.change_directory).grid(row=1, column=0, pady=5)
        
        # Control buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=20)
        
        self.record_button = ttk.Button(
            button_frame, 
            text=f"Start Recording ({self.video_format})", 
            command=self.toggle_recording,
            state="disabled"
        )
        self.record_button.pack(side=tk.LEFT, padx=10)
        
        self.quit_button = ttk.Button(
            button_frame, 
            text="Quit", 
            command=self.quit_app
        )
        self.quit_button.pack(side=tk.LEFT, padx=10)
        
        # Instructions
        instructions = ttk.Label(
            main_frame, 
            text="Instructions:\n1. Point camera at QR code to scan\n2. Press SPACE BAR or click 'Start Recording' to record\n3. Press SPACE BAR again or click 'Stop Recording' when done\n4. Choose format: 9:16 (vertical) or 16:9 (horizontal)",
            justify=tk.LEFT,
            foreground="blue"
        )
        instructions.grid(row=6, column=0, columnspan=2, pady=20)
    
    def change_format(self):
        """Change video recording format and update live preview"""
        self.video_format = self.format_var.get()
        self.set_video_dimensions()
        self.record_button.config(text=f"Start Recording ({self.video_format})")
        
        # Update camera display dimensions to match new ratio
        if self.video_format == "9:16":  # Vertical format
            new_width = 360
            new_height = 640
        else:  # 16:9 format
            new_width = 640
            new_height = 360
            
        # Update the camera label size (if needed, tkinter will auto-adjust)
        # The next frame update will show the new aspect ratio
        
        messagebox.showinfo("Format Changed", f"Video format changed to {self.video_format}\nOutput: {self.video_width}x{self.video_height}\nPreview: {new_width}x{new_height}")
    
    def change_directory(self):
        """Allow user to change save directory"""
        new_dir = filedialog.askdirectory(
            title="Choose directory to save recordings",
            initialdir=self.save_directory
        )
        if new_dir:
            self.save_directory = new_dir
            if not os.path.exists(self.save_directory):
                os.makedirs(self.save_directory)
            self.dir_label.config(text=f"Current: {self.save_directory}")
            messagebox.showinfo("Directory Changed", f"Recordings will be saved to:\n{self.save_directory}")
    
    def start_camera(self):
        """Initialize camera and start video feed"""
        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                messagebox.showerror("Error", "Could not open camera")
                return
            
            # Set camera properties for better quality
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
            self.cap.set(cv2.CAP_PROP_FPS, 30)
            
            self.update_camera_feed()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start camera: {str(e)}")
    
    def update_camera_feed(self):
        """Update camera feed and scan for QR codes"""
        if self.cap is not None and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                # Flip frame horizontally for mirror effect
                frame = cv2.flip(frame, 1)
                
                # Only scan for QR codes when NOT recording (for better performance)
                if not self.recording:
                    self.scan_qr_codes(frame)
                
                # Resize frame for display to match selected video format
                if self.video_format == "9:16":  # Vertical format
                    display_width = 360  # 9:16 ratio for preview (smaller for simple app)
                    display_height = 640
                else:  # 16:9 format
                    display_width = 640  # 16:9 ratio for preview
                    display_height = 360
                    
                frame_display = cv2.resize(frame, (display_width, display_height))
                
                # Convert frame for tkinter display
                frame_rgb = cv2.cvtColor(frame_display, cv2.COLOR_BGR2RGB)
                frame_pil = Image.fromarray(frame_rgb)
                frame_tk = ImageTk.PhotoImage(frame_pil)
                
                # Update camera display
                self.camera_label.configure(image=frame_tk)
                self.camera_label.image = frame_tk
                
                # Write frame to video file if recording (resize to selected format)
                if self.recording and self.video_writer is not None:
                    # Simple frame writing - write every frame we receive
                    # The video writer's FPS setting will handle playback speed
                    recording_frame = cv2.flip(frame, 1)
                    recording_frame = cv2.resize(recording_frame, (self.video_width, self.video_height))
                    self.video_writer.write(recording_frame)
                    self.frame_count += 1
        
        # Schedule next update with slower frequency for better performance
        self.root.after(66, self.update_camera_feed)  # ~15 FPS (reduced from 30)
    
    def scan_qr_codes(self, frame):
        """Enhanced QR code scanning with better detection"""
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
                    self.qr_label.config(text=f"QR Code: {qr_data}")
                    self.record_button.config(state="normal")
                    self.status_label.config(text="Status: QR code detected - Ready to record (Press SPACE)")
                    print(f"✅ QR Code detected: {qr_data}")  # Console feedback
                
                # Only process first QR code found
                break
                
            except Exception as e:
                print(f"Error processing QR code: {e}")
                continue
    
    def on_space_pressed(self, event):
        """Handle space bar press to toggle recording"""
        # Check if we have any QR code available (current or last)
        qr_code_available = self.current_qr_code or self.last_qr_code
        
        if qr_code_available:
            self.toggle_recording()
        else:
            messagebox.showwarning("No QR Code", "Please scan a QR code first before recording!")
        return "break"  # Prevent other space handling
    
    def toggle_recording(self):
        """Start or stop video recording"""
        if not self.recording:
            self.start_recording()
        else:
            self.stop_recording()
    
    def start_recording(self):
        """Start video recording in selected format"""
        # Use current QR code if available, otherwise use last scanned QR code
        qr_code_to_use = self.current_qr_code or self.last_qr_code
        
        if qr_code_to_use is None:
            messagebox.showwarning("Warning", "No QR code detected")
            return
        
        try:
            # Create filename with timestamp and QR code
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_qr_code = "".join(c for c in qr_code_to_use if c.isalnum() or c in (' ', '-', '_')).rstrip()
            filename = f"{self.save_directory}/{safe_qr_code}_{timestamp}.mp4"
            
            # Initialize video writer with selected aspect ratio
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            fps = self.target_fps  # Use configurable FPS (reduced to 15fps)
            frame_size = (self.video_width, self.video_height)  # 480x854 (9:16)
            
            self.video_writer = cv2.VideoWriter(filename, fourcc, fps, frame_size)
            
            if not self.video_writer.isOpened():
                messagebox.showerror("Error", "Could not initialize video writer")
                return
            
            self.recording = True
            
            # Reset frame counter
            self.frame_count = 0
            
            self.record_button.config(text=f"Stop Recording (SPACE) - {self.video_format}")
            self.status_label.config(text=f"Status: Recording in {self.video_format} format to {filename}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start recording: {str(e)}")
    
    def stop_recording(self):
        """Stop video recording"""
        if self.recording and self.video_writer is not None:
            self.recording = False
            self.video_writer.release()
            self.video_writer = None
            
            self.record_button.config(text=f"Start Recording ({self.video_format})")
            self.status_label.config(text=f"Status: Recording saved successfully in {self.video_format} format!")
            
            result = messagebox.askyesno("Success", f"Recording saved successfully in {self.video_format} format!\n\nSaved to: {self.save_directory}\n\nOpen recordings folder?")
            if result:
                self.open_recordings_folder()
    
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
                self.status_label.config(text=f"Status: Auto-deleted {len(deleted_files)} old file(s) (older than {self.auto_delete_days} days)")
                print(f"✅ Auto-cleanup completed: Deleted {len(deleted_files)} files older than {self.auto_delete_days} days")
            
        except Exception as e:
            print(f"❌ Error during auto-delete: {e}")

    def open_recordings_folder(self):
        """Open recordings folder in file explorer"""
        import subprocess
        import platform
        
        try:
            if platform.system() == "Windows":
                subprocess.run(["explorer", self.save_directory])
            elif platform.system() == "Darwin":  # macOS
                subprocess.run(["open", self.save_directory])
            else:  # Linux
                subprocess.run(["xdg-open", self.save_directory])
        except Exception as e:
            messagebox.showinfo("Folder Location", f"Recordings saved to:\n{os.path.abspath(self.save_directory)}")
    
    def quit_app(self):
        """Clean up and quit application with confirmation"""
        # First check if recording
        if self.recording:
            result = messagebox.askyesno("Recording in Progress", "Stop recording and quit?")
            if result:
                self.stop_recording()
            else:
                return
        
        # Always ask for confirmation before quitting
        confirm_quit = messagebox.askyesno(
            "Quit Application", 
            "Are you sure you want to quit Package Recording App?\n\nThis will close the application completely."
        )
        
        if not confirm_quit:
            return  # Don't quit if user cancels
        
        # Proceed with cleanup
        if self.cap is not None:
            self.cap.release()
        
        cv2.destroyAllWindows()
        self.root.quit()
        self.root.destroy()
    
    def run(self):
        """Start the application"""
        self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
        
        # Perform auto-cleanup on startup (after 2 seconds)
        self.root.after(2000, self.auto_delete_old_files)
        
        self.root.mainloop()

if __name__ == "__main__":
    app = PackageRecorderApp()
    app.run() 