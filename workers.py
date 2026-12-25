from typing import Any, Dict, List, Optional

from PyQt6.QtCore import QThread, pyqtSignal

from calculator import calculate_period_summary
from database import DatabaseManager
from exporter import export_period_to_excel


class ReportWorker(QThread):
    """Background worker for computing period summaries and exporting Excel files[cite: 9]."""

    calculation_finished = pyqtSignal(dict)
    export_finished = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    # أسماء توافقية في حال ربطها ui_dashboard بأسماء مختصرة[cite: 9]
    finished = calculation_finished
    error = error_occurred

    def __init__(self, *args, **kwargs) -> None:
        parent = kwargs.pop("parent", None)
        super().__init__(parent)

        self.mode: str = "calculate"
        self.db_manager: Optional[DatabaseManager] = None
        self.period_type: str = "month"
        self.ref_date: str = ""
        self.start_date: str = ""
        self.end_date: str = ""
        self.label: str = ""
        self.summary: Dict[str, Any] = {}
        self.output_path: str = ""

        if "db_manager" in kwargs and isinstance(kwargs["db_manager"], DatabaseManager):
            self.db_manager = kwargs.pop("db_manager")
        if "mode" in kwargs and isinstance(kwargs["mode"], str):
            self.mode = kwargs.pop("mode")
        if "period_type" in kwargs and kwargs["period_type"] is not None:
            self.period_type = str(kwargs.pop("period_type"))
        if "ref_date" in kwargs and kwargs["ref_date"] is not None:
            self.ref_date = str(kwargs.pop("ref_date"))
        if "start_date" in kwargs and kwargs["start_date"] is not None:
            self.start_date = str(kwargs.pop("start_date"))
        if "end_date" in kwargs and kwargs["end_date"] is not None:
            self.end_date = str(kwargs.pop("end_date"))
        if "label" in kwargs and kwargs["label"] is not None:
            self.label = str(kwargs.pop("label"))
        if "summary" in kwargs and isinstance(kwargs["summary"], dict):
            self.summary = kwargs.pop("summary")
        if "output_path" in kwargs and kwargs["output_path"] is not None:
            self.output_path = str(kwargs.pop("output_path"))

        str_args = []
        for arg in args:
            if isinstance(arg, DatabaseManager):
                self.db_manager = arg
            elif isinstance(arg, dict):
                self.summary = arg
            elif isinstance(arg, str):
                str_args.append(arg)

        if str_args:
            if str_args[0] in ("calculate", "export"):
                self.mode = str_args[0]
                rest = str_args[1:]
            else:
                rest = str_args

            if self.mode == "export":
                if rest and not self.output_path:
                    self.output_path = rest[-1]
            else:
                if len(rest) >= 3:
                    if not self.period_type or self.period_type == "month":
                        self.period_type = rest[0]
                    if not self.start_date:
                        self.start_date = rest[1]
                    if not self.end_date:
                        self.end_date = rest[2]
                    if len(rest) >= 4 and not self.label:
                        self.label = rest[3]
                elif len(rest) == 2:
                    if not self.period_type or self.period_type == "month":
                        self.period_type = rest[0]
                    if not self.ref_date:
                        self.ref_date = rest[1]
                elif len(rest) == 1 and not self.ref_date:
                    self.ref_date = rest[0]

    def run(self) -> None:
        try:
            if self.db_manager is None or not hasattr(self.db_manager, "get_settings"):
                raise ValueError("لم يتم تمرير كائن قاعدة البيانات (DatabaseManager) بشكل صحيح إلى ReportWorker.")

            settings = self.db_manager.get_settings()

            if self.mode == "calculate":
                if self.start_date and self.end_date:
                    s_date, e_date = self.start_date, self.end_date
                    label = self.label or f"مخصص ({s_date} إلى {e_date})"
                else:
                    ref = self.ref_date or self.start_date or ""
                    s_date, e_date, calc_label = self.db_manager.get_period_bounds(
                        self.period_type, ref
                    )
                    label = self.label or calc_label

                records = self.db_manager.get_records_by_range(s_date, e_date)
                products: List[Dict[str, Any]] = []
                outputs_map: Dict[int, List[Dict[str, Any]]] = {}

                if hasattr(self.db_manager, "get_products"):
                    products = self.db_manager.get_products(active_only=False)
                if hasattr(self.db_manager, "get_period_outputs"):
                    for rec in records:
                        pid = rec.get("id")
                        if pid is not None:
                            rows = self.db_manager.get_period_outputs(int(pid))
                            if rows:
                                outputs_map[int(pid)] = rows

                result = calculate_period_summary(
                    records=records,
                    settings=settings,
                    period_label=label,
                    start_date=s_date,
                    end_date=e_date,
                    products=products,
                    period_outputs_map=outputs_map,
                )
                self.calculation_finished.emit(result)

            elif self.mode == "export":
                saved_path = export_period_to_excel(
                    summary=self.summary,
                    settings=settings,
                    output_path=self.output_path,
                )
                self.export_finished.emit(saved_path)

            else:
                self.error_occurred.emit(f"وضع تشغيل غير معروف في ReportWorker: {self.mode}")

        except Exception as exc:
            self.error_occurred.emit(str(exc))
