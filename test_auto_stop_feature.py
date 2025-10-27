#!/usr/bin/env python3
"""
Auto-Stop Feature Test
====================

Test script to verify the auto-stop functionality works correctly.
This simulates a long recording to test the auto-stop feature.
"""

import time
import tkinter as tk
from tkinter import messagebox

class AutoStopTester:
    """Test the auto-stop functionality"""
    
    def __init__(self):
        self.recording = False
        self.recording_duration = 0
        self.max_recording_minutes = 1  # Test with 1 minute for quick testing
        self.auto_stop_enabled = True
        
        # Create simple test GUI
        self.root = tk.Tk()
        self.root.title("Auto-Stop Test")
        self.root.geometry("400x200")
        
        # Timer display
        self.timer_label = tk.Label(self.root, text="00:00:00", font=("Arial", 20))
        self.timer_label.pack(pady=20)
        
        # Status label
        self.status_label = tk.Label(self.root, text="Ready to test auto-stop", font=("Arial", 12))
        self.status_label.pack(pady=10)
        
        # Control buttons
        button_frame = tk.Frame(self.root)
        button_frame.pack(pady=20)
        
        self.start_button = tk.Button(button_frame, text="Start Test Recording", 
                                     command=self.start_test_recording, bg="green", fg="white")
        self.start_button.pack(side=tk.LEFT, padx=10)
        
        self.stop_button = tk.Button(button_frame, text="Stop Recording", 
                                    command=self.stop_recording, bg="red", fg="white", state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=10)
        
        # Info label
        info_text = f"Test will auto-stop after {self.max_recording_minutes} minute(s)\nWarnings at 50s and 58s"
        self.info_label = tk.Label(self.root, text=info_text, font=("Arial", 10), fg="gray")
        self.info_label.pack(pady=10)
        
        self.recording_timer = None
    
    def start_test_recording(self):
        """Start the test recording"""
        self.recording = True
        self.recording_duration = 0
        
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.status_label.config(text="🔴 Test recording in progress...")
        
        print(f"🧪 Starting auto-stop test (max duration: {self.max_recording_minutes} minutes)")
        self.update_recording_timer()
    
    def stop_recording(self):
        """Stop the recording"""
        if self.recording_timer:
            self.root.after_cancel(self.recording_timer)
            self.recording_timer = None
        
        self.recording = False
        
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.status_label.config(text="✅ Recording stopped")
        self.timer_label.config(text="00:00:00")
        
        print("⏹️ Test recording stopped")
    
    def update_recording_timer(self):
        """Update the recording timer with auto-stop logic (same as main app)"""
        if self.recording:
            self.recording_duration += 1
            hours = self.recording_duration // 3600
            minutes = (self.recording_duration % 3600) // 60
            seconds = self.recording_duration % 60
            
            time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            self.timer_label.config(text=time_str)
            
            # AUTO-STOP: Check if recording has exceeded maximum duration
            if self.auto_stop_enabled:
                MAX_RECORDING_DURATION = self.max_recording_minutes * 60  # Convert minutes to seconds
                
                if self.recording_duration >= MAX_RECORDING_DURATION:
                    print(f"🛑 AUTO-STOP: Recording reached maximum duration ({self.max_recording_minutes} minutes)")
                    self.status_label.config(text=f"🛑 Auto-stopped: {self.max_recording_minutes}-minute limit reached")
                    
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
                
                # Warning at 5 minutes before auto-stop (or 10 seconds for 1-minute test)
                warning_time_1 = MAX_RECORDING_DURATION - 10  # 10 seconds before for test
                warning_time_2 = MAX_RECORDING_DURATION - 2   # 2 seconds before for test
                
                if self.recording_duration == warning_time_1 and warning_time_1 > 0:
                    print(f"⚠️ Recording will auto-stop in 10 seconds ({self.max_recording_minutes}-minute limit)")
                    self.status_label.config(text="⚠️ Recording will auto-stop in 10 seconds")
                    messagebox.showinfo("⏱️ Recording Warning", 
                        f"Recording will automatically stop in 10 seconds ({self.max_recording_minutes}-minute limit).\n\n"
                        "You can stop manually now if desired.")
                
                # Warning at 2 seconds before auto-stop
                elif self.recording_duration == warning_time_2 and warning_time_2 > 0:
                    print(f"⚠️ Recording will auto-stop in 2 seconds ({self.max_recording_minutes}-minute limit)")
                    self.status_label.config(text="⚠️ Recording will auto-stop in 2 seconds")
            
            # Schedule next update
            self.recording_timer = self.root.after(1000, self.update_recording_timer)
    
    def run(self):
        """Run the test"""
        print("🧪 Auto-Stop Feature Test")
        print("=" * 25)
        print(f"Max recording duration: {self.max_recording_minutes} minute(s)")
        print(f"Auto-stop enabled: {self.auto_stop_enabled}")
        print("Click 'Start Test Recording' to begin")
        
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            print("\n👋 Test cancelled")

def main():
    """Main test function"""
    tester = AutoStopTester()
    tester.run()

if __name__ == "__main__":
    main()












