#!/usr/bin/env python3
"""
Simple script to generate test QR codes for testing the package recorder app
"""

import qrcode
import os

def generate_test_qr_codes():
    """Generate several test QR codes for testing"""
    
    # Create test_qr_codes directory
    if not os.path.exists("test_qr_codes"):
        os.makedirs("test_qr_codes")
    
    test_codes = [
        "PACKAGE_12345",
        "BOX_ABC789", 
        "SHIPMENT_XYZ123",
        "ORDER_456DEF",
        "CONTAINER_789GHI",
        "DELIVERY_321JKL",
        "https://example.com/package/12345",
        "SKU:ABC123-XYZ789",
        "BATCH_2024_001"
    ]
    
    print("🏭 Generating test QR codes...")
    
    for i, code in enumerate(test_codes, 1):
        # Create QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=4,
        )
        qr.add_data(code)
        qr.make(fit=True)
        
        # Create image
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save with descriptive filename
        filename = f"test_qr_codes/{i:02d}_{code.replace(':', '_').replace('/', '_').replace('https_', 'web_')}.png"
        img.save(filename)
        
        print(f"✅ Generated: {filename}")
        print(f"   Content: {code}")
    
    print(f"\n🎉 Generated {len(test_codes)} test QR codes in 'test_qr_codes/' folder")
    print("📱 You can display these on your phone or print them to test the scanner!")

if __name__ == "__main__":
    generate_test_qr_codes() 