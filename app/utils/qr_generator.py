import qrcode
from pathlib import Path

def generate_qr_code(qr_data, file_name):
    """Generate QR code and save to static folder"""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    # Save to static folder
    qr_path = f"static/qr_codes/{file_name}"
    Path("static/qr_codes").mkdir(parents=True, exist_ok=True)
    img.save(qr_path)

    return qr_path
