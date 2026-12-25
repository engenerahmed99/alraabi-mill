import os
import subprocess
import tempfile
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import QDate, QRectF, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QImage, QMouseEvent, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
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
    QTabWidget,
)

from calculator import UNIT_LABELS, from_tons
from database import DatabaseManager
from excel_importer import ExcelPeriodImporter
from workers import ReportWorker
from .styles import APP_STYLESHEET


class PeriodBarChartWidget(QWidget):
    """مخطط أعمدة مباشر لمقارنة إنتاج الدقيق والتكاليف والهامش مع النقر المزدوج."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._rows: List[Dict[str, Any]] = []
        self._hit_boxes: List[Dict[str, Any]] = []
        self._selected_idx: Optional[int] = None
        self._selected_info_text: str = "انقر نقراً مزدوجاً على أي فترة في الرسم لإظهار اسمها الكامل وتفاصيلها"
        self.setMinimumHeight(295)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    def set_data(self, rows: List[Dict[str, Any]]) -> None:
        self._rows = list(rows or [])
        self._selected_idx = None
        self._selected_info_text = (
            "انقر نقراً مزدوجاً على أي فترة في الرسم لإظهار اسمها الكامل وتفاصيلها"
            if self._rows
            else "لا توجد فترات ضمن النطاق الحالي لعرض الرسم البياني"
        )
        self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        for box in self._hit_boxes:
            if box["rect"].contains(pos):
                idx = box["index"]
                row = box["row"]
                self._selected_idx = idx
                full_name = str(row.get("period_name") or f"فترة #{idx + 1}")
                p_date = str(row.get("entry_date") or "")
                flour = float(row.get("tons_flour_total", 0.0))
                cost = float(row.get("variable_and_direct_cost", 0.0))
                margin = float(row.get("gross_operating_margin", 0.0))
                self._selected_info_text = (
                    f"اسم الفترة: {full_name}  |  التاريخ: {p_date}  |  "
                    f"الدقيق: {flour:.2f} طن  |  التكاليف: ${cost:,.2f}  |  الهامش: ${margin:,.2f}"
                )
                self.update()
                QMessageBox.information(
                    self,
                    "تفاصيل الفترة المحددة",
                    f"اسم الفترة الكامل:\n{full_name}\n\nالتاريخ: {p_date}\n"
                    f"إنتاج الدقيق: {flour:.2f} طن\nالتكاليف المباشرة: ${cost:,.2f}\nالهامش التشغيلي: ${margin:,.2f}",
                )
                return
        super().mouseDoubleClickEvent(event)

    def render_to_image(self, width: int = 1100, height: int = 420) -> QImage:
        img = QImage(width, height, QImage.Format.Format_ARGB32)
        img.fill(QColor("#FFFFFF"))
        self._paint_chart(img, show_banner=True)
        return img

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        self._paint_chart(self, show_banner=True)

    def _paint_chart(self, target, show_banner: bool = True) -> None:
        painter = QPainter(target)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = target.rect()
        painter.fillRect(rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#94A3B8"), 1.5))
        painter.drawRoundedRect(QRectF(rect).adjusted(1, 1, -1, -1), 6, 6)
        if target is self:
            self._hit_boxes = []

        banner_h = 28 if show_banner else 0
        if show_banner:
            banner_rect = QRectF(10, 8, rect.width() - 20, banner_h)
            painter.fillRect(banner_rect, QColor("#EFF6FF"))
            painter.setPen(QPen(QColor("#1E3A8A"), 1.0))
            painter.drawRoundedRect(banner_rect, 4, 4)
            painter.setPen(QColor("#0F294A"))
            painter.setFont(QFont("Calibri", 10, QFont.Weight.Bold))
            painter.drawText(
                banner_rect.adjusted(8, 0, -8, 0),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                self._selected_info_text,
            )

        legend_y = 12 + banner_h
        legend_items = [
            ("إنتاج الدقيق (طن)", QColor("#1E3A8A")),
            ("التكاليف المباشرة ($)", QColor("#B91C1C")),
            ("الهامش التشغيلي ($)", QColor("#15803D")),
        ]
        x_cursor = rect.width() - 24
        painter.setFont(QFont("Calibri", 10, QFont.Weight.Bold))
        for text, col in legend_items:
            tw = painter.fontMetrics().horizontalAdvance(text)
            x_cursor -= 14
            painter.fillRect(QRectF(x_cursor, legend_y + 2, 12, 12), col)
            x_cursor -= (tw + 6)
            painter.setPen(QColor("#0F172A"))
            painter.drawText(
                QRectF(x_cursor, legend_y, tw + 4, 18),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                text,
            )
            x_cursor -= 18

        if not self._rows:
            painter.setPen(QColor("#475569"))
            painter.setFont(QFont("Calibri", 11, QFont.Weight.Bold))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "لا توجد فترات ضمن النطاق الحالي لعرض الرسم البياني")
            painter.end()
            return

        display_rows = self._rows[-12:]
        margin_top = legend_y + 28
        margin_bottom = 44
        margin_side = 28
        plot_w = max(100.0, rect.width() - 2 * margin_side)
        plot_h = max(80.0, rect.height() - margin_top - margin_bottom)
        base_y = margin_top + plot_h
        painter.setPen(QPen(QColor("#334155"), 1.5))
        painter.drawLine(int(margin_side), int(base_y), int(margin_side + plot_w), int(base_y))

        max_val = 1.0
        for r in display_rows:
            max_val = max(
                max_val,
                abs(float(r.get("tons_flour_total", 0.0))),
                abs(float(r.get("variable_and_direct_cost", 0.0))),
                abs(float(r.get("gross_operating_margin", 0.0))),
            )

        slot_w = plot_w / len(display_rows)
        bar_w = max(6.0, min(22.0, (slot_w - 14.0) / 3.0))
        gap_w = 3.0
        val_font = QFont("Calibri", 8, QFont.Weight.Bold)
        lbl_font = QFont("Calibri", 9, QFont.Weight.Bold)

        for idx, r in enumerate(display_rows):
            slot_left = margin_side + idx * slot_w
            slot_rect = QRectF(slot_left, margin_top - 14, slot_w, plot_h + margin_bottom + 10)
            if target is self:
                self._hit_boxes.append({"index": idx, "row": r, "rect": slot_rect})
            if self._selected_idx == idx:
                painter.fillRect(slot_rect.adjusted(2, 0, -2, -2), QColor("#FEF3C7"))
                painter.setPen(QPen(QColor("#D97706"), 1.5))
                painter.drawRoundedRect(slot_rect.adjusted(2, 0, -2, -2), 4, 4)

            group_w = 3 * bar_w + 2 * gap_w
            start_x = slot_left + max(0.0, (slot_w - group_w) / 2.0)
            series = [
                (float(r.get("tons_flour_total", 0.0)), QColor("#1E3A8A"), f"{float(r.get('tons_flour_total', 0.0)):.1f}"),
                (float(r.get("variable_and_direct_cost", 0.0)), QColor("#B91C1C"), f"{float(r.get('variable_and_direct_cost', 0.0)):.0f}"),
                (float(r.get("gross_operating_margin", 0.0)), QColor("#15803D"), f"{float(r.get('gross_operating_margin', 0.0)):.0f}"),
            ]
            for s_i, (val, col, txt_val) in enumerate(series):
                bx = start_x + s_i * (bar_w + gap_w)
                bh = max(2.0, min(1.0, abs(val) / max_val) * (plot_h - 18.0))
                by = base_y - bh
                painter.fillRect(QRectF(bx, by, bar_w, bh), col)
                painter.setPen(col)
                painter.setFont(val_font)
                painter.drawText(QRectF(bx - 8, by - 13, bar_w + 16, 12), Qt.AlignmentFlag.AlignCenter, txt_val)

            p_label = str(r.get("period_name") or r.get("entry_date") or f"#{idx + 1}")
            if len(p_label) > 12:
                p_label = p_label[:11] + "…"
            painter.setPen(QColor("#0F172A"))
            painter.setFont(lbl_font)
            painter.drawText(
                QRectF(slot_left + 2, base_y + 4, slot_w - 4, 34),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                p_label,
            )
        painter.end()


class ReportsTab(QWidget):
    """تبويب التقارير والرسوم البيانية ومزامنة Excel وإدارة التقارير المستخرجة."""

    edit_day_requested = pyqtSignal(str)
    data_restored = pyqtSignal()
    branding_updated = pyqtSignal(str, str)

    def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self._current_summary: Dict[str, Any] = {}
        self._all_report_rows: List[Dict[str, Any]] = []
        self._pending_export_meta: Dict[str, Any] = {}
        self._worker: Optional[ReportWorker] = None

        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(APP_STYLESHEET)
        self._build_ui()
        self._connect_signals()
        self.refresh_exported_reports_table()
        self.set_period("month", date.today().isoformat())

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(APP_STYLESHEET)

        # ==================== التبويب 1: الملخص والفترة (الافتراضي) ====================
        ov_scroll = QScrollArea()
        ov_scroll.setWidgetResizable(True)
        ov_scroll.setFrameShape(QFrame.Shape.NoFrame)
        QScroller.grabGesture(ov_scroll.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)

        tab_overview = QWidget()
        ov_lay = QVBoxLayout(tab_overview)
        ov_lay.setContentsMargins(10, 10, 10, 10)
        ov_lay.setSpacing(10)

        grp_filter = QGroupBox("1. تحديد نوع التقرير والفترة الزمنية")
        f_grid = QGridLayout(grp_filter)
        self.cmb_period_type = QComboBox()
        self.cmb_period_type.addItem("يوم محدد", "day")
        self.cmb_period_type.addItem("من تاريخ إلى تاريخ (مخصص)", "custom")
        self.cmb_period_type.addItem("تقرير شهري", "month")
        self.cmb_period_type.addItem("تقرير سنوي", "year")
        self.cmb_period_type.setCurrentIndex(2)

        today = date.today()
        q_today = QDate(today.year, today.month, today.day)
        self.date_ref = QDateEdit(q_today)
        self.date_ref.setCalendarPopup(True)
        self.date_ref.setDisplayFormat("yyyy-MM-dd")
        self.date_from = QDateEdit(QDate(today.year, today.month, 1))
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_to = QDateEdit(q_today)
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")

        self.btn_run_report = QPushButton("عرض التقرير")
        self.btn_run_report.setStyleSheet(
            "background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 8px 16px; border-radius: 5px;"
        )
        self.btn_export_excel = QPushButton("تصدير إلى Excel")
        self.btn_export_excel.setStyleSheet(
            "background-color: #15803D; color: #FFFFFF; font-weight: bold; padding: 8px 16px; border-radius: 5px;"
        )

        f_grid.addWidget(QLabel("نوع التقرير:"), 0, 0)
        f_grid.addWidget(self.cmb_period_type, 0, 1)
        f_grid.addWidget(QLabel("التاريخ المرجعي:"), 0, 2)
        f_grid.addWidget(self.date_ref, 0, 3)
        f_grid.addWidget(QLabel("من تاريخ:"), 1, 0)
        f_grid.addWidget(self.date_from, 1, 1)
        f_grid.addWidget(QLabel("إلى تاريخ:"), 1, 2)
        f_grid.addWidget(self.date_to, 1, 3)

        btn_h = QHBoxLayout()
        btn_h.addWidget(self.btn_run_report)
        btn_h.addWidget(self.btn_export_excel)
        btn_h.addStretch()
        f_grid.addLayout(btn_h, 2, 0, 1, 4)

        self.lbl_active_range = QLabel("النطاق الحالي: ...")
        self.lbl_active_range.setStyleSheet(
            "background-color: #1E3A8A; color: #FFFFFF; padding: 6px 12px; border-radius: 4px;"
        )
        f_grid.addWidget(self.lbl_active_range, 3, 0, 1, 4)
        ov_lay.addWidget(grp_filter)

        grp_cards = QGroupBox("2. ملخص الفترة المختارة")
        grp_cards.setMinimumHeight(275)
        c_grid = QGridLayout(grp_cards)
        c_grid.setSpacing(10)

        self.card_periods_count = self._make_kpi_card("عدد الفترات المنفذة", "0 فترة", "#FEF3C7", "#92400E")
        self.card_wheat_tons = self._make_kpi_card("القمح الخام (طن)", "0.00", "#DBEAFE", "#0F294A")
        self.card_flour_tons = self._make_kpi_card("إجمالي الدقيق", "0.00", "#DBEAFE", "#0F294A")
        self.card_output_tons = self._make_kpi_card("إجمالي المخرجات", "0.00", "#E0E7FF", "#1E3A8A")
        self.card_total_costs = self._make_kpi_card("إجمالي التكاليف ($)", "$0.00", "#FEE2E2", "#991B1B")
        self.card_net_profit = self._make_kpi_card("صافي الربح التشغيلي ($)", "$0.00", "#DCFCE7", "#14532D")
        for idx, card in enumerate([
            self.card_periods_count, self.card_wheat_tons, self.card_flour_tons,
            self.card_output_tons, self.card_total_costs, self.card_net_profit,
        ]):
            c_grid.addWidget(card, idx // 3, idx % 3)

        self.lbl_grades_summary = QLabel("تفصيل الأصناف: —")
        self.lbl_grades_summary.setWordWrap(True)
        self.lbl_grades_summary.setMinimumHeight(20)
        self.lbl_grades_summary.setStyleSheet(
            "background-color: #EFF6FF; border: 1px solid #93C5FD; border-radius: 4px; padding: 6px 10px; color: #0F294A;"
        )
        c_grid.addWidget(self.lbl_grades_summary, 2, 0, 1, 3)
        ov_lay.addWidget(grp_cards)
        ov_lay.addStretch(1)

        ov_scroll.setWidget(tab_overview)

        # ==================== التبويب 2: الرسوم البيانية ====================
        tab_chart = QWidget()
        ch_root = QVBoxLayout(tab_chart)
        ch_root.setContentsMargins(10, 10, 10, 10)
        grp_chart = QGroupBox("3. الرسم البياني المقارن")
        ch_lay = QVBoxLayout(grp_chart)
        self.chart_widget = PeriodBarChartWidget()
        ch_lay.addWidget(self.chart_widget, stretch=1)
        ch_root.addWidget(grp_chart, stretch=1)

        # ==================== التبويب 3: تفاصيل الفترات ====================
        tab_details = QWidget()
        dt_root = QVBoxLayout(tab_details)
        dt_root.setContentsMargins(10, 10, 10, 10)
        grp_table = QGroupBox("4. تفاصيل الفترات في النطاق + البحث والتعديل والمسح")
        t_lay = QVBoxLayout(grp_table)
        t_lay.setSpacing(8)

        search_bar = QHBoxLayout()
        self.txt_search_period = QLineEdit()
        self.txt_search_period.setPlaceholderText("بحث باسم الفترة أو التاريخ...")
        self.btn_clear_search = QPushButton("إظهار كل الفترات")
        self.btn_export_filtered = QPushButton("تصدير الفترات الظاهرة فقط")
        search_bar.addWidget(QLabel("بحث:"))
        search_bar.addWidget(self.txt_search_period, stretch=2)
        search_bar.addWidget(self.btn_clear_search)
        search_bar.addWidget(self.btn_export_filtered)
        t_lay.addLayout(search_bar)

        # صف أزرار التعديل والمسح (ظاهر دائماً فوق الجدول)
        actions_bar = QHBoxLayout()
        self.btn_edit_period = QPushButton("تعديل فترة")
        self.btn_edit_period.setStyleSheet(
            "background-color: #1D4ED8; color: #FFFFFF; font-weight: bold; padding: 7px 16px; border-radius: 4px;"
        )
        # self.btn_delete_period = QPushButton("مسح فترة محددة")
        # self.btn_delete_period.setStyleSheet(
        #     "background-color: #B91C1C; color: #FFFFFF; font-weight: bold; padding: 7px 16px; border-radius: 4px;"
        # )
        self.btn_delete_all_periods = QPushButton("مسح الكل")
        self.btn_delete_all_periods.setStyleSheet(
            "background-color: #7F1D1D; color: #FFFFFF; font-weight: bold; padding: 7px 16px; border-radius: 4px;"
        )
        actions_bar.addWidget(self.btn_edit_period)
        # actions_bar.addWidget(self.btn_delete_period)
        actions_bar.addWidget(self.btn_delete_all_periods)
        actions_bar.addStretch()
        t_lay.addLayout(actions_bar)

        self.tbl_report_periods = QTableWidget(0, 10)
        self.tbl_report_periods.setAlternatingRowColors(True)
        self.tbl_report_periods.setHorizontalHeaderLabels([
            "م", "التاريخ", "اسم الفترة", "نوع القمح", "ساعات التشغيل",
            "القمح (طن)", "إجمالي الدقيق", "إجمالي المخرجات",
            "التكاليف المباشرة ($)", "الهامش التشغيلي ($)",
        ])
        self.tbl_report_periods.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_report_periods.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_report_periods.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_report_periods.horizontalHeader().setStretchLastSection(True)
        QScroller.grabGesture(self.tbl_report_periods.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
        t_lay.addWidget(self.tbl_report_periods, stretch=1)
        dt_root.addWidget(grp_table, stretch=1)

        # ==================== التبويب 4: التقارير المستخرجة ====================
        tab_exported = QWidget()
        ex_root = QVBoxLayout(tab_exported)
        ex_root.setContentsMargins(10, 10, 10, 10)
        grp_exported = QGroupBox("5. إدارة التقارير المستخرجة (نقر مزدوج أو زر لفتح التقرير)")
        ex_lay = QVBoxLayout(grp_exported)
        ex_btns = QHBoxLayout()
        self.btn_open_report = QPushButton("فتح التقرير المحدد")
        self.btn_open_report.setStyleSheet(
            "background-color: #15803D; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;"
        )
        self.btn_open_folder = QPushButton("فتح مجلد التقرير")
        self.btn_open_folder.setStyleSheet(
            "background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;"
        )
        self.btn_delete_report_log = QPushButton("حذف من السجل")
        self.btn_delete_report_log.setStyleSheet(
            "background-color: #B91C1C; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;"
        )
        self.btn_refresh_reports_log = QPushButton("تحديث السجل")
        self.btn_refresh_reports_log.setStyleSheet(
            "background-color: #334155; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;"
        )
        ex_btns.addWidget(self.btn_open_report)
        ex_btns.addWidget(self.btn_open_folder)
        ex_btns.addWidget(self.btn_delete_report_log)
        ex_btns.addWidget(self.btn_refresh_reports_log)
        ex_btns.addStretch()
        ex_lay.addLayout(ex_btns)

        self.tbl_exported_reports = QTableWidget(0, 8)
        self.tbl_exported_reports.setAlternatingRowColors(True)
        self.tbl_exported_reports.setHorizontalHeaderLabels([
            "المعرف", "تاريخ الاستخراج", "عنوان التقرير", "النطاق الزمني",
            "عدد الفترات", "النسخة", "الحجم (KB)", "المسار / الحالة",
        ])
        self.tbl_exported_reports.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_exported_reports.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_exported_reports.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_exported_reports.horizontalHeader().setStretchLastSection(True)
        ex_lay.addWidget(self.tbl_exported_reports, stretch=1)
        ex_root.addWidget(grp_exported, stretch=1)

        self.tabs.addTab(ov_scroll, "الملخص والفترة")
        self.tabs.addTab(tab_chart, "الرسوم البيانية")
        self.tabs.addTab(tab_details, "تفاصيل الفترات")
        self.tabs.addTab(tab_exported, "التقارير المستخرجة")
        self.tabs.setCurrentIndex(0)

        root.addWidget(self.tabs)

    @staticmethod
    def _make_kpi_card(title: str, value: str, bg_hex: str, fg_hex: str) -> QFrame:
        frame = QFrame()
        frame.setMinimumHeight(96)
        frame.setSizePolicy(
            frame.sizePolicy().horizontalPolicy(),
            frame.sizePolicy().verticalPolicy().Minimum,
        )
        frame.setStyleSheet(
            f"QFrame {{ background-color: {bg_hex}; border: 1.5px solid {fg_hex}; border-radius: 6px; padding: 10px; }}"
        )
        v = QVBoxLayout(frame)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(4)

        lbl_t = QLabel(title)
        lbl_t.setMinimumHeight(22)
        lbl_t.setStyleSheet(f"color: {fg_hex}; font-size: 12px; font-weight: bold; border: none; background: transparent;")
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_v = QLabel(value)
        lbl_v.setObjectName("kpi_value")
        lbl_v.setMinimumHeight(28)
        lbl_v.setStyleSheet(f"color: {fg_hex}; font-size: 17px; font-weight: 800; border: none; background: transparent;")
        lbl_v.setAlignment(Qt.AlignmentFlag.AlignCenter)

        v.addWidget(lbl_t)
        v.addWidget(lbl_v)
        return frame

    @staticmethod
    def _set_card_value(card: QFrame, text: str) -> None:
        lbl = card.findChild(QLabel, "kpi_value")
        if lbl:
            lbl.setText(text)

    @staticmethod
    def _set_card_title(card: QFrame, text: str) -> None:
        labels = card.findChildren(QLabel)
        if labels:
            labels[0].setText(text)

    def _connect_signals(self) -> None:
        self.btn_run_report.clicked.connect(self._on_run_report_clicked)
        self.cmb_period_type.currentIndexChanged.connect(lambda _: self._on_run_report_clicked())
        self.date_ref.dateChanged.connect(lambda _: self._on_run_report_clicked())
        self.date_from.dateChanged.connect(lambda _: self._on_run_report_clicked())
        self.date_to.dateChanged.connect(lambda _: self._on_run_report_clicked())

        self.btn_export_excel.clicked.connect(lambda: self._on_export_clicked(filtered_only=False))
        self.btn_export_filtered.clicked.connect(lambda: self._on_export_clicked(filtered_only=True))

        self.txt_search_period.textChanged.connect(self._apply_search_filter)
        self.btn_clear_search.clicked.connect(self._clear_search_filter)
        self.tbl_report_periods.cellDoubleClicked.connect(self._on_report_row_double_clicked)

        # أزرار تعديل ومسح الفترات
        self.btn_edit_period.clicked.connect(self._edit_selected_period)
        # self.btn_delete_period.clicked.connect(self._delete_selected_period)
        self.btn_delete_all_periods.clicked.connect(self._delete_all_periods)

        self.btn_open_report.clicked.connect(self._open_selected_report)
        self.btn_open_folder.clicked.connect(self._open_selected_report_folder)
        self.btn_delete_report_log.clicked.connect(self._delete_selected_report_log)
        self.btn_refresh_reports_log.clicked.connect(self.refresh_exported_reports_table)
        self.tbl_exported_reports.cellDoubleClicked.connect(self._open_selected_report)

    def refresh_meta_ui(self) -> None:
        """دالة توافقية عند الاستدعاء من main.py بعد استعادة قاعدة البيانات."""
        pass

    def _selected_period_info(self) -> Optional[Tuple[int, str, str]]:
        row = self.tbl_report_periods.currentRow()
        if row < 0:
            return None
        date_item = self.tbl_report_periods.item(row, 1)
        name_item = self.tbl_report_periods.item(row, 2)
        entry_date = (date_item.text() if date_item else "").strip()
        period_name = (name_item.text() if name_item else "").strip()
        rows = self._get_filtered_rows()
        period_id = -1
        if 0 <= row < len(rows):
            raw_id = rows[row].get("id") or rows[row].get("period_id")
            if raw_id is not None:
                try:
                    period_id = int(raw_id)
                except (TypeError, ValueError):
                    period_id = -1
        return period_id, entry_date, period_name

    def _edit_selected_period(self) -> None:
        sel = self._selected_period_info()
        if not sel:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد فترة من الجدول أولاً لتعديلها.")
            return
        _, entry_date, _ = sel
        if not entry_date:
            QMessageBox.warning(self, "تنبيه", "تعذر تحديد تاريخ الفترة المختارة.")
            return
        self.edit_day_requested.emit(entry_date)

    def _delete_selected_period(self) -> None:
        sel = self._selected_period_info()
        if not sel:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد فترة من الجدول أولاً لمسحها.")
            return
        period_id, entry_date, period_name = sel
        ans = QMessageBox.question(
            self,
            "تأكيد مسح الفترة",
            f"هل أنت متأكد من مسح الفترة التالية؟\n• الاسم: {period_name or '—'}\n• التاريخ: {entry_date or '—'}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return

        deleted = False
        if period_id > 0 and hasattr(self.db_manager, "delete_period_by_id"):
            self.db_manager.delete_period_by_id(period_id)
            deleted = True
        elif period_id > 0 and hasattr(self.db_manager, "delete_period"):
            self.db_manager.delete_period(period_id)
            deleted = True
        elif entry_date and hasattr(self.db_manager, "delete_periods_by_date"):
            self.db_manager.delete_periods_by_date(entry_date)
            deleted = True

        if not deleted:
            QMessageBox.critical(self, "غير مدعوم", "دالة حذف الفترة غير متوفرة في مدير قاعدة البيانات.")
            return

        self.refresh_current_period()
        self.data_restored.emit()
        QMessageBox.information(self, "تم المسح", "تم مسح الفترة المحددة بنجاح.")

    def _delete_all_periods(self) -> None:
        if not self._all_report_rows:
            QMessageBox.information(self, "تنبيه", "لا توجد فترات في النطاق الحالي لمسحها.")
            return
        ans = QMessageBox.warning(
            self,
            "تأكيد مسح الكل",
            "سيتم مسح جميع الفترات التشغيلية في قاعدة البيانات.\nهل تريد المتابعة؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return

        deleted = False
        for fn_name in ("delete_all_periods", "clear_all_periods", "delete_periods"):
            if hasattr(self.db_manager, fn_name):
                getattr(self.db_manager, fn_name)()
                deleted = True
                break

        if not deleted:
            QMessageBox.critical(self, "غير مدعوم", "دالة مسح جميع الفترات غير متوفرة في مدير قاعدة البيانات.")
            return

        self.refresh_current_period()
        self.data_restored.emit()
        QMessageBox.information(self, "تم المسح", "تم مسح جميع الفترات بنجاح.")

    def _on_import_excel_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "اختيار ملف Excel للمزامنة", "", "Excel Files (*.xlsx)")
        if not path:
            return
        try:
            importer = ExcelPeriodImporter(self.db_manager)
            preview = importer.preview_import(path)
            if preview["errors"]:
                QMessageBox.critical(self, "أخطاء في الملف", "\n".join(preview["errors"]))
                return
            ans = QMessageBox.question(
                self,
                "تأكيد عكس التعديلات من Excel",
                f"سيتم أخذ نسخة أمان تلقائية ثم تطبيق:\n"
                f"• إضافة فترات جديدة: {preview['to_insert']}\n"
                f"• تحديث فترات حالية: {preview['to_update']}\n\nهل تريد المتابعة؟",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return
            res = importer.apply_import(path, create_safety_backup=True)
            self.refresh_current_period()
            self.data_restored.emit()
            QMessageBox.information(
                self,
                "تمت المزامنة",
                f"تمت إضافة ({res['inserted']}) وتحديث ({res['updated']}) فترة.\nنسخة الأمان: {res['backup_path']}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "خطأ في الاستيراد", str(exc))

    def refresh_exported_reports_table(self) -> None:
        if not hasattr(self.db_manager, "get_exported_reports"):
            return
        rows = self.db_manager.get_exported_reports() or []
        self.tbl_exported_reports.setRowCount(len(rows))
        for r_idx, r in enumerate(rows):
            exists = bool(r.get("exists"))
            path_txt = str(r.get("file_path") or "")
            status_txt = path_txt if exists else f"[مفقود] {path_txt}"
            vals = [
                str(r.get("id", "")),
                str(r.get("exported_at", "")),
                str(r.get("report_title", "")),
                str(r.get("date_range", "")),
                str(r.get("periods_count", 0)),
                str(r.get("active_db_label", "")),
                f"{float(r.get('file_size_kb', 0.0)):,.1f}",
                status_txt,
            ]
            for c_idx, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, path_txt)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight if c_idx == 7 else Qt.AlignmentFlag.AlignCenter)
                if not exists:
                    item.setForeground(QColor("#B91C1C"))
                self.tbl_exported_reports.setItem(r_idx, c_idx, item)

    def _selected_report_row(self) -> Optional[Tuple[int, str]]:
        row = self.tbl_exported_reports.currentRow()
        if row < 0:
            return None
        id_item = self.tbl_exported_reports.item(row, 0)
        path_item = self.tbl_exported_reports.item(row, 7)
        if not id_item or not path_item:
            return None
        try:
            rep_id = int(id_item.text())
        except ValueError:
            return None
        return rep_id, str(path_item.data(Qt.ItemDataRole.UserRole) or "").strip()

    def _open_selected_report(self, _row: int = -1, _col: int = -1) -> None:
        sel = self._selected_report_row()
        if not sel:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد تقرير من السجل أولاً.")
            return
        _, file_path = sel
        if not file_path or not os.path.exists(file_path):
            QMessageBox.critical(self, "الملف غير موجود", "تعذر العثور على ملف التقرير في المسار المسجل.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))

    def _open_selected_report_folder(self) -> None:
        sel = self._selected_report_row()
        if not sel:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد تقرير من السجل أولاً.")
            return
        _, file_path = sel
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "تنبيه", "الملف غير موجود في المسار المسجل.")
            return
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(file_path)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(file_path)))

    def _delete_selected_report_log(self) -> None:
        sel = self._selected_report_row()
        if not sel:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد تقرير من السجل أولاً.")
            return
        rep_id, _ = sel
        self.db_manager.delete_exported_report(rep_id)
        self.refresh_exported_reports_table()

    def _on_report_row_double_clicked(self, row: int, _col: int) -> None:
        date_item = self.tbl_report_periods.item(row, 1)
        if date_item and date_item.text().strip():
            self.edit_day_requested.emit(date_item.text().strip())

    def set_period(self, period_type: str, ref_date_str: str) -> None:
        idx = self.cmb_period_type.findData(period_type)
        if idx >= 0:
            self.cmb_period_type.blockSignals(True)
            self.cmb_period_type.setCurrentIndex(idx)
            self.cmb_period_type.blockSignals(False)
        parts = [int(x) for x in str(ref_date_str).split("-")]
        if len(parts) == 3:
            self.date_ref.blockSignals(True)
            self.date_ref.setDate(QDate(parts[0], parts[1], parts[2]))
            self.date_ref.blockSignals(False)
        self._on_run_report_clicked()

    def refresh_current_period(self) -> None:
        self._on_run_report_clicked()

    def _on_run_report_clicked(self) -> None:
        ptype = str(self.cmb_period_type.currentData() or "month")
        ref_s = self.date_ref.date().toString("yyyy-MM-dd")
        from_s = self.date_from.date().toString("yyyy-MM-dd")
        to_s = self.date_to.date().toString("yyyy-MM-dd")
        if ptype == "custom":
            if from_s > to_s:
                from_s, to_s = to_s, from_s
            self.lbl_active_range.setText(f"النطاق الحالي: من ({from_s}) إلى ({to_s})")
            self._start_worker(mode="calculate", period_type="custom", start_date=from_s, end_date=to_s)
        else:
            s_bound, e_bound, label = self.db_manager.get_period_bounds(ptype, ref_s)
            self.lbl_active_range.setText(f"النطاق الحالي: {label} | من ({s_bound}) إلى ({e_bound})")
            self._start_worker(mode="calculate", period_type=ptype, ref_date=ref_s, label=label)

    def _start_worker(self, **kwargs) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(500)
        self._worker = ReportWorker(db_manager=self.db_manager, parent=self, **kwargs)
        self._worker.calculation_finished.connect(self._on_calculation_finished)
        self._worker.export_finished.connect(self._on_export_finished)
        self._worker.error_occurred.connect(self._on_worker_error)
        self._worker.start()

    def _on_calculation_finished(self, result: Dict[str, Any]) -> None:
        self._current_summary = result or {}
        self._all_report_rows = list(self._current_summary.get("daily_rows") or [])
        unit_label = str(self._current_summary.get("output_unit_label") or "طن")

        self._set_card_title(self.card_flour_tons, f"إجمالي الدقيق ({unit_label})")
        self._set_card_title(self.card_output_tons, f"إجمالي المخرجات ({unit_label})")

        self._set_card_value(self.card_periods_count, f"{int(self._current_summary.get('periods_count', 0))} فترة")
        self._set_card_value(self.card_wheat_tons, f"{float(self._current_summary.get('raw_wheat_tons', 0.0)):,.2f}")
        self._set_card_value(
            self.card_flour_tons,
            f"{float(self._current_summary.get('tons_flour_display', self._current_summary.get('tons_flour_total', 0.0))):,.2f}",
        )
        self._set_card_value(
            self.card_output_tons,
            f"{float(self._current_summary.get('total_output_display', self._current_summary.get('total_output_tons', 0.0))):,.2f}",
        )
        self._set_card_value(self.card_total_costs, f"${float(self._current_summary.get('total_costs', 0.0)):,.2f}")
        net_p = float(self._current_summary.get("net_operating_profit", 0.0))
        self._set_card_value(self.card_net_profit, f"${net_p:,.2f}")

        breakdown = self._current_summary.get("flour_grade_breakdown") or []
        if breakdown:
            parts = [
                f"{g.get('name', g.get('code'))}: {float(g.get('display_qty', 0.0)):,.2f} {unit_label}"
                for g in breakdown
            ]
            self.lbl_grades_summary.setText("تفصيل الأصناف: " + "  |  ".join(parts))
        else:
            self.lbl_grades_summary.setText("تفصيل الأصناف: لا توجد بيانات أصناف في هذا النطاق")

        self.tbl_report_periods.setHorizontalHeaderLabels([
            "م", "التاريخ", "اسم الفترة", "نوع القمح", "ساعات التشغيل",
            "القمح (طن)", f"إجمالي الدقيق ({unit_label})", f"إجمالي المخرجات ({unit_label})",
            "التكاليف المباشرة ($)", "الهامش التشغيلي ($)",
        ])
        self._apply_search_filter()

    def _clear_search_filter(self) -> None:
        self.txt_search_period.setText("")
        self._apply_search_filter()

    def _get_filtered_rows(self) -> List[Dict[str, Any]]:
        query = self.txt_search_period.text().strip().lower()
        if not query:
            return list(self._all_report_rows)
        return [
            r for r in self._all_report_rows
            if query in str(r.get("period_name") or "").lower()
            or query in str(r.get("entry_date") or "").lower()
            or query in str(r.get("wheat_name") or "").lower()
        ]

    def _apply_search_filter(self) -> None:
        rows = self._get_filtered_rows()
        self.chart_widget.set_data(rows)
        self.tbl_report_periods.setRowCount(len(rows))
        settings = self.db_manager.get_settings() or {}
        output_unit = str(settings.get("output_unit") or "ton").lower()
        if output_unit not in UNIT_LABELS:
            output_unit = "ton"
        bag_kg = float(settings.get("flour_bag_kg", 50.0))

        for r_idx, r in enumerate(rows):
            flour_disp = from_tons(float(r.get("tons_flour_total", 0.0)), output_unit, bag_kg)
            out_disp = from_tons(float(r.get("total_output_tons", 0.0)), output_unit, bag_kg)
            vals = [
                str(r.get("period_seq", r_idx + 1)), str(r.get("entry_date", "")),
                str(r.get("period_name", "")), str(r.get("wheat_name", "")),
                f"{float(r.get('actual_run_hours', 0.0)):.1f}", f"{float(r.get('raw_wheat_tons', 0.0)):.2f}",
                f"{flour_disp:,.2f}", f"{out_disp:,.2f}",
                f"${float(r.get('variable_and_direct_cost', 0.0)):,.2f}", f"${float(r.get('gross_operating_margin', 0.0)):,.2f}",
            ]
            for c_idx, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_report_periods.setItem(r_idx, c_idx, item)

    def _on_export_clicked(self, filtered_only: bool = False) -> None:
        if not self._current_summary:
            QMessageBox.warning(self, "تنبيه", "يرجى عرض التقرير أولاً قبل التصدير.")
            return
        summary_to_export = dict(self._current_summary)
        if filtered_only:
            filtered = self._get_filtered_rows()
            summary_to_export["daily_rows"] = filtered
            summary_to_export["periods_count"] = len(filtered)
        meta = self.db_manager.get_app_meta() or {}
        if meta.get("logo_path"):
            summary_to_export["logo_path"] = meta["logo_path"]
        if meta.get("active_db_label"):
            summary_to_export["active_db_label"] = meta["active_db_label"]

        file_path, _ = QFileDialog.getSaveFileName(
            self, "حفظ تقرير Excel", f"تقرير_مطاحن_الراعبي_{date.today().isoformat()}.xlsx", "Excel Files (*.xlsx)"
        )
        if not file_path:
            return

        chart_img = self.chart_widget.render_to_image(width=1100, height=420)
        tmp_fd, tmp_img_path = tempfile.mkstemp(suffix=".png", prefix="alraabi_chart_")
        os.close(tmp_fd)
        chart_img.save(tmp_img_path, "PNG")
        summary_to_export["chart_image_path"] = tmp_img_path

        self._pending_export_meta = {
            "report_title": str(summary_to_export.get("period_label") or os.path.basename(file_path)),
            "period_type": str(self.cmb_period_type.currentData() or ""),
            "date_range": f"{summary_to_export.get('start_date', '')} -> {summary_to_export.get('end_date', '')}",
            "periods_count": int(summary_to_export.get("periods_count", 0)),
            "active_db_label": str(summary_to_export.get("active_db_label") or ""),
        }
        self._start_worker(mode="export", summary=summary_to_export, output_path=file_path)

    def _on_export_finished(self, saved_path: str) -> None:
        meta = self._pending_export_meta or {}
        if hasattr(self.db_manager, "record_exported_report"):
            self.db_manager.record_exported_report(
                file_path=saved_path,
                report_title=meta.get("report_title") or os.path.basename(saved_path),
                period_type=meta.get("period_type") or "",
                date_range=meta.get("date_range") or "",
                periods_count=int(meta.get("periods_count") or 0),
                active_db_label=meta.get("active_db_label") or "",
            )
        self.refresh_exported_reports_table()
        QMessageBox.information(self, "تم التصدير", f"تم تصدير التقرير بنجاح إلى:\n{saved_path}")

    def _on_worker_error(self, err_msg: str) -> None:
        QMessageBox.critical(self, "خطأ في التقرير", f"حدث خطأ أثناء حساب الفترة:\n{err_msg}")
