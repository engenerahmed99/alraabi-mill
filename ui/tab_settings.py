from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QScroller,
    QVBoxLayout,
    QWidget,
)

from database import DatabaseManager
from .styles import APP_STYLESHEET


class SettingsTab(QWidget):
    """تبويب الإعدادات التشغيلية والتكاليف وأوزان الأكياس والقفل التلقائي."""

    settings_updated = pyqtSignal()

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self._spins: Dict[str, QDoubleSpinBox] = {}
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(APP_STYLESHEET)
        self._build_ui()
        self.load_settings_to_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        QScroller.grabGesture(scroll.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setSpacing(10)

        grp_unit = QGroupBox("وحدة القياس الافتراضية والقفل التلقائي")
        u_grid = QGridLayout(grp_unit)
        self.cmb_output_unit = QComboBox()
        self.cmb_output_unit.addItem("طن (ton)", "ton")
        self.cmb_output_unit.addItem("كيس (bag)", "bag")
        self.cmb_output_unit.addItem("كيلوجرام (kg)", "kg")

        sp_idle = QDoubleSpinBox()
        sp_idle.setRange(0.0, 720.0)
        sp_idle.setSingleStep(5.0)
        sp_idle.setDecimals(0)
        self._spins["idle_lock_minutes"] = sp_idle

        u_grid.addWidget(QLabel("وحدة العرض والإدخال:"), 0, 0)
        u_grid.addWidget(self.cmb_output_unit, 0, 1)
        u_grid.addWidget(QLabel("القفل التلقائي عند الخمول (دقيقة):"), 0, 2)
        u_grid.addWidget(sp_idle, 0, 3)
        lay.addWidget(grp_unit)

        groups = [
            ("طاقة المطحنة وأوزان الأكياس", [
                ("الطاقة الاسمية اليومية (طن/يوم):", "nominal_capacity_tpd", 0.0, 5000.0, 10.0, 1),
                ("الساعات المخططة الافتراضية (س):", "planned_hours_default", 1.0, 24.0, 1.0, 1),
                ("أيام العمل المخططة شهرياً:", "planned_days_month", 1.0, 31.0, 1.0, 0),
                ("وزن كيس الدقيق (كجم):", "flour_bag_kg", 1.0, 200.0, 5.0, 1),
                ("وزن كيس السميد (كجم):", "semolina_bag_kg", 1.0, 200.0, 5.0, 1),
                ("وزن كيس النخالة (كجم):", "bran_bag_kg", 1.0, 200.0, 5.0, 1),
            ]),
            ("الكهرباء والمياه وأسعار البيع ($/طن)", [
                ("استهلاك الكهرباء المعياري (ك.و.س/طن):", "power_kwh_per_ton", 0.0, 500.0, 1.0, 1),
                ("تعرفة الكهرباء ($/ك.و.س):", "power_tariff_per_kwh", 0.0, 10.0, 0.01, 3),
                ("تكلفة المتر المكعب للماء ($/م³):", "water_cost_per_m3", 0.0, 50.0, 0.1, 2),
                ("سعر بيع دقيق 76% ($/طن):", "price_flour_76", 0.0, 5000.0, 5.0, 2),
                ("سعر بيع دقيق 87% ($/طن):", "price_flour_87", 0.0, 5000.0, 5.0, 2),
                ("سعر بيع دقيق 95% ($/طن):", "price_flour_95", 0.0, 5000.0, 5.0, 2),
                ("سعر بيع السميد ($/طن):", "price_semolina", 0.0, 5000.0, 5.0, 2),
                ("سعر بيع النخالة ($/طن):", "price_bran", 0.0, 5000.0, 5.0, 2),
                ("سعر بيع المخلفات ($/طن):", "price_waste_clean_sweep", 0.0, 5000.0, 5.0, 2),
            ]),
            ("التكاليف الثابتة الشهرية ($)", [
                ("رواتب وأجور شهرية ($):", "monthly_labor", 0.0, 1000000.0, 500.0, 2),
                ("صيانة شهرية ($):", "monthly_maintenance", 0.0, 1000000.0, 500.0, 2),
                ("إهلاك شهري ($):", "monthly_depreciation", 0.0, 1000000.0, 500.0, 2),
                ("مصاريف إدارية شهرية ($):", "monthly_admin", 0.0, 1000000.0, 500.0, 2),
            ]),
        ]
        for title, fields in groups:
            grp = QGroupBox(title)
            grid = QGridLayout(grp)
            for idx, (lbl, key, mn, mx, step, dec) in enumerate(fields):
                sp = QDoubleSpinBox()
                sp.setRange(mn, mx)
                sp.setSingleStep(step)
                sp.setDecimals(dec)
                self._spins[key] = sp
                r, c = idx // 2, (idx % 2) * 2
                grid.addWidget(QLabel(lbl), r, c)
                grid.addWidget(sp, r, c + 1)
            lay.addWidget(grp)

        btn_save = QPushButton("حفظ الإعدادات التشغيلية")
        btn_save.setStyleSheet("background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 10px 22px; border-radius: 5px;")
        btn_save.clicked.connect(self._on_save)
        lay.addWidget(btn_save, alignment=Qt.AlignmentFlag.AlignRight)
        lay.addStretch()

        scroll.setWidget(content)
        root.addWidget(scroll)

    def load_settings_to_ui(self) -> None:
        settings = self.db_manager.get_settings() or {}
        for key, sp in self._spins.items():
            if key in settings:
                sp.setValue(float(settings[key]))
        unit = str(settings.get("output_unit") or "ton").lower()
        idx = self.cmb_output_unit.findData(unit)
        if idx >= 0:
            self.cmb_output_unit.setCurrentIndex(idx)

    def _on_save(self) -> None:
        updates: Dict[str, Any] = {k: sp.value() for k, sp in self._spins.items()}
        updates["output_unit"] = str(self.cmb_output_unit.currentData() or "ton")
        self.db_manager.update_settings(updates)
        self.settings_updated.emit()
        QMessageBox.information(self, "تم الحفظ", "تم حفظ الإعدادات التشغيلية بنجاح.")
