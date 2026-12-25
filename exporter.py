import os
from datetime import datetime
from typing import Any, Dict, List, Tuple

import openpyxl
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def _add_sheet_header(
    ws,
    title_text: str,
    subtitle_text: str,
    max_col: int,
    logo_path: str,
    navy_fill: PatternFill,
    sub_navy_fill: PatternFill,
    font_title: Font,
    font_subtitle: Font,
    cell_border: Border,
    align_center: Alignment,
) -> int:
    """يضيف ترويسة موحدة مع شعار يغطي خلية A1 بالكامل، ويرجع رقم صف رأس الجدول."""
    end_col_ltr = get_column_letter(max(1, max_col))
    has_logo = bool(logo_path and os.path.exists(logo_path))

    # عرض كافٍ لخلية الشعار لتغطية المساحة المخصصة بوضوح
    logo_col_width = 22
    current_a_width = ws.column_dimensions["A"].width or 0
    if current_a_width < logo_col_width:
        ws.column_dimensions["A"].width = logo_col_width

    header_height_px = 86
    ws.row_dimensions[1].height = 66

    for c in range(1, max_col + 1):
        ws.cell(row=1, column=c).fill = navy_fill
        ws.cell(row=2, column=c).fill = sub_navy_fill
        ws.cell(row=2, column=c).border = cell_border

    if has_logo and max_col >= 2:
        ws.merge_cells(f"B1:{end_col_ltr}1")
        ws["B1"] = title_text
        ws["B1"].font = font_title
        ws["B1"].fill = navy_fill
        ws["B1"].alignment = align_center
        ws["A1"].border = cell_border

        try:
            logo_img = XLImage(logo_path)
            # ملء المنطقة المخصصة للشعار داخل A1 بنسبة أبعاد متوازنة
            box_w = int(logo_col_width * 7.5)
            box_h = header_height_px
            if logo_img.width and logo_img.height:
                ratio = min(box_w / float(logo_img.width), box_h / float(logo_img.height))
                logo_img.width = max(60, int(logo_img.width * ratio))
                logo_img.height = max(48, int(logo_img.height * ratio))
            else:
                logo_img.width = box_w
                logo_img.height = box_h
            ws.add_image(logo_img, "A1")
        except Exception:
            ws.unmerge_cells(f"B1:{end_col_ltr}1")
            ws.merge_cells(f"A1:{end_col_ltr}1")
            ws["A1"] = title_text
            ws["A1"].font = font_title
            ws["A1"].alignment = align_center
    else:
        ws.merge_cells(f"A1:{end_col_ltr}1")
        ws["A1"] = title_text
        ws["A1"].font = font_title
        ws["A1"].alignment = align_center

    ws.merge_cells(f"A2:{end_col_ltr}2")
    ws["A2"] = subtitle_text
    ws["A2"].font = font_subtitle
    ws["A2"].alignment = align_center
    ws.row_dimensions[2].height = 24

    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    # صف 3 فاصل بسيط، والجدول يبدأ من الصف 4 مباشرة
    ws.row_dimensions[3].height = 8
    return 4


def _extract_period_grade_tons(period_row: Dict[str, Any], code: str, fallback_key: str = "") -> float:
    """يستخرج كمية الصنف (بالطن) من سجل الفترة سواء عبر grade_tons/outputs أو المفاتيح التقليدية."""
    grade_tons_map = period_row.get("grade_tons") or period_row.get("grades_tons")
    if isinstance(grade_tons_map, dict) and code in grade_tons_map:
        try:
            return float(grade_tons_map[code] or 0.0)
        except (TypeError, ValueError):
            pass

    outputs = period_row.get("outputs")
    if isinstance(outputs, list):
        for item in outputs:
            if isinstance(item, dict) and str(item.get("code") or "") == code:
                try:
                    return float(item.get("tons") or item.get("quantity_tons") or 0.0)
                except (TypeError, ValueError):
                    pass

    if fallback_key and fallback_key in period_row:
        try:
            return float(period_row.get(fallback_key) or 0.0)
        except (TypeError, ValueError):
            pass
    return 0.0


def export_period_to_excel(summary: Dict[str, Any], settings: Dict[str, Any], output_path: str) -> str:
    """
    تصدير تقرير احترافي متعدد الأوراق مع ترويسة وشعار يغطي خلية A1 بالكامل في كل ورقة،
    ودعم كامل لأصناف الدقيق الديناميكية وحسابات الإجماليات في ورقة سجل الفترات.
    """
    wb = openpyxl.Workbook()

    navy_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    sub_navy_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    section_fill = PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid")
    zebra_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    highlight_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    profit_pos_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    profit_neg_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")

    font_title = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    font_subtitle = Font(name="Calibri", size=10, bold=True, color="E2E8F0")
    font_sec = Font(name="Calibri", size=11, bold=True, color="0F294A")
    font_tbl_hdr = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    font_body = Font(name="Calibri", size=10, bold=False, color="0F172A")
    font_bold = Font(name="Calibri", size=10, bold=True, color="0F172A")
    font_profit = Font(name="Calibri", size=11, bold=True, color="14532D")
    font_loss = Font(name="Calibri", size=11, bold=True, color="7F1D1D")

    thin_side = Side(style="thin", color="94A3B8")
    med_navy = Side(style="medium", color="0F294A")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    total_border = Border(left=thin_side, right=thin_side, top=med_navy, bottom=med_navy)

    align_right = Alignment(horizontal="right", vertical="center", wrap_text=True)
    align_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    align_left = Alignment(horizontal="left", vertical="center")

    period_label = str(summary.get("period_label") or "تقرير الفترة")
    active_db_label = str(summary.get("active_db_label") or "").strip()
    start_date = str(summary.get("start_date") or "")
    end_date = str(summary.get("end_date") or "")
    range_text = f"من {start_date} إلى {end_date}" if start_date != end_date else f"التاريخ: {start_date}"
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    unit_label = str(summary.get("output_unit_label") or "طن")
    default_flour_bag_kg = max(1.0, float((settings or {}).get("flour_bag_kg") or 50.0))
    grade_breakdown: List[Dict[str, Any]] = summary.get("flour_grade_breakdown") or []
    daily_rows: List[Dict[str, Any]] = summary.get("daily_rows") or []

    logo_path = str(summary.get("logo_path") or (settings or {}).get("logo_path") or "").strip()
    db_tag = f" | النسخة: {active_db_label}" if active_db_label else ""
    common_subtitle = (
        f"المهندس محمد عبد الملك | {period_label} | {range_text} | وحدة العرض: {unit_label}"
        f"{db_tag} | تاريخ التوليد: {generated_at}"
    )

    # تحديد قائمة الأصناف الديناميكية (مع ضمان ظهور أي صنف موجود في الفترات أيضاً)
    grade_cols: List[Tuple[str, str, str]] = []  # (code, label, fallback_key)
    seen_codes = set()
    for g in grade_breakdown:
        code = str(g.get("code") or g.get("name") or "").strip()
        name = str(g.get("name") or code or "صنف").strip()
        key = code or name
        if key not in seen_codes:
            seen_codes.add(key)
            fallback = {"F76": "tons_f76", "F87": "tons_f87", "F95": "tons_f95"}.get(code.upper(), "")
            grade_cols.append((code or name, f"{name} (طن)", fallback))

    for r in daily_rows:
        for map_key in ("grade_tons", "grades_tons"):
            m = r.get(map_key)
            if isinstance(m, dict):
                for k in m.keys():
                    ks = str(k).strip()
                    if ks and ks not in seen_codes:
                        seen_codes.add(ks)
                        grade_cols.append((ks, f"{ks} (طن)", ""))

    if not grade_cols:
        grade_cols = [
            ("F76", "دقيق 76% (طن)", "tons_f76"),
            ("F87", "دقيق 87% (طن)", "tons_f87"),
            ("F95", "دقيق 95% (طن)", "tons_f95"),
        ]

    # ---------------- Sheet 1: Summary ----------------
    ws_sum = wb.active
    ws_sum.title = "الملخص التنفيذي"
    ws_sum.views.sheetView[0].rightToLeft = True

    cur_row = _add_sheet_header(
        ws_sum,
        "مطاحن الراعبي — المهندس محمد عبد الملك | الملخص التنفيذي",
        common_subtitle,
        4,
        logo_path,
        navy_fill,
        sub_navy_fill,
        font_title,
        font_subtitle,
        cell_border,
        align_center,
    )

    flour_items: List[tuple] = []
    if grade_breakdown:
        for g in grade_breakdown:
            g_name = str(g.get("name") or g.get("code") or "صنف")
            flour_items.append(
                (f"{g_name} ({unit_label})", float(g.get("display_qty", g.get("tons", 0.0))), "#,##0.00")
            )
    else:
        flour_items = [
            ("دقيق 76% (طن)", float(summary.get("tons_f76", 0.0)), "#,##0.00"),
            ("دقيق 87% (طن)", float(summary.get("tons_f87", 0.0)), "#,##0.00"),
            ("دقيق 95% (طن)", float(summary.get("tons_f95", 0.0)), "#,##0.00"),
        ]

    production_rows = [
        ("القمح الخام المعتمد (طن)", float(summary.get("raw_wheat_tons", 0.0)), "#,##0.00"),
        ("مياه الترطيب المضافة (م³)", float(summary.get("conditioning_water_tons", 0.0)), "#,##0.00"),
        *flour_items,
        (f"إجمالي الدقيق المنتج ({unit_label})", float(summary.get("tons_flour_display", summary.get("tons_flour_total", 0.0))), "#,##0.00"),
        ("إجمالي الدقيق المنتج (طن)", float(summary.get("tons_flour_total", 0.0)), "#,##0.00"),
        ("سميد الأسرة المنتج (طن)", float(summary.get("tons_semolina", 0.0)), "#,##0.00"),
        ("النخالة المنتجة (طن)", float(summary.get("tons_bran", 0.0)), "#,##0.00"),
        ("المخلفات (طن)", float(summary.get("tons_waste_total", 0.0)), "#,##0.00"),
        (f"إجمالي المخرجات الكلية ({unit_label})", float(summary.get("total_output_display", summary.get("total_output_tons", 0.0))), "#,##0.00"),
        ("إجمالي المخرجات الكلية (طن)", float(summary.get("total_output_tons", 0.0)), "#,##0.00"),
        ("نسبة الاستخراج الكلي (دقيق + سميد)", float(summary.get("total_extraction_pct", 0.0)), "0.0%"),
    ]

    summary_sections = [
        (
            "1. عدد الفترات المنفذة والتشغيل والكفاءة",
            [
                ("عدد الفترات التي اشتغلت في هذا النطاق", int(summary.get("periods_count", 0)), "#,##0"),
                ("عدد الأيام النشطة", int(summary.get("active_days_count", 0)), "#,##0"),
                ("الساعات المخططة", float(summary.get("planned_hours", 0.0)), "#,##0.0"),
                ("ساعات التشغيل الفعلية", float(summary.get("actual_run_hours", 0.0)), "#,##0.0"),
                ("إجمالي ساعات التوقف", float(summary.get("total_stop_hours", 0.0)), "#,##0.0"),
                ("نسبة التوافر (Availability)", float(summary.get("availability_pct", 0.0)), "0.0%"),
                ("الكفاءة الشاملة للمعدات (OEE)", float(summary.get("oee_pct", 0.0)), "0.0%"),
            ],
        ),
        ("2. موازنة القمح والإنتاج والأصناف ونسب الاستخراج", production_rows),
        (
            "3. الطاقة والتكاليف والإيرادات وصافي الربح",
            [
                ("إجمالي استهلاك الكهرباء (ك.و.س)", float(summary.get("energy_kwh", 0.0)), "#,##0"),
                ("تكلفة الكهرباء ($)", float(summary.get("energy_cost", 0.0)), "$#,##0.00"),
                ("تكلفة المياه ($)", float(summary.get("water_cost", 0.0)), "$#,##0.00"),
                ("تكلفة القمح ($)", float(summary.get("wheat_cost", 0.0)), "$#,##0.00"),
                ("التكاليف المتغيرة والمباشرة ($)", float(summary.get("variable_and_direct_cost", 0.0)), "$#,##0.00"),
                ("التكاليف الثابتة المخصصة للفترة ($)", float(summary.get("fixed_cost_allocated", 0.0)), "$#,##0.00"),
                ("إجمالي التكاليف ($)", float(summary.get("total_costs", 0.0)), "$#,##0.00"),
                ("إجمالي الإيرادات ($)", float(summary.get("total_revenue", 0.0)), "$#,##0.00"),
                ("صافي الربح التشغيلي ($)", float(summary.get("net_operating_profit", 0.0)), "$#,##0.00"),
                ("هامش صافي الربح (%)", float(summary.get("profit_margin_pct", 0.0)), "0.0%"),
                ("صافي تكلفة الطن من الدقيق ($/طن)", float(summary.get("net_cost_per_ton_flour", 0.0)), "$#,##0.00"),
            ],
        ),
    ]

    for sec_title, items in summary_sections:
        ws_sum.merge_cells(start_row=cur_row, start_column=1, end_row=cur_row, end_column=4)
        c_sec = ws_sum.cell(row=cur_row, column=1, value=sec_title)
        c_sec.font = font_sec
        c_sec.fill = section_fill
        c_sec.alignment = align_right
        ws_sum.row_dimensions[cur_row].height = 24
        cur_row += 1

        for idx, (metric_name, val, num_fmt) in enumerate(items):
            ws_sum.merge_cells(start_row=cur_row, start_column=1, end_row=cur_row, end_column=2)
            c_lbl = ws_sum.cell(row=cur_row, column=1, value=metric_name)
            c_val = ws_sum.cell(row=cur_row, column=3, value=val)
            ws_sum.cell(row=cur_row, column=4, value="")

            is_key_total = any(k in metric_name for k in ("عدد الفترات", "إجمالي التكاليف", "إجمالي الإيرادات", "صافي الربح"))
            c_lbl.font = font_bold if is_key_total else font_body
            c_val.font = font_bold if is_key_total else font_body
            c_lbl.alignment = align_right
            c_val.alignment = align_left
            c_val.number_format = num_fmt

            row_fill = zebra_fill if idx % 2 == 1 else PatternFill(fill_type=None)
            if "عدد الفترات" in metric_name:
                row_fill = highlight_fill
            elif "صافي الربح التشغيلي" in metric_name:
                if float(val) >= 0:
                    row_fill = profit_pos_fill
                    c_val.font = font_profit
                else:
                    row_fill = profit_neg_fill
                    c_val.font = font_loss

            for col_i in range(1, 5):
                cell_i = ws_sum.cell(row=cur_row, column=col_i)
                if row_fill.fill_type:
                    cell_i.fill = row_fill
                cell_i.border = total_border if "صافي الربح التشغيلي" in metric_name else cell_border

            ws_sum.row_dimensions[cur_row].height = 21
            cur_row += 1
        cur_row += 1

    ws_sum.merge_cells(start_row=cur_row, start_column=1, end_row=cur_row, end_column=4)
    c_p_hdr = ws_sum.cell(row=cur_row, column=1, value="أسماء وتواريخ الفترات المنفذة في هذا التقرير")
    c_p_hdr.font = font_sec
    c_p_hdr.fill = section_fill
    c_p_hdr.alignment = align_right
    ws_sum.row_dimensions[cur_row].height = 24
    cur_row += 1

    ws_sum.merge_cells(start_row=cur_row, start_column=1, end_row=cur_row, end_column=4)
    c_p_list = ws_sum.cell(row=cur_row, column=1, value=str(summary.get("executed_periods_summary") or ""))
    c_p_list.font = font_bold
    c_p_list.fill = zebra_fill
    c_p_list.alignment = align_right
    ws_sum.row_dimensions[cur_row].height = 34
    for col_i in range(1, 5):
        ws_sum.cell(row=cur_row, column=col_i).border = cell_border

    for col_idx, width in {1: 30, 2: 20, 3: 24, 4: 14}.items():
        ws_sum.column_dimensions[get_column_letter(col_idx)].width = width

    # ---------------- Sheet 2: Periods Breakdown (Dynamic Grades + Formulas) ----------------
    ws_days = wb.create_sheet(title="سجل الفترات")
    ws_days.views.sheetView[0].rightToLeft = True

    prefix_headers = [
        "م", "التاريخ", "اسم الفترة", "نوع القمح / الخلطة",
        "مخطط (س)", "تشغيل فعلي (س)", "توقفات (س)", "القمح المعتمد (طن)",
    ]
    grade_headers = [lbl for _, lbl, _ in grade_cols]
    suffix_headers = [
        "إجمالي الدقيق (طن)", "السميد (طن)", "النخالة (طن)", "المخلفات (طن)",
        "إجمالي المخرجات (طن)", "استخراج كلي %", "OEE %", "الكهرباء (ك.و.س)",
        "تكلفة الكهرباء ($)", "الإيرادات ($)", "التكاليف المباشرة ($)", "الهامش التشغيلي ($)",
    ]
    headers = prefix_headers + grade_headers + suffix_headers
    total_cols = len(headers)

    hdr_row = _add_sheet_header(
        ws_days,
        "مطاحن الراعبي — المهندس محمد عبد الملك | سجل الفترات التشغيلية",
        common_subtitle,
        total_cols,
        logo_path,
        navy_fill,
        sub_navy_fill,
        font_title,
        font_subtitle,
        cell_border,
        align_center,
    )

    for col_i, h_text in enumerate(headers, start=1):
        hc = ws_days.cell(row=hdr_row, column=col_i, value=h_text)
        hc.font = font_tbl_hdr
        hc.fill = navy_fill
        hc.alignment = align_center
        hc.border = cell_border
    ws_days.row_dimensions[hdr_row].height = 26

    # تثبيت صف عناوين الأعمدة ومنع تكرار الترويسة العلوية عند الطباعة
    ws_days.freeze_panes = f"A{hdr_row + 1}"
    ws_days.print_title_rows = f"{hdr_row}:{hdr_row}"

    grade_start_col = len(prefix_headers) + 1
    grade_end_col = grade_start_col + len(grade_cols) - 1
    flour_total_col = grade_end_col + 1
    semolina_col = flour_total_col + 1
    bran_col = flour_total_col + 2
    waste_col = flour_total_col + 3
    total_out_col = flour_total_col + 4
    ext_pct_col = flour_total_col + 5
    oee_pct_col = flour_total_col + 6
    kwh_col = flour_total_col + 7
    elec_cost_col = flour_total_col + 8
    rev_col = flour_total_col + 9
    direct_cost_col = flour_total_col + 10
    margin_col = flour_total_col + 11

    first_data_row = hdr_row + 1
    for idx_r, r in enumerate(daily_rows):
        row_num = first_data_row + idx_r
        grade_vals = [_extract_period_grade_tons(r, code, fb) for code, _, fb in grade_cols]

        raw_wheat = float(r.get("raw_wheat_tons", 0.0))
        semolina = float(r.get("tons_semolina", 0.0))
        bran = float(r.get("tons_bran", 0.0))
        waste = float(r.get("tons_waste_total", 0.0))
        rev_val = float(r.get("total_revenue", 0.0))
        dir_cost_val = float(r.get("variable_and_direct_cost", 0.0))

        row_vals = [
            int(r.get("period_seq", idx_r + 1)),
            str(r.get("entry_date", "")),
            str(r.get("period_name", "")),
            str(r.get("wheat_name", "")),
            float(r.get("planned_hours", 0.0)),
            float(r.get("actual_run_hours", 0.0)),
            float(r.get("total_stop_hours", 0.0)),
            raw_wheat,
            *grade_vals,
            f"=SUM({get_column_letter(grade_start_col)}{row_num}:{get_column_letter(grade_end_col)}{row_num})",
            semolina,
            bran,
            waste,
            f"={get_column_letter(flour_total_col)}{row_num}+{get_column_letter(semolina_col)}{row_num}+{get_column_letter(bran_col)}{row_num}+{get_column_letter(waste_col)}{row_num}",
            f"=IF(H{row_num}>0,({get_column_letter(flour_total_col)}{row_num}+{get_column_letter(semolina_col)}{row_num})/H{row_num},0)",
            float(r.get("oee_pct", 0.0)),
            float(r.get("energy_kwh", 0.0)),
            float(r.get("energy_cost", 0.0)),
            rev_val,
            dir_cost_val,
            f"={get_column_letter(rev_col)}{row_num}-{get_column_letter(direct_cost_col)}{row_num}",
        ]

        fill_cur = zebra_fill if idx_r % 2 == 1 else PatternFill(fill_type=None)
        for col_i, v in enumerate(row_vals, start=1):
            cell = ws_days.cell(row=row_num, column=col_i, value=v)
            cell.font = font_body
            cell.border = cell_border
            if fill_cur.fill_type:
                cell.fill = fill_cur

            if col_i in (1, 2, 3, 4):
                cell.alignment = align_center
                if col_i in (1, 3):
                    cell.font = font_bold
            elif col_i in (ext_pct_col, oee_pct_col):
                cell.alignment = align_left
                cell.number_format = "0.0%"
            elif col_i == kwh_col:
                cell.alignment = align_left
                cell.number_format = "#,##0"
            elif col_i in (elec_cost_col, rev_col, direct_cost_col, margin_col):
                cell.alignment = align_left
                cell.number_format = "$#,##0.00"
            else:
                cell.alignment = align_left
                cell.number_format = "#,##0.00"
        ws_days.row_dimensions[row_num].height = 20

    last_data_row = first_data_row + len(daily_rows) - 1
    tot_row = max(first_data_row, last_data_row + 1)

    ws_days.cell(row=tot_row, column=1, value="—").alignment = align_center
    ws_days.cell(row=tot_row, column=2, value="الإجمالي").alignment = align_center
    ws_days.cell(row=tot_row, column=3, value=f"{len(daily_rows)} فترة").alignment = align_center
    ws_days.cell(row=tot_row, column=4, value="").alignment = align_center

    for col_i in range(5, total_cols + 1):
        col_ltr = get_column_letter(col_i)
        if len(daily_rows) > 0:
            if col_i in (ext_pct_col, oee_pct_col):
                c = ws_days.cell(row=tot_row, column=col_i, value=f"=AVERAGE({col_ltr}{first_data_row}:{col_ltr}{last_data_row})")
                c.number_format = "0.0%"
            else:
                c = ws_days.cell(row=tot_row, column=col_i, value=f"=SUM({col_ltr}{first_data_row}:{col_ltr}{last_data_row})")
                c.number_format = "#,##0" if col_i == kwh_col else ("$#,##0.00" if col_i in (elec_cost_col, rev_col, direct_cost_col, margin_col) else "#,##0.00")
        else:
            c = ws_days.cell(row=tot_row, column=col_i, value=0.0)
        c.alignment = align_left
        c.font = font_bold
        c.fill = section_fill
        c.border = total_border

    for c_fix in (1, 2, 3, 4):
        ws_days.cell(row=tot_row, column=c_fix).font = font_bold
        ws_days.cell(row=tot_row, column=c_fix).fill = section_fill
        ws_days.cell(row=tot_row, column=c_fix).border = total_border
    ws_days.row_dimensions[tot_row].height = 24

    for col_i in range(1, total_cols + 1):
        col_ltr = get_column_letter(col_i)
        max_len = len(str(ws_days.cell(row=hdr_row, column=col_i).value or ""))
        for r_i in range(first_data_row, tot_row + 1):
            v_str = str(ws_days.cell(row=r_i, column=col_i).value or "")
            if not v_str.startswith("="):
                max_len = max(max_len, len(v_str))
        # الحفاظ على عرض كافٍ للعمود A حتى لا ينضغط الشعار في A1
        min_w = 22 if col_i == 1 else 14
        ws_days.column_dimensions[col_ltr].width = max(min_w, min(28, max_len + 4))

    # ---------------- Sheet 3: Dynamic Flour Grades Summary ----------------
    if grade_breakdown:
        ws_grades = wb.create_sheet(title="تفصيل أصناف الدقيق")
        ws_grades.views.sheetView[0].rightToLeft = True

        g_start = _add_sheet_header(
            ws_grades,
            "مطاحن الراعبي — المهندس محمد عبد الملك | تفصيل أصناف الدقيق",
            common_subtitle,
            7,
            logo_path,
            navy_fill,
            sub_navy_fill,
            font_title,
            font_subtitle,
            cell_border,
            align_center,
        )
        g_headers = [
            "رمز الصنف", "اسم الصنف", "الكمية (طن)", f"الكمية ({unit_label})",
            "وزن الكيس (كجم)", "عدد الأكياس المنتجة", "الإيرادات ($)",
        ]
        for col_i, h_text in enumerate(g_headers, start=1):
            hc = ws_grades.cell(row=g_start, column=col_i, value=h_text)
            hc.font = font_tbl_hdr
            hc.fill = navy_fill
            hc.alignment = align_center
            hc.border = cell_border
        ws_grades.row_dimensions[g_start].height = 25

        g_first = g_start + 1
        for idx_g, g in enumerate(grade_breakdown):
            r_i = g_first + idx_g
            tons_val = float(g.get("tons", 0.0))
            bag_kg = max(1.0, float(g.get("bag_weight_kg") or default_flour_bag_kg))
            bags_val = (
                int(g["bags_count"])
                if g.get("bags_count") is not None
                else int(round((tons_val * 1000.0) / bag_kg))
            )
            vals = [
                str(g.get("code", "")),
                str(g.get("name", "")),
                tons_val,
                float(g.get("display_qty", tons_val)),
                bag_kg,
                bags_val,
                float(g.get("revenue", 0.0)),
            ]
            row_fill = zebra_fill if idx_g % 2 == 1 else PatternFill(fill_type=None)
            for c_i, v in enumerate(vals, start=1):
                c = ws_grades.cell(row=r_i, column=c_i, value=v)
                c.font = font_body
                c.border = cell_border
                if row_fill.fill_type:
                    c.fill = row_fill
                if c_i in (1, 2):
                    c.alignment = align_center
                elif c_i == 6:
                    c.alignment = align_left
                    c.number_format = "#,##0"
                elif c_i == 7:
                    c.alignment = align_left
                    c.number_format = "$#,##0.00"
                else:
                    c.alignment = align_left
                    c.number_format = "#,##0.00"
            ws_grades.row_dimensions[r_i].height = 20

        g_last = g_first + len(grade_breakdown) - 1
        g_tot = g_last + 1
        ws_grades.cell(row=g_tot, column=1, value="—").alignment = align_center
        ws_grades.cell(row=g_tot, column=2, value="الإجمالي").alignment = align_center
        for col_i, num_fmt in [(3, "#,##0.00"), (4, "#,##0.00"), (6, "#,##0"), (7, "$#,##0.00")]:
            col_ltr = get_column_letter(col_i)
            c = ws_grades.cell(row=g_tot, column=col_i, value=f"=SUM({col_ltr}{g_first}:{col_ltr}{g_last})")
            c.number_format = num_fmt
            c.alignment = align_left
        ws_grades.cell(row=g_tot, column=5, value="").alignment = align_center
        for col_i in range(1, len(g_headers) + 1):
            cell_t = ws_grades.cell(row=g_tot, column=col_i)
            cell_t.font = font_bold
            cell_t.fill = section_fill
            cell_t.border = total_border
        ws_grades.row_dimensions[g_tot].height = 23

        for col_idx, width in {1: 22, 2: 26, 3: 16, 4: 18, 5: 16, 6: 22, 7: 18}.items():
            ws_grades.column_dimensions[get_column_letter(col_idx)].width = width

    # ---------------- Sheet 4: Chart Image ----------------
    chart_img_path = summary.get("chart_image_path")
    try:
        if chart_img_path and os.path.exists(chart_img_path):
            try:
                ws_chart = wb.create_sheet(title="الرسم البياني")
                ws_chart.views.sheetView[0].rightToLeft = True
                c_start = _add_sheet_header(
                    ws_chart,
                    "مطاحن الراعبي — المهندس محمد عبد الملك | الرسم البياني المقارن",
                    common_subtitle,
                    8,
                    logo_path,
                    navy_fill,
                    sub_navy_fill,
                    font_title,
                    font_subtitle,
                    cell_border,
                    align_center,
                )
                xl_img = XLImage(chart_img_path)
                xl_img.width = 920
                xl_img.height = 360
                ws_chart.add_image(xl_img, f"A{c_start}")
            except Exception:
                pass

        try:
            wb.save(output_path)
        except PermissionError as exc:
            raise PermissionError(
                f"الملف ({output_path}) مفتوح حالياً في برنامج آخر (مثل Excel). يرجى إغلاقه ثم إعادة التصدير."
            ) from exc
    finally:
        if chart_img_path and os.path.exists(chart_img_path):
            try:
                os.remove(chart_img_path)
            except Exception:
                pass

    return output_path
