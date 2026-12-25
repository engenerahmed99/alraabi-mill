from datetime import date
from typing import Any, Dict, List, Optional

from PyQt6.QtCore import QDate, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QScroller,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from calculator import UNIT_LABELS, from_tons, to_tons
from database import DatabaseManager


class DailyEntryTab(QWidget):
    """
    واجهة تسجيل الفترات التشغيلية المحدّثة:
    - أصناف دقيق ديناميكية تُبنى تلقائياً من flour_grades النشطة.
    - دعم وحدات القياس (طن / كيس / كجم) من الإعدادات مع التخزين الداخلي بالطن.
    - تتبع التعديلات غير المحفوظة عبر الإشارة dirty_changed.
    """

    entry_saved = pyqtSignal(str)
    dirty_changed = pyqtSignal(bool)

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self._settings: Dict[str, Any] = {}
        self._output_unit: str = "ton"
        self._unit_label: str = "طن"
        self._flour_grades: List[Dict[str, Any]] = []
        self._grade_spins: Dict[int, QDoubleSpinBox] = {}
        self._editing_period_id: Optional[int] = None
        self._loading: bool = False
        self._is_dirty: bool = False

        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._build_ui()
        self._connect_signals()
        self.reload_settings()
        self.clear_form()
        self.refresh_periods_table()

    def _build_ui(self) -> None:
        self.setStyleSheet("""
            QWidget {
                background-color: #F1F5F9;
                color: #0F172A;
                font-size: 12px;
            }
            QGroupBox {
                background-color: #FFFFFF;
                border: 1.5px solid #94A3B8;
                border-radius: 6px;
                margin-top: 12px;
                padding: 14px 10px 10px 10px;
                font-weight: bold;
                color: #0F294A;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top right;
                padding: 3px 12px;
                background-color: #0F294A;
                color: #FFFFFF;
                border-radius: 4px;
            }
            QLabel {
                background-color: transparent;
                color: #0F172A;
                font-weight: 700;
            }
            QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox {
                background-color: #FFFFFF;
                color: #0F172A;
                border: 1.2px solid #64748B;
                border-radius: 4px;
                padding: 5px 8px;
                font-weight: 600;
                selection-background-color: #0F294A;
                selection-color: #FFFFFF;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDoubleSpinBox:focus {
                border: 2px solid #1E3A8A;
                background-color: #EFF6FF;
            }
            QTableWidget {
                background-color: #FFFFFF;
                alternate-background-color: #E2E8F0;
                color: #0F172A;
                gridline-color: #94A3B8;
                border: 1.5px solid #64748B;
                border-radius: 4px;
                font-size: 11px;
                font-weight: 600;
            }
            QTableWidget::item:selected {
                background-color: #0F294A;
                color: #FFFFFF;
            }
            QHeaderView::section {
                background-color: #0F294A;
                color: #FFFFFF;
                font-size: 11px;
                font-weight: bold;
                padding: 5px 4px;
                border: 1px solid #1E293B;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        QScroller.grabGesture(scroll.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)

        content = QWidget()
        main_lay = QVBoxLayout(content)
        main_lay.setSpacing(10)

        # 1. بيانات الفترة والتاريخ
        grp_meta = QGroupBox("1. تعريف الفترة التشغيلية والتاريخ")
        meta_grid = QGridLayout(grp_meta)
        meta_grid.setSpacing(8)

        self.date_entry = QDateEdit()
        self.date_entry.setCalendarPopup(True)
        self.date_entry.setDisplayFormat("yyyy-MM-dd")

        self.txt_period_name = QLineEdit()
        self.txt_period_name.setPlaceholderText("مثال: فترة صباحية أو وردية 1...")
        self.txt_period_name.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.cmb_wheat_type = QComboBox()
        self.cmb_wheat_type.setEditable(True)

        self.lbl_mode_status = QLabel("الوضع الحالي: تسجيل فترة جديدة")
        self.lbl_mode_status.setStyleSheet(
            "background-color: #1E3A8A; color: #FFFFFF; padding: 6px 12px; border-radius: 4px; font-weight: bold;"
        )

        self.lbl_unit_badge = QLabel("وحدة الإدخال الحالية: طن")
        self.lbl_unit_badge.setStyleSheet(
            "background-color: #FEF3C7; color: #92400E; padding: 6px 12px; border: 1px solid #D97706; border-radius: 4px; font-weight: bold;"
        )

        meta_grid.addWidget(QLabel("التاريخ:"), 0, 0)
        meta_grid.addWidget(self.date_entry, 0, 1)
        meta_grid.addWidget(QLabel("اسم / تسمية الفترة:"), 0, 2)
        meta_grid.addWidget(self.txt_period_name, 0, 3)

        meta_grid.addWidget(QLabel("نوع القمح / الخلطة:"), 1, 0)
        meta_grid.addWidget(self.cmb_wheat_type, 1, 1)
        meta_grid.addWidget(self.lbl_mode_status, 1, 2)
        meta_grid.addWidget(self.lbl_unit_badge, 1, 3)
        main_lay.addWidget(grp_meta)

        # 2. ساعات التشغيل والقمح والطاقة
        grp_op = QGroupBox("2. ساعات التشغيل والقمح الخام والكهرباء")
        op_grid = QGridLayout(grp_op)
        op_grid.setSpacing(8)

        self._num_inputs: Dict[str, QDoubleSpinBox] = {}
        op_fields = [
            ("الساعات المخططة (س):", "planned_hours", 0.0, 72.0, 0.5, 1),
            ("ساعات التوقف (س):", "total_stop_hours", 0.0, 72.0, 0.5, 1),
            ("ساعات التشغيل الفعلية (تلقائي):", "actual_run_hours", 0.0, 72.0, 0.5, 1),
            ("القمح الخام المطحون (طن):", "raw_wheat_tons", 0.0, 100000.0, 1.0, 2),
            ("مياه الترطيب (م³):", "conditioning_water_tons", 0.0, 50000.0, 0.5, 2),
            ("استهلاك الكهرباء (ك.و.س):", "energy_kwh", 0.0, 1000000.0, 50.0, 0),
        ]
        for idx, (lbl, key, mn, mx, step, dec) in enumerate(op_fields):
            sp = self._make_spin(mn, mx, step, dec)
            if key == "actual_run_hours":
                sp.setReadOnly(True)
                sp.setStyleSheet("background-color: #CBD5E1; color: #0F172A; font-weight: bold;")
            self._num_inputs[key] = sp
            r, c = idx // 2, (idx % 2) * 2
            op_grid.addWidget(QLabel(lbl), r, c)
            op_grid.addWidget(sp, r, c + 1)
        main_lay.addWidget(grp_op)

        # 3. أصناف الدقيق الديناميكية
        self.grp_flour = QGroupBox("3. مخرجات الدقيق (أصناف ديناميكية)")
        self.flour_grid = QGridLayout(self.grp_flour)
        self.flour_grid.setSpacing(8)
        main_lay.addWidget(self.grp_flour)

        # 4. بقية المخرجات والمصروفات والإجماليات
        self.grp_other_out = QGroupBox("4. بقية المخرجات والمصروفات والإجماليات")
        out_grid = QGridLayout(self.grp_other_out)
        out_grid.setSpacing(8)

        self._other_labels: Dict[str, QLabel] = {}
        other_fields = [
            ("سميد الأسرة", "tons_semolina", 0.0, 1000000.0, 0.5, 2),
            ("النخالة", "tons_bran", 0.0, 1000000.0, 0.5, 2),
            ("المخلفات", "tons_waste_total", 0.0, 1000000.0, 0.5, 2),
            ("إجمالي الدقيق (تلقائي)", "tons_flour_total", 0.0, 1000000.0, 0.5, 2),
            ("إجمالي المخرجات الكلية (تلقائي)", "total_output_tons", 0.0, 1000000.0, 0.5, 2),
            ("مصروفات إضافية مباشرة ($):", "variable_and_direct_cost", 0.0, 10000000.0, 10.0, 2),
        ]
        for idx, (lbl_text, key, mn, mx, step, dec) in enumerate(other_fields):
            lbl_w = QLabel(lbl_text)
            sp = self._make_spin(mn, mx, step, dec)
            if key in ("tons_flour_total", "total_output_tons"):
                sp.setReadOnly(True)
                sp.setStyleSheet("background-color: #CBD5E1; color: #0F172A; font-weight: bold;")
            self._num_inputs[key] = sp
            self._other_labels[key] = lbl_w
            r, c = idx // 2, (idx % 2) * 2
            out_grid.addWidget(lbl_w, r, c)
            out_grid.addWidget(sp, r, c + 1)
        main_lay.addWidget(self.grp_other_out)

        # أزرار الحفظ والتفريغ
        btn_bar = QHBoxLayout()
        self.btn_save = QPushButton("حفظ الفترة الجديدة")
        self.btn_save.setStyleSheet(
            "QPushButton { background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 9px 22px; border-radius: 5px; }"
            "QPushButton:hover { background-color: #1E3A8A; }"
        )
        self.btn_new_entry = QPushButton("فترة جديدة / تفريغ الحقول")
        self.btn_new_entry.setStyleSheet(
            "QPushButton { background-color: #334155; color: #FFFFFF; font-weight: bold; padding: 9px 16px; border-radius: 5px; }"
            "QPushButton:hover { background-color: #475569; }"
        )
        btn_bar.addWidget(self.btn_save)
        btn_bar.addWidget(self.btn_new_entry)
        btn_bar.addStretch()
        main_lay.addLayout(btn_bar)

        # 5. جدول الفترات المسجلة
        grp_list = QGroupBox("5. سجل الفترات المحفوظة (انقر مرتين للتعديل أو حدد فترات لحذفها)")
        list_lay = QVBoxLayout(grp_list)

        self.tbl_periods = QTableWidget()
        self.tbl_periods.setAlternatingRowColors(True)
        self.tbl_periods.setColumnCount(8)
        self.tbl_periods.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_periods.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tbl_periods.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_periods.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_periods.horizontalHeader().setStretchLastSection(True)
        self.tbl_periods.setMinimumHeight(220)
        QScroller.grabGesture(self.tbl_periods.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
        list_lay.addWidget(self.tbl_periods)

        del_bar = QHBoxLayout()
        self.btn_load_selected = QPushButton("تحميل الفترة المحددة للتعديل")
        self.btn_load_selected.setStyleSheet(
            "QPushButton { background-color: #1D4ED8; color: #FFFFFF; font-weight: bold; padding: 8px 14px; border-radius: 5px; }"
            "QPushButton:hover { background-color: #1E40AF; }"
        )
        self.btn_delete_selected = QPushButton("حذف الفترات المحددة")
        self.btn_delete_selected.setStyleSheet(
            "QPushButton { background-color: #B91C1C; color: #FFFFFF; font-weight: bold; padding: 8px 14px; border-radius: 5px; }"
            "QPushButton:hover { background-color: #991B1B; }"
        )
        self.btn_delete_all = QPushButton("حذف الكل")
        self.btn_delete_all.setStyleSheet(
            "QPushButton { background-color: #7F1D1D; color: #FFFFFF; font-weight: bold; padding: 8px 14px; border-radius: 5px; }"
            "QPushButton:hover { background-color: #450A0A; }"
        )
        del_bar.addWidget(self.btn_load_selected)
        del_bar.addWidget(self.btn_delete_selected)
        del_bar.addStretch()
        del_bar.addWidget(self.btn_delete_all)
        list_lay.addLayout(del_bar)

        main_lay.addWidget(grp_list)
        scroll.setWidget(content)
        root.addWidget(scroll)

    @staticmethod
    def _make_spin(mn: float, mx: float, step: float, dec: int) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(mn, mx)
        sp.setSingleStep(step)
        sp.setDecimals(dec)
        sp.setAlignment(Qt.AlignmentFlag.AlignRight)
        return sp

    def _set_dirty(self, dirty: bool) -> None:
        if self._is_dirty != dirty:
            self._is_dirty = dirty
            self.dirty_changed.emit(dirty)

    def _connect_signals(self) -> None:
        self.btn_new_entry.clicked.connect(self.clear_form)
        self.btn_save.clicked.connect(self._on_save_clicked)
        self.btn_load_selected.clicked.connect(self._on_load_selected_clicked)
        self.tbl_periods.cellDoubleClicked.connect(lambda _r, _c: self._on_load_selected_clicked())
        self.btn_delete_selected.clicked.connect(self._on_delete_selected_clicked)
        self.btn_delete_all.clicked.connect(self._on_delete_all_clicked)

        self.txt_period_name.textChanged.connect(lambda: None if self._loading else self._set_dirty(True))
        self.date_entry.dateChanged.connect(lambda: None if self._loading else self._set_dirty(True))
        self.cmb_wheat_type.currentTextChanged.connect(lambda: None if self._loading else self._set_dirty(True))

        for key, sp in self._num_inputs.items():
            if key in ("actual_run_hours", "tons_flour_total", "total_output_tons"):
                continue
            sp.valueChanged.connect(self._on_any_value_changed)

    def _on_any_value_changed(self) -> None:
        self._recalculate_live_totals()
        if not self._loading:
            self._set_dirty(True)

    def _bag_weight_for(self, key: str) -> float:
        if key == "tons_semolina":
            return float(self._settings.get("semolina_bag_kg", 50.0))
        if key == "tons_bran":
            return float(self._settings.get("bran_bag_kg", 40.0))
        return float(self._settings.get("flour_bag_kg", 50.0))

    def _rebuild_flour_inputs(self) -> None:
        # مسح العناصر السابقة
        while self.flour_grid.count():
            item = self.flour_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._grade_spins.clear()

        if not self._flour_grades:
            self.flour_grid.addWidget(
                QLabel("لا توجد أصناف دقيق نشطة. يمكنك إضافتها من (الإدارة → أصناف الدقيق)."), 0, 0
            )
            return

        dec = 0 if self._output_unit == "bag" else 2
        step = 1.0 if self._output_unit == "bag" else (10.0 if self._output_unit == "kg" else 0.5)

        for idx, g in enumerate(self._flour_grades):
            gid = int(g["id"])
            g_name = str(g.get("name") or g.get("code") or f"صنف {gid}")
            lbl = QLabel(f"{g_name} ({self._unit_label}):")
            sp = self._make_spin(0.0, 1_000_000.0, step, dec)
            sp.valueChanged.connect(self._on_any_value_changed)
            self._grade_spins[gid] = sp
            r, c = idx // 2, (idx % 2) * 2
            self.flour_grid.addWidget(lbl, r, c)
            self.flour_grid.addWidget(sp, r, c + 1)

    def _update_unit_labels(self) -> None:
        u = self._unit_label
        self.lbl_unit_badge.setText(f"وحدة الإدخال والعرض: {u}")
        self.grp_flour.setTitle(f"3. مخرجات الدقيق — أصناف ديناميكية ({u})")
        self._other_labels["tons_semolina"].setText(f"سميد الأسرة ({u}):")
        self._other_labels["tons_bran"].setText(f"النخالة ({u}):")
        self._other_labels["tons_waste_total"].setText(f"المخلفات ({u}):")
        self._other_labels["tons_flour_total"].setText(f"إجمالي الدقيق (تلقائي - {u}):")
        self._other_labels["total_output_tons"].setText(f"إجمالي المخرجات الكلية (تلقائي - {u}):")

        self.tbl_periods.setHorizontalHeaderLabels([
            "م",
            "التاريخ",
            "اسم الفترة",
            "نوع القمح",
            "ساعات التشغيل",
            "القمح (طن)",
            f"إجمالي الدقيق ({u})",
            f"إجمالي المخرجات ({u})",
        ])

    def _recalculate_live_totals(self) -> None:
        planned = self._num_inputs["planned_hours"].value()
        stop = self._num_inputs["total_stop_hours"].value()
        self._num_inputs["actual_run_hours"].setValue(max(0.0, planned - stop))

        flour_tons = 0.0
        for g in self._flour_grades:
            gid = int(g["id"])
            sp = self._grade_spins.get(gid)
            if sp is not None:
                flour_tons += to_tons(sp.value(), self._output_unit, float(g.get("bag_weight_kg", 50.0)))

        sem_tons = to_tons(self._num_inputs["tons_semolina"].value(), self._output_unit, self._bag_weight_for("tons_semolina"))
        bran_tons = to_tons(self._num_inputs["tons_bran"].value(), self._output_unit, self._bag_weight_for("tons_bran"))
        waste_tons = to_tons(self._num_inputs["tons_waste_total"].value(), self._output_unit, self._bag_weight_for("tons_waste_total"))
        out_tons = flour_tons + sem_tons + bran_tons + waste_tons

        disp_bag = self._bag_weight_for("tons_flour_total")
        self._num_inputs["tons_flour_total"].setValue(from_tons(flour_tons, self._output_unit, disp_bag))
        self._num_inputs["total_output_tons"].setValue(from_tons(out_tons, self._output_unit, disp_bag))

    def reload_settings(self) -> None:
        prev_loading = self._loading
        self._loading = True
        try:
            self._settings = self.db_manager.get_settings() or {}
            self._output_unit = str(self._settings.get("output_unit") or "ton").strip().lower()
            if self._output_unit not in UNIT_LABELS:
                self._output_unit = "ton"
            self._unit_label = UNIT_LABELS[self._output_unit]
            self._flour_grades = self.db_manager.get_flour_grades(active_only=True)

            self._update_unit_labels()
            self._rebuild_flour_inputs()

            self.cmb_wheat_type.clear()
            for w in self.db_manager.get_wheat_types():
                self.cmb_wheat_type.addItem(w["name"], w["id"])
        finally:
            self._loading = prev_loading

        self._recalculate_live_totals()
        self.refresh_periods_table()

    def clear_form(self) -> None:
        self._loading = True
        try:
            self._editing_period_id = None
            self.lbl_mode_status.setText("الوضع الحالي: تسجيل فترة جديدة")
            self.lbl_mode_status.setStyleSheet(
                "background-color: #1E3A8A; color: #FFFFFF; padding: 6px 12px; border-radius: 4px; font-weight: bold;"
            )
            self.btn_save.setText("حفظ الفترة الجديدة")

            today = date.today()
            self.date_entry.setDate(QDate(today.year, today.month, today.day))
            self.txt_period_name.setText("")

            for sp in self._grade_spins.values():
                sp.setValue(0.0)

            for key, sp in self._num_inputs.items():
                if key == "planned_hours" and "planned_hours_default" in self._settings:
                    sp.setValue(float(self._settings["planned_hours_default"]))
                else:
                    sp.setValue(0.0)
            self._recalculate_live_totals()
        finally:
            self._loading = False
            self._set_dirty(False)

    def load_date(self, entry_date_str: str) -> None:
        parts = [int(x) for x in str(entry_date_str).split("-")]
        if len(parts) == 3:
            self.date_entry.setDate(QDate(parts[0], parts[1], parts[2]))

        self.refresh_periods_table()
        matching_rows = self.db_manager.get_records_by_range(entry_date_str, entry_date_str)
        if not matching_rows:
            return

        target_id = int(matching_rows[-1]["id"])
        for row_idx in range(self.tbl_periods.rowCount()):
            item = self.tbl_periods.item(row_idx, 0)
            if item and item.data(Qt.ItemDataRole.UserRole) == target_id:
                self.tbl_periods.selectRow(row_idx)
                self._on_load_selected_clicked()
                break

    def refresh_periods_table(self) -> None:
        rows = self.db_manager.get_all_periods()
        self.tbl_periods.setRowCount(len(rows))
        disp_bag = self._bag_weight_for("tons_flour_total")
        for r_idx, r in enumerate(rows):
            seq_num = r_idx + 1
            db_id = int(r["id"])
            flour_tons = float(r.get("tons_flour_total", 0.0))
            out_tons = float(r.get("total_output_tons", 0.0))

            flour_disp = from_tons(flour_tons, self._output_unit, disp_bag)
            out_disp = from_tons(out_tons, self._output_unit, disp_bag)

            items = [
                str(seq_num),
                str(r.get("entry_date", "")),
                str(r.get("period_name", "")),
                str(r.get("wheat_name", "")),
                f"{float(r.get('actual_run_hours', 0.0)):.1f}",
                f"{float(r.get('raw_wheat_tons', 0.0)):.2f}",
                f"{flour_disp:,.2f}",
                f"{out_disp:,.2f}",
            ]
            for c_idx, val in enumerate(items):
                it = QTableWidgetItem(val)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it.setData(Qt.ItemDataRole.UserRole, db_id)
                self.tbl_periods.setItem(r_idx, c_idx, it)

    def _get_selected_period_ids(self) -> List[int]:
        ids: List[int] = []
        sel_model = self.tbl_periods.selectionModel()
        if sel_model:
            for idx in sel_model.selectedRows():
                cell = self.tbl_periods.item(idx.row(), 0)
                if cell:
                    raw_id = cell.data(Qt.ItemDataRole.UserRole)
                    if raw_id is not None:
                        ids.append(int(raw_id))
        if not ids:
            cur_row = self.tbl_periods.currentRow()
            if cur_row >= 0:
                cell = self.tbl_periods.item(cur_row, 0)
                if cell:
                    raw_id = cell.data(Qt.ItemDataRole.UserRole)
                    if raw_id is not None:
                        ids.append(int(raw_id))
        return list(dict.fromkeys(ids))

    def _on_load_selected_clicked(self) -> None:
        ids = self._get_selected_period_ids()
        if not ids:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد فترة من الجدول أولاً.")
            return
        period_id = ids[0]
        rec = self.db_manager.get_period_by_id(period_id)
        if not rec:
            QMessageBox.warning(self, "تنبيه", "تعذر العثور على الفترة المحددة في قاعدة البيانات.")
            self.refresh_periods_table()
            return

        self._loading = True
        try:
            self._editing_period_id = period_id
            self.lbl_mode_status.setText(f"الوضع الحالي: تعديل الفترة ({rec.get('period_name', '')})")
            self.lbl_mode_status.setStyleSheet(
                "background-color: #92400E; color: #FFFFFF; padding: 6px 12px; border-radius: 4px; font-weight: bold;"
            )
            self.btn_save.setText("حفظ التعديلات على الفترة")

            parts = [int(x) for x in str(rec["entry_date"]).split("-")]
            if len(parts) == 3:
                self.date_entry.setDate(QDate(parts[0], parts[1], parts[2]))

            self.txt_period_name.setText(str(rec.get("period_name") or ""))
            self.cmb_wheat_type.setCurrentText(str(rec.get("wheat_name") or ""))

            # تحميل الأصناف الديناميكية
            for sp in self._grade_spins.values():
                sp.setValue(0.0)
            dyn_outputs = rec.get("flour_outputs") or []
            if dyn_outputs:
                for item in dyn_outputs:
                    gid = int(item.get("flour_grade_id") or 0)
                    sp = self._grade_spins.get(gid)
                    if sp is not None:
                        bag_kg = float(item.get("bag_weight_kg") or 50.0)
                        sp.setValue(from_tons(float(item.get("quantity_tons") or 0.0), self._output_unit, bag_kg))
            else:
                legacy_map = {"F76": "tons_f76", "F87": "tons_f87", "F95": "tons_f95"}
                for g in self._flour_grades:
                    code = str(g.get("code") or "").upper()
                    if code in legacy_map:
                        sp = self._grade_spins.get(int(g["id"]))
                        if sp is not None:
                            sp.setValue(from_tons(float(rec.get(legacy_map[code]) or 0.0), self._output_unit, float(g.get("bag_weight_kg", 50.0))))

            for key, sp in self._num_inputs.items():
                if key == "variable_and_direct_cost":
                    sp.setValue(float(rec.get("extra_daily_expense") or 0.0))
                elif key in ("tons_semolina", "tons_bran", "tons_waste_total"):
                    sp.setValue(from_tons(float(rec.get(key) or 0.0), self._output_unit, self._bag_weight_for(key)))
                elif key in rec and rec[key] is not None:
                    sp.setValue(float(rec[key]))
            self._recalculate_live_totals()
        finally:
            self._loading = False
            self._set_dirty(False)

    def _on_save_clicked(self) -> None:
        entry_date_str = self.date_entry.date().toString("yyyy-MM-dd")
        period_name = self.txt_period_name.text().strip()
        if not period_name:
            next_num = self.tbl_periods.rowCount() + 1
            period_name = f"فترة {next_num} ({entry_date_str})"

        flour_outputs = []
        for g in self._flour_grades:
            gid = int(g["id"])
            sp = self._grade_spins.get(gid)
            if sp is not None:
                qty_tons = to_tons(sp.value(), self._output_unit, float(g.get("bag_weight_kg", 50.0)))
                flour_outputs.append({
                    "flour_grade_id": gid,
                    "code": str(g.get("code") or "").upper(),
                    "quantity_tons": qty_tons,
                })

        payload: Dict[str, Any] = {
            "entry_date": entry_date_str,
            "period_name": period_name,
            "wheat_name": self.cmb_wheat_type.currentText().strip(),
            "wheat_type_id": self.cmb_wheat_type.currentData(),
            "flour_outputs": flour_outputs,
            "planned_hours": self._num_inputs["planned_hours"].value(),
            "total_stop_hours": self._num_inputs["total_stop_hours"].value(),
            "raw_wheat_tons": self._num_inputs["raw_wheat_tons"].value(),
            "conditioning_water_tons": self._num_inputs["conditioning_water_tons"].value(),
            "energy_kwh": self._num_inputs["energy_kwh"].value(),
            "tons_semolina": to_tons(self._num_inputs["tons_semolina"].value(), self._output_unit, self._bag_weight_for("tons_semolina")),
            "tons_bran": to_tons(self._num_inputs["tons_bran"].value(), self._output_unit, self._bag_weight_for("tons_bran")),
            "tons_waste_total": to_tons(self._num_inputs["tons_waste_total"].value(), self._output_unit, self._bag_weight_for("tons_waste_total")),
            "variable_and_direct_cost": self._num_inputs["variable_and_direct_cost"].value(),
        }

        try:
            self.db_manager.save_period(payload, period_id=self._editing_period_id)
            self._set_dirty(False)
            QMessageBox.information(self, "تم الحفظ", f"تم حفظ ({period_name}) بتاريخ {entry_date_str} بنجاح.")
            self.refresh_periods_table()
            self.clear_form()
            self.entry_saved.emit(entry_date_str)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ في الحفظ", "تعذر حفظ الفترة:\n" + str(exc))

    def _on_delete_selected_clicked(self) -> None:
        ids = self._get_selected_period_ids()
        if not ids:
            QMessageBox.warning(self, "تنبيه", "حدد فترة واحدة أو أكثر من الجدول لحذفها.")
            return

        reply = QMessageBox.question(
            self,
            "تأكيد الحذف",
            f"هل أنت متأكد من حذف ({len(ids)}) فترة/فترات محددة نهائياً من قاعدة البيانات؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            deleted_count = self.db_manager.delete_periods_by_ids(ids)
            if self._editing_period_id in ids:
                self.clear_form()
            self.refresh_periods_table()
            self.entry_saved.emit(self.date_entry.date().toString("yyyy-MM-dd"))
            QMessageBox.information(self, "تم الحذف", f"تم حذف ({deleted_count}) فترة بنجاح.")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ في الحذف", "تعذر حذف الفترات:\n" + str(exc))

    def _on_delete_all_clicked(self) -> None:
        if self.tbl_periods.rowCount() == 0:
            QMessageBox.information(self, "معلومة", "لا توجد فترات مسجلة لحذفها.")
            return

        reply = QMessageBox.question(
            self,
            "تأكيد حذف الكل",
            "تحذير: سيتم حذف جميع الفترات المسجلة نهائياً وإعادة الترقيم من (1)!\nهل تريد المتابعة؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            deleted_count = self.db_manager.delete_all_periods()
            self.clear_form()
            self.refresh_periods_table()
            self.entry_saved.emit(self.date_entry.date().toString("yyyy-MM-dd"))
            QMessageBox.information(self, "تم حذف الكل", f"تم حذف جميع الفترات ({deleted_count}) بنجاح.")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ في الحذف", "تعذر حذف جميع الفترات:\n" + str(exc))
