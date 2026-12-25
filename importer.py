import os
from typing import Any, Dict, List, Optional

import openpyxl

from database import DatabaseManager


def _to_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    if isinstance(val, (int, float)):
        return float(val)
    txt = str(val).strip().replace("$", "").replace(",", "").replace("طن", "").strip()
    try:
        return float(txt)
    except Exception:
        return default


def parse_excel_periods(xlsx_path: str) -> List[Dict[str, Any]]:
    """
    قراءة شيت (سجل الفترات) من ملف Excel المصدّر من النظام أو المعدّل يدوياً،
    وإرجاع قائمة فترات جاهزة للمعاينة والمزامنة.
    """
    if not xlsx_path or not os.path.exists(xlsx_path):
        raise FileNotFoundError("ملف Excel غير موجود.")

    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    sheet_name = "سجل الفترات" if "سجل الفترات" in wb.sheetnames else wb.sheetnames[0]
    ws = wb[sheet_name]

    headers: List[str] = []
    for col_idx in range(1, ws.max_column + 1):
        headers.append(str(ws.cell(row=1, column=col_idx).value or "").strip())

    col_map: Dict[str, int] = {}
    for idx, h in enumerate(headers, start=1):
        hl = h.lower()
        if "التاريخ" in h:
            col_map["entry_date"] = idx
        elif "اسم الفترة" in h:
            col_map["period_name"] = idx
        elif "نوع القمح" in h or "الخلطة" in h:
            col_map["wheat_name"] = idx
        elif "مخطط" in h:
            col_map["planned_hours"] = idx
        elif "توقفات" in h:
            col_map["total_stop_hours"] = idx
        elif "القمح" in h:
            col_map["raw_wheat_tons"] = idx
        elif "76" in hl:
            col_map["tons_f76"] = idx
        elif "87" in hl:
            col_map["tons_f87"] = idx
        elif "95" in hl:
            col_map["tons_f95"] = idx
        elif "السميد" in h:
            col_map["tons_semolina"] = idx
        elif "النخالة" in h:
            col_map["tons_bran"] = idx
        elif "المخلفات" in h:
            col_map["tons_waste_total"] = idx
        elif "الكهرباء (ك.و.س)" in h:
            col_map["energy_kwh"] = idx
        elif "التكاليف المباشرة" in h:
            col_map["extra_daily_expense"] = idx

    if "entry_date" not in col_map:
        raise ValueError("تعذر العثور على عمود (التاريخ) في ملف Excel.")

    parsed: List[Dict[str, Any]] = []
    for r_idx in range(2, ws.max_row + 1):
        raw_date = ws.cell(row=r_idx, column=col_map["entry_date"]).value
        if raw_date is None or str(raw_date).strip() in ("", "الإجمالي", "—"):
            continue
        entry_date = str(raw_date).strip()[:10]
        p_name = str(ws.cell(row=r_idx, column=col_map["period_name"]).value or "").strip() if "period_name" in col_map else ""
        if p_name.endswith("فترة") and " " not in p_name:
            continue

        planned_h = _to_float(ws.cell(row=r_idx, column=col_map["planned_hours"]).value, 24.0) if "planned_hours" in col_map else 24.0
        stop_h = _to_float(ws.cell(row=r_idx, column=col_map["total_stop_hours"]).value, 0.0) if "total_stop_hours" in col_map else 0.0

        parsed.append({
            "entry_date": entry_date,
            "period_name": p_name or f"فترة مستوردة ({entry_date})",
            "wheat_name": str(ws.cell(row=r_idx, column=col_map["wheat_name"]).value or "").strip() if "wheat_name" in col_map else "",
            "planned_hours": planned_h,
            "total_stop_hours": stop_h,
            "actual_run_hours": max(0.0, planned_h - stop_h),
            "raw_wheat_tons": _to_float(ws.cell(row=r_idx, column=col_map["raw_wheat_tons"]).value, 0.0) if "raw_wheat_tons" in col_map else 0.0,
            "tons_f76": _to_float(ws.cell(row=r_idx, column=col_map["tons_f76"]).value, 0.0) if "tons_f76" in col_map else 0.0,
            "tons_f87": _to_float(ws.cell(row=r_idx, column=col_map["tons_f87"]).value, 0.0) if "tons_f87" in col_map else 0.0,
            "tons_f95": _to_float(ws.cell(row=r_idx, column=col_map["tons_f95"]).value, 0.0) if "tons_f95" in col_map else 0.0,
            "tons_semolina": _to_float(ws.cell(row=r_idx, column=col_map["tons_semolina"]).value, 0.0) if "tons_semolina" in col_map else 0.0,
            "tons_bran": _to_float(ws.cell(row=r_idx, column=col_map["tons_bran"]).value, 0.0) if "tons_bran" in col_map else 0.0,
            "tons_waste_total": _to_float(ws.cell(row=r_idx, column=col_map["tons_waste_total"]).value, 0.0) if "tons_waste_total" in col_map else 0.0,
            "energy_kwh": _to_float(ws.cell(row=r_idx, column=col_map["energy_kwh"]).value, 0.0) if "energy_kwh" in col_map else 0.0,
            "extra_daily_expense": 0.0,
        })

    return parsed


def sync_periods_from_excel(
    db_manager: DatabaseManager,
    xlsx_path: str,
    update_existing: bool = True,
) -> Dict[str, int]:
    """
    مزامنة الفترات المقروءة من Excel إلى قاعدة البيانات:
    - إذا تطابق (entry_date + period_name) مع فترة موجودة يتم تحديثها (عند تفعيل update_existing).
    - وإلا تُضاف كفترة جديدة.
    """
    rows = parse_excel_periods(xlsx_path)
    existing = db_manager.get_all_periods()
    index: Dict[tuple, int] = {}
    for rec in existing:
        key = (str(rec.get("entry_date") or "").strip(), str(rec.get("period_name") or "").strip())
        index[key] = int(rec["id"])

    inserted = 0
    updated = 0
    skipped = 0

    for payload in rows:
        key = (payload["entry_date"], payload["period_name"])
        if key in index:
            if update_existing:
                db_manager.save_period(payload, period_id=index[key])
                updated += 1
            else:
                skipped += 1
        else:
            new_id = db_manager.save_period(payload, period_id=None)
            index[key] = new_id
            inserted += 1

    return {"inserted": inserted, "updated": updated, "skipped": skipped, "total": len(rows)}
