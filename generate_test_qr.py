import qrcode
import sys

def generate_test_qr(text="PACKAGE_12345"):
    """Generate a test QR code for testing the package recorder app"""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(text)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    filename = f"test_qr_{text.replace(' ', '_')}.png"
    img.save(filename)
    print(f"QR code saved as: {filename}")
    print(f"QR code content: {text}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
        generate_test_qr(text)
    else:
        # Generate some test QR codes
        test_codes = [
            "PACKAGE_12345",
            "BOX_ABC789",
            "SHIPMENT_XYZ123",
            "ORDER_456DEF"
        ]
        
        for code in test_codes:
            generate_test_qr(code) 