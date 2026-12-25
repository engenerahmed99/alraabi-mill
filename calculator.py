from typing import Any, Dict, List, Optional


UNIT_LABELS: Dict[str, str] = {
    "ton": "طن",
    "bag": "كيس",
    "kg": "كجم",
}


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def to_tons(value: float, unit: str, bag_weight_kg: float = 50.0) -> float:
    """تحويل قيمة من وحدة الإدخال (طن / كيس / كجم) إلى طن للتخزين والحساب الموحد."""
    u = (unit or "ton").strip().lower()
    bag_kg = max(1.0, _safe_float(bag_weight_kg, 50.0))
    if u == "kg":
        return float(value) / 1000.0
    if u == "bag":
        return (float(value) * bag_kg) / 1000.0
    return float(value)


def from_tons(tons: float, unit: str, bag_weight_kg: float = 50.0) -> float:
    """تحويل كمية بالطن إلى وحدة العرض المطلوبة (طن / كيس / كجم)."""
    u = (unit or "ton").strip().lower()
    bag_kg = max(1.0, _safe_float(bag_weight_kg, 50.0))
    if u == "kg":
        return float(tons) * 1000.0
    if u == "bag":
        return (float(tons) * 1000.0) / bag_kg
    return float(tons)


def calculate_period_summary(
    records: List[Dict[str, Any]],
    settings: Dict[str, Any],
    period_label: str = "",
    start_date: str = "",
    end_date: str = "",
    products: Optional[List[Dict[str, Any]]] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """حساب ملخص الفترات بشكل ديناميكي لأي عدد من أصناف الدقيق مع دعم وحدات القياس."""
    settings = settings or {}
    records = records or []

    output_unit = str(settings.get("output_unit") or "ton").strip().lower()
    if output_unit not in UNIT_LABELS:
        output_unit = "ton"
    unit_label = UNIT_LABELS[output_unit]

    flour_bag_kg = max(1.0, _safe_float(settings.get("flour_bag_kg"), 50.0))
    semolina_bag_kg = max(1.0, _safe_float(settings.get("semolina_bag_kg"), 25.0))
    bran_bag_kg = max(1.0, _safe_float(settings.get("bran_bag_kg"), 40.0))

    nominal_tpd = max(1.0, _safe_float(settings.get("nominal_capacity_tpd"), 220.0))
    default_planned_h = max(1.0, _safe_float(settings.get("planned_hours_default"), 24.0))
    planned_days_month = max(1.0, _safe_float(settings.get("planned_days_month"), 26.0))

    default_kwh_per_ton = _safe_float(settings.get("power_kwh_per_ton"), 64.0)
    power_tariff = _safe_float(settings.get("power_tariff_per_kwh"), 0.11)
    water_tariff = _safe_float(settings.get("water_cost_per_m3"), 1.5)

    grades_catalog: Dict[int, Dict[str, Any]] = {}
    grade_items = settings.get("flour_grades") or products or kwargs.get("flour_grades") or []
    for g in grade_items:
        gid = g.get("id") if g.get("id") is not None else g.get("flour_grade_id")
        if gid is not None:
            grades_catalog[int(gid)] = g

    price_f76 = _safe_float(settings.get("price_flour_76"), 440.0)
    price_f87 = _safe_float(settings.get("price_flour_87"), 405.0)
    price_f95 = _safe_float(settings.get("price_flour_95"), 385.0)
    price_semolina = _safe_float(settings.get("price_semolina"), 520.0)
    price_bran = _safe_float(settings.get("price_bran"), 225.0)
    price_waste = _safe_float(settings.get("price_waste_clean_sweep"), 110.0)

    bag_cost_flour = _safe_float(settings.get("bag_cost_flour"), 0.38)
    bag_cost_semolina = _safe_float(settings.get("bag_cost_semolina"), 0.28)
    bag_cost_bran_offal = _safe_float(settings.get("bag_cost_bran_offal"), 0.30)
    premix_per_ton_flour = _safe_float(settings.get("premix_cost_per_ton_flour"), 1.8)
    handling_per_ton_out = _safe_float(settings.get("handling_cost_per_ton_out"), 2.0)

    monthly_fixed = (
        _safe_float(settings.get("monthly_labor"), 24000.0)
        + _safe_float(settings.get("monthly_maintenance"), 11500.0)
        + _safe_float(settings.get("monthly_depreciation"), 19500.0)
        + _safe_float(settings.get("monthly_admin"), 12000.0)
    )
    daily_fixed_cost = monthly_fixed / planned_days_month

    tot_planned_h = tot_actual_run_h = tot_stop_h = 0.0
    tot_raw_wheat = tot_water = 0.0
    tot_f76 = tot_f87 = tot_f95 = 0.0
    tot_flour_dyn = 0.0
    tot_flour_bags = 0
    tot_semolina = tot_bran = tot_waste = 0.0
    tot_kwh = 0.0
    tot_wheat_cost = tot_energy_cost = tot_water_cost = 0.0
    tot_bags_cost = tot_premix_cost = tot_handling_cost = tot_extra_expense = 0.0
    tot_revenue = 0.0

    grade_totals: Dict[str, Dict[str, Any]] = {}
    daily_rows: List[Dict[str, Any]] = []
    period_names_list: List[str] = []
    distinct_dates = set()

    for idx, r in enumerate(records, start=1):
        entry_d = str(r.get("entry_date", ""))
        if entry_d:
            distinct_dates.add(entry_d)

        p_name = str(r.get("period_name") or "").strip() or f"فترة {idx} ({entry_d})"
        period_names_list.append(f"{idx}) {p_name} [{entry_d}]")

        planned_h = _safe_float(r.get("planned_hours"), default_planned_h)
        stop_h = _safe_float(r.get("total_stop_hours"), 0.0)
        run_h = _safe_float(r.get("actual_run_hours"), max(0.0, planned_h - stop_h))
        if run_h == 0.0 and planned_h > stop_h:
            run_h = planned_h - stop_h

        raw_wheat = _safe_float(r.get("raw_wheat_tons"))
        wheat_price = _safe_float(r.get("purchase_price_per_ton"), 303.0)

        t76 = _safe_float(r.get("tons_f76"))
        t87 = _safe_float(r.get("tons_f87"))
        t95 = _safe_float(r.get("tons_f95"))

        flour_outputs = r.get("flour_outputs") or []
        flour_rev = 0.0
        flour_bags_period = 0
        period_grade_tons: Dict[str, float] = {}

        if flour_outputs:
            t_flour = 0.0
            for item in flour_outputs:
                gid = int(item.get("flour_grade_id") or 0)
                meta = grades_catalog.get(gid, item)
                code = str(meta.get("code") or f"G{gid}")
                name = str(meta.get("name") or code)
                qty_tons = _safe_float(item.get("quantity_tons"))
                price_t = _safe_float(item.get("price_per_ton"), price_f87)
                bag_kg = max(1.0, _safe_float(item.get("bag_weight_kg"), flour_bag_kg))

                t_flour += qty_tons
                flour_rev += qty_tons * price_t
                flour_bags_period += int(round((qty_tons * 1000.0) / bag_kg))
                period_grade_tons[code] = period_grade_tons.get(code, 0.0) + qty_tons

                bucket = grade_totals.setdefault(
                    code,
                    {"code": code, "name": name, "tons": 0.0, "revenue": 0.0, "bag_weight_kg": bag_kg},
                )
                bucket["tons"] += qty_tons
                bucket["revenue"] += qty_tons * price_t
        else:
            t_flour = t76 + t87 + t95
            flour_rev = (t76 * price_f76) + (t87 * price_f87) + (t95 * price_f95)
            flour_bags_period = int(round((t_flour * 1000.0) / flour_bag_kg))
            if t76:
                period_grade_tons["F76"] = t76
            if t87:
                period_grade_tons["F87"] = t87
            if t95:
                period_grade_tons["F95"] = t95

        t_sem = _safe_float(r.get("tons_semolina"))
        t_bran = _safe_float(r.get("tons_bran"))
        t_waste = _safe_float(r.get("tons_waste_total"))
        t_out = t_flour + t_sem + t_bran + t_waste

        b_sem = int(round((t_sem * 1000.0) / semolina_bag_kg))
        b_bran = int(round((t_bran * 1000.0) / bran_bag_kg))

        kwh_val = _safe_float(r.get("energy_kwh"))
        kwh = kwh_val if kwh_val > 0 else (raw_wheat * default_kwh_per_ton)
        water_val = _safe_float(r.get("conditioning_water_tons"))
        water = water_val if water_val > 0 else (raw_wheat * 0.04)

        w_cost = raw_wheat * wheat_price
        e_cost = kwh * power_tariff
        wa_cost = water * water_tariff
        b_cost = (flour_bags_period * bag_cost_flour) + (b_sem * bag_cost_semolina) + (b_bran * bag_cost_bran_offal)
        p_cost = t_flour * premix_per_ton_flour
        h_cost = t_out * handling_per_ton_out
        extra_cost = _safe_float(r.get("extra_daily_expense"))
        var_direct_cost = w_cost + e_cost + wa_cost + b_cost + p_cost + h_cost + extra_cost

        rev = flour_rev + (t_sem * price_semolina) + (t_bran * price_bran) + (t_waste * price_waste)
        gross_margin = rev - var_direct_cost

        avail = (run_h / planned_h) if planned_h > 0 else 0.0
        perf = min(1.0, (raw_wheat / ((nominal_tpd / default_planned_h) * run_h))) if run_h > 0 else 0.0
        qual = min(1.0, ((t_flour + t_sem) / raw_wheat) / 0.86) if raw_wheat > 0 else 0.0
        oee = max(0.0, min(1.0, avail * perf * qual))
        ext_pct = ((t_flour + t_sem) / raw_wheat) if raw_wheat > 0 else 0.0

        tot_planned_h += planned_h
        tot_actual_run_h += run_h
        tot_stop_h += stop_h
        tot_raw_wheat += raw_wheat
        tot_water += water
        tot_f76 += t76
        tot_f87 += t87
        tot_f95 += t95
        tot_flour_dyn += t_flour
        tot_flour_bags += flour_bags_period
        tot_semolina += t_sem
        tot_bran += t_bran
        tot_waste += t_waste
        tot_kwh += kwh
        tot_wheat_cost += w_cost
        tot_energy_cost += e_cost
        tot_water_cost += wa_cost
        tot_bags_cost += b_cost
        tot_premix_cost += p_cost
        tot_handling_cost += h_cost
        tot_extra_expense += extra_cost
        tot_revenue += rev

        daily_rows.append({
            "period_seq": idx,
            "entry_date": entry_d,
            "period_name": p_name,
            "wheat_name": r.get("wheat_name") or "",
            "planned_hours": planned_h,
            "actual_run_hours": run_h,
            "total_stop_hours": stop_h,
            "raw_wheat_tons": raw_wheat,
            "grade_tons": period_grade_tons,
            "tons_f76": t76,
            "tons_f87": t87,
            "tons_f95": t95,
            "tons_flour_total": t_flour,
            "tons_semolina": t_sem,
            "tons_bran": t_bran,
            "tons_waste_total": t_waste,
            "total_output_tons": t_out,
            "total_extraction_pct": ext_pct,
            "oee_pct": oee,
            "energy_kwh": kwh,
            "energy_cost": e_cost,
            "total_revenue": rev,
            "variable_and_direct_cost": var_direct_cost,
            "gross_operating_margin": gross_margin,
        })

    active_days = len(distinct_dates)
    periods_count = len(records)
    tot_output = tot_flour_dyn + tot_semolina + tot_bran + tot_waste

    availability_pct = (tot_actual_run_h / tot_planned_h) if tot_planned_h > 0 else 0.0
    avg_oee = (sum(x["oee_pct"] for x in daily_rows) / periods_count) if periods_count > 0 else 0.0
    flour_ext_pct = (tot_flour_dyn / tot_raw_wheat) if tot_raw_wheat > 0 else 0.0
    tot_ext_pct = ((tot_flour_dyn + tot_semolina) / tot_raw_wheat) if tot_raw_wheat > 0 else 0.0
    inv_loss_pct = max(0.0, ((tot_raw_wheat + tot_water - tot_output) / tot_raw_wheat)) if tot_raw_wheat > 0 else 0.0

    spec_kwh = (tot_kwh / tot_raw_wheat) if tot_raw_wheat > 0 else 0.0
    var_direct_total = (
        tot_wheat_cost + tot_energy_cost + tot_water_cost + tot_bags_cost
        + tot_premix_cost + tot_handling_cost + tot_extra_expense
    )
    fixed_allocated = active_days * daily_fixed_cost
    total_costs = var_direct_total + fixed_allocated
    net_profit = tot_revenue - total_costs
    profit_margin = (net_profit / tot_revenue) if tot_revenue > 0 else 0.0
    cost_per_ton_flour = (total_costs / tot_flour_dyn) if tot_flour_dyn > 0 else 0.0
    cost_per_bag_50 = (cost_per_ton_flour * (flour_bag_kg / 1000.0)) if tot_flour_dyn > 0 else 0.0

    grade_breakdown = list(grade_totals.values())
    for g in grade_breakdown:
        bag_kg = max(1.0, _safe_float(g.get("bag_weight_kg"), flour_bag_kg))
        g["bag_weight_kg"] = bag_kg
        g["bags_count"] = int(round((float(g.get("tons", 0.0)) * 1000.0) / bag_kg))
        g["display_qty"] = from_tons(g["tons"], output_unit, bag_kg)
        g["unit_label"] = unit_label

    return {
        "period_label": period_label,
        "start_date": start_date,
        "end_date": end_date,
        "output_unit": output_unit,
        "output_unit_label": unit_label,
        "active_days_count": active_days,
        "periods_count": periods_count,
        "executed_periods_summary": "  |  ".join(period_names_list) if period_names_list else "لا توجد فترات مسجلة في هذا النطاق",
        "planned_hours": tot_planned_h,
        "actual_run_hours": tot_actual_run_h,
        "total_stop_hours": tot_stop_h,
        "availability_pct": availability_pct,
        "oee_pct": avg_oee,
        "raw_wheat_tons": tot_raw_wheat,
        "raw_wheat_display": from_tons(tot_raw_wheat, output_unit, flour_bag_kg),
        "reverse_raw_wheat_tons": tot_raw_wheat,
        "conditioning_water_tons": tot_water,
        "total_flour_bags": tot_flour_bags,
        "tons_f76": tot_f76,
        "tons_f87": tot_f87,
        "tons_f95": tot_f95,
        "tons_flour_total": tot_flour_dyn,
        "tons_flour_display": from_tons(tot_flour_dyn, output_unit, flour_bag_kg),
        "tons_semolina": tot_semolina,
        "tons_bran": tot_bran,
        "tons_waste_total": tot_waste,
        "total_output_tons": tot_output,
        "total_output_display": from_tons(tot_output, output_unit, flour_bag_kg),
        "flour_grade_breakdown": grade_breakdown,
        "flour_extraction_pct": flour_ext_pct,
        "total_extraction_pct": tot_ext_pct,
        "invisible_loss_pct": inv_loss_pct,
        "energy_kwh": tot_kwh,
        "specific_kwh_actual": spec_kwh,
        "wheat_cost": tot_wheat_cost,
        "energy_cost": tot_energy_cost,
        "water_cost": tot_water_cost,
        "bags_cost": tot_bags_cost,
        "premix_cost": tot_premix_cost,
        "handling_cost": tot_handling_cost,
        "variable_and_direct_cost": var_direct_total,
        "fixed_cost_allocated": fixed_allocated,
        "total_costs": total_costs,
        "total_revenue": tot_revenue,
        "net_operating_profit": net_profit,
        "profit_margin_pct": profit_margin,
        "net_cost_per_ton_flour": cost_per_ton_flour,
        "net_cost_per_bag_50kg": cost_per_bag_50,
        "daily_rows": daily_rows,
    }

