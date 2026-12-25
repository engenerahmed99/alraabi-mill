import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import openpyxl

from database import DatabaseManager


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("$", "").replace(",", "").replace("%", "")
    if not text or text == "—":
        return default
    try:
        return float(text)
    except ValueError:
        return default


def _normalize_date(value: Any) -> str:
    if value is None:
        return ""
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    text = str(value).strip()
    return text[:10] if len(text) >= 10 else text


class ExcelPeriodImporter:
    """قراءة التعديلات من شيت (سجل الفترات) في ملف Excel وعكسها على قاعدة البيانات."""

    SHEET_NAME = "سجل الفترات"

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db_manager = db_manager

    def preview_import(self, excel_path: str) -> Dict[str, Any]:
        clean_path = os.path.abspath(str(excel_path or "").strip())
        if not os.path.exists(clean_path):
            raise FileNotFoundError(f"ملف Excel غير موجود: {clean_path}")

        wb = openpyxl.load_workbook(clean_path, data_only=True)
        try:
            sheet_name = self.SHEET_NAME if self.SHEET_NAME in wb.sheetnames else wb.sheetnames[0]
            ws = wb[sheet_name]

            header_map: Dict[str, int] = {}
            for col_idx in range(1, ws.max_column + 1):
                title = str(ws.cell(row=1, column=col_idx).value or "").strip()
                if title:
                    header_map[title] = col_idx

            def col_val(row_idx: int, *candidates: str) -> Any:
                for name in candidates:
                    c_idx = header_map.get(name)
                    if c_idx is not None:
                        return ws.cell(row=row_idx, column=c_idx).value
                return None

            existing_periods = self.db_manager.get_all_periods()
            by_key: Dict[Tuple[str, str], Dict[str, Any]] = {
                (str(p.get("entry_date", "")).strip(), str(p.get("period_name", "")).strip()): p
                for p in existing_periods
            }

            parsed_rows: List[Dict[str, Any]] = []
            errors: List[str] = []
            to_insert = 0
            to_update = 0

            for r_idx in range(2, ws.max_row + 1):
                seq_raw = str(col_val(r_idx, "م") or "").strip()
                date_str = _normalize_date(col_val(r_idx, "التاريخ"))
                period_name = str(col_val(r_idx, "اسم الفترة") or "").strip()

                # تجاهل صفوف الإجمالي أو الفارغة
                if not date_str and not period_name:
                    continue
                if date_str == "الإجمالي" or seq_raw == "—":
                    continue

                if len(date_str) != 10 or date_str.count("-") != 2:
                    errors.append(f"الصف {r_idx}: صيغة التاريخ غير صالحة ({date_str}).")
                    continue

                if not period_name:
                    period_name = f"فترة مستوردة ({date_str})"

                payload: Dict[str, Any] = {
                    "entry_date": date_str,
                    "period_name": period_name,
                    "wheat_name": str(col_val(r_idx, "نوع القمح / الخلطة", "نوع القمح") or "").strip(),
                    "planned_hours": _to_float(col_val(r_idx, "مخطط (س)"), 24.0),
                    "total_stop_hours": _to_float(col_val(r_idx, "توقفات (س)"), 0.0),
                    "raw_wheat_tons": _to_float(col_val(r_idx, "القمح المعتمد (طن)", "القمح (طن)"), 0.0),
                    "tons_f76": _to_float(col_val(r_idx, "دقيق 76% (طن)"), 0.0),
                    "tons_f87": _to_float(col_val(r_idx, "دقيق 87% (طن)"), 0.0),
                    "tons_f95": _to_float(col_val(r_idx, "دقيق 95% (طن)"), 0.0),
                    "tons_semolina": _to_float(col_val(r_idx, "السميد (طن)"), 0.0),
                    "tons_bran": _to_float(col_val(r_idx, "النخالة (طن)"), 0.0),
                    "tons_waste_total": _to_float(col_val(r_idx, "المخلفات (طن)"), 0.0),
                    "energy_kwh": _to_float(col_val(r_idx, "الكهرباء (ك.و.س)"), 0.0),
                    "variable_and_direct_cost": _to_float(col_val(r_idx, "التكاليف المباشرة ($)"), 0.0),
                }

                matched = by_key.get((date_str, period_name))
                if matched is not None:
                    action = "update"
                    target_id: Optional[int] = int(matched["id"])
                    to_update += 1
                else:
                    action = "insert"
                    target_id = None
                    to_insert += 1

                parsed_rows.append({
                    "row_num": r_idx,
                    "action": action,
                    "period_id": target_id,
                    "payload": payload,
                })

            return {
                "file_path": clean_path,
                "sheet_name": sheet_name,
                "total_rows": len(parsed_rows),
                "to_insert": to_insert,
                "to_update": to_update,
                "errors": errors,
                "rows": parsed_rows,
            }
        finally:
            wb.close()

    def apply_import(self, excel_path: str, create_safety_backup: bool = True) -> Dict[str, Any]:
        preview = self.preview_import(excel_path)
        if preview["errors"]:
            raise ValueError("يوجد أخطاء في ملف Excel:\n" + "\n".join(preview["errors"]))

        backup_path = ""
        if create_safety_backup:
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            bak_res = self.db_manager.create_managed_backup(
                name=f"نسخة قبل استيراد Excel ({stamp})",
                source_type="pre_import",
                notes=os.path.basename(excel_path),
                tags="pre-import,excel",
                skip_if_duplicate=True,
            )
            backup_path = str(bak_res.get("file_path") or "")

        inserted = 0
        updated = 0
        for item in preview["rows"]:
            action = item["action"]
            pid = item["period_id"]
            payload = item["payload"]
            self.db_manager.save_period(payload, period_id=pid)
            if action == "update":
                updated += 1
            else:
                inserted += 1

        return {
            "inserted": inserted,
            "updated": updated,
            "backup_path": backup_path,
        }
