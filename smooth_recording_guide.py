#!/usr/bin/env python3
"""
Smooth Recording Performance Guide
Helps diagnose and fix stuttering issues in video recording
"""

import psutil
import platform
import time
import cv2

def check_system_performance():
    """Check system performance metrics that affect recording"""
    print("💻 SYSTEM PERFORMANCE ANALYSIS")
    print("=" * 45)
    
    # CPU usage
    cpu_percent = psutil.cpu_percent(interval=1)
    cpu_count = psutil.cpu_count()
    
    print(f"🖥️ CPU Information:")
    print(f"   Cores: {cpu_count}")
    print(f"   Usage: {cpu_percent}%")
    
    if cpu_percent > 80:
        print("   ⚠️ HIGH CPU usage detected - may cause stuttering")
    elif cpu_percent > 60:
        print("   ⚠️ Moderate CPU usage - monitor during recording")
    else:
        print("   ✅ CPU usage looks good")
    
    # Memory usage
    memory = psutil.virtual_memory()
    memory_percent = memory.percent
    memory_available = memory.available / (1024**3)  # GB
    
    print(f"\n🧠 Memory Information:")
    print(f"   Usage: {memory_percent}%")
    print(f"   Available: {memory_available:.1f} GB")
    
    if memory_percent > 85:
        print("   ⚠️ HIGH memory usage - may cause performance issues")
    elif memory_percent > 70:
        print("   ⚠️ Moderate memory usage - close unnecessary apps")
    else:
        print("   ✅ Memory usage looks good")
    
    # Disk usage (for recording location)
    disk = psutil.disk_usage('.')
    disk_free = disk.free / (1024**3)  # GB
    
    print(f"\n💾 Disk Space:")
    print(f"   Free space: {disk_free:.1f} GB")
    
    if disk_free < 1:
        print("   ❌ LOW disk space - may cause recording failures")
    elif disk_free < 5:
        print("   ⚠️ Limited disk space - monitor during long recordings")
    else:
        print("   ✅ Disk space looks good")
    
    return {
        'cpu_usage': cpu_percent,
        'memory_usage': memory_percent,
        'disk_free': disk_free
    }

def analyze_stuttering_causes():
    """Analyze common causes of video stuttering"""
    print("\n🔍 STUTTERING ANALYSIS")
    print("=" * 30)
    
    causes_and_solutions = [
        {
            "cause": "High CPU Usage",
            "symptoms": ["Jerky video playback", "Frame drops", "Delayed response"],
            "solutions": [
                "Close unnecessary applications",
                "Reduce video resolution/FPS",
                "Use hardware acceleration if available",
                "Enable adaptive timing (now implemented)"
            ]
        },
        {
            "cause": "Network Issues (RTSP)",
            "symptoms": ["Inconsistent frame timing", "Periodic freezes", "Frame skipping"],
            "solutions": [
                "Check network stability",
                "Use wired connection instead of WiFi",
                "Reduce RTSP stream quality",
                "Increase frame timeout (now implemented)"
            ]
        },
        {
            "cause": "Frame Processing Overhead",
            "symptoms": ["Consistent stuttering", "High processing delays"],
            "solutions": [
                "Disable QR detection during recording",
                "Use faster interpolation methods",
                "Reduce console output frequency",
                "Skip heavy operations during recording"
            ]
        },
        {
            "cause": "Inconsistent Timing",
            "symptoms": ["Irregular stuttering", "Variable frame rates"],
            "solutions": [
                "Enable adaptive timing",
                "Use frame buffering",
                "Optimize frame capture intervals",
                "Synchronize camera feeds"
            ]
        }
    ]
    
    for i, item in enumerate(causes_and_solutions, 1):
        print(f"\n{i}. {item['cause']}")
        print("   Symptoms:")
        for symptom in item['symptoms']:
            print(f"     • {symptom}")
        print("   Solutions:")
        for solution in item['solutions']:
            print(f"     ✅ {solution}")

def recommend_settings(system_stats):
    """Recommend optimal settings based on system performance"""
    print("\n⚙️ RECOMMENDED SETTINGS")
    print("=" * 30)
    
    cpu_usage = system_stats['cpu_usage']
    memory_usage = system_stats['memory_usage']
    
    # Determine performance tier
    if cpu_usage < 40 and memory_usage < 60:
        tier = "high_performance"
        print("🚀 HIGH PERFORMANCE system detected")
    elif cpu_usage < 60 and memory_usage < 75:
        tier = "balanced"
        print("⚖️ BALANCED system performance")
    else:
        tier = "conservative"
        print("🐢 CONSERVATIVE settings recommended")
    
    settings = {
        "high_performance": {
            "fps": 25,
            "resolution": "720x1280 (9:16) or 1280x720 (16:9)",
            "adaptive_timing": True,
            "frame_smoothing": True,
            "qr_detection_skip": 2,  # Every 2nd frame
            "rtsp_timeout": 0.05,
            "console_updates": "Every 60 frames"
        },
        "balanced": {
            "fps": 20,
            "resolution": "720x1280 (9:16)",
            "adaptive_timing": True,
            "frame_smoothing": True,
            "qr_detection_skip": 3,  # Every 3rd frame
            "rtsp_timeout": 0.08,
            "console_updates": "Every 60 frames"
        },
        "conservative": {
            "fps": 15,
            "resolution": "640x720 or smaller",
            "adaptive_timing": True,
            "frame_smoothing": True,
            "qr_detection_skip": 5,  # Every 5th frame
            "rtsp_timeout": 0.1,
            "console_updates": "Every 90 frames"
        }
    }
    
    recommended = settings[tier]
    
    print(f"\n📋 Recommended Configuration:")
    for key, value in recommended.items():
        print(f"   {key.replace('_', ' ').title()}: {value}")
    
    return recommended

def test_frame_processing_speed():
    """Test frame processing speed to identify bottlenecks"""
    print("\n⚡ FRAME PROCESSING SPEED TEST")
    print("=" * 35)
    
    # Create test frames
    test_frames = [
        ("640x360", (640, 360)),
        ("640x720", (640, 720)),
        ("720x1280", (720, 1280)),
        ("1280x720", (1280, 720))
    ]
    
    for name, dimensions in test_frames:
        width, height = dimensions
        
        # Create test frame
        test_frame = cv2.imread("test_frame.jpg") if cv2.os.path.exists("test_frame.jpg") else \
                     cv2.np.random.randint(0, 255, (height, width, 3), dtype=cv2.np.uint8)
        
        # Time frame operations
        operations = []
        
        # Test resize operation
        start_time = time.time()
        for _ in range(100):
            resized = cv2.resize(test_frame, (720, 480), interpolation=cv2.INTER_LINEAR)
        resize_time = (time.time() - start_time) * 10  # ms per operation
        operations.append(("Resize", resize_time))
        
        # Test color conversion
        start_time = time.time()
        for _ in range(100):
            gray = cv2.cvtColor(test_frame, cv2.COLOR_BGR2GRAY)
        convert_time = (time.time() - start_time) * 10
        operations.append(("Color Convert", convert_time))
        
        print(f"\n📐 {name} frame processing:")
        total_time = 0
        for op_name, op_time in operations:
            print(f"   {op_name}: {op_time:.2f} ms")
            total_time += op_time
        
        print(f"   Total: {total_time:.2f} ms per frame")
        max_fps = 1000 / total_time if total_time > 0 else float('inf')
        print(f"   Max sustainable FPS: {max_fps:.1f}")

def provide_optimization_tips():
    """Provide specific optimization tips"""
    print("\n🎯 OPTIMIZATION TIPS")
    print("=" * 25)
    
    tips = [
        {
            "category": "Hardware Optimization",
            "tips": [
                "Use SSD instead of HDD for recording",
                "Ensure adequate cooling to prevent thermal throttling",
                "Close background applications consuming CPU/memory",
                "Use wired network connection for RTSP cameras"
            ]
        },
        {
            "category": "Software Settings",
            "tips": [
                "Enable adaptive timing (automatically enabled)",
                "Use multiprocess backend for RTSP cameras",
                "Reduce QR detection frequency during recording",
                "Lower video resolution if stuttering persists"
            ]
        },
        {
            "category": "Network Optimization (RTSP)",
            "tips": [
                "Reduce RTSP stream bitrate at source",
                "Use dedicated network for camera traffic",
                "Monitor network latency and packet loss",
                "Consider local network cameras over internet streams"
            ]
        },
        {
            "category": "Recording Optimization",
            "tips": [
                "Record to fast local storage",
                "Use appropriate codec (mp4v for compatibility)",
                "Monitor disk space during long recordings",
                "Test with shorter recordings first"
            ]
        }
    ]
    
    for category_info in tips:
        print(f"\n{category_info['category']}:")
        for tip in category_info['tips']:
            print(f"   ✅ {tip}")

def main():
    """Main performance analysis and optimization guide"""
    print("📹 SMOOTH RECORDING PERFORMANCE GUIDE")
    print("=" * 60)
    print("🎯 This guide helps diagnose and fix video stuttering issues")
    print("   in dual camera recording mode.")
    print()
    
    try:
        # System performance check
        system_stats = check_system_performance()
        
        # Analyze stuttering causes
        analyze_stuttering_causes()
        
        # Recommend settings
        recommended = recommend_settings(system_stats)
        
        # Test frame processing speed
        test_frame_processing_speed()
        
        # Provide optimization tips
        provide_optimization_tips()
        
        print("\n" + "=" * 60)
        print("🎉 PERFORMANCE ANALYSIS COMPLETE!")
        print("-" * 40)
        
        print("📋 IMPLEMENTED OPTIMIZATIONS:")
        print("✅ Adaptive timing based on processing speed")
        print("✅ Increased FPS to 20 for smoother recording")
        print("✅ QR detection skipping during heavy processing")
        print("✅ Longer timeouts during recording to prevent drops")
        print("✅ Faster interpolation methods for resizing")
        print("✅ Reduced console output frequency")
        
        print("\n🎬 NEXT STEPS:")
        print("1. Apply recommended settings for your system tier")
        print("2. Test recording with shorter videos first")
        print("3. Monitor console output for performance metrics")
        print("4. Adjust settings based on actual performance")
        
        if system_stats['cpu_usage'] > 70:
            print("\n⚠️ WARNING: High CPU usage detected!")
            print("   Consider closing other applications before recording.")
        
    except Exception as e:
        print(f"\n❌ Analysis failed: {e}")
        print("🔧 Manual optimization may be required")

if __name__ == "__main__":
    main()

