import hashlib
import hmac
import os
import secrets
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from database import DatabaseManager
# from generate_conf import sign_conf_mod

# بصمة/سر توقيع ملفات الاستعادة (.conf) — غيّرها إلى قيمتك السرية الخاصة قبل البناء النهائي
CONF_SIGNING_SECRET = b"ALRAABI_CONF_PEPPER_CHANGE_ME_2026"
EXPECTED_CODE_LEN = 8
VERSION = "!"
CODE = "???????"

def _hash_secret(secret: str, salt_hex: Optional[str] = None) -> Tuple[str, str]:
    """تجزئة آمنة باستخدام PBKDF2-HMAC-SHA256 مع ملح عشوائي."""
    if not salt_hex:
        salt = secrets.token_bytes(16)
        salt_hex = salt.hex()
    else:
        salt = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, 120_000)
    return digest.hex(), salt_hex


def validate_code_pattern(code: str) -> Tuple[bool, str]:
    """
    فحص البصمة البنيوية الديناميكية للرمز:
    - يبدأ برقم n بين 4 و 9
    - الطول الفعلي يساوي n
    - الخانة الأخيرة تساوي (n - 1)
    """
    clean = (code or "").strip()
    if not clean or not clean[0].isdigit():
        return False, "يجب أن يبدأ الرمز برقم بين 4 و 9."

    n = int(clean[0])
    if not (4 <= n <= 9):
        return False, "خطاء حاول مجددا S"

    if len(clean) != n:
        return False, f"L خطاء حاول مجدد"

    expected_last = str(n - 1)
    if clean[-1] != expected_last:
        return False, f"خطاء حاول مجددا E "

    return True, ""




def sign_conf_payload(code: str, version: str = "1") -> str:
    msg = f"{version.strip()}|{code.strip()}".encode("utf-8")
    return hmac.new(CONF_SIGNING_SECRET, msg, hashlib.sha256).hexdigest()


def parse_conf_file(conf_path: str) -> Dict[str, str]:
    path = Path(conf_path)
    if not path.is_file():
        raise ValueError("ملف .conf غير موجود.")
    data: Dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip().upper()] = v.strip()
    return data


def verify_conf_recovery(conf_path: str, entered_code: str) -> Tuple[bool, str]:
    parsed = parse_conf_file(conf_path)
    version = parsed.get("VERSION", "1")
    file_code = parsed.get("CODE", "")
    file_sig = parsed.get("SIG", "").lower()
    user_code = (entered_code or "").strip()

    if not file_code or not file_sig:
        return False, "ملف .conf ينقصه الرمز أو التوقيع."

    ok_pattern, reason = validate_code_pattern(file_code)
    if not ok_pattern:
        return False, reason

    if not secrets.compare_digest(user_code, file_code):
        return False, "الرمز المدخل لا يطابق الرمز الموجود في الملف."

    expected_sig = sign_conf_payload(file_code, version)
    if not secrets.compare_digest(file_sig, expected_sig):
        return False, "توقيع ملف .conf غير صالح أو تم التلاعب بالملف."

    return True, ""


def _resolve_logo_file(logo_path: str = "") -> str:
    project_root = Path(__file__).resolve().parent
    candidates: List[str] = [
        (logo_path or "").strip(),
        str(project_root / "assets" / "logo.png"),
        str(project_root / "asset" / "logo.png"),
        str(project_root / "assest" / "logo.png"),
        "./assets/logo.png",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return ""


def _show_msg(parent: Optional[QWidget], icon: QMessageBox.Icon, title: str, text: str) -> None:
    """رسالة منبثقة عالية التباين وواضحة القراءة."""
    box = QMessageBox(parent)
    box.setIcon(icon)
    box.setWindowTitle(title)
    box.setText(text)
    box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    box.setStyleSheet(
        """
        QMessageBox {
            background-color: #FFFFFF;
            color: #0F172A;
            font-size: 13px;
        }
        QMessageBox QLabel {
            color: #0F172A;
            font-size: 13px;
            font-weight: 700;
            background: transparent;
            min-width: 280px;
        }
        QMessageBox QPushButton {
            background-color: #0F294A;
            color: #FFFFFF;
            font-weight: 800;
            padding: 7px 18px;
            border-radius: 6px;
            min-width: 84px;
        }
        QMessageBox QPushButton:hover {
            background-color: #1E3A8A;
        }
        """
    )
    box.exec()


class AuthStorageAdapter:
    """
    طبقة مواءمة تتعامل مع دوال المصادقة في DatabaseManager إن وُجدت،
    أو تستخدم جدول auth_config مباشرة داخل قاعدة البيانات نفسها.
    """

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db_manager = db_manager
        self._ensure_table()

    def _get_conn(self):
        conn = getattr(self.db_manager, "_conn", None)
        if conn is None:
            db_path = getattr(self.db_manager, "db_path", "alraabi_mill.db")
            return None, db_path
        return conn, None

    def _ensure_table(self) -> None:
        if hasattr(self.db_manager, "ensure_auth_table"):
            self.db_manager.ensure_auth_table()
            return
        conn, db_path = self._get_conn()
        sql = """
            CREATE TABLE IF NOT EXISTS auth_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                recovery_hash TEXT NOT NULL,
                recovery_salt TEXT NOT NULL,
                recovery_hint TEXT DEFAULT '',
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """
        if conn is not None:
            lock = getattr(self.db_manager, "_lock", None)
            if lock:
                with lock:
                    conn.execute(sql)
                    conn.commit()
            else:
                conn.execute(sql)
                conn.commit()
        else:
            import sqlite3
            with sqlite3.connect(db_path) as c:
                c.execute(sql)
                c.commit()

    def is_password_configured(self) -> bool:
        if hasattr(self.db_manager, "is_auth_configured"):
            return bool(self.db_manager.is_auth_configured())
        row = self._fetch_config()
        return bool(row and row.get("password_hash"))

    def get_recovery_hint(self) -> str:
        if hasattr(self.db_manager, "get_recovery_hint"):
            return str(self.db_manager.get_recovery_hint() or "")
        row = self._fetch_config()
        return str((row or {}).get("recovery_hint") or "")

    def setup_credentials(self, password: str, recovery_code: str, recovery_hint: str = "") -> None:
        if hasattr(self.db_manager, "setup_auth_credentials"):
            self.db_manager.setup_auth_credentials(password, recovery_code, recovery_hint)
            return
        pw_hash, pw_salt = _hash_secret(password)
        rec_hash, rec_salt = _hash_secret(recovery_code.strip())
        self._upsert_config(pw_hash, pw_salt, rec_hash, rec_salt, recovery_hint.strip())

    def verify_password(self, password: str) -> bool:
        if hasattr(self.db_manager, "verify_password"):
            return bool(self.db_manager.verify_password(password))
        row = self._fetch_config()
        if not row:
            return False
        computed, _ = _hash_secret(password, row["password_salt"])
        return secrets.compare_digest(computed, row["password_hash"])

    def reset_password_with_recovery(self, recovery_code: str, new_password: str) -> bool:
        if hasattr(self.db_manager, "reset_password_with_recovery"):
            return bool(self.db_manager.reset_password_with_recovery(recovery_code, new_password))
        row = self._fetch_config()
        if not row:
            return False
        computed, _ = _hash_secret(recovery_code.strip(), row["recovery_salt"])
        if not secrets.compare_digest(computed, row["recovery_hash"]):
            return False
        pw_hash, pw_salt = _hash_secret(new_password)
        self._upsert_config(
            pw_hash,
            pw_salt,
            row["recovery_hash"],
            row["recovery_salt"],
            row.get("recovery_hint") or "",
        )
        return True

    def force_reset_password_with_conf(self, new_password: str) -> None:
        """إعادة ضبط كلمة المرور بعد التحقق من ملف .conf والرمز والتوقيع."""
        row = self._fetch_config()
        pw_hash, pw_salt = _hash_secret(new_password)
        if row:
            self._upsert_config(
                pw_hash,
                pw_salt,
                row["recovery_hash"],
                row["recovery_salt"],
                row.get("recovery_hint") or "",
            )
        else:
            rec_hash, rec_salt = _hash_secret(secrets.token_hex(8))
            self._upsert_config(pw_hash, pw_salt, rec_hash, rec_salt, "")

    def _fetch_config(self) -> Optional[Dict[str, Any]]:
        conn, db_path = self._get_conn()
        sql = "SELECT password_hash, password_salt, recovery_hash, recovery_salt, recovery_hint FROM auth_config WHERE id = 1"
        if conn is not None:
            lock = getattr(self.db_manager, "_lock", None)
            if lock:
                with lock:
                    row = conn.execute(sql).fetchone()
            else:
                row = conn.execute(sql).fetchone()
            if not row:
                return None
            return {
                "password_hash": row[0],
                "password_salt": row[1],
                "recovery_hash": row[2],
                "recovery_salt": row[3],
                "recovery_hint": row[4],
            }
        import sqlite3
        with sqlite3.connect(db_path) as c:
            row = c.execute(sql).fetchone()
        if not row:
            return None
        return {
            "password_hash": row[0],
            "password_salt": row[1],
            "recovery_hash": row[2],
            "recovery_salt": row[3],
            "recovery_hint": row[4],
        }

    def _upsert_config(
        self,
        pw_hash: str,
        pw_salt: str,
        rec_hash: str,
        rec_salt: str,
        recovery_hint: str,
    ) -> None:
        conn, db_path = self._get_conn()
        sql = """
            INSERT INTO auth_config (id, password_hash, password_salt, recovery_hash, recovery_salt, recovery_hint, updated_at)
            VALUES (1, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(id) DO UPDATE SET
                password_hash = excluded.password_hash,
                password_salt = excluded.password_salt,
                recovery_hash = excluded.recovery_hash,
                recovery_salt = excluded.recovery_salt,
                recovery_hint = excluded.recovery_hint,
                updated_at = CURRENT_TIMESTAMP;
        """
        params = (pw_hash, pw_salt, rec_hash, rec_salt, recovery_hint)
        if conn is not None:
            lock = getattr(self.db_manager, "_lock", None)
            if lock:
                with lock:
                    conn.execute(sql, params)
                    conn.commit()
            else:
                conn.execute(sql, params)
                conn.commit()
        else:
            import sqlite3
            with sqlite3.connect(db_path) as c:
                c.execute(sql, params)
                c.commit()


AUTH_STYLESHEET = """
    QDialog {
        background-color: #0F294A;
        color: #0F172A;
        font-size: 13px;
    }
    QFrame#Card {
        background-color: rgba(255, 255, 255, 0.97);
        border: 2px solid #D97706;
        border-radius: 14px;
    }
    QLabel#Header {
        background-color: #0F294A;
        color: #FFFFFF;
        font-size: 16px;
        font-weight: 800;
        padding: 12px;
        border-radius: 8px;
    }
    QLabel#Subtitle {
        color: #334155;
        font-size: 12px;
        font-weight: 700;
    }
    QLabel {
        color: #0F172A;
        font-weight: 700;
    }
    QLineEdit {
        background-color: #FFFFFF;
        color: #0F172A;
        border: 1.5px solid #475569;
        border-radius: 6px;
        padding: 8px 10px;
        font-weight: 600;
    }
    QLineEdit:focus {
        border: 2px solid #1E3A8A;
        background-color: #EFF6FF;
    }
    QPushButton#Primary {
        background-color: #0F294A;
        color: #FFFFFF;
        font-weight: bold;
        padding: 10px 18px;
        border-radius: 6px;
    }
    QPushButton#Primary:hover {
        background-color: #1E3A8A;
    }
    QPushButton#Secondary {
        background-color: #E2E8F0;
        color: #0F172A;
        font-weight: bold;
        padding: 9px 14px;
        border: 1px solid #94A3B8;
        border-radius: 6px;
    }
    QPushButton#Secondary:hover {
        background-color: #CBD5E1;
    }
    QPushButton#Link {
        background-color: transparent;
        color: #1E3A8A;
        font-weight: bold;
        text-decoration: underline;
        border: none;
        padding: 4px;
    }
"""


class ConfRecoveryDialog(QDialog):
    """استعادة كلمة المرور عبر اختيار ملف .conf ومطابقة الرمز والبصمة والتوقيع."""

    def __init__(self, storage: AuthStorageAdapter, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.setWindowTitle("استعادة عبر ملف CONF — مطاحن الراعبي")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setModal(True)
        self.resize(520, 380)
        self.setStyleSheet(AUTH_STYLESHEET)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)

        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.setSpacing(10)

        lbl_hdr = QLabel("استعادة كلمة المرور عبر ملف (.conf)")
        lbl_hdr.setObjectName("Header")
        lbl_hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_hdr)

        lbl_note = QLabel(
            "اختر ملف الاستعادة (.conf) من أي مجلد، ثم أدخل الرمز المرسل مع الملف لإعادة تعيين كلمة المرور."
        )
        lbl_note.setObjectName("Subtitle")
        lbl_note.setWordWrap(True)
        lay.addWidget(lbl_note)

        file_row = QHBoxLayout()
        self.txt_conf_path = QLineEdit()
        self.txt_conf_path.setReadOnly(True)
        self.txt_conf_path.setPlaceholderText("اختر ملف الاستعادة (.conf)...")
        btn_browse = QPushButton("فتح ملف .conf")
        btn_browse.setObjectName("Secondary")
        btn_browse.clicked.connect(self._on_browse)
        file_row.addWidget(self.txt_conf_path, stretch=1)
        file_row.addWidget(btn_browse)
        lay.addLayout(file_row)

        form = QFormLayout()
        self.txt_code = QLineEdit()
        self.txt_code.setPlaceholderText("أدخل الرمز المرسل مع الملف (مثال: 8008tyl7)")

        self.txt_new_pw = QLineEdit()
        self.txt_new_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_new_pw.setPlaceholderText("كلمة المرور الجديدة (4 أحرف على الأقل)")

        self.txt_confirm_pw = QLineEdit()
        self.txt_confirm_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_confirm_pw.setPlaceholderText("تأكيد كلمة المرور الجديدة")

        form.addRow("الرمز:", self.txt_code)
        form.addRow("كلمة المرور الجديدة:", self.txt_new_pw)
        form.addRow("تأكيد كلمة المرور:", self.txt_confirm_pw)
        lay.addLayout(form)

        btns = QHBoxLayout()
        btn_apply = QPushButton("التحقق وتعيين كلمة المرور")
        btn_apply.setObjectName("Primary")
        btn_cancel = QPushButton("إلغاء")
        btn_cancel.setObjectName("Secondary")
        btn_apply.clicked.connect(self._on_apply)
        btn_cancel.clicked.connect(self.reject)
        btns.addWidget(btn_apply)
        btns.addWidget(btn_cancel)
        lay.addLayout(btns)

        root.addWidget(card)

    def _on_browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "اختيار ملف الاستعادة",
            "",
            "Config Files (*.conf);;All Files (*)",
        )
        if path:
            self.txt_conf_path.setText(path)

    def _on_apply(self) -> None:
        conf_path = self.txt_conf_path.text().strip()
        code = self.txt_code.text().strip()
        new_pw = self.txt_new_pw.text()
        conf_pw = self.txt_confirm_pw.text()

        if not conf_path:
            _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "يرجى اختيار ملف .conf أولاً.")
            return
        if len(new_pw) < 4 or new_pw != conf_pw:
            _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "تحقق من طول كلمة المرور (4 أحرف على الأقل) وتطابقها.")
            return

        try:
            ok, msg = verify_conf_recovery(conf_path, code)
        except Exception as exc:
            _show_msg(self, QMessageBox.Icon.Critical, "خطأ", f"تعذر قراءة ملف .conf:\n{exc}")
            return

        if not ok:
            _show_msg(self, QMessageBox.Icon.Critical, "مرفوض", msg)
            return

        self.storage.force_reset_password_with_conf(new_pw)
        _show_msg(self, QMessageBox.Icon.Information, "تم التحديث", "تمت إعادة تعيين كلمة المرور بنجاح.لايمكنك استخدام الملف مرة اخرى ")
        self.mod_file(conf_path)
        self.accept()
   

    def mod_file(self,path_file) -> None:
        sig = sign_conf_payload(CODE, VERSION)

        content = f"VERSION={VERSION}\nCODE={CODE}\nSIG={sig}\n"
        OUTPUT_FILE=Path(path_file)
        OUTPUT_FILE.write_text(content, encoding="utf-8")

class RecoveryDialog(QDialog):
    """حوار استعادة كلمة المرور عبر رمز الأمان أو ملف .conf."""

    def __init__(self, storage: AuthStorageAdapter, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.storage = storage
        self.setWindowTitle("استعادة كلمة المرور — مطاحن الراعبي")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setModal(True)
        self.resize(470, 360)
        self.setStyleSheet(AUTH_STYLESHEET)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(18, 18, 18, 18)
        c_lay.setSpacing(10)

        lbl_hdr = QLabel("استعادة كلمة المرور")
        lbl_hdr.setObjectName("Header")
        lbl_hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_lay.addWidget(lbl_hdr)

        hint = self.storage.get_recovery_hint()
        if hint:
            lbl_hint = QLabel(f"تلميح الأمان: {hint}")
            lbl_hint.setStyleSheet("color: #1E3A8A; background-color: #EFF6FF; padding: 7px 10px; border-radius: 5px;")
            lbl_hint.setWordWrap(True)
            c_lay.addWidget(lbl_hint)

        form = QFormLayout()
        self.txt_recovery = QLineEdit()
        self.txt_recovery.setPlaceholderText("أدخل رمز الأمان المحفوظ...")

        self.txt_new_pw = QLineEdit()
        self.txt_new_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_new_pw.setPlaceholderText("كلمة المرور الجديدة (4 أحرف على الأقل)")

        self.txt_confirm_pw = QLineEdit()
        self.txt_confirm_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_confirm_pw.setPlaceholderText("تأكيد كلمة المرور الجديدة")

        form.addRow("رمز الأمان:", self.txt_recovery)
        form.addRow("كلمة المرور الجديدة:", self.txt_new_pw)
        form.addRow("تأكيد كلمة المرور:", self.txt_confirm_pw)
        c_lay.addLayout(form)

        self.btn_conf = QPushButton("تعذر رمز الأمان؟ استعادة عبر ملف .conf")
        self.btn_conf.setObjectName("Link")
        c_lay.addWidget(self.btn_conf, alignment=Qt.AlignmentFlag.AlignRight)

        btns = QHBoxLayout()
        self.btn_reset = QPushButton("تعيين كلمة المرور الجديدة")
        self.btn_reset.setObjectName("Primary")
        self.btn_cancel = QPushButton("إلغاء")
        self.btn_cancel.setObjectName("Secondary")
        btns.addWidget(self.btn_reset)
        btns.addWidget(self.btn_cancel)
        c_lay.addLayout(btns)

        root.addWidget(card)
        self.btn_reset.clicked.connect(self._on_reset_clicked)
        self.btn_conf.clicked.connect(self._on_conf_clicked)
        self.btn_cancel.clicked.connect(self.reject)

    def _on_conf_clicked(self) -> None:
        if ConfRecoveryDialog(self.storage, self).exec() == QDialog.DialogCode.Accepted:
            self.accept()

    def _on_reset_clicked(self) -> None:
        code = self.txt_recovery.text().strip()
        new_pw = self.txt_new_pw.text()
        conf_pw = self.txt_confirm_pw.text()

        if not code:
            _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "يرجى إدخال رمز الأمان.")
            return
        if len(new_pw) < 4:
            _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "يجب أن تتكون كلمة المرور الجديدة من 4 أحرف على الأقل.")
            return
        if new_pw != conf_pw:
            _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "كلمتا المرور غير متطابقتين.")
            return

        if not self.storage.reset_password_with_recovery(code, new_pw):
            _show_msg(self, QMessageBox.Icon.Critical, "خطأ", "رمز الأمان غير صحيح. تعذر استعادة كلمة المرور.")
            return

        _show_msg(self, QMessageBox.Icon.Information, "تم التحديث", "تمت استعادة وتحديث كلمة المرور بنجاح.")
        self.accept()


class ChangePasswordDialog(QDialog):
    """حوار تغيير كلمة المرور الحالية وتحديث رمز الأمان اختيارياً."""

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.storage = AuthStorageAdapter(db_manager)
        self.setWindowTitle("تغيير كلمة المرور — مطاحن الراعبي")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setModal(True)
        self.resize(460, 360)
        self.setStyleSheet(AUTH_STYLESHEET)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(18, 18, 18, 18)
        c_lay.setSpacing(10)

        lbl_hdr = QLabel("تغيير كلمة المرور وإدارة الأمان")
        lbl_hdr.setObjectName("Header")
        lbl_hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_lay.addWidget(lbl_hdr)

        form = QFormLayout()
        self.txt_current = QLineEdit()
        self.txt_current.setEchoMode(QLineEdit.EchoMode.Password)

        self.txt_new = QLineEdit()
        self.txt_new.setEchoMode(QLineEdit.EchoMode.Password)

        self.txt_confirm = QLineEdit()
        self.txt_confirm.setEchoMode(QLineEdit.EchoMode.Password)

        self.txt_recovery = QLineEdit()
        self.txt_recovery.setPlaceholderText("اتركه فارغاً للإبقاء على رمز الأمان الحالي")

        self.txt_hint = QLineEdit()
        self.txt_hint.setText(self.storage.get_recovery_hint())
        self.txt_hint.setPlaceholderText("تلميح اختياري لمساعدتك في تذكر رمز الأمان")

        form.addRow("كلمة المرور الحالية:", self.txt_current)
        form.addRow("كلمة المرور الجديدة:", self.txt_new)
        form.addRow("تأكيد الجديدة:", self.txt_confirm)
        form.addRow("رمز أمان جديد (اختياري):", self.txt_recovery)
        form.addRow("تلميح الأمان:", self.txt_hint)
        c_lay.addLayout(form)

        btns = QHBoxLayout()
        self.btn_save = QPushButton("حفظ التغييرات")
        self.btn_save.setObjectName("Primary")
        self.btn_cancel = QPushButton("إلغاء")
        self.btn_cancel.setObjectName("Secondary")
        btns.addWidget(self.btn_save)
        btns.addWidget(self.btn_cancel)
        c_lay.addLayout(btns)

        root.addWidget(card)
        self.btn_save.clicked.connect(self._on_save_clicked)
        self.btn_cancel.clicked.connect(self.reject)

    def _on_save_clicked(self) -> None:
        cur_pw = self.txt_current.text()
        new_pw = self.txt_new.text()
        conf_pw = self.txt_confirm.text()
        new_rec = self.txt_recovery.text().strip()
        hint = self.txt_hint.text().strip()

        if not self.storage.verify_password(cur_pw):
            _show_msg(self, QMessageBox.Icon.Critical, "خطأ", "كلمة المرور الحالية غير صحيحة.")
            return
        if len(new_pw) < 4:
            _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "يجب أن تتكون كلمة المرور الجديدة من 4 أحرف على الأقل.")
            return
        if new_pw != conf_pw:
            _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "كلمتا المرور الجديدتان غير متطابقتين.")
            return

        row = self.storage._fetch_config()
        if not row:
            _show_msg(self, QMessageBox.Icon.Critical, "خطأ", "تعذر قراءة إعدادات المصادقة الحالية.")
            return

        pw_hash, pw_salt = _hash_secret(new_pw)
        if new_rec:
            rec_hash, rec_salt = _hash_secret(new_rec)
        else:
            rec_hash, rec_salt = row["recovery_hash"], row["recovery_salt"]

        self.storage._upsert_config(pw_hash, pw_salt, rec_hash, rec_salt, hint)
        _show_msg(self, QMessageBox.Icon.Information, "تم الحفظ", "تم تحديث كلمة المرور بنجاح.")
        self.accept()


class LoginDialog(QDialog):
    """
    نافذة تسجيل الدخول / القفل بملء الشاشة مع الشعار كخلفية كاملة:
    - عند التشغيل الأول: تطلب إنشاء كلمة مرور ورمز أمان للاستعادة.
    - في المرات التالية: تطلب كلمة المرور وتتيح الاستعادة عبر رمز الأمان أو ملف .conf.
    """

    def __init__(
        self,
        db_manager: DatabaseManager,
        parent: Optional[QWidget] = None,
        fullscreen_lock: bool = True,
        logo_path: str = "./assets/logo.png",
    ) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self.storage = AuthStorageAdapter(db_manager)
        self._is_first_setup = not self.storage.is_password_configured()
        self._fullscreen_lock = fullscreen_lock
        self._logo_path = _resolve_logo_file(logo_path)
        self._bg_pixmap = QPixmap(self._logo_path) if self._logo_path else QPixmap()

        self.setWindowTitle("تسجيل الدخول — مطاحن الراعبي (المهندس محمد عبد الملك)")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setModal(True)
        self.setStyleSheet(AUTH_STYLESHEET)

        self._build_ui()

        if self._fullscreen_lock:
            self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
            self.showFullScreen()
        else:
            self.resize(520, 440 if self._is_first_setup else 360)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        rect = self.rect()
        painter.fillRect(rect, QColor("#0F294A"))

        if not self._bg_pixmap.isNull():
            scaled = self._bg_pixmap.scaled(
                rect.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (rect.width() - scaled.width()) // 2
            y = (rect.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)

        painter.fillRect(rect, QColor(15, 41, 74, 175))
        painter.end()
        super().paintEvent(event)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.addStretch()

        center_row = QHBoxLayout()
        center_row.addStretch()

        card = QFrame()
        card.setObjectName("Card")
        card.setMinimumWidth(460)
        card.setMaximumWidth(560)
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(24, 24, 24, 24)
        c_lay.setSpacing(12)

        self.lbl_logo = QLabel()
        self.lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_logo.setFixedHeight(96)
        if not self._bg_pixmap.isNull():
            self.lbl_logo.setPixmap(
                self._bg_pixmap.scaled(
                    180, 90, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
        else:
            self.lbl_logo.setText("مطاحن الراعبي")
            self.lbl_logo.setStyleSheet("font-size: 22px; font-weight: 900; color: #0F294A;")
        c_lay.addWidget(self.lbl_logo)

        title = (
            "إعداد كلمة المرور لأول مرة — مطاحن الراعبي"
            if self._is_first_setup
            else "تسجيل الدخول وقفل النظام — مطاحن الراعبي"
        )
        lbl_hdr = QLabel(title)
        lbl_hdr.setObjectName("Header")
        lbl_hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_lay.addWidget(lbl_hdr)

        lbl_sub = QLabel("المهندس محمد عبد الملك | تطوير: أحمد عبد الملك")
        lbl_sub.setObjectName("Subtitle")
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_lay.addWidget(lbl_sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.txt_password = QLineEdit()
        self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_password.setPlaceholderText("أدخل كلمة المرور")
        form.addRow("كلمة المرور:", self.txt_password)

        if self._is_first_setup:
            self.txt_confirm = QLineEdit()
            self.txt_confirm.setEchoMode(QLineEdit.EchoMode.Password)
            self.txt_confirm.setPlaceholderText("أعد إدخال كلمة المرور")
            form.addRow("تأكيد كلمة المرور:", self.txt_confirm)

            self.txt_recovery = QLineEdit()
            self.txt_recovery.setPlaceholderText("مثال: كود سري أو رقم تحفظه لاستعادة الدخول")
            form.addRow("رمز الأمان (للاستعادة):", self.txt_recovery)

            self.txt_hint = QLineEdit()
            self.txt_hint.setPlaceholderText("تلميح اختياري يظهر عند نسيان الرمز")
            form.addRow("تلميح الأمان:", self.txt_hint)

        c_lay.addLayout(form)

        if not self._is_first_setup:
            forgot_row = QHBoxLayout()
            self.btn_forgot = QPushButton("نسيت كلمة المرور؟ استعادة عبر رمز الأمان أو ملف .conf")
            self.btn_forgot.setObjectName("Link")
            forgot_row.addWidget(self.btn_forgot)
            forgot_row.addStretch()
            c_lay.addLayout(forgot_row)
            self.btn_forgot.clicked.connect(self._on_forgot_clicked)

        btns = QHBoxLayout()
        self.btn_submit = QPushButton("حفظ والدخول" if self._is_first_setup else "دخول")
        self.btn_submit.setObjectName("Primary")
        self.btn_exit = QPushButton("خروج")
        self.btn_exit.setObjectName("Secondary")
        btns.addWidget(self.btn_submit)
        btns.addWidget(self.btn_exit)
        c_lay.addLayout(btns)

        center_row.addWidget(card)
        center_row.addStretch()
        root.addLayout(center_row)
        root.addStretch()

        self.txt_password.returnPressed.connect(self._on_submit_clicked)
        self.btn_submit.clicked.connect(self._on_submit_clicked)
        self.btn_exit.clicked.connect(self.reject)

    def _on_submit_clicked(self) -> None:
        pw = self.txt_password.text()
        if self._is_first_setup:
            conf = self.txt_confirm.text()
            rec = self.txt_recovery.text().strip()
            hint = self.txt_hint.text().strip()

            if len(pw) < 4:
                _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "يجب أن تتكون كلمة المرور من 4 أحرف على الأقل.")
                return
            if pw != conf:
                _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "كلمتا المرور غير متطابقتين.")
                return
            if len(rec) < 3:
                _show_msg(
                    self,
                    QMessageBox.Icon.Warning,
                    "تنبيه",
                    "يرجى إدخال رمز أمان (3 أحرف على الأقل) لاستخدامه عند نسيان كلمة المرور.",
                )
                return

            try:
                self.storage.setup_credentials(pw, rec, hint)
                _show_msg(self, QMessageBox.Icon.Information, "تم الإعداد", "تم حفظ كلمة المرور ورمز الأمان بنجاح.")
                self.accept()
            except Exception as exc:
                _show_msg(self, QMessageBox.Icon.Critical, "خطأ", f"تعذر حفظ بيانات الدخول:\n{exc}")
            return

        if not pw:
            _show_msg(self, QMessageBox.Icon.Warning, "تنبيه", "يرجى إدخال كلمة المرور.")
            return

        if self.storage.verify_password(pw):
            self.accept()
        else:
            _show_msg(self, QMessageBox.Icon.Critical, "دخول مرفوض", "كلمة المرور غير صحيحة.")
            self.txt_password.clear()
            self.txt_password.setFocus()

    def _on_forgot_clicked(self) -> None:
        dlg = RecoveryDialog(self.storage, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.txt_password.clear()
            self.txt_password.setFocus()
