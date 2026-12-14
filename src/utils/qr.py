import io
import segno


def student_qr_png(roll_number: str, name: str = "") -> bytes:
    """QR code carrying the roll number. It is an identification aid, not proof of presence."""
    qr = segno.make(f"ATTENDANCE|{roll_number}", error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=10, border=2, dark="#0b1220", light="#ffffff")
    return buf.getvalue()
