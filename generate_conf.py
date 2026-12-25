import hashlib
import hmac
from pathlib import Path

# يجب أن يطابق حرفياً CONF_SIGNING_SECRET الموجود في auth_dialog.py
CONF_SIGNING_SECRET = b"ALRAABI_CONF_PEPPER_CHANGE_ME_2026"

VERSION = "1"
CODE = "8089uty7"  # طوله 8، يبدأ بـ 8، وينتهي بـ 7 (8 - 1)
OUTPUT_FILE = Path("recovery_alraabi.conf")


def sign_conf_payload(code: str, version: str = "1") -> str:
    msg = f"{version.strip()}|{code.strip()}".encode("utf-8")
    return hmac.new(CONF_SIGNING_SECRET, msg, hashlib.sha256).hexdigest()


def main() -> None:
    sig = sign_conf_payload(CODE, VERSION)
    content = f"VERSION={VERSION}\nCODE={CODE}\nSIG={sig}\n"
    OUTPUT_FILE.write_text(content, encoding="utf-8")
    print(f"تم إنشاء الملف: {OUTPUT_FILE.resolve()}")
    print(f"الرمز الذي ترسله للعميل: {CODE}")


if __name__ == "__main__":
    main()
