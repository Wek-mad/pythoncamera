#!/usr/bin/env python3
"""
Cleanup Corrupted Recordings Script
=================================

This script safely removes the corrupted 257-byte recording files
and provides a summary of what was cleaned up.
"""

import os
import sys
from pathlib import Path
import datetime

def find_corrupted_files():
    """Find all corrupted 257-byte recording files"""
    recordings_dir = Path("recordings")
    
    if not recordings_dir.exists():
        print("❌ Recordings directory not found")
        return []
    
    corrupted_files = []
    total_files = 0
    
    print("🔍 Scanning recordings directory...")
    
    for mp4_file in recordings_dir.glob("*.mp4"):
        total_files += 1
        file_size = mp4_file.stat().st_size
        
        if file_size == 257:
            corrupted_files.append({
                'path': mp4_file,
                'name': mp4_file.name,
                'size': file_size,
                'modified': datetime.datetime.fromtimestamp(mp4_file.stat().st_mtime)
            })
    
    print(f"📊 Found {total_files} total MP4 files")
    print(f"📊 Found {len(corrupted_files)} corrupted files (257 bytes)")
    
    return corrupted_files

def analyze_corrupted_files(corrupted_files):
    """Analyze the corrupted files to understand the pattern"""
    if not corrupted_files:
        return
    
    print("\n🔬 Analyzing corrupted files...")
    
    # Group by date
    dates = {}
    for file_info in corrupted_files:
        date_str = file_info['modified'].strftime("%Y-%m-%d")
        if date_str not in dates:
            dates[date_str] = []
        dates[date_str].append(file_info)
    
    print(f"📅 Corrupted files span {len(dates)} days:")
    for date_str, files in sorted(dates.items()):
        print(f"   {date_str}: {len(files)} files")
    
    # Show most recent files
    sorted_files = sorted(corrupted_files, key=lambda x: x['modified'], reverse=True)
    print(f"\n📝 Most recent corrupted files:")
    for file_info in sorted_files[:5]:
        print(f"   {file_info['name']} - {file_info['modified'].strftime('%Y-%m-%d %H:%M:%S')}")

def create_backup_list(corrupted_files):
    """Create a backup list of files to be deleted"""
    backup_file = f"corrupted_files_backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    
    try:
        with open(backup_file, 'w') as f:
            f.write("Corrupted Recording Files Backup List\n")
            f.write("=====================================\n")
            f.write(f"Generated: {datetime.datetime.now()}\n")
            f.write(f"Total files: {len(corrupted_files)}\n\n")
            
            for file_info in corrupted_files:
                f.write(f"File: {file_info['name']}\n")
                f.write(f"Size: {file_info['size']} bytes\n")
                f.write(f"Modified: {file_info['modified']}\n")
                f.write(f"Path: {file_info['path']}\n")
                f.write("-" * 40 + "\n")
        
        print(f"💾 Backup list saved to: {backup_file}")
        return backup_file
        
    except Exception as e:
        print(f"⚠️ Could not create backup list: {e}")
        return None

def cleanup_files(corrupted_files, confirm=True):
    """Clean up the corrupted files"""
    if not corrupted_files:
        print("✅ No corrupted files to clean up")
        return 0
    
    print(f"\n🧹 Preparing to delete {len(corrupted_files)} corrupted files")
    
    if confirm:
        print("\n⚠️  This will permanently delete these files:")
        for i, file_info in enumerate(corrupted_files[:10]):  # Show first 10
            print(f"   {i+1}. {file_info['name']}")
        
        if len(corrupted_files) > 10:
            print(f"   ... and {len(corrupted_files) - 10} more files")
        
        response = input(f"\nAre you sure you want to delete {len(corrupted_files)} corrupted files? (y/N): ")
        if response.lower() not in ['y', 'yes']:
            print("🚫 Cleanup cancelled")
            return 0
    
    # Create backup list before deletion
    backup_file = create_backup_list(corrupted_files)
    
    # Delete files
    deleted_count = 0
    failed_count = 0
    
    print("\n🗑️  Deleting corrupted files...")
    
    for file_info in corrupted_files:
        try:
            file_info['path'].unlink()
            deleted_count += 1
            print(f"   ✅ Deleted: {file_info['name']}")
        except Exception as e:
            failed_count += 1
            print(f"   ❌ Failed to delete {file_info['name']}: {e}")
    
    print(f"\n📊 Cleanup Results:")
    print(f"   ✅ Successfully deleted: {deleted_count} files")
    if failed_count > 0:
        print(f"   ❌ Failed to delete: {failed_count} files")
    
    # Calculate space freed (though it's minimal)
    space_freed = deleted_count * 257
    print(f"   💾 Space freed: {space_freed} bytes ({space_freed/1024:.1f} KB)")
    
    return deleted_count

def check_recording_setup():
    """Check current recording setup for potential issues"""
    print("\n🔧 Checking recording setup...")
    
    issues = []
    
    # Check if package_recorder.py exists
    if not os.path.exists("package_recorder.py"):
        issues.append("package_recorder.py not found in current directory")
    
    # Check recordings directory
    recordings_dir = Path("recordings")
    if not recordings_dir.exists():
        issues.append("recordings directory does not exist")
    elif not os.access(recordings_dir, os.W_OK):
        issues.append("recordings directory is not writable")
    
    # Check disk space
    try:
        stat = os.statvfs(recordings_dir if recordings_dir.exists() else ".")
        free_space = stat.f_bavail * stat.f_frsize
        if free_space < 100 * 1024 * 1024:  # Less than 100MB
            issues.append(f"Low disk space: {free_space/1024/1024:.1f} MB available")
    except:
        issues.append("Cannot check disk space")
    
    if issues:
        print("⚠️  Potential issues found:")
        for issue in issues:
            print(f"   • {issue}")
    else:
        print("✅ Recording setup looks good")
    
    return len(issues) == 0

def main():
    """Main cleanup function"""
    print("🧹 Corrupted Recording Files Cleanup Tool")
    print("=" * 45)
    
    # Check if we're in the right directory
    if not os.path.exists("recordings"):
        print("❌ Please run this script from the pythoncamera directory")
        print("   (The directory should contain the 'recordings' folder)")
        return False
    
    # Find corrupted files
    corrupted_files = find_corrupted_files()
    
    if not corrupted_files:
        print("🎉 No corrupted files found! Your recordings directory is clean.")
        check_recording_setup()
        return True
    
    # Analyze corrupted files
    analyze_corrupted_files(corrupted_files)
    
    # Show options
    print(f"\n🛠️  Options:")
    print(f"   1. Delete all {len(corrupted_files)} corrupted files")
    print(f"   2. Create backup list only (no deletion)")
    print(f"   3. Exit without changes")
    
    try:
        choice = input("\nEnter your choice (1/2/3): ").strip()
        
        if choice == '1':
            deleted = cleanup_files(corrupted_files, confirm=True)
            if deleted > 0:
                print(f"\n🎉 Successfully cleaned up {deleted} corrupted files!")
                print("💡 Tip: To prevent future corrupted files:")
                print("   • Ensure camera is connected before recording")
                print("   • Check that QR codes are detected properly")
                print("   • Verify sufficient disk space")
                print("   • Use the improved recording functions")
        
        elif choice == '2':
            backup_file = create_backup_list(corrupted_files)
            if backup_file:
                print(f"✅ Backup list created: {backup_file}")
                print("   You can review this list and delete files manually if needed")
        
        elif choice == '3':
            print("👋 Exiting without changes")
        
        else:
            print("❌ Invalid choice")
            return False
        
        # Check setup regardless of choice
        check_recording_setup()
        return True
        
    except KeyboardInterrupt:
        print("\n👋 Cleanup cancelled by user")
        return False

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Cleanup failed: {e}")
        sys.exit(1)


