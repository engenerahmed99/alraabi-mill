import os
import sys
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QGuiApplication, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QStatusBar,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
    QScroller,
)

from auth_dialog import LoginDialog
from database import DatabaseManager
from ui import (
    AboutTab,
    AppearanceTab,
    BackupsTab,
    DailyEntryTab,
    GradesTab,
    HelpTab,
    ReportsTab,
    SecurityTab,
    SettingsTab,
)
from ui.styles import APP_STYLESHEET
from version import APP_NAME, APP_VERSION, DEFAULT_ICON_PATH, DEFAULT_LOGO_PATH

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_ASSET_LOGO = PROJECT_ROOT / "asset" / "logo.png"


def _resolve_brand_asset(meta_path: str, default_path: str) -> str:
    candidates = [
        (meta_path or "").strip(),
        (default_path or "").strip(),
        str(DEFAULT_ASSET_LOGO),
    ]
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    return ""


def _present_auth_dialog(db_manager: DatabaseManager, parent: QWidget | None = None) -> int:
    meta = db_manager.get_app_meta() or {}
    logo_path = _resolve_brand_asset(str(meta.get("logo_path") or ""), DEFAULT_LOGO_PATH)
    icon_path = _resolve_brand_asset(str(meta.get("icon_path") or ""), DEFAULT_ICON_PATH or logo_path)

    dlg = LoginDialog(db_manager, parent, fullscreen_lock=True, logo_path=logo_path)
    dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    if icon_path:
       icon = QIcon(icon_path)
    if not icon.isNull():
        dlg.setWindowIcon(icon)
    return dlg.exec()


class AlRaabiMillWindow(QMainWindow):
    """النافذة الرئيسية بتخطيط عمودين وشريط قوائم وتبويبات مقسّمة إلى ملفات مستقلة."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        super().__init__()
        self.db_manager = db_manager
        self._has_unsaved_changes = False
        self._idle_seconds = 0

        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} — نظام إدارة التشغيل والتقارير")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self._build_ui()
        self._build_menubar()
        self._build_toolbar()
        self._build_statusbar()
        self._connect_signals()
        self._apply_branding_from_meta()
        self._fit_to_available_screen()

    def _fit_to_available_screen(self) -> None:
        # 1) تفعيل أزرار التحكم (تصغير، تكبير/استعادة، إغلاق) صراحةً
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )

        # 2) عدم تقييد الحد الأقصى للنافذة ليبقى زر التكبير/الاستعادة فعالاً في ويندوز
        self.setMaximumSize(16777215, 16777215)  # QWIDGETSIZE_MAX

        screen = self.screen() or QGuiApplication.primaryScreen()
        if not screen:
            self.showMaximized()
            return

        avail = screen.availableGeometry()
        # وضع حد أدنى مريح فقط (يسمح بالتحجيم والتصغير)
        self.setMinimumSize(min(960, avail.width()), min(620, avail.height()))

        # فتح النافذة مكبرة تلقائياً داخل مساحة الشاشة المتاحة (فوق شريط المهام)
        self.showMaximized()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # شريط مصغّر يظهر عند إخفاء القائمة الجانبية لإرجاعها بضغطة واحدة
        self.collapsed_strip = QFrame()
        self.collapsed_strip.setObjectName("CollapsedSidebarStrip")
        self.collapsed_strip.setFixedWidth(40)
        strip_lay = QVBoxLayout(self.collapsed_strip)
        strip_lay.setContentsMargins(2, 10, 2, 10)
        strip_lay.setSpacing(8)

        self.btn_expand_sidebar = QPushButton("‹")
        self.btn_expand_sidebar.setObjectName("SidebarArrowBtn")
        self.btn_expand_sidebar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_expand_sidebar.setToolTip("إظهار القائمة الجانبية (Ctrl+B)")
        self.btn_expand_sidebar.setFixedSize(32, 32)
        self.btn_expand_sidebar.clicked.connect(lambda: self.toggle_sidebar(False))
        strip_lay.addWidget(self.btn_expand_sidebar, alignment=Qt.AlignmentFlag.AlignHCenter)
        strip_lay.addStretch(1)
        self.collapsed_strip.hide()

        self.side_frame = QFrame()
        self.side_frame.setObjectName("SidebarFrame")
        self.side_frame.setFixedWidth(245)
        side_lay = QVBoxLayout(self.side_frame)
        side_lay.setContentsMargins(10, 10, 10, 10)
        side_lay.setSpacing(10)

        # صف علوي أنيق يحتوي على سهم الإخفاء بدون حدود
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(2, 0, 2, 0)
        lbl_menu_title = QLabel("القائمة")
        lbl_menu_title.setStyleSheet("color: #DBEAFE; font-size: 13px; font-weight: 800; border: none;")
        self.btn_toggle_sidebar = QPushButton("›")
        self.btn_toggle_sidebar.setObjectName("SidebarArrowBtn")
        self.btn_toggle_sidebar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_sidebar.setToolTip("إخفاء القائمة الجانبية لتوسيع المحتوى (Ctrl+B)")
        self.btn_toggle_sidebar.setFixedSize(32, 30)
        self.btn_toggle_sidebar.clicked.connect(lambda: self.toggle_sidebar(True))
        top_bar.addWidget(lbl_menu_title)
        top_bar.addStretch(1)
        top_bar.addWidget(self.btn_toggle_sidebar)
        side_lay.addLayout(top_bar)

        # بطاقة الشعار بدون أي حدود
        brand_card = QFrame()
        brand_card.setObjectName("BrandCard")
        brand_lay = QVBoxLayout(brand_card)
        brand_lay.setContentsMargins(4, 6, 4, 8)
        brand_lay.setSpacing(6)

        self.lbl_side_logo = QLabel()
        self.lbl_side_logo.setObjectName("SideLogo")
        self.lbl_side_logo.setFixedHeight(88)
        self.lbl_side_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_lay.addWidget(self.lbl_side_logo)

        lbl_app = QLabel(APP_NAME)
        lbl_app.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_app.setStyleSheet("color: #FFFFFF; font-size: 16px; font-weight: 800; border: none;")
        brand_lay.addWidget(lbl_app)

        lbl_sub = QLabel(f"الإصدار {APP_VERSION}")
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_sub.setStyleSheet("color: #93C5FD; font-size: 11px; font-weight: 700; border: none;")
        brand_lay.addWidget(lbl_sub)

        side_lay.addWidget(brand_card)

        # القائمة الجانبية مع إخفاء شريط التمرير وتفعيل التمرير باللمس والسحب
        self.sidebar = QListWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sidebar.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        QScroller.grabGesture(
            self.sidebar.viewport(),
            QScroller.ScrollerGestureType.LeftMouseButtonGesture,
        )

        for text in [
            "لوحة التحكم والتقارير",
            "تسجيل الفترات",
            "الإدارة والنسخ والأصناف",
            "الإعدادات والمظهر",
            "مساعدة",
            "حول النظام",
        ]:
            self.sidebar.addItem(QListWidgetItem(text))
        side_lay.addWidget(self.sidebar, stretch=1)

        self.reports_tab = ReportsTab(self.db_manager)

        if DailyEntryTab is not None:
            self.daily_tab = DailyEntryTab(self.db_manager)
        else:
            self.daily_tab = QWidget()
            lay = QVBoxLayout(self.daily_tab)
            lbl = QLabel("تبويب تسجيل الفترات غير متاح حالياً (أضف ui/tab_daily_entry.py).")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("font-size: 15px; font-weight: bold; color: #991B1B;")
            lay.addWidget(lbl)

        self.admin_tabs = QTabWidget()
        self.admin_tabs.setStyleSheet(APP_STYLESHEET)
        self.grades_tab = GradesTab(self.db_manager)
        self.settings_tab = SettingsTab(self.db_manager)
        self.backups_tab = BackupsTab(self.db_manager)
        self.security_tab = SecurityTab(self.db_manager)
        self.admin_tabs.addTab(self.grades_tab, "أصناف الدقيق والأسعار")
        self.admin_tabs.addTab(self.settings_tab, "الإعدادات التشغيلية والتكاليف")
        self.admin_tabs.addTab(self.backups_tab, "النسخ الاحتياطي والاستعادة")
        self.admin_tabs.addTab(self.security_tab, "الحسابات والأمان")

        self.appearance_tab = AppearanceTab(self.db_manager)
        self.help_tab = HelpTab()
        self.about_tab = AboutTab(self.db_manager)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.reports_tab)     # 0
        self.stack.addWidget(self.daily_tab)       # 1
        self.stack.addWidget(self.admin_tabs)      # 2
        self.stack.addWidget(self.appearance_tab)  # 3
        self.stack.addWidget(self.help_tab)        # 4
        self.stack.addWidget(self.about_tab)       # 5

        root.addWidget(self.collapsed_strip)
        root.addWidget(self.side_frame)
        root.addWidget(self.stack, stretch=1)
        self.sidebar.setCurrentRow(0)

    def toggle_sidebar(self, collapsed: bool | None = None) -> None:
        target_collapsed = (not self.side_frame.isHidden()) if collapsed is None else bool(collapsed)
        self.side_frame.setVisible(not target_collapsed)
        self.collapsed_strip.setVisible(target_collapsed)

    def _build_menubar(self) -> None:
        mb = self.menuBar()
        mb.clear()

        m_file = mb.addMenu("ملف")
        act_bak = QAction("نسخ احتياطي سريع", self)
        act_bak.triggered.connect(self._quick_backup)
        act_backups_tab = QAction("إدارة النسخ والاستعادة", self)
        act_backups_tab.triggered.connect(lambda: self._open_admin_subtab(2))
        act_lock = QAction("قفل الشاشة", self)
        act_lock.triggered.connect(self._lock_session)
        act_exit = QAction("خروج", self)
        act_exit.triggered.connect(self.close)
        m_file.addAction(act_bak)
        m_file.addAction(act_backups_tab)
        m_file.addSeparator()
        m_file.addAction(act_lock)
        m_file.addAction(act_exit)

        m_view = mb.addMenu("عرض")
        nav_items = [
            ("لوحة التحكم والتقارير", 0),
            ("تسجيل الفترات", 1),
            ("الإدارة والنسخ والأصناف", 2),
            ("الإعدادات والمظهر", 3),
        ]
        for label, idx in nav_items:
            act = QAction(label, self)
            act.triggered.connect(lambda _checked=False, i=idx: self.sidebar.setCurrentRow(i))
            m_view.addAction(act)
        m_view.addSeparator()
        act_sidebar = QAction("إظهار / إخفاء القائمة الجانبية", self)
        act_sidebar.setShortcut("Ctrl+B")
        act_sidebar.triggered.connect(lambda: self.toggle_sidebar(None))
        m_view.addAction(act_sidebar)
        act_fit = QAction("ملاءمة حجم الشاشة", self)
        act_fit.triggered.connect(self._fit_to_available_screen)
        m_view.addAction(act_fit)

        m_tools = mb.addMenu("أدوات")
        act_grades = QAction("أصناف الدقيق والأسعار", self)
        act_grades.triggered.connect(lambda: self._open_admin_subtab(0))
        act_settings = QAction("الإعدادات التشغيلية والتكاليف", self)
        act_settings.triggered.connect(lambda: self._open_admin_subtab(1))
        act_security = QAction("الحسابات والأمان", self)
        act_security.triggered.connect(lambda: self._open_admin_subtab(3))
        m_tools.addAction(act_grades)
        m_tools.addAction(act_settings)
        m_tools.addAction(act_security)

        m_help = mb.addMenu("مساعدة")
        act_help = QAction("دليل المساعدة", self)
        act_help.triggered.connect(lambda: self.sidebar.setCurrentRow(4))
        act_about = QAction("حول النظام", self)
        act_about.triggered.connect(lambda: self.sidebar.setCurrentRow(5))
        m_help.addAction(act_help)
        m_help.addAction(act_about)

    def _open_admin_subtab(self, tab_index: int) -> None:
        self.sidebar.setCurrentRow(2)
        self.admin_tabs.setCurrentIndex(tab_index)

    def _build_toolbar(self) -> None:
        tb = QToolBar("شريط الأدوات السريع")
        tb.setMovable(False)

        act_dash = QAction("التقارير", self)
        act_dash.triggered.connect(lambda: self.sidebar.setCurrentRow(0))
        act_entry = QAction("تسجيل فترة", self)
        act_entry.triggered.connect(lambda: self.sidebar.setCurrentRow(1))
        act_bak = QAction("النسخ الاحتياطي ", self)
        act_bak.triggered.connect(lambda:self._open_admin_subtab(2))
        act_lock = QAction("قفل الشاشة", self)
        act_lock.triggered.connect(self._lock_session)

        tb.addAction(act_dash)
        tb.addAction(act_entry)
        tb.addSeparator()
        tb.addAction(act_bak)
        tb.addAction(act_lock)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, tb)

    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)
        self.lbl_status_db = QLabel("النسخة النشطة: —")
        self.lbl_status_dirty = QLabel("● محفوظ")
        self.lbl_status_dirty.setStyleSheet("color: #86EFAC; font-weight: 800; padding: 0 8px;")
        self.lbl_status_ver = QLabel(f"الإصدار: {APP_VERSION}")
        self.lbl_status_clock = QLabel("")

        sb.addWidget(self.lbl_status_db)
        sb.addWidget(self.lbl_status_dirty)
        sb.addPermanentWidget(self.lbl_status_ver)
        sb.addPermanentWidget(self.lbl_status_clock)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._tick_clock)
        self._clock_timer.start(1000)
        self._tick_clock()

    def _tick_clock(self) -> None:
        self.lbl_status_clock.setText(datetime.now().strftime("%Y-%m-%d  %H:%M:%S"))
        settings = self.db_manager.get_settings() or {}
        idle_mins = float(settings.get("idle_lock_minutes") or 0.0)
        if idle_mins > 0:
            self._idle_seconds += 1
            if self._idle_seconds >= idle_mins * 60:
                self._idle_seconds = 0
                self._lock_session()

    def _connect_signals(self) -> None:
        self.sidebar.currentRowChanged.connect(self.stack.setCurrentIndex)

        if hasattr(self.daily_tab, "entry_saved"):
            self.daily_tab.entry_saved.connect(self._on_data_changed)
        if hasattr(self.daily_tab, "dirty_changed"):
            self.daily_tab.dirty_changed.connect(self._on_dirty_changed)

        self.reports_tab.edit_day_requested.connect(self._on_edit_day_requested)
        self.reports_tab.data_restored.connect(self._on_data_restored)
        self.reports_tab.branding_updated.connect(self._on_branding_updated)
        self.appearance_tab.branding_updated.connect(self._on_branding_updated)
        self.grades_tab.grades_updated.connect(self._on_settings_updated)
        self.settings_tab.settings_updated.connect(self._on_settings_updated)
        self.backups_tab.data_restored.connect(self._on_data_restored)

    def _on_dirty_changed(self, dirty: bool) -> None:
        self._has_unsaved_changes = bool(dirty)
        if self._has_unsaved_changes:
            self.lbl_status_dirty.setText("● تعديلات غير محفوظة")
            self.lbl_status_dirty.setStyleSheet("color: #FCA5A5; font-weight: 800; padding: 0 8px;")
        else:
            self.lbl_status_dirty.setText("● محفوظ")
            self.lbl_status_dirty.setStyleSheet("color: #86EFAC; font-weight: 800; padding: 0 8px;")

    def _quick_backup(self) -> None:
        try:
            res = self.db_manager.create_backup(
                source_type="manual",
                notes="نسخة سريعة من شريط الأدوات",
                deduplicate=True,
            )
            self.backups_tab.refresh_backups()
            self.appearance_tab.refresh_meta_ui()
            if res.get("status") == "duplicate":
                QMessageBox.information(
                    self,
                    "نسخة مطابقة",
                    f"البيانات لم تتغير؛ النسخة المطابقة موجودة مسبقاً في:\n{res['file_path']}",
                )
            else:
                QMessageBox.information(self, "تم النسخ الاحتياطي", f"تم حفظ النسخة في:\n{res['file_path']}")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", str(exc))

    def _lock_session(self) -> None:
        if _present_auth_dialog(self.db_manager, self) != QDialog.DialogCode.Accepted:
            self.close()

    def _apply_branding_from_meta(self) -> None:
        meta = self.db_manager.get_app_meta() or {}
        logo_path = _resolve_brand_asset(str(meta.get("logo_path") or ""), DEFAULT_LOGO_PATH)
        icon_path = _resolve_brand_asset(str(meta.get("icon_path") or ""), DEFAULT_ICON_PATH or logo_path)
        db_label = str(meta.get("active_db_label") or os.path.basename(self.db_manager.db_path)).strip()
        self.lbl_status_db.setText(f"النسخة النشطة: {db_label}")

        if logo_path:
            pix = QPixmap(logo_path)
            if not pix.isNull():
                self.lbl_side_logo.setPixmap(
                    pix.scaled(196, 82, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                )
        else:
            self.lbl_side_logo.setText(APP_NAME)
            self.lbl_side_logo.setStyleSheet("color: #FFFFFF; font-size: 15px; font-weight: 800;")

        if icon_path:
            icon = QIcon(icon_path)
            if not icon.isNull():
                self.setWindowIcon(icon)
                app = QApplication.instance()
                if app:
                    app.setWindowIcon(icon)

    def _on_branding_updated(self, _logo: str, _icon: str) -> None:
        self._apply_branding_from_meta()
        self.appearance_tab.refresh_meta_ui()

    def _on_data_changed(self, _entry_date: str) -> None:
        self._on_dirty_changed(False)
        self.reports_tab.refresh_current_period()

    def _on_edit_day_requested(self, entry_date: str) -> None:
        if hasattr(self.daily_tab, "load_date"):
            self.daily_tab.load_date(entry_date)
        self.sidebar.setCurrentRow(1)

    def _on_settings_updated(self) -> None:
        if hasattr(self.daily_tab, "reload_settings"):
            self.daily_tab.reload_settings()
        self.reports_tab.refresh_current_period()

    def _on_data_restored(self) -> None:
        if hasattr(self.daily_tab, "reload_settings"):
            self.daily_tab.reload_settings()
        if hasattr(self.daily_tab, "clear_form"):
            self.daily_tab.clear_form()
        if hasattr(self.daily_tab, "refresh_periods_table"):
            self.daily_tab.refresh_periods_table()
        self.reports_tab.refresh_meta_ui()
        self.reports_tab.refresh_exported_reports_table()
        self.reports_tab.refresh_current_period()
        self.grades_tab.refresh_grades()
        self.settings_tab.load_settings_to_ui()
        self.backups_tab.refresh_backups()
        self.appearance_tab.refresh_meta_ui()
        self._apply_branding_from_meta()

    def closeEvent(self, event) -> None:
        msg = (
            "توجد تعديلات لم يتم حفظها. هل أنت متأكد من إغلاق البرنامج؟"
            if self._has_unsaved_changes
            else "هل أنت متأكد من إغلاق نظام مطاحن الراعبي؟"
        )
        ans = QMessageBox.question(
            self,
            "تأكيد الإغلاق",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            self._lock_session()
            event.ignore()
            return

        if not self._has_unsaved_changes:
            try:
                self.db_manager.create_backup(
                    source_type="daily",
                    notes="نسخة يومية عند إغلاق البرنامج",
                    deduplicate=True,
                )
            except Exception:
                pass

        try:
            self.db_manager.close()
        except Exception:
            pass
        event.accept()


def main() -> None:
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setStyleSheet(APP_STYLESHEET)

    default_icon = _resolve_brand_asset("", DEFAULT_ICON_PATH or str(DEFAULT_ASSET_LOGO))
    if default_icon:
        icon = QIcon(default_icon)
        if not icon.isNull():
            app.setWindowIcon(icon)

    db_manager = DatabaseManager()
    if _present_auth_dialog(db_manager) != QDialog.DialogCode.Accepted:
        db_manager.close()
        sys.exit(0)

    window = AlRaabiMillWindow(db_manager)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
