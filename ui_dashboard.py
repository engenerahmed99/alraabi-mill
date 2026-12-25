# import os
# import subprocess
# import tempfile
# from datetime import date, datetime
# from typing import Any, Dict, List, Optional, Tuple

# from PyQt6.QtCore import QDate, QRectF, Qt, QUrl, pyqtSignal
# from PyQt6.QtGui import QColor, QDesktopServices, QFont, QImage, QMouseEvent, QPainter, QPen, QPixmap
# from PyQt6.QtWidgets import (
#     QAbstractItemView,
#     QComboBox,
#     QDateEdit,
#     QDialog,
#     QDoubleSpinBox,
#     QFileDialog,
#     QFrame,
#     QGridLayout,
#     QGroupBox,
#     QHBoxLayout,
#     QHeaderView,
#     QLabel,
#     QLineEdit,
#     QMessageBox,
#     QPushButton,
#     QScrollArea,
#     QScroller,
#     QTabWidget,
#     QTableWidget,
#     QTableWidgetItem,
#     QVBoxLayout,
#     QWidget,
# )

# from auth_dialog import ChangePasswordDialog
# from calculator import UNIT_LABELS, from_tons
# from database import DatabaseManager
# from excel_importer import ExcelPeriodImporter
# from workers import ReportWorker


# class PeriodBarChartWidget(QWidget):
#     """مخطط أعمدة مباشر لمقارنة إنتاج الدقيق والتكاليف والهامش مع النقر المزدوج."""

#     def __init__(self, parent: Optional[QWidget] = None) -> None:
#         super().__init__(parent)
#         self._rows: List[Dict[str, Any]] = []
#         self._hit_boxes: List[Dict[str, Any]] = []
#         self._selected_idx: Optional[int] = None
#         self._selected_info_text: str = "انقر نقراً مزدوجاً على أي فترة في الرسم لإظهار اسمها الكامل وتفاصيلها"
#         self.setMinimumHeight(295)
#         self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

#     def set_data(self, rows: List[Dict[str, Any]]) -> None:
#         self._rows = list(rows or [])
#         self._selected_idx = None
#         self._selected_info_text = (
#             "انقر نقراً مزدوجاً على أي فترة في الرسم لإظهار اسمها الكامل وتفاصيلها"
#             if self._rows
#             else "لا توجد فترات ضمن النطاق الحالي لعرض الرسم البياني"
#         )
#         self.update()

#     def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
#         pos = event.position()
#         for box in self._hit_boxes:
#             if box["rect"].contains(pos):
#                 idx = box["index"]
#                 row = box["row"]
#                 self._selected_idx = idx
#                 full_name = str(row.get("period_name") or f"فترة #{idx + 1}")
#                 p_date = str(row.get("entry_date") or "")
#                 flour = float(row.get("tons_flour_total", 0.0))
#                 cost = float(row.get("variable_and_direct_cost", 0.0))
#                 margin = float(row.get("gross_operating_margin", 0.0))
#                 self._selected_info_text = (
#                     f"اسم الفترة: {full_name}  |  التاريخ: {p_date}  |  "
#                     f"الدقيق: {flour:.2f} طن  |  التكاليف: ${cost:,.2f}  |  الهامش: ${margin:,.2f}"
#                 )
#                 self.update()
#                 QMessageBox.information(
#                     self,
#                     "تفاصيل الفترة المحددة",
#                     f"اسم الفترة الكامل:\n{full_name}\n\nالتاريخ: {p_date}\n"
#                     f"إنتاج الدقيق: {flour:.2f} طن\nالتكاليف المباشرة: ${cost:,.2f}\nالهامش التشغيلي: ${margin:,.2f}",
#                 )
#                 return
#         super().mouseDoubleClickEvent(event)

#     def render_to_image(self, width: int = 1100, height: int = 420) -> QImage:
#         img = QImage(width, height, QImage.Format.Format_ARGB32)
#         img.fill(QColor("#FFFFFF"))
#         self._paint_chart(img, show_banner=True)
#         return img

#     def paintEvent(self, event) -> None:
#         super().paintEvent(event)
#         self._paint_chart(self, show_banner=True)

#     def _paint_chart(self, target, show_banner: bool = True) -> None:
#         painter = QPainter(target)
#         painter.setRenderHint(QPainter.RenderHint.Antialiasing)
#         rect = target.rect()
#         painter.fillRect(rect, QColor("#FFFFFF"))
#         painter.setPen(QPen(QColor("#94A3B8"), 1.5))
#         painter.drawRoundedRect(QRectF(rect).adjusted(1, 1, -1, -1), 6, 6)
#         if target is self:
#             self._hit_boxes = []

#         banner_h = 28 if show_banner else 0
#         if show_banner:
#             banner_rect = QRectF(10, 8, rect.width() - 20, banner_h)
#             painter.fillRect(banner_rect, QColor("#EFF6FF"))
#             painter.setPen(QPen(QColor("#1E3A8A"), 1.0))
#             painter.drawRoundedRect(banner_rect, 4, 4)
#             painter.setPen(QColor("#0F294A"))
#             painter.setFont(QFont("Calibri", 10, QFont.Weight.Bold))
#             painter.drawText(
#                 banner_rect.adjusted(8, 0, -8, 0),
#                 Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
#                 self._selected_info_text,
#             )

#         legend_y = 12 + banner_h
#         legend_items = [
#             ("إنتاج الدقيق (طن)", QColor("#1E3A8A")),
#             ("التكاليف المباشرة ($)", QColor("#B91C1C")),
#             ("الهامش التشغيلي ($)", QColor("#15803D")),
#         ]
#         x_cursor = rect.width() - 24
#         painter.setFont(QFont("Calibri", 10, QFont.Weight.Bold))
#         for text, col in legend_items:
#             tw = painter.fontMetrics().horizontalAdvance(text)
#             x_cursor -= 14
#             painter.fillRect(QRectF(x_cursor, legend_y + 2, 12, 12), col)
#             x_cursor -= (tw + 6)
#             painter.setPen(QColor("#0F172A"))
#             painter.drawText(QRectF(x_cursor, legend_y, tw + 4, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, text)
#             x_cursor -= 18

#         if not self._rows:
#             painter.setPen(QColor("#475569"))
#             painter.setFont(QFont("Calibri", 11, QFont.Weight.Bold))
#             painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "لا توجد فترات ضمن النطاق الحالي لعرض الرسم البياني")
#             painter.end()
#             return

#         display_rows = self._rows[-12:]
#         margin_top = legend_y + 28
#         margin_bottom = 44
#         margin_side = 28
#         plot_w = max(100.0, rect.width() - 2 * margin_side)
#         plot_h = max(80.0, rect.height() - margin_top - margin_bottom)
#         base_y = margin_top + plot_h
#         painter.setPen(QPen(QColor("#334155"), 1.5))
#         painter.drawLine(int(margin_side), int(base_y), int(margin_side + plot_w), int(base_y))

#         max_val = 1.0
#         for r in display_rows:
#             max_val = max(
#                 max_val,
#                 abs(float(r.get("tons_flour_total", 0.0))),
#                 abs(float(r.get("variable_and_direct_cost", 0.0))),
#                 abs(float(r.get("gross_operating_margin", 0.0))),
#             )

#         slot_w = plot_w / len(display_rows)
#         bar_w = max(6.0, min(22.0, (slot_w - 14.0) / 3.0))
#         gap_w = 3.0
#         val_font = QFont("Calibri", 8, QFont.Weight.Bold)
#         lbl_font = QFont("Calibri", 9, QFont.Weight.Bold)

#         for idx, r in enumerate(display_rows):
#             slot_left = margin_side + idx * slot_w
#             slot_rect = QRectF(slot_left, margin_top - 14, slot_w, plot_h + margin_bottom + 10)
#             if target is self:
#                 self._hit_boxes.append({"index": idx, "row": r, "rect": slot_rect})
#             if self._selected_idx == idx:
#                 painter.fillRect(slot_rect.adjusted(2, 0, -2, -2), QColor("#FEF3C7"))
#                 painter.setPen(QPen(QColor("#D97706"), 1.5))
#                 painter.drawRoundedRect(slot_rect.adjusted(2, 0, -2, -2), 4, 4)

#             group_w = 3 * bar_w + 2 * gap_w
#             start_x = slot_left + max(0.0, (slot_w - group_w) / 2.0)
#             series = [
#                 (float(r.get("tons_flour_total", 0.0)), QColor("#1E3A8A"), f"{float(r.get('tons_flour_total', 0.0)):.1f}"),
#                 (float(r.get("variable_and_direct_cost", 0.0)), QColor("#B91C1C"), f"{float(r.get('variable_and_direct_cost', 0.0)):.0f}"),
#                 (float(r.get("gross_operating_margin", 0.0)), QColor("#15803D"), f"{float(r.get('gross_operating_margin', 0.0)):.0f}"),
#             ]
#             for s_i, (val, col, txt_val) in enumerate(series):
#                 bx = start_x + s_i * (bar_w + gap_w)
#                 bh = max(2.0, min(1.0, abs(val) / max_val) * (plot_h - 18.0))
#                 by = base_y - bh
#                 painter.fillRect(QRectF(bx, by, bar_w, bh), col)
#                 painter.setPen(col)
#                 painter.setFont(val_font)
#                 painter.drawText(QRectF(bx - 8, by - 13, bar_w + 16, 12), Qt.AlignmentFlag.AlignCenter, txt_val)

#             p_label = str(r.get("period_name") or r.get("entry_date") or f"#{idx + 1}")
#             if len(p_label) > 12:
#                 p_label = p_label[:11] + "…"
#             painter.setPen(QColor("#0F172A"))
#             painter.setFont(lbl_font)
#             painter.drawText(QRectF(slot_left + 2, base_y + 4, slot_w - 4, 34), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, p_label)
#         painter.end()


# class ReportsAndSettingsTab(QWidget):
#     """تبويب التقارير والرسوم البيانية وإدارة المستخرجات والإعدادات والنسخ الاحتياطي."""

#     settings_updated = pyqtSignal()
#     edit_day_requested = pyqtSignal(str)
#     data_restored = pyqtSignal()
#     branding_updated = pyqtSignal(str, str)

#     def __init__(self, db_manager: DatabaseManager, parent: Optional[QWidget] = None) -> None:
#         super().__init__(parent)
#         self.db_manager = db_manager
#         self._current_summary: Dict[str, Any] = {}
#         self._all_report_rows: List[Dict[str, Any]] = []
#         self._pending_export_meta: Dict[str, Any] = {}
#         self._worker: Optional[ReportWorker] = None
#         self._setting_spins: Dict[str, QDoubleSpinBox] = {}

#         self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
#         self._build_ui()
#         self._connect_signals()
#         self.load_settings_to_ui()
#         self.refresh_meta_ui()
#         self.refresh_exported_reports_table()
#         self.set_period("month", date.today().isoformat())

#     def _build_ui(self) -> None:
#         self.setStyleSheet("""
#             QWidget { background-color: #F1F5F9; color: #0F172A; font-size: 12px; }
#             QTabWidget::pane { border: 1.5px solid #94A3B8; border-radius: 6px; background-color: #F8FAFC; top: -1px; }
#             QTabBar::tab { background-color: #CBD5E1; color: #0F172A; font-weight: bold; padding: 9px 18px; margin-left: 4px; border-top-left-radius: 6px; border-top-right-radius: 6px; border: 1px solid #94A3B8; }
#             QTabBar::tab:selected { background-color: #0F294A; color: #FFFFFF; border-color: #0F294A; }
#             QGroupBox { background-color: #FFFFFF; border: 1.5px solid #94A3B8; border-radius: 6px; margin-top: 12px; padding: 14px 10px 10px 10px; font-weight: bold; color: #0F294A; }
#             QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top right; padding: 3px 12px; background-color: #0F294A; color: #FFFFFF; border-radius: 4px; }
#             QLabel { background-color: transparent; color: #0F172A; font-weight: 700; }
#             QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox { background-color: #FFFFFF; color: #0F172A; border: 1.2px solid #64748B; border-radius: 4px; padding: 5px 8px; font-weight: 600; }
#             QTableWidget { background-color: #FFFFFF; alternate-background-color: #E2E8F0; color: #0F172A; gridline-color: #94A3B8; border: 1.5px solid #64748B; border-radius: 4px; font-size: 11px; font-weight: 600; }
#             QTableWidget::item:selected { background-color: #0F294A; color: #FFFFFF; }
#             QHeaderView::section { background-color: #0F294A; color: #FFFFFF; font-size: 11px; font-weight: bold; padding: 5px 4px; border: 1px solid #1E3A8A; }
#         """)
#         root = QVBoxLayout(self)
#         root.setContentsMargins(8, 8, 8, 8)
#         root.setSpacing(6)

#         self.sub_tabs = QTabWidget()
#         self.sub_tabs.addTab(self._build_reports_subtab(), "التقارير والرسوم البيانية وإدارة المستخرجات")
#         self.sub_tabs.addTab(self._build_settings_subtab(), "الإعدادات والنسخ الاحتياطي والأمان")
#         root.addWidget(self.sub_tabs)

#     def _build_reports_subtab(self) -> QWidget:
#         tab = QWidget()
#         scroll = QScrollArea()
#         scroll.setWidgetResizable(True)
#         QScroller.grabGesture(scroll.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)

#         content = QWidget()
#         lay = QVBoxLayout(content)
#         lay.setSpacing(10)

#         grp_filter = QGroupBox("1. تحديد نوع التقرير والفترة الزمنية — المهندس محمد عبد الملك")
#         f_grid = QGridLayout(grp_filter)
#         self.cmb_period_type = QComboBox()
#         self.cmb_period_type.addItem("يوم محدد", "day")
#         self.cmb_period_type.addItem("من تاريخ إلى تاريخ (مخصص)", "custom")
#         self.cmb_period_type.addItem("تقرير شهري", "month")
#         self.cmb_period_type.addItem("تقرير سنوي", "year")
#         self.cmb_period_type.setCurrentIndex(2)

#         today = date.today()
#         q_today = QDate(today.year, today.month, today.day)
#         self.date_ref = QDateEdit(q_today)
#         self.date_ref.setCalendarPopup(True)
#         self.date_ref.setDisplayFormat("yyyy-MM-dd")
#         self.date_from = QDateEdit(QDate(today.year, today.month, 1))
#         self.date_from.setCalendarPopup(True)
#         self.date_from.setDisplayFormat("yyyy-MM-dd")
#         self.date_to = QDateEdit(q_today)
#         self.date_to.setCalendarPopup(True)
#         self.date_to.setDisplayFormat("yyyy-MM-dd")

#         self.btn_run_report = QPushButton("عرض التقرير")
#         self.btn_run_report.setStyleSheet("background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 8px 16px; border-radius: 5px;")
#         self.btn_export_excel = QPushButton("تصدير إلى Excel")
#         self.btn_export_excel.setStyleSheet("background-color: #15803D; color: #FFFFFF; font-weight: bold; padding: 8px 16px; border-radius: 5px;")
#         self.btn_import_excel = QPushButton("استيراد / عكس من Excel")
#         self.btn_import_excel.setStyleSheet("background-color: #1D4ED8; color: #FFFFFF; font-weight: bold; padding: 8px 16px; border-radius: 5px;")

#         f_grid.addWidget(QLabel("نوع التقرير:"), 0, 0)
#         f_grid.addWidget(self.cmb_period_type, 0, 1)
#         f_grid.addWidget(QLabel("التاريخ المرجعي:"), 0, 2)
#         f_grid.addWidget(self.date_ref, 0, 3)
#         f_grid.addWidget(QLabel("من تاريخ:"), 1, 0)
#         f_grid.addWidget(self.date_from, 1, 1)
#         f_grid.addWidget(QLabel("إلى تاريخ:"), 1, 2)
#         f_grid.addWidget(self.date_to, 1, 3)

#         btn_h = QHBoxLayout()
#         btn_h.addWidget(self.btn_run_report)
#         btn_h.addWidget(self.btn_export_excel)
#         btn_h.addWidget(self.btn_import_excel)
#         btn_h.addStretch()
#         f_grid.addLayout(btn_h, 2, 0, 1, 4)

#         self.lbl_active_range = QLabel("النطاق الحالي: ...")
#         self.lbl_active_range.setStyleSheet("background-color: #1E3A8A; color: #FFFFFF; padding: 6px 12px; border-radius: 4px;")
#         f_grid.addWidget(self.lbl_active_range, 3, 0, 1, 4)
#         lay.addWidget(grp_filter)

#         grp_cards = QGroupBox("2. ملخص الفترة المختارة")
#         c_grid = QGridLayout(grp_cards)
#         self.card_periods_count = self._make_kpi_card("عدد الفترات المنفذة", "0 فترة", "#FEF3C7", "#92400E")
#         self.card_wheat_tons = self._make_kpi_card("القمح الخام (طن)", "0.00", "#DBEAFE", "#0F294A")
#         self.card_flour_tons = self._make_kpi_card("إجمالي الدقيق", "0.00", "#DBEAFE", "#0F294A")
#         self.card_output_tons = self._make_kpi_card("إجمالي المخرجات", "0.00", "#E0E7FF", "#1E3A8A")
#         self.card_total_costs = self._make_kpi_card("إجمالي التكاليف ($)", "$0.00", "#FEE2E2", "#991B1B")
#         self.card_net_profit = self._make_kpi_card("صافي الربح التشغيلي ($)", "$0.00", "#DCFCE7", "#14532D")
#         for idx, card in enumerate([
#             self.card_periods_count, self.card_wheat_tons, self.card_flour_tons,
#             self.card_output_tons, self.card_total_costs, self.card_net_profit,
#         ]):
#             c_grid.addWidget(card, idx // 3, idx % 3)

#         self.lbl_grades_summary = QLabel("تفصيل الأصناف: —")
#         self.lbl_grades_summary.setWordWrap(True)
#         self.lbl_grades_summary.setStyleSheet("background-color: #EFF6FF; border: 1px solid #93C5FD; border-radius: 4px; padding: 6px 10px; color: #0F294A;")
#         c_grid.addWidget(self.lbl_grades_summary, 2, 0, 1, 3)
#         lay.addWidget(grp_cards)

#         grp_chart = QGroupBox("3. الرسم البياني المقارن")
#         ch_lay = QVBoxLayout(grp_chart)
#         self.chart_widget = PeriodBarChartWidget()
#         ch_lay.addWidget(self.chart_widget)
#         lay.addWidget(grp_chart)

#         grp_table = QGroupBox("4. تفاصيل الفترات في النطاق + البحث")
#         t_lay = QVBoxLayout(grp_table)
#         search_bar = QHBoxLayout()
#         self.txt_search_period = QLineEdit()
#         self.txt_search_period.setPlaceholderText("بحث باسم الفترة أو التاريخ...")
#         self.btn_clear_search = QPushButton("إظهار كل الفترات")
#         self.btn_export_filtered = QPushButton("تصدير الفترات الظاهرة فقط")
#         search_bar.addWidget(QLabel("بحث:"))
#         search_bar.addWidget(self.txt_search_period, stretch=2)
#         search_bar.addWidget(self.btn_clear_search)
#         search_bar.addWidget(self.btn_export_filtered)
#         t_lay.addLayout(search_bar)

#         self.tbl_report_periods = QTableWidget(0, 10)
#         self.tbl_report_periods.setAlternatingRowColors(True)
#         self.tbl_report_periods.setHorizontalHeaderLabels([
#             "م", "التاريخ", "اسم الفترة", "نوع القمح", "ساعات التشغيل",
#             "القمح (طن)", "إجمالي الدقيق", "إجمالي المخرجات",
#             "التكاليف المباشرة ($)", "الهامش التشغيلي ($)",
#         ])
#         self.tbl_report_periods.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
#         self.tbl_report_periods.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
#         self.tbl_report_periods.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
#         self.tbl_report_periods.horizontalHeader().setStretchLastSection(True)
#         self.tbl_report_periods.setMinimumHeight(200)
#         QScroller.grabGesture(self.tbl_report_periods.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
#         t_lay.addWidget(self.tbl_report_periods)
#         lay.addWidget(grp_table)

#         grp_exported = QGroupBox("5. إدارة التقارير المستخرجة (نقر مزدوج أو زر لفتح التقرير)")
#         ex_lay = QVBoxLayout(grp_exported)
#         ex_btns = QHBoxLayout()
#         self.btn_open_report = QPushButton("فتح التقرير المحدد")
#         self.btn_open_report.setStyleSheet("background-color: #15803D; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
#         self.btn_open_folder = QPushButton("فتح مجلد التقرير")
#         self.btn_open_folder.setStyleSheet("background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
#         self.btn_delete_report_log = QPushButton("حذف من السجل")
#         self.btn_delete_report_log.setStyleSheet("background-color: #B91C1C; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
#         self.btn_refresh_reports_log = QPushButton("تحديث السجل")
#         self.btn_refresh_reports_log.setStyleSheet("background-color: #334155; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
#         ex_btns.addWidget(self.btn_open_report)
#         ex_btns.addWidget(self.btn_open_folder)
#         ex_btns.addWidget(self.btn_delete_report_log)
#         ex_btns.addWidget(self.btn_refresh_reports_log)
#         ex_btns.addStretch()
#         ex_lay.addLayout(ex_btns)

#         self.tbl_exported_reports = QTableWidget(0, 8)
#         self.tbl_exported_reports.setAlternatingRowColors(True)
#         self.tbl_exported_reports.setHorizontalHeaderLabels([
#             "المعرف", "تاريخ الاستخراج", "عنوان التقرير", "النطاق الزمني",
#             "عدد الفترات", "النسخة", "الحجم (KB)", "المسار / الحالة",
#         ])
#         self.tbl_exported_reports.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
#         self.tbl_exported_reports.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
#         self.tbl_exported_reports.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
#         self.tbl_exported_reports.horizontalHeader().setStretchLastSection(True)
#         self.tbl_exported_reports.setMinimumHeight(180)
#         ex_lay.addWidget(self.tbl_exported_reports)
#         lay.addWidget(grp_exported)

#         scroll.setWidget(content)
#         t_main = QVBoxLayout(tab)
#         t_main.setContentsMargins(0, 0, 0, 0)
#         t_main.addWidget(scroll)
#         return tab

#     @staticmethod
#     def _make_kpi_card(title: str, value: str, bg_hex: str, fg_hex: str) -> QFrame:
#         frame = QFrame()
#         frame.setStyleSheet(f"QFrame {{ background-color: {bg_hex}; border: 1.5px solid {fg_hex}; border-radius: 6px; padding: 8px; }}")
#         v = QVBoxLayout(frame)
#         lbl_t = QLabel(title)
#         lbl_t.setStyleSheet(f"color: {fg_hex}; font-size: 12px; font-weight: bold;")
#         lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
#         lbl_v = QLabel(value)
#         lbl_v.setObjectName("kpi_value")
#         lbl_v.setStyleSheet(f"color: {fg_hex}; font-size: 17px; font-weight: 800;")
#         lbl_v.setAlignment(Qt.AlignmentFlag.AlignCenter)
#         v.addWidget(lbl_t)
#         v.addWidget(lbl_v)
#         return frame

#     @staticmethod
#     def _set_card_value(card: QFrame, text: str) -> None:
#         lbl = card.findChild(QLabel, "kpi_value")
#         if lbl:
#             lbl.setText(text)

#     @staticmethod
#     def _set_card_title(card: QFrame, text: str) -> None:
#         labels = card.findChildren(QLabel)
#         if labels:
#             labels[0].setText(text)

#     def _build_settings_subtab(self) -> QWidget:
#         tab = QWidget()
#         scroll = QScrollArea()
#         scroll.setWidgetResizable(True)
#         QScroller.grabGesture(scroll.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)

#         content = QWidget()
#         lay = QVBoxLayout(content)
#         lay.setSpacing(10)

#         grp_unit = QGroupBox("وحدة القياس الافتراضية للإدخال والتقارير")
#         u_lay = QHBoxLayout(grp_unit)
#         self.cmb_output_unit = QComboBox()
#         self.cmb_output_unit.addItem("طن (ton)", "ton")
#         self.cmb_output_unit.addItem("كيس (bag)", "bag")
#         self.cmb_output_unit.addItem("كيلوجرام (kg)", "kg")
#         u_lay.addWidget(QLabel("اختر الوحدة:"))
#         u_lay.addWidget(self.cmb_output_unit)
#         u_lay.addStretch()
#         lay.addWidget(grp_unit)

#         grp_meta = QGroupBox("النسخة النشطة لقاعدة البيانات (app_meta)")
#         meta_grid = QGridLayout(grp_meta)
#         self.txt_db_label = QLineEdit()
#         self.btn_save_db_label = QPushButton("حفظ اسم النسخة")
#         self.btn_save_db_label.setStyleSheet("background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
#         self.lbl_meta_path = QLabel("المسار: —")
#         self.lbl_meta_backup = QLabel("آخر نسخ احتياطي: —")
#         self.lbl_meta_restore = QLabel("آخر استعادة: —")
#         meta_grid.addWidget(QLabel("اسم النسخة النشطة:"), 0, 0)
#         meta_grid.addWidget(self.txt_db_label, 0, 1)
#         meta_grid.addWidget(self.btn_save_db_label, 0, 2)
#         meta_grid.addWidget(self.lbl_meta_path, 1, 0, 1, 3)
#         meta_grid.addWidget(self.lbl_meta_backup, 2, 0, 1, 3)
#         meta_grid.addWidget(self.lbl_meta_restore, 3, 0, 1, 3)
#         lay.addWidget(grp_meta)

#         grp_brand = QGroupBox("الهوية البصرية (الشعار والأيقونة)")
#         brand_grid = QGridLayout(grp_brand)
#         self.lbl_logo_preview = QLabel("لا يوجد شعار")
#         self.lbl_logo_preview.setFixedSize(110, 64)
#         self.lbl_logo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
#         self.txt_logo_path = QLineEdit()
#         self.txt_logo_path.setReadOnly(True)
#         self.btn_pick_logo = QPushButton("اختيار شعار")
#         self.btn_clear_logo = QPushButton("إزالة الشعار")
#         self.txt_icon_path = QLineEdit()
#         self.txt_icon_path.setReadOnly(True)
#         self.btn_pick_icon = QPushButton("اختيار أيقونة")
#         self.btn_clear_icon = QPushButton("إزالة الأيقونة")
#         brand_grid.addWidget(self.lbl_logo_preview, 0, 0, 2, 1)
#         brand_grid.addWidget(QLabel("شعار المطحنة:"), 0, 1)
#         brand_grid.addWidget(self.txt_logo_path, 0, 2)
#         brand_grid.addWidget(self.btn_pick_logo, 0, 3)
#         brand_grid.addWidget(self.btn_clear_logo, 0, 4)
#         brand_grid.addWidget(QLabel("أيقونة البرنامج:"), 1, 1)
#         brand_grid.addWidget(self.txt_icon_path, 1, 2)
#         brand_grid.addWidget(self.btn_pick_icon, 1, 3)
#         brand_grid.addWidget(self.btn_clear_icon, 1, 4)
#         lay.addWidget(grp_brand)

#         grp_sec = QGroupBox("الأمان وإدارة كلمات المرور")
#         sec_lay = QHBoxLayout(grp_sec)
#         self.btn_change_password = QPushButton("تغيير كلمة المرور ورمز الأمان")
#         self.btn_change_password.setStyleSheet("background-color: #1E3A8A; color: #FFFFFF; font-weight: bold; padding: 9px 18px; border-radius: 5px;")
#         sec_lay.addWidget(self.btn_change_password)
#         sec_lay.addStretch()
#         lay.addWidget(grp_sec)

#         grp_lock = QGroupBox("القفل التلقائي عند الخمول")
#         lock_lay = QHBoxLayout(grp_lock)
#         sp_idle = QDoubleSpinBox()
#         sp_idle.setRange(0.0, 720.0)
#         sp_idle.setSingleStep(5.0)
#         sp_idle.setDecimals(0)
#         self._setting_spins["idle_lock_minutes"] = sp_idle
#         lock_lay.addWidget(QLabel("قفل البرنامج بعد خمول (دقيقة) — 0 للتعطيل:"))
#         lock_lay.addWidget(sp_idle)
#         lock_lay.addStretch()
#         lay.addWidget(grp_lock)

#         groups = [
#             ("طاقة المطحنة وأوزان الأكياس", [
#                 ("الطاقة الاسمية اليومية (طن/يوم):", "nominal_capacity_tpd", 0.0, 5000.0, 10.0, 1),
#                 ("الساعات المخططة الافتراضية (س):", "planned_hours_default", 1.0, 24.0, 1.0, 1),
#                 ("أيام العمل المخططة شهرياً:", "planned_days_month", 1.0, 31.0, 1.0, 0),
#                 ("وزن كيس الدقيق (كجم):", "flour_bag_kg", 1.0, 200.0, 5.0, 1),
#                 ("وزن كيس السميد (كجم):", "semolina_bag_kg", 1.0, 200.0, 5.0, 1),
#                 ("وزن كيس النخالة (كجم):", "bran_bag_kg", 1.0, 200.0, 5.0, 1),
#             ]),
#             ("الكهرباء والمياه وأسعار البيع ($/طن)", [
#                 ("استهلاك الكهرباء المعياري (ك.و.س/طن):", "power_kwh_per_ton", 0.0, 500.0, 1.0, 1),
#                 ("تعرفة الكهرباء ($/ك.و.س):", "power_tariff_per_kwh", 0.0, 10.0, 0.01, 3),
#                 ("تكلفة المتر المكعب للماء ($/م³):", "water_cost_per_m3", 0.0, 50.0, 0.1, 2),
#                 ("سعر بيع دقيق 76% ($/طن):", "price_flour_76", 0.0, 5000.0, 5.0, 2),
#                 ("سعر بيع دقيق 87% ($/طن):", "price_flour_87", 0.0, 5000.0, 5.0, 2),
#                 ("سعر بيع دقيق 95% ($/طن):", "price_flour_95", 0.0, 5000.0, 5.0, 2),
#                 ("سعر بيع السميد ($/طن):", "price_semolina", 0.0, 5000.0, 5.0, 2),
#                 ("سعر بيع النخالة ($/طن):", "price_bran", 0.0, 5000.0, 5.0, 2),
#                 ("سعر بيع المخلفات ($/طن):", "price_waste_clean_sweep", 0.0, 5000.0, 5.0, 2),
#             ]),
#             ("التكاليف الثابتة الشهرية ($)", [
#                 ("رواتب وأجور شهرية ($):", "monthly_labor", 0.0, 1000000.0, 500.0, 2),
#                 ("صيانة شهرية ($):", "monthly_maintenance", 0.0, 1000000.0, 500.0, 2),
#                 ("إهلاك شهري ($):", "monthly_depreciation", 0.0, 1000000.0, 500.0, 2),
#                 ("مصاريف إدارية شهرية ($):", "monthly_admin", 0.0, 1000000.0, 500.0, 2),
#             ]),
#         ]
#         for title, fields in groups:
#             grp = QGroupBox(title)
#             grid = QGridLayout(grp)
#             for idx, (lbl, key, mn, mx, step, dec) in enumerate(fields):
#                 sp = QDoubleSpinBox()
#                 sp.setRange(mn, mx)
#                 sp.setSingleStep(step)
#                 sp.setDecimals(dec)
#                 self._setting_spins[key] = sp
#                 r, c = idx // 2, (idx % 2) * 2
#                 grid.addWidget(QLabel(lbl), r, c)
#                 grid.addWidget(sp, r, c + 1)
#             lay.addWidget(grp)

#         self.btn_save_settings = QPushButton("حفظ الإعدادات")
#         self.btn_save_settings.setStyleSheet("background-color: #0F294A; color: #FFFFFF; font-weight: bold; padding: 10px 20px; border-radius: 5px;")
#         lay.addWidget(self.btn_save_settings)

#         grp_db = QGroupBox("إدارة قاعدة البيانات (النسخ الاحتياطي والاستعادة)")
#         db_lay = QHBoxLayout(grp_db)
#         self.btn_backup_db = QPushButton("نسخ احتياطي لقاعدة البيانات")
#         self.btn_backup_db.setStyleSheet("background-color: #15803D; color: #FFFFFF; font-weight: bold; padding: 9px 18px; border-radius: 5px;")
#         self.btn_restore_db = QPushButton("استعادة نسخة احتياطية")
#         self.btn_restore_db.setStyleSheet("background-color: #B45309; color: #FFFFFF; font-weight: bold; padding: 9px 18px; border-radius: 5px;")
#         self.lbl_db_status = QLabel("حالة القاعدة: متصلة وجاهزة")
#         db_lay.addWidget(self.btn_backup_db)
#         db_lay.addWidget(self.btn_restore_db)
#         db_lay.addWidget(self.lbl_db_status)
#         db_lay.addStretch()
#         lay.addWidget(grp_db)
#         lay.addStretch()

#         scroll.setWidget(content)
#         s_main = QVBoxLayout(tab)
#         s_main.setContentsMargins(0, 0, 0, 0)
#         s_main.addWidget(scroll)
#         return tab

#     def _connect_signals(self) -> None:
#         self.btn_run_report.clicked.connect(self._on_run_report_clicked)
#         self.cmb_period_type.currentIndexChanged.connect(lambda _: self._on_run_report_clicked())
#         self.date_ref.dateChanged.connect(lambda _: self._on_run_report_clicked())
#         self.date_from.dateChanged.connect(lambda _: self._on_run_report_clicked())
#         self.date_to.dateChanged.connect(lambda _: self._on_run_report_clicked())

#         self.btn_export_excel.clicked.connect(lambda: self._on_export_clicked(filtered_only=False))
#         self.btn_export_filtered.clicked.connect(lambda: self._on_export_clicked(filtered_only=True))
#         self.btn_import_excel.clicked.connect(self._on_import_excel_clicked)

#         self.txt_search_period.textChanged.connect(self._apply_search_filter)
#         self.btn_clear_search.clicked.connect(self._clear_search_filter)
#         self.tbl_report_periods.cellDoubleClicked.connect(self._on_report_row_double_clicked)

#         self.btn_open_report.clicked.connect(self._open_selected_report)
#         self.btn_open_folder.clicked.connect(self._open_selected_report_folder)
#         self.btn_delete_report_log.clicked.connect(self._delete_selected_report_log)
#         self.btn_refresh_reports_log.clicked.connect(self.refresh_exported_reports_table)
#         self.tbl_exported_reports.cellDoubleClicked.connect(self._open_selected_report)

#         self.btn_save_db_label.clicked.connect(self._on_save_db_label_clicked)
#         self.btn_pick_logo.clicked.connect(self._on_pick_logo_clicked)
#         self.btn_clear_logo.clicked.connect(self._on_clear_logo_clicked)
#         self.btn_pick_icon.clicked.connect(self._on_pick_icon_clicked)
#         self.btn_clear_icon.clicked.connect(self._on_clear_icon_clicked)
#         self.btn_change_password.clicked.connect(self._on_change_password_clicked)
#         self.btn_save_settings.clicked.connect(self._on_save_settings_clicked)
#         self.btn_backup_db.clicked.connect(self._on_backup_db_clicked)
#         self.btn_restore_db.clicked.connect(self._on_restore_db_clicked)

#     # ---------------- Excel Import / Sync ----------------
#     def _on_import_excel_clicked(self) -> None:
#         path, _ = QFileDialog.getOpenFileName(self, "اختيار ملف Excel للمزامنة", "", "Excel Files (*.xlsx)")
#         if not path:
#             return
#         try:
#             importer = ExcelPeriodImporter(self.db_manager)
#             preview = importer.preview_import(path)
#             if preview["errors"]:
#                 QMessageBox.critical(self, "أخطاء في الملف", "\n".join(preview["errors"]))
#                 return
#             ans = QMessageBox.question(
#                 self,
#                 "تأكيد عكس التعديلات من Excel",
#                 f"سيتم أخذ نسخة أمان تلقائية ثم تطبيق:\n"
#                 f"• إضافة فترات جديدة: {preview['to_insert']}\n"
#                 f"• تحديث فترات حالية: {preview['to_update']}\n\nهل تريد المتابعة؟",
#                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
#             )
#             if ans != QMessageBox.StandardButton.Yes:
#                 return
#             res = importer.apply_import(path, create_safety_backup=True)
#             self.refresh_current_period()
#             self.data_restored.emit()
#             QMessageBox.information(
#                 self,
#                 "تمت المزامنة",
#                 f"تمت إضافة ({res['inserted']}) وتحديث ({res['updated']}) فترة.\nنسخة الأمان: {res['backup_path']}",
#             )
#         except Exception as exc:
#             QMessageBox.critical(self, "خطأ في الاستيراد", str(exc))

#     # ---------------- Exported Reports Actions ----------------
#     def refresh_exported_reports_table(self) -> None:
#         if not hasattr(self.db_manager, "get_exported_reports"):
#             return
#         rows = self.db_manager.get_exported_reports() or []
#         self.tbl_exported_reports.setRowCount(len(rows))
#         for r_idx, r in enumerate(rows):
#             exists = bool(r.get("exists"))
#             path_txt = str(r.get("file_path") or "")
#             status_txt = path_txt if exists else f"[مفقود] {path_txt}"
#             vals = [
#                 str(r.get("id", "")),
#                 str(r.get("exported_at", "")),
#                 str(r.get("report_title", "")),
#                 str(r.get("date_range", "")),
#                 str(r.get("periods_count", 0)),
#                 str(r.get("active_db_label", "")),
#                 f"{float(r.get('file_size_kb', 0.0)):,.1f}",
#                 status_txt,
#             ]
#             for c_idx, text in enumerate(vals):
#                 item = QTableWidgetItem(text)
#                 item.setData(Qt.ItemDataRole.UserRole, path_txt)
#                 item.setTextAlignment(Qt.AlignmentFlag.AlignRight if c_idx == 7 else Qt.AlignmentFlag.AlignCenter)
#                 if not exists:
#                     item.setForeground(QColor("#B91C1C"))
#                 self.tbl_exported_reports.setItem(r_idx, c_idx, item)

#     def _selected_report_row(self) -> Optional[Tuple[int, str]]:
#         row = self.tbl_exported_reports.currentRow()
#         if row < 0:
#             return None
#         id_item = self.tbl_exported_reports.item(row, 0)
#         path_item = self.tbl_exported_reports.item(row, 7)
#         if not id_item or not path_item:
#             return None
#         try:
#             rep_id = int(id_item.text())
#         except ValueError:
#             return None
#         return rep_id, str(path_item.data(Qt.ItemDataRole.UserRole) or "").strip()

#     def _open_selected_report(self, _row: int = -1, _col: int = -1) -> None:
#         sel = self._selected_report_row()
#         if not sel:
#             QMessageBox.warning(self, "تنبيه", "يرجى تحديد تقرير من السجل أولاً.")
#             return
#         _, file_path = sel
#         if not file_path or not os.path.exists(file_path):
#             QMessageBox.critical(self, "الملف غير موجود", "تعذر العثور على ملف التقرير في المسار المسجل.")
#             return
#         QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))

#     def _open_selected_report_folder(self) -> None:
#         sel = self._selected_report_row()
#         if not sel:
#             QMessageBox.warning(self, "تنبيه", "يرجى تحديد تقرير من السجل أولاً.")
#             return
#         _, file_path = sel
#         if not file_path or not os.path.exists(file_path):
#             QMessageBox.warning(self, "تنبيه", "الملف غير موجود في المسار المسجل.")
#             return
#         if os.name == "nt":
#             subprocess.Popen(["explorer", "/select,", os.path.normpath(file_path)])
#         else:
#             QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(file_path)))

#     def _delete_selected_report_log(self) -> None:
#         sel = self._selected_report_row()
#         if not sel:
#             QMessageBox.warning(self, "تنبيه", "يرجى تحديد تقرير من السجل أولاً.")
#             return
#         rep_id, _ = sel
#         self.db_manager.delete_exported_report(rep_id)
#         self.refresh_exported_reports_table()

#     # ---------------- Meta & Branding & Settings ----------------
#     def refresh_meta_ui(self) -> None:
#         meta = self.db_manager.get_app_meta() or {}
#         logo_path = str(meta.get("logo_path") or "")
#         icon_path = str(meta.get("icon_path") or "")
#         self.txt_db_label.setText(str(meta.get("active_db_label") or ""))
#         self.lbl_meta_path.setText(f"المسار النشط: {meta.get('active_db_path') or self.db_manager.db_path}")
#         self.lbl_meta_backup.setText(f"آخر نسخ احتياطي: {meta.get('last_backup_at') or '—'}")
#         self.lbl_meta_restore.setText(f"آخر استعادة: {meta.get('last_restored_at') or '—'}")
#         self.txt_logo_path.setText(logo_path)
#         self.txt_icon_path.setText(icon_path)
#         if logo_path and os.path.exists(logo_path):
#             pix = QPixmap(logo_path)
#             if not pix.isNull():
#                 self.lbl_logo_preview.setPixmap(pix.scaled(102, 56, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
#                 return
#         self.lbl_logo_preview.setPixmap(QPixmap())
#         self.lbl_logo_preview.setText("لا يوجد شعار")

#     def _on_save_db_label_clicked(self) -> None:
#         self.db_manager.set_active_db_label(self.txt_db_label.text().strip())
#         self.refresh_meta_ui()
#         QMessageBox.information(self, "تم الحفظ", "تم تحديث اسم النسخة النشطة.")

#     def _on_pick_logo_clicked(self) -> None:
#         path, _ = QFileDialog.getOpenFileName(self, "اختيار شعار المطحنة", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
#         if path:
#             self.db_manager.set_branding_paths(logo_path=path)
#             self.refresh_meta_ui()
#             meta = self.db_manager.get_app_meta()
#             self.branding_updated.emit(meta.get("logo_path", ""), meta.get("icon_path", ""))

#     def _on_clear_logo_clicked(self) -> None:
#         self.db_manager.set_branding_paths(logo_path="")
#         self.refresh_meta_ui()
#         meta = self.db_manager.get_app_meta()
#         self.branding_updated.emit("", meta.get("icon_path", ""))

#     def _on_pick_icon_clicked(self) -> None:
#         path, _ = QFileDialog.getOpenFileName(self, "اختيار أيقونة التطبيق", "", "Icons (*.ico *.png *.jpg *.jpeg)")
#         if path:
#             self.db_manager.set_branding_paths(icon_path=path)
#             self.refresh_meta_ui()
#             meta = self.db_manager.get_app_meta()
#             self.branding_updated.emit(meta.get("logo_path", ""), meta.get("icon_path", ""))

#     def _on_clear_icon_clicked(self) -> None:
#         self.db_manager.set_branding_paths(icon_path="")
#         self.refresh_meta_ui()
#         meta = self.db_manager.get_app_meta()
#         self.branding_updated.emit(meta.get("logo_path", ""), "")

#     def _on_change_password_clicked(self) -> None:
#         if ChangePasswordDialog(self.db_manager, self).exec() == QDialog.DialogCode.Accepted:
#             self.lbl_db_status.setText("تم تحديث بيانات المصادقة بنجاح")

#     def _on_report_row_double_clicked(self, row: int, _col: int) -> None:
#         date_item = self.tbl_report_periods.item(row, 1)
#         if date_item and date_item.text().strip():
#             self.edit_day_requested.emit(date_item.text().strip())

#     def load_settings_to_ui(self) -> None:
#         settings = self.db_manager.get_settings() or {}
#         for key, sp in self._setting_spins.items():
#             if key in settings:
#                 sp.setValue(float(settings[key]))
#         unit = str(settings.get("output_unit") or "ton").lower()
#         idx = self.cmb_output_unit.findData(unit)
#         if idx >= 0:
#             self.cmb_output_unit.setCurrentIndex(idx)

#     def _on_save_settings_clicked(self) -> None:
#         updates: Dict[str, Any] = {k: sp.value() for k, sp in self._setting_spins.items()}
#         updates["output_unit"] = str(self.cmb_output_unit.currentData() or "ton")
#         self.db_manager.update_settings(updates)
#         QMessageBox.information(self, "تم الحفظ", "تم حفظ الإعدادات بنجاح.")
#         self.settings_updated.emit()
#         self._on_run_report_clicked()

#     def _on_backup_db_clicked(self) -> None:
#         dest_path, _ = QFileDialog.getSaveFileName(self, "حفظ نسخة احتياطية", f"نسخة_احتياطية_الراعبي_{datetime.now().strftime('%Y%m%d_%H%M')}.db", "SQLite Database (*.db)")
#         if dest_path:
#             saved = self.db_manager.backup_database(dest_path)
#             self.refresh_meta_ui()
#             QMessageBox.information(self, "تم النسخ الاحتياطي", f"تم الحفظ في:\n{saved}")

#     def _on_restore_db_clicked(self) -> None:
#         src_path, _ = QFileDialog.getOpenFileName(self, "استعادة نسخة احتياطية", "", "SQLite Database (*.db)")
#         if not src_path:
#             return
#         if QMessageBox.question(self, "تأكيد الاستعادة", "سيتم أخذ نسخة أمان أولاً ثم استبدال البيانات الحالية بالنسخة المختارة. هل تريد المتابعة؟") != QMessageBox.StandardButton.Yes:
#             return
#         self.db_manager.restore_database(src_path)
#         self.load_settings_to_ui()
#         self.refresh_meta_ui()
#         self.refresh_exported_reports_table()
#         self._on_run_report_clicked()
#         self.data_restored.emit()
#         meta = self.db_manager.get_app_meta()
#         self.branding_updated.emit(meta.get("logo_path", ""), meta.get("icon_path", ""))

#     def set_period(self, period_type: str, ref_date_str: str) -> None:
#         idx = self.cmb_period_type.findData(period_type)
#         if idx >= 0:
#             self.cmb_period_type.blockSignals(True)
#             self.cmb_period_type.setCurrentIndex(idx)
#             self.cmb_period_type.blockSignals(False)
#         parts = [int(x) for x in str(ref_date_str).split("-")]
#         if len(parts) == 3:
#             self.date_ref.blockSignals(True)
#             self.date_ref.setDate(QDate(parts[0], parts[1], parts[2]))
#             self.date_ref.blockSignals(False)
#         self._on_run_report_clicked()

#     def refresh_current_period(self) -> None:
#         self._on_run_report_clicked()

#     def _on_run_report_clicked(self) -> None:
#         ptype = str(self.cmb_period_type.currentData() or "month")
#         ref_s = self.date_ref.date().toString("yyyy-MM-dd")
#         from_s = self.date_from.date().toString("yyyy-MM-dd")
#         to_s = self.date_to.date().toString("yyyy-MM-dd")
#         if ptype == "custom":
#             if from_s > to_s:
#                 from_s, to_s = to_s, from_s
#             self.lbl_active_range.setText(f"النطاق الحالي: من ({from_s}) إلى ({to_s})")
#             self._start_worker(mode="calculate", period_type="custom", start_date=from_s, end_date=to_s)
#         else:
#             s_bound, e_bound, label = self.db_manager.get_period_bounds(ptype, ref_s)
#             self.lbl_active_range.setText(f"النطاق الحالي: {label} | من ({s_bound}) إلى ({e_bound})")
#             self._start_worker(mode="calculate", period_type=ptype, ref_date=ref_s, label=label)

#     def _start_worker(self, **kwargs) -> None:
#         if self._worker is not None and self._worker.isRunning():
#             self._worker.wait(500)
#         self._worker = ReportWorker(db_manager=self.db_manager, parent=self, **kwargs)
#         self._worker.calculation_finished.connect(self._on_calculation_finished)
#         self._worker.export_finished.connect(self._on_export_finished)
#         self._worker.error_occurred.connect(self._on_worker_error)
#         self._worker.start()

#     def _on_calculation_finished(self, result: Dict[str, Any]) -> None:
#         self._current_summary = result or {}
#         self._all_report_rows = list(self._current_summary.get("daily_rows") or [])
#         unit_label = str(self._current_summary.get("output_unit_label") or "طن")

#         self._set_card_title(self.card_flour_tons, f"إجمالي الدقيق ({unit_label})")
#         self._set_card_title(self.card_output_tons, f"إجمالي المخرجات ({unit_label})")

#         self._set_card_value(self.card_periods_count, f"{int(self._current_summary.get('periods_count', 0))} فترة")
#         self._set_card_value(self.card_wheat_tons, f"{float(self._current_summary.get('raw_wheat_tons', 0.0)):,.2f}")
#         self._set_card_value(self.card_flour_tons, f"{float(self._current_summary.get('tons_flour_display', self._current_summary.get('tons_flour_total', 0.0))):,.2f}")
#         self._set_card_value(self.card_output_tons, f"{float(self._current_summary.get('total_output_display', self._current_summary.get('total_output_tons', 0.0))):,.2f}")
#         self._set_card_value(self.card_total_costs, f"${float(self._current_summary.get('total_costs', 0.0)):,.2f}")
#         net_p = float(self._current_summary.get("net_operating_profit", 0.0))
#         self._set_card_value(self.card_net_profit, f"${net_p:,.2f}")

#         breakdown = self._current_summary.get("flour_grade_breakdown") or []
#         if breakdown:
#             parts = [f"{g.get('name', g.get('code'))}: {float(g.get('display_qty', 0.0)):,.2f} {unit_label}" for g in breakdown]
#             self.lbl_grades_summary.setText("تفصيل الأصناف: " + "  |  ".join(parts))
#         else:
#             self.lbl_grades_summary.setText("تفصيل الأصناف: لا توجد بيانات أصناف في هذا النطاق")

#         self.tbl_report_periods.setHorizontalHeaderLabels([
#             "م", "التاريخ", "اسم الفترة", "نوع القمح", "ساعات التشغيل",
#             "القمح (طن)", f"إجمالي الدقيق ({unit_label})", f"إجمالي المخرجات ({unit_label})",
#             "التكاليف المباشرة ($)", "الهامش التشغيلي ($)",
#         ])
#         self._apply_search_filter()

#     def _clear_search_filter(self) -> None:
#         self.txt_search_period.setText("")
#         self._apply_search_filter()

#     def _get_filtered_rows(self) -> List[Dict[str, Any]]:
#         query = self.txt_search_period.text().strip().lower()
#         if not query:
#             return list(self._all_report_rows)
#         return [
#             r for r in self._all_report_rows
#             if query in str(r.get("period_name") or "").lower()
#             or query in str(r.get("entry_date") or "").lower()
#             or query in str(r.get("wheat_name") or "").lower()
#         ]

#     def _apply_search_filter(self) -> None:
#         rows = self._get_filtered_rows()
#         self.chart_widget.set_data(rows)
#         self.tbl_report_periods.setRowCount(len(rows))
#         settings = self.db_manager.get_settings() or {}
#         output_unit = str(settings.get("output_unit") or "ton").lower()
#         if output_unit not in UNIT_LABELS:
#             output_unit = "ton"
#         bag_kg = float(settings.get("flour_bag_kg", 50.0))

#         for r_idx, r in enumerate(rows):
#             flour_disp = from_tons(float(r.get("tons_flour_total", 0.0)), output_unit, bag_kg)
#             out_disp = from_tons(float(r.get("total_output_tons", 0.0)), output_unit, bag_kg)
#             vals = [
#                 str(r.get("period_seq", r_idx + 1)), str(r.get("entry_date", "")),
#                 str(r.get("period_name", "")), str(r.get("wheat_name", "")),
#                 f"{float(r.get('actual_run_hours', 0.0)):.1f}", f"{float(r.get('raw_wheat_tons', 0.0)):.2f}",
#                 f"{flour_disp:,.2f}", f"{out_disp:,.2f}",
#                 f"${float(r.get('variable_and_direct_cost', 0.0)):,.2f}", f"${float(r.get('gross_operating_margin', 0.0)):,.2f}",
#             ]
#             for c_idx, text in enumerate(vals):
#                 item = QTableWidgetItem(text)
#                 item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
#                 self.tbl_report_periods.setItem(r_idx, c_idx, item)

#     def _on_export_clicked(self, filtered_only: bool = False) -> None:
#         if not self._current_summary:
#             QMessageBox.warning(self, "تنبيه", "يرجى عرض التقرير أولاً قبل التصدير.")
#             return
#         summary_to_export = dict(self._current_summary)
#         if filtered_only:
#             filtered = self._get_filtered_rows()
#             summary_to_export["daily_rows"] = filtered
#             summary_to_export["periods_count"] = len(filtered)
#         meta = self.db_manager.get_app_meta() or {}
#         if meta.get("logo_path"):
#             summary_to_export["logo_path"] = meta["logo_path"]
#         if meta.get("active_db_label"):
#             summary_to_export["active_db_label"] = meta["active_db_label"]

#         file_path, _ = QFileDialog.getSaveFileName(self, "حفظ تقرير Excel", f"تقرير_مطاحن_الراعبي_{date.today().isoformat()}.xlsx", "Excel Files (*.xlsx)")
#         if not file_path:
#             return

#         chart_img = self.chart_widget.render_to_image(width=1100, height=420)
#         tmp_fd, tmp_img_path = tempfile.mkstemp(suffix=".png", prefix="alraabi_chart_")
#         os.close(tmp_fd)
#         chart_img.save(tmp_img_path, "PNG")
#         summary_to_export["chart_image_path"] = tmp_img_path

#         self._pending_export_meta = {
#             "report_title": str(summary_to_export.get("period_label") or os.path.basename(file_path)),
#             "period_type": str(self.cmb_period_type.currentData() or ""),
#             "date_range": f"{summary_to_export.get('start_date', '')} -> {summary_to_export.get('end_date', '')}",
#             "periods_count": int(summary_to_export.get("periods_count", 0)),
#             "active_db_label": str(summary_to_export.get("active_db_label") or ""),
#         }
#         self._start_worker(mode="export", summary=summary_to_export, output_path=file_path)

#     def _on_export_finished(self, saved_path: str) -> None:
#         meta = self._pending_export_meta or {}
#         if hasattr(self.db_manager, "record_exported_report"):
#             self.db_manager.record_exported_report(
#                 file_path=saved_path,
#                 report_title=meta.get("report_title") or os.path.basename(saved_path),
#                 period_type=meta.get("period_type") or "",
#                 date_range=meta.get("date_range") or "",
#                 periods_count=int(meta.get("periods_count") or 0),
#                 active_db_label=meta.get("active_db_label") or "",
#             )
#         self.refresh_exported_reports_table()
#         QMessageBox.information(self, "تم التصدير", f"تم تصدير التقرير بنجاح إلى:\n{saved_path}")

#     def _on_worker_error(self, err_msg: str) -> None:
#         QMessageBox.critical(self, "خطأ في التقرير", f"حدث خطأ أثناء حساب الفترة:\n{err_msg}")
