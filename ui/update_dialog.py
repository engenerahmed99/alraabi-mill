import os
import sys
from typing import Any, Dict, Optional

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from updater import GitHubUpdater
from version import APP_NAME, APP_VERSION


class _CheckUpdateThread(QThread):
    finished_ok = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, updater: GitHubUpdater) -> None:
        super().__init__()
        self.updater = updater

    def run(self) -> None:
        try:
            res = self.updater.check_for_update()
            self.finished_ok.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))


class _DownloadUpdateThread(QThread):
    progress = pyqtSignal(int, int)
    finished_ok = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, updater: GitHubUpdater, check_result: Dict[str, Any]) -> None:
        super().__init__()
        self.updater = updater
        self.check_result = check_result

    def run(self) -> None:
        try:
            path = self.updater.download_update(
                self.check_result,
                progress_cb=lambda d, t: self.progress.emit(d, t),
            )
            self.finished_ok.emit(path)
        except Exception as exc:
            self.failed.emit(str(exc))


class UpdateDialog(QDialog):
    """نافذة إدارة التحديثات: فحص، عرض الملاحظات، تنزيل مع شريط تقدم، وتثبيت."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"إدارة التحديثات — {APP_NAME}")
        self.setMinimumWidth(460)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.updater = GitHubUpdater()
        self._last_result: Optional[Dict[str, Any]] = None
        self._check_thread: Optional[_CheckUpdateThread] = None
        self._dl_thread: Optional[_DownloadUpdateThread] = None

        self._build_ui()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.setContentsMargins(16, 16, 16, 16)

        self.lbl_current = QLabel(f"الإصدار الحالي: <b>v{APP_VERSION}</b>")
        self.lbl_status = QLabel("انقر «فحص التحديثات» للتحقق من وجود إصدار جديد.")
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet("color: #0F294A; font-weight: 700; font-size: 13px;")

        self.txt_notes = QTextEdit()
        self.txt_notes.setReadOnly(True)
        self.txt_notes.setPlaceholderText("ستظهر هنا ملاحظات الإصدار الجديد عند توفره...")
        self.txt_notes.setMaximumHeight(130)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        self.progress.setTextVisible(True)

        btns = QHBoxLayout()
        self.btn_check = QPushButton("فحص التحديثات")
        self.btn_check.setStyleSheet(
            "background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 7px 14px; border-radius: 5px;"
        )
        self.btn_download = QPushButton("تنزيل التحديث")
        self.btn_download.setEnabled(False)
        self.btn_download.setStyleSheet(
            "background-color: #15803D; color: #FFFFFF; font-weight: bold; padding: 7px 14px; border-radius: 5px;"
        )
        self.btn_close = QPushButton("إغلاق")

        btns.addWidget(self.btn_check)
        btns.addWidget(self.btn_download)
        btns.addStretch()
        btns.addWidget(self.btn_close)

        lay.addWidget(self.lbl_current)
        lay.addWidget(self.lbl_status)
        lay.addWidget(self.txt_notes)
        lay.addWidget(self.progress)
        lay.addLayout(btns)

        self.btn_check.clicked.connect(self._on_check)
        self.btn_download.clicked.connect(self._on_download)
        self.btn_close.clicked.connect(self.reject)

    def _on_check(self) -> None:
        self.btn_check.setEnabled(False)
        self.btn_download.setEnabled(False)
        self.progress.setVisible(False)
        self.lbl_status.setText("جارٍ الاتصال بـ GitHub لفحص التحديثات...")
        self.txt_notes.clear()

        self._check_thread = _CheckUpdateThread(self.updater)
        self._check_thread.finished_ok.connect(self._on_check_ok)
        self._check_thread.failed.connect(self._on_check_err)
        self._check_thread.start()

    def _on_check_ok(self, res: Dict[str, Any]) -> None:
        self.btn_check.setEnabled(True)
        self._last_result = res
        latest = res.get("latest_version") or "غير معروف"
        notes = res.get("notes") or "لا توجد ملاحظات مرفقة بهذا الإصدار."
        self.txt_notes.setPlainText(notes)

        if res.get("has_update"):
            self.lbl_status.setText(f"يتوفر تحديث جديد: {latest} ({res.get('asset_name') or 'ملف الإصدار'})")
            self.btn_download.setEnabled(bool(res.get("download_url")))
        else:
            self.lbl_status.setText(f"أنت تستخدم أحدث إصدار حالياً ({latest}).")
            self.btn_download.setEnabled(False)

    def _on_check_err(self, err: str) -> None:
        self.btn_check.setEnabled(True)
        self.lbl_status.setText(f"تعذر الفحص: {err}")

    def _on_download(self) -> None:
        if not self._last_result:
            return
        self.btn_check.setEnabled(False)
        self.btn_download.setEnabled(False)
        self.btn_close.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.lbl_status.setText("جارٍ تنزيل التحديث...")

        self._dl_thread = _DownloadUpdateThread(self.updater, self._last_result)
        self._dl_thread.progress.connect(self._on_progress)
        self._dl_thread.finished_ok.connect(self._on_download_ok)
        self._dl_thread.failed.connect(self._on_download_err)
        self._dl_thread.start()

    def _on_progress(self, downloaded: int, total: int) -> None:
        if total > 0:
            pct = int(min(100, (downloaded / total) * 100))
            self.progress.setValue(pct)
            self.lbl_status.setText(
                f"جارٍ التنزيل: {downloaded / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB ({pct}%)"
            )
        else:
            self.lbl_status.setText(f"جارٍ التنزيل: {downloaded / (1024 * 1024):.1f} MB")

    def _on_download_ok(self, file_path: str) -> None:
        self.progress.setValue(100)
        self.btn_close.setEnabled(True)
        self.lbl_status.setText("اكتمل التنزيل بنجاح!")

        if file_path.lower().endswith(".zip"):
            ans = QMessageBox.question(
                self,
                "تثبيت التحديث",
                "اكتمل تنزيل حزمة التحديث.\nهل تريد إغلاق البرنامج الآن لتطبيق التحديث وإعادة التشغيل تلقائياً؟",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans == QMessageBox.StandardButton.Yes:
                install_dir = (
                    os.path.dirname(sys.executable)
                    if getattr(sys, "frozen", False)
                    else os.path.dirname(os.path.abspath(sys.argv[0]))
                )
                exe_name = os.path.basename(sys.executable) if getattr(sys, "frozen", False) else "main.py"
                GitHubUpdater.launch_windows_zip_updater(file_path, install_dir, exe_name=exe_name)
        else:
            ans = QMessageBox.question(
                self,
                "تشغيل المثبّت",
                f"تم تنزيل ملف التثبيت في:\n{file_path}\n\nهل تريد تشغيله الآن؟",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans == QMessageBox.StandardButton.Yes:
                os.startfile(file_path)
                sys.exit(0)

    def _on_download_err(self, err: str) -> None:
        self.btn_check.setEnabled(True)
        self.btn_download.setEnabled(True)
        self.btn_close.setEnabled(True)
        self.lbl_status.setText(f"فشل التنزيل: {err}")
        QMessageBox.critical(self, "خطأ في التحديث", err)
