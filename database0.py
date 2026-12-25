import hashlib
import os
import secrets
import sqlite3
import threading
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_SETTINGS: Dict[str, float] = {
    "nominal_capacity_tpd": 120.0,
    "planned_hours_default": 24.0,
    "planned_days_month": 30.0,
    "flour_bag_kg": 50.0,
    "semolina_bag_kg": 50.0,
    "bran_bag_kg": 40.0,
    "power_kwh_per_ton": 65.0,
    "power_tariff_per_kwh": 0.12,
    "water_cost_per_m3": 1.20,
    "price_flour_76": 480.0,
    "price_flour_87": 450.0,
    "price_flour_95": 420.0,
    "price_semolina": 460.0,
    "price_bran": 210.0,
    "price_waste_clean_sweep": 120.0,
    "bag_cost_flour": 0.38,
    "bag_cost_semolina": 0.28,
    "bag_cost_bran_offal": 0.30,
    "premix_cost_per_ton_flour": 1.8,
    "handling_cost_per_ton_out": 2.0,
    "monthly_labor": 15000.0,
    "monthly_maintenance": 4000.0,
    "monthly_depreciation": 5000.0,
    "monthly_admin": 2500.0,
    "idle_lock_minutes": 30.0,
}

DEFAULT_WHEAT_TYPES: List[Tuple[str, float, float, float]] = [
    ("خلطة الراعبي القياسية", 360.0, 0.76, 0.03),
    ("قمح صلب ممتاز", 385.0, 0.78, 0.04),
    ("قمح لين محلي", 340.0, 0.74, 0.02),
]

# (code, name, extraction_pct, price_per_ton, bag_weight_kg, sort_order)
DEFAULT_FLOUR_GRADES: List[Tuple[str, str, float, float, float, int]] = [
    ("F76", "دقيق 76%", 0.76, 480.0, 50.0, 1),
    ("F87", "دقيق 87%", 0.87, 450.0, 50.0, 2),
    ("F95", "دقيق 95%", 0.95, 420.0, 50.0, 3),
]


def _resolve_default_db_path() -> str:
    """إنشاء مجلد database بجانب هذا الملف واستخدام قاعدة بيانات مستقلة داخله."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    db_dir = os.path.join(base_dir, "database")
    os.makedirs(db_dir, exist_ok=True)
    return os.path.join(db_dir, "alraabi_mill.db")


def _hash_secret(secret: str, salt_hex: Optional[str] = None) -> Tuple[str, str]:
    if not salt_hex:
        salt = secrets.token_bytes(16)
        salt_hex = salt.hex()
    else:
        salt = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, 120_000)
    return digest.hex(), salt_hex


def compute_file_sha256(file_path: str) -> str:
    """حساب بصمة SHA-256 لملف قاعدة البيانات لمنع تكرار النسخ المتطابقة."""
    clean_path = os.path.abspath(str(file_path or "").strip())
    if not clean_path or not os.path.exists(clean_path):
        return ""
    h = hashlib.sha256()
    with open(clean_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class DatabaseManager:
    """إدارة قاعدة بيانات SQLite مستقلة داخل مجلد database مع ترقية تلقائية للمخطط."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path: str = os.path.abspath(db_path) if db_path else _resolve_default_db_path()
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._initialize()

    @property
    def backups_dir(self) -> str:
        path = os.path.join(os.path.dirname(os.path.abspath(self.db_path)), "backups")
        os.makedirs(path, exist_ok=True)
        return path

    def backups_subdir(self, source_type: str = "manual") -> str:
        clean = (source_type or "manual").strip().lower()
        if clean not in ("manual", "pre_restore", "pre_import", "daily"):
            clean = "manual"
        sub = os.path.join(self.backups_dir, clean)
        os.makedirs(sub, exist_ok=True)
        return sub

    def _has_column(self, table: str, column: str) -> bool:
        cols = {
            row["name"]
            for row in self._conn.execute(f"PRAGMA table_info({table});").fetchall()
        }
        return column in cols

    def _ensure_column(self, table: str, column: str, definition: str) -> None:
        if not self._has_column(table, column):
            self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition};")

    def _migrate_schema(self) -> None:
        self._ensure_column("backup_registry", "name", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("backup_registry", "file_path", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("backup_registry", "created_at", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("backup_registry", "size_kb", "REAL NOT NULL DEFAULT 0.0")
        self._ensure_column("backup_registry", "periods_count", "INTEGER NOT NULL DEFAULT 0")
        self._ensure_column("backup_registry", "source_type", "TEXT NOT NULL DEFAULT 'manual'")
        self._ensure_column("backup_registry", "notes", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("backup_registry", "tags", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("backup_registry", "is_pinned", "INTEGER NOT NULL DEFAULT 0")
        self._ensure_column("backup_registry", "is_archived", "INTEGER NOT NULL DEFAULT 0")
        self._ensure_column("backup_registry", "sha256", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("backup_registry", "db_label", "TEXT NOT NULL DEFAULT ''")

        if self._has_column("backup_registry", "backup_name") and self._has_column("backup_registry", "name"):
            self._conn.execute(
                """
                UPDATE backup_registry
                SET name = COALESCE(NULLIF(name, ''), backup_name),
                    backup_name = COALESCE(NULLIF(backup_name, ''), name, '')
                WHERE name IS NULL OR name = '' OR backup_name IS NULL OR backup_name = '';
                """
            )

        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_backup_sha256 ON backup_registry (sha256);")
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_backup_source_type ON backup_registry (source_type);")

        self._ensure_column("app_meta", "active_db_label", "TEXT NOT NULL DEFAULT 'القاعدة الرئيسية'")
        self._ensure_column("app_meta", "active_db_path", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("app_meta", "last_backup_path", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("app_meta", "last_backup_at", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("app_meta", "last_restored_from", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("app_meta", "last_restored_at", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("app_meta", "logo_path", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("app_meta", "icon_path", "TEXT NOT NULL DEFAULT ''")
        self._ensure_column("app_meta", "updated_at", "TEXT NOT NULL DEFAULT ''")

    def _initialize(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA foreign_keys=ON;")

            cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value REAL NOT NULL);")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS app_prefs (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS wheat_types (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    price_per_ton REAL NOT NULL DEFAULT 360.0,
                    target_extraction REAL NOT NULL DEFAULT 0.76,
                    moisture_loss REAL NOT NULL DEFAULT 0.03
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS flour_grades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    extraction_pct REAL NOT NULL DEFAULT 0.76,
                    price_per_ton REAL NOT NULL DEFAULT 450.0,
                    bag_weight_kg REAL NOT NULL DEFAULT 50.0,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    sort_order INTEGER NOT NULL DEFAULT 10
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS operation_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entry_date TEXT NOT NULL,
                    period_name TEXT NOT NULL DEFAULT '',
                    wheat_type_id INTEGER,
                    wheat_name TEXT NOT NULL DEFAULT '',
                    planned_hours REAL NOT NULL DEFAULT 24.0,
                    total_stop_hours REAL NOT NULL DEFAULT 0.0,
                    actual_run_hours REAL NOT NULL DEFAULT 24.0,
                    raw_wheat_tons REAL NOT NULL DEFAULT 0.0,
                    conditioning_water_tons REAL NOT NULL DEFAULT 0.0,
                    energy_kwh REAL NOT NULL DEFAULT 0.0,
                    tons_f76 REAL NOT NULL DEFAULT 0.0,
                    tons_f87 REAL NOT NULL DEFAULT 0.0,
                    tons_f95 REAL NOT NULL DEFAULT 0.0,
                    tons_flour_total REAL NOT NULL DEFAULT 0.0,
                    tons_semolina REAL NOT NULL DEFAULT 0.0,
                    tons_bran REAL NOT NULL DEFAULT 0.0,
                    tons_waste_total REAL NOT NULL DEFAULT 0.0,
                    total_output_tons REAL NOT NULL DEFAULT 0.0,
                    extra_daily_expense REAL NOT NULL DEFAULT 0.0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (wheat_type_id) REFERENCES wheat_types(id) ON DELETE SET NULL
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS period_flour_outputs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_id INTEGER NOT NULL,
                    flour_grade_id INTEGER NOT NULL,
                    quantity_tons REAL NOT NULL DEFAULT 0.0,
                    UNIQUE(period_id, flour_grade_id),
                    FOREIGN KEY (period_id) REFERENCES operation_periods(id) ON DELETE CASCADE,
                    FOREIGN KEY (flour_grade_id) REFERENCES flour_grades(id) ON DELETE RESTRICT
                );
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_periods_date ON operation_periods (entry_date, id);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_pfo_period ON period_flour_outputs (period_id);")

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS app_meta (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    active_db_label TEXT NOT NULL DEFAULT 'القاعدة الرئيسية',
                    active_db_path TEXT NOT NULL DEFAULT '',
                    last_backup_path TEXT NOT NULL DEFAULT '',
                    last_backup_at TEXT NOT NULL DEFAULT '',
                    last_restored_from TEXT NOT NULL DEFAULT '',
                    last_restored_at TEXT NOT NULL DEFAULT '',
                    logo_path TEXT NOT NULL DEFAULT '',
                    icon_path TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS auth_config (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    password_hash TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    recovery_hash TEXT NOT NULL,
                    recovery_salt TEXT NOT NULL,
                    recovery_hint TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS exported_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_title TEXT NOT NULL DEFAULT '',
                    period_type TEXT NOT NULL DEFAULT '',
                    date_range TEXT NOT NULL DEFAULT '',
                    periods_count INTEGER NOT NULL DEFAULT 0,
                    active_db_label TEXT NOT NULL DEFAULT '',
                    file_path TEXT NOT NULL,
                    file_size_kb REAL NOT NULL DEFAULT 0.0,
                    exported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS backup_registry (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    size_kb REAL NOT NULL DEFAULT 0.0,
                    periods_count INTEGER NOT NULL DEFAULT 0,
                    source_type TEXT NOT NULL DEFAULT 'manual',
                    notes TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '',
                    is_pinned INTEGER NOT NULL DEFAULT 0,
                    is_archived INTEGER NOT NULL DEFAULT 0,
                    sha256 TEXT NOT NULL DEFAULT '',
                    db_label TEXT NOT NULL DEFAULT ''
                );
                """
            )
            self._migrate_schema()
            cur.execute("CREATE INDEX IF NOT EXISTS idx_backup_registry_created ON backup_registry (id DESC);")

            for key, val in DEFAULT_SETTINGS.items():
                cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?);", (key, float(val)))

            cur.execute("INSERT OR IGNORE INTO app_prefs (key, value) VALUES ('output_unit', 'ton');")

            for w_name, price, ext, loss in DEFAULT_WHEAT_TYPES:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO wheat_types (name, price_per_ton, target_extraction, moisture_loss)
                    VALUES (?, ?, ?, ?);
                    """,
                    (w_name, float(price), float(ext), float(loss)),
                )

            for code, name, ext, price, bag_kg, order in DEFAULT_FLOUR_GRADES:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO flour_grades (code, name, extraction_pct, price_per_ton, bag_weight_kg, is_active, sort_order)
                    VALUES (?, ?, ?, ?, ?, 1, ?);
                    """,
                    (code, name, float(ext), float(price), float(bag_kg), int(order)),
                )

            default_label = os.path.basename(self.db_path) or "alraabi_mill.db"
            cur.execute(
                "INSERT OR IGNORE INTO app_meta (id, active_db_label, active_db_path) VALUES (1, ?, ?);",
                (default_label, self.db_path),
            )
            self._conn.commit()

    # ---------------- Preferences & Unit Conversion ----------------
    def get_pref(self, key: str, default: str = "") -> str:
        with self._lock:
            row = self._conn.execute("SELECT value FROM app_prefs WHERE key = ?;", (key,)).fetchone()
        return str(row["value"]) if row else default

    def set_pref(self, key: str, value: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO app_prefs (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value;",
                (key, str(value)),
            )
            self._conn.commit()

    def get_output_unit(self) -> str:
        unit = (self.get_pref("output_unit", "ton") or "ton").strip().lower()
        return unit if unit in ("ton", "bag", "kg") else "ton"

    def set_output_unit(self, unit: str) -> str:
        clean = (unit or "ton").strip().lower()
        if clean not in ("ton", "bag", "kg"):
            raise ValueError("وحدة القياس غير مدعومة. القيم المسموحة: ton, bag, kg")
        self.set_pref("output_unit", clean)
        return clean

    # ---------------- Dynamic Flour Grades CRUD ----------------
    def get_flour_grades(self, active_only: bool = False) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM flour_grades"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY sort_order ASC, id ASC;"
        with self._lock:
            rows = self._conn.execute(sql).fetchall()
        return [dict(r) for r in rows]

    def upsert_flour_grade(self, payload: Dict[str, Any], grade_id: Optional[int] = None) -> int:
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        if not code or not name:
            raise ValueError("يجب إدخال رمز الصنف واسمه.")

        extraction_pct = float(payload.get("extraction_pct", 0.76))
        price_per_ton = float(payload.get("price_per_ton", 0.0))
        bag_weight_kg = max(1.0, float(payload.get("bag_weight_kg", 50.0)))
        is_active = 1 if payload.get("is_active", 1) else 0
        sort_order = int(payload.get("sort_order", 10))

        with self._lock:
            if grade_id is not None:
                self._conn.execute(
                    """
                    UPDATE flour_grades
                    SET code = ?, name = ?, extraction_pct = ?, price_per_ton = ?,
                        bag_weight_kg = ?, is_active = ?, sort_order = ?
                    WHERE id = ?;
                    """,
                    (code, name, extraction_pct, price_per_ton, bag_weight_kg, is_active, sort_order, int(grade_id)),
                )
                self._conn.commit()
                return int(grade_id)

            cur = self._conn.execute(
                """
                INSERT INTO flour_grades (code, name, extraction_pct, price_per_ton, bag_weight_kg, is_active, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (code, name, extraction_pct, price_per_ton, bag_weight_kg, is_active, sort_order),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def set_flour_grade_active(self, grade_id: int, is_active: bool) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE flour_grades SET is_active = ? WHERE id = ?;",
                (1 if is_active else 0, int(grade_id)),
            )
            self._conn.commit()

    # ---------------- Settings & Wheat Types ----------------
    def get_settings(self) -> Dict[str, Any]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM settings;").fetchall()
        data: Dict[str, Any] = dict(DEFAULT_SETTINGS)
        for r in rows:
            data[str(r["key"])] = float(r["value"])
        data["output_unit"] = self.get_output_unit()
        data["flour_grades"] = self.get_flour_grades(active_only=False)
        return data

    def update_settings(self, updates: Dict[str, Any]) -> None:
        if not updates:
            return
        with self._lock:
            if "output_unit" in updates and updates["output_unit"]:
                self.set_output_unit(str(updates["output_unit"]))
            for key, val in updates.items():
                if key in DEFAULT_SETTINGS and val is not None:
                    self._conn.execute(
                        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value;",
                        (key, float(val)),
                    )
            self._conn.commit()

    def get_wheat_types(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, name, price_per_ton, target_extraction, moisture_loss FROM wheat_types ORDER BY id ASC;"
            ).fetchall()
        return [dict(r) for r in rows]

    # ---------------- Periods & Dynamic Flour Outputs ----------------
    def _get_flour_outputs_map(self, period_ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
        if not period_ids:
            return {}
        placeholders = ", ".join("?" for _ in period_ids)
        sql = f"""
            SELECT
                pfo.period_id,
                pfo.flour_grade_id,
                pfo.quantity_tons,
                fg.code,
                fg.name,
                fg.extraction_pct,
                fg.price_per_ton,
                fg.bag_weight_kg
            FROM period_flour_outputs pfo
            JOIN flour_grades fg ON fg.id = pfo.flour_grade_id
            WHERE pfo.period_id IN ({placeholders})
            ORDER BY fg.sort_order ASC, fg.id ASC;
        """
        grouped: Dict[int, List[Dict[str, Any]]] = {pid: [] for pid in period_ids}
        with self._lock:
            rows = self._conn.execute(sql, period_ids).fetchall()
        for r in rows:
            grouped[int(r["period_id"])].append(dict(r))
        return grouped

    def _enrich_periods(self, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not rows:
            return []
        ids = [int(r["id"]) for r in rows if r.get("id") is not None]
        outputs_map = self._get_flour_outputs_map(ids)
        for r in rows:
            pid = int(r["id"])
            dynamic_list = outputs_map.get(pid, [])
            if dynamic_list:
                r["flour_outputs"] = dynamic_list
                r["tons_flour_total"] = sum(float(x.get("quantity_tons", 0.0)) for x in dynamic_list)
            else:
                legacy_flour = (
                    float(r.get("tons_f76", 0.0))
                    + float(r.get("tons_f87", 0.0))
                    + float(r.get("tons_f95", 0.0))
                )
                r["flour_outputs"] = []
                r["tons_flour_total"] = float(r.get("tons_flour_total") or legacy_flour)
            r["total_output_tons"] = (
                float(r["tons_flour_total"])
                + float(r.get("tons_semolina", 0.0))
                + float(r.get("tons_bran", 0.0))
                + float(r.get("tons_waste_total", 0.0))
            )
        return rows

    def save_period(self, payload: Dict[str, Any], period_id: Optional[int] = None) -> int:
        entry_date = str(payload.get("entry_date") or date.today().isoformat()).strip()
        period_name = str(payload.get("period_name") or "").strip()
        wheat_type_id = payload.get("wheat_type_id")
        wheat_name = str(payload.get("wheat_name") or "").strip()
        planned_hours = float(payload.get("planned_hours", 0.0))
        total_stop_hours = float(payload.get("total_stop_hours", 0.0))
        actual_run_hours = max(0.0, planned_hours - total_stop_hours)
        raw_wheat_tons = float(payload.get("raw_wheat_tons", 0.0))
        conditioning_water_tons = float(payload.get("conditioning_water_tons", 0.0))
        energy_kwh = float(payload.get("energy_kwh", 0.0))

        raw_outputs = payload.get("flour_outputs")
        normalized_outputs: List[Tuple[int, float, str]] = []
        if isinstance(raw_outputs, list):
            for item in raw_outputs:
                gid = item.get("flour_grade_id") or item.get("grade_id")
                if gid is None:
                    continue
                qty = float(item.get("quantity_tons", 0.0))
                code = str(item.get("code") or "").upper()
                normalized_outputs.append((int(gid), qty, code))

        tons_f76 = float(payload.get("tons_f76", 0.0))
        tons_f87 = float(payload.get("tons_f87", 0.0))
        tons_f95 = float(payload.get("tons_f95", 0.0))

        if normalized_outputs:
            tons_flour_total = sum(qty for _, qty, _ in normalized_outputs)
            for _, qty, code in normalized_outputs:
                if code == "F76":
                    tons_f76 = qty
                elif code == "F87":
                    tons_f87 = qty
                elif code == "F95":
                    tons_f95 = qty
        else:
            tons_flour_total = tons_f76 + tons_f87 + tons_f95

        tons_semolina = float(payload.get("tons_semolina", 0.0))
        tons_bran = float(payload.get("tons_bran", 0.0))
        tons_waste_total = float(payload.get("tons_waste_total", 0.0))
        total_output_tons = tons_flour_total + tons_semolina + tons_bran + tons_waste_total
        extra_expense = float(payload.get("extra_daily_expense", payload.get("variable_and_direct_cost", 0.0)))

        with self._lock:
            if period_id is not None:
                self._conn.execute(
                    """
                    UPDATE operation_periods SET
                        entry_date = ?, period_name = ?, wheat_type_id = ?, wheat_name = ?,
                        planned_hours = ?, total_stop_hours = ?, actual_run_hours = ?,
                        raw_wheat_tons = ?, conditioning_water_tons = ?, energy_kwh = ?,
                        tons_f76 = ?, tons_f87 = ?, tons_f95 = ?, tons_flour_total = ?,
                        tons_semolina = ?, tons_bran = ?, tons_waste_total = ?, total_output_tons = ?,
                        extra_daily_expense = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (
                        entry_date, period_name, wheat_type_id, wheat_name, planned_hours, total_stop_hours,
                        actual_run_hours, raw_wheat_tons, conditioning_water_tons, energy_kwh, tons_f76, tons_f87,
                        tons_f95, tons_flour_total, tons_semolina, tons_bran, tons_waste_total, total_output_tons,
                        extra_expense, int(period_id),
                    ),
                )
                saved_id = int(period_id)
            else:
                cur = self._conn.execute(
                    """
                    INSERT INTO operation_periods (
                        entry_date, period_name, wheat_type_id, wheat_name,
                        planned_hours, total_stop_hours, actual_run_hours,
                        raw_wheat_tons, conditioning_water_tons, energy_kwh,
                        tons_f76, tons_f87, tons_f95, tons_flour_total,
                        tons_semolina, tons_bran, tons_waste_total, total_output_tons,
                        extra_daily_expense
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        entry_date, period_name, wheat_type_id, wheat_name, planned_hours, total_stop_hours,
                        actual_run_hours, raw_wheat_tons, conditioning_water_tons, energy_kwh, tons_f76, tons_f87,
                        tons_f95, tons_flour_total, tons_semolina, tons_bran, tons_waste_total, total_output_tons,
                        extra_expense,
                    ),
                )
                saved_id = int(cur.lastrowid)

            if normalized_outputs:
                self._conn.execute("DELETE FROM period_flour_outputs WHERE period_id = ?;", (saved_id,))
                for gid, qty, _ in normalized_outputs:
                    self._conn.execute(
                        """
                        INSERT INTO period_flour_outputs (period_id, flour_grade_id, quantity_tons)
                        VALUES (?, ?, ?);
                        """,
                        (saved_id, gid, qty),
                    )
            self._conn.commit()
            return saved_id

    def get_period_by_id(self, period_id: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM operation_periods WHERE id = ?;", (int(period_id),)).fetchone()
        if not row:
            return None
        return self._enrich_periods([dict(row)])[0]

    def get_all_periods(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM operation_periods ORDER BY entry_date ASC, id ASC;").fetchall()
        return self._enrich_periods([dict(r) for r in rows])

    def get_records_by_range(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM operation_periods WHERE entry_date >= ? AND entry_date <= ? ORDER BY entry_date ASC, id ASC;",
                (str(start_date), str(end_date)),
            ).fetchall()
        return self._enrich_periods([dict(r) for r in rows])

    def delete_periods_by_ids(self, ids: List[int]) -> int:
        clean_ids = [int(i) for i in ids if i is not None]
        if not clean_ids:
            return 0
        placeholders = ", ".join("?" for _ in clean_ids)
        with self._lock:
            cur = self._conn.execute(f"DELETE FROM operation_periods WHERE id IN ({placeholders});", clean_ids)
            self._conn.commit()
            return int(cur.rowcount)

    def delete_all_periods(self) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM operation_periods;")
            self._conn.commit()
            return int(cur.rowcount)

    @staticmethod
    def get_period_bounds(period_type: str, ref_date_str: str) -> Tuple[str, str, str]:
        try:
            ref = date.fromisoformat(str(ref_date_str))
        except Exception:
            ref = date.today()
        ptype = (period_type or "month").lower()
        if ptype == "day":
            s = ref.isoformat()
            return s, s, f"تقرير يوم ({s})"
        if ptype == "year":
            s = date(ref.year, 1, 1).isoformat()
            e = date(ref.year, 12, 31).isoformat()
            return s, e, f"تقرير سنوي ({ref.year})"
        s = date(ref.year, ref.month, 1).isoformat()
        e_date = date(ref.year, 12, 31) if ref.month == 12 else (date(ref.year, ref.month + 1, 1) - timedelta(days=1))
        return s, e_date.isoformat(), f"تقرير شهري ({ref.year}-{ref.month:02d})"

    # ---------------- Backup Registry, Deduplication, Retention & Safe Restore ----------------
    def _count_periods_in_file(self, db_file: str) -> int:
        conn = sqlite3.connect(f"file:{os.path.abspath(db_file)}?mode=ro", uri=True)
        try:
            row = conn.execute("SELECT COUNT(*) FROM operation_periods;").fetchone()
            return int(row[0]) if row else 0
        finally:
            conn.close()

    def find_backup_by_sha256(self, sha256_digest: str) -> Optional[Dict[str, Any]]:
        digest = (sha256_digest or "").strip().lower()
        if not digest:
            return None
        with self._lock:
            self._migrate_schema()
            row = self._conn.execute(
                "SELECT * FROM backup_registry WHERE LOWER(sha256) = ? ORDER BY id DESC LIMIT 1;",
                (digest,),
            ).fetchone()
        if not row:
            return None
        item = dict(row)
        p = str(item.get("file_path") or "")
        if not p or not os.path.exists(p):
            return None
        item["exists"] = True
        if not item.get("name"):
            item["name"] = item.get("backup_name") or os.path.basename(p)
        return item

    def register_backup(
        self,
        file_path: str,
        name: Optional[str] = None,
        source_type: str = "manual",
        notes: str = "",
        tags: str = "",
        is_pinned: bool = False,
        sha256: Optional[str] = None,
        skip_if_duplicate: bool = True,
    ) -> int:
        clean_path = os.path.abspath(file_path)
        exists = os.path.exists(clean_path)
        size_kb = round(os.path.getsize(clean_path) / 1024.0, 2) if exists else 0.0
        periods_count = self._count_periods_in_file(clean_path) if exists else 0
        title = (name or "").strip() or os.path.basename(clean_path)
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_notes = (notes or "").strip()
        clean_tags = (tags or "").strip()
        clean_type = (source_type or "manual").strip().lower()
        digest = (sha256 or (compute_file_sha256(clean_path) if exists else "")).strip().lower()

        with self._lock:
            self._migrate_schema()
            if skip_if_duplicate and digest:
                dup = self.find_backup_by_sha256(digest)
                if dup is not None:
                    return int(dup["id"])

            db_label = str((self.get_app_meta() or {}).get("active_db_label") or os.path.basename(self.db_path))
            has_backup_name = self._has_column("backup_registry", "backup_name")
            has_name = self._has_column("backup_registry", "name")

            if has_backup_name and has_name:
                cur = self._conn.execute(
                    """
                    INSERT INTO backup_registry (
                        name, backup_name, file_path, created_at, size_kb, periods_count,
                        source_type, notes, tags, is_pinned, is_archived, sha256, db_label
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?);
                    """,
                    (
                        title, title, clean_path, created_at, size_kb, periods_count,
                        clean_type, clean_notes, clean_tags, 1 if is_pinned else 0, digest, db_label,
                    ),
                )
            else:
                cur = self._conn.execute(
                    """
                    INSERT INTO backup_registry (
                        name, file_path, created_at, size_kb, periods_count,
                        source_type, notes, tags, is_pinned, is_archived, sha256, db_label
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?);
                    """,
                    (
                        title, clean_path, created_at, size_kb, periods_count,
                        clean_type, clean_notes, clean_tags, 1 if is_pinned else 0, digest, db_label,
                    ),
                )
            self._conn.commit()
            return int(cur.lastrowid)

    def create_managed_backup(
        self,
        name: str = "",
        notes: str = "",
        tags: str = "",
        dest_path: Optional[str] = None,
        source_type: str = "manual",
        skip_if_duplicate: bool = True,
    ) -> Dict[str, Any]:
        clean_type = (source_type or "manual").strip().lower()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = os.path.abspath(dest_path) if dest_path else os.path.join(
            self.backups_subdir(clean_type),
            f"alraabi_{clean_type}_{stamp}.db",
        )
        res = self.backup_database_with_meta(
            dest_path=target,
            name=name or f"نسخة {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            source_type=clean_type,
            notes=notes,
            tags=tags,
            skip_if_duplicate=skip_if_duplicate,
        )
        return res

    def list_backups(
        self,
        search: str = "",
        source_type: str = "",
        pinned_only: bool = False,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            self._migrate_schema()
            rows = self._conn.execute("SELECT * FROM backup_registry ORDER BY is_pinned DESC, id DESC;").fetchall()

        q = (search or "").strip().lower()
        stype = (source_type or "").strip().lower()
        result: List[Dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            p = str(item.get("file_path") or "")
            item["exists"] = bool(p and os.path.exists(p))
            item["is_pinned"] = bool(item.get("is_pinned", 0))
            item["is_archived"] = bool(item.get("is_archived", 0))
            if not item.get("name"):
                item["name"] = item.get("backup_name") or (os.path.basename(p) if p else "")

            if stype and str(item.get("source_type") or "").lower() != stype:
                continue
            if pinned_only and not item["is_pinned"]:
                continue
            if q:
                hay = " ".join([
                    str(item.get("name") or ""),
                    str(item.get("tags") or ""),
                    str(item.get("notes") or ""),
                    str(item.get("created_at") or ""),
                    str(item.get("source_type") or ""),
                    p,
                ]).lower()
                if q not in hay:
                    continue
            result.append(item)
        return result

    def set_backup_pinned(self, backup_id: int, pinned: bool) -> None:
        with self._lock:
            self._migrate_schema()
            self._conn.execute(
                "UPDATE backup_registry SET is_pinned = ? WHERE id = ?;",
                (1 if pinned else 0, int(backup_id)),
            )
            self._conn.commit()

    def set_backup_archived(self, backup_id: int, archived: bool) -> None:
        with self._lock:
            self._migrate_schema()
            self._conn.execute(
                "UPDATE backup_registry SET is_archived = ? WHERE id = ?;",
                (1 if archived else 0, int(backup_id)),
            )
            self._conn.commit()

    def update_backup_meta(self, backup_id: int, name: Optional[str] = None, tags: Optional[str] = None, notes: Optional[str] = None) -> None:
        sets: List[str] = []
        params: List[Any] = []
        if name is not None:
            sets.append("name = ?")
            params.append(name.strip())
        if tags is not None:
            sets.append("tags = ?")
            params.append(tags.strip())
        if notes is not None:
            sets.append("notes = ?")
            params.append(notes.strip())
        if not sets:
            return
        params.append(int(backup_id))
        with self._lock:
            self._migrate_schema()
            self._conn.execute(f"UPDATE backup_registry SET {', '.join(sets)} WHERE id = ?;", params)
            self._conn.commit()

    def apply_retention_policy(
        self,
        keep_pre_restore: int = 5,
        keep_pre_import: int = 5,
        delete_files: bool = False,
    ) -> Dict[str, Any]:
        """تنظيف النسخ التلقائية القديمة (pre_restore / pre_import) مع استثناء المثبّتة والمؤرشفة."""
        policies = [
            ("pre_restore", max(0, int(keep_pre_restore))),
            ("pre_import", max(0, int(keep_pre_import))),
        ]
        candidates: List[Dict[str, Any]] = []
        removed_count = 0
        freed_bytes = 0

        with self._lock:
            self._migrate_schema()
            for src_type, keep_n in policies:
                rows = self._conn.execute(
                    """
                    SELECT id, file_path, name, source_type, created_at
                    FROM backup_registry
                    WHERE source_type = ? AND COALESCE(is_pinned, 0) = 0 AND COALESCE(is_archived, 0) = 0
                    ORDER BY id DESC;
                    """,
                    (src_type,),
                ).fetchall()
                for r in rows[keep_n:]:
                    candidates.append(dict(r))

            if delete_files and candidates:
                orig_abs = os.path.abspath(self.db_path)
                for item in candidates:
                    fp = str(item.get("file_path") or "")
                    if fp and os.path.exists(fp) and os.path.abspath(fp) != orig_abs:
                        try:
                            freed_bytes += os.path.getsize(fp)
                            os.remove(fp)
                        except OSError:
                            pass
                    self._conn.execute("DELETE FROM backup_registry WHERE id = ?;", (int(item["id"]),))
                    removed_count += 1
                self._conn.commit()

        return {
            "candidates": candidates,
            "candidates_count": len(candidates),
            "removed_count": removed_count,
            "freed_kb": round(freed_bytes / 1024.0, 1),
        }

    def delete_backup(self, backup_id: int, delete_file: bool = False) -> None:
        orig_abs = os.path.abspath(self.db_path)
        with self._lock:
            row = self._conn.execute("SELECT file_path FROM backup_registry WHERE id = ?;", (int(backup_id),)).fetchone()
            self._conn.execute("DELETE FROM backup_registry WHERE id = ?;", (int(backup_id),))
            self._conn.commit()
        if delete_file and row:
            fp = str(row["file_path"] or "")
            if fp and os.path.exists(fp) and os.path.abspath(fp) != orig_abs:
                try:
                    os.remove(fp)
                except Exception:
                    pass

    def preview_backup(self, backup_path: str, limit: int = 30) -> Dict[str, Any]:
        """معاينة محتويات نسخة احتياطية في وضع القراءة فقط دون استعادتها."""
        clean_path = os.path.abspath(backup_path)
        if not os.path.exists(clean_path):
            raise FileNotFoundError(f"ملف النسخة غير موجود: {clean_path}")

        conn = sqlite3.connect(f"file:{clean_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            periods_rows = conn.execute(
                """
                SELECT id, entry_date, period_name, wheat_name, raw_wheat_tons,
                       tons_flour_total, total_output_tons
                FROM operation_periods
                ORDER BY entry_date DESC, id DESC
                LIMIT ?;
                """,
                (int(limit),),
            ).fetchall()
            totals = conn.execute(
                """
                SELECT COUNT(*) AS cnt,
                       COALESCE(SUM(raw_wheat_tons), 0) AS wheat_sum,
                       COALESCE(SUM(tons_flour_total), 0) AS flour_sum,
                       COALESCE(SUM(total_output_tons), 0) AS out_sum
                FROM operation_periods;
                """
            ).fetchone()
            reports_rows = conn.execute(
                """
                SELECT id, report_title, date_range, periods_count, exported_at
                FROM exported_reports
                ORDER BY id DESC
                LIMIT 15;
                """
            ).fetchall()
        finally:
            conn.close()

        return {
            "file_path": clean_path,
            "periods_count": int(totals["cnt"]) if totals else 0,
            "raw_wheat_tons": float(totals["wheat_sum"]) if totals else 0.0,
            "tons_flour_total": float(totals["flour_sum"]) if totals else 0.0,
            "total_output_tons": float(totals["out_sum"]) if totals else 0.0,
            "periods_preview": [dict(r) for r in periods_rows],
            "reports_preview": [dict(r) for r in reports_rows],
        }

    def backup_database_with_meta(
        self,
        dest_path: str,
        name: str = "",
        source_type: str = "manual",
        notes: str = "",
        tags: str = "",
        is_pinned: bool = False,
        skip_if_duplicate: bool = True,
    ) -> Dict[str, Any]:
        """حفظ نسخة متسقة في أي مسار مع منع التكرار عبر SHA-256."""
        clean_dest = os.path.abspath(str(dest_path or "").strip())
        if not clean_dest:
            raise ValueError("يجب تحديد مسار صالح للنسخة الاحتياطية.")
        if clean_dest == os.path.abspath(self.db_path):
            raise ValueError("لا يمكن حفظ نسخة احتياطية فوق القاعدة الأصلية مباشرة.")

        os.makedirs(os.path.dirname(clean_dest), exist_ok=True)
        tmp_path = f"{clean_dest}.tmp"
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with self._lock:
            self._conn.commit()
            src_conn = sqlite3.connect(self.db_path)
            try:
                dst_conn = sqlite3.connect(tmp_path)
                try:
                    src_conn.backup(dst_conn)
                finally:
                    dst_conn.close()
            finally:
                src_conn.close()

        digest = compute_file_sha256(tmp_path)
        if skip_if_duplicate and digest:
            existing = self.find_backup_by_sha256(digest)
            if existing is not None:
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
                return {"status": "duplicate", "record": existing, "sha256": digest, "file_path": existing["file_path"]}

        if os.path.exists(clean_dest):
            os.remove(clean_dest)
        os.replace(tmp_path, clean_dest)

        rec_id = self.register_backup(
            file_path=clean_dest,
            name=name or f"نسخة {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            source_type=source_type,
            notes=notes,
            tags=tags,
            is_pinned=is_pinned,
            sha256=digest,
            skip_if_duplicate=False,
        )
        self.record_backup_meta(clean_dest, stamp)
        return {"status": "created", "id": rec_id, "file_path": clean_dest, "sha256": digest}

    def backup_database(self, dest_path: str, register: bool = True) -> str:
        clean_dest = os.path.abspath(str(dest_path or "").strip())
        if clean_dest == os.path.abspath(self.db_path):
            raise ValueError("لا يمكن حفظ نسخة احتياطية فوق القاعدة الأصلية مباشرة.")
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        os.makedirs(os.path.dirname(clean_dest), exist_ok=True)
        with self._lock:
            self._conn.commit()
            backup_conn = sqlite3.connect(clean_dest)
            try:
                self._conn.backup(backup_conn)
            finally:
                backup_conn.close()
        self.record_backup_meta(clean_dest, stamp)
        if register:
            self.register_backup(clean_dest, source_type="manual", skip_if_duplicate=True)
        return clean_dest

    def restore_database(self, source_path: str) -> str:
        """
        استعادة نسخة احتياطية إلى القاعدة الأصلية (self.db_path) فقط،
        مع فحص السلامة وأخذ نسخة أمان pre_restore تلقائياً ومنع تحويل النسخة إلى قاعدة نشطة.
        """
        src_abs = os.path.abspath(str(source_path or "").strip())
        orig_abs = os.path.abspath(self.db_path)
        if not os.path.exists(src_abs):
            raise FileNotFoundError(f"ملف النسخة الاحتياطية غير موجود: {src_abs}")
        if src_abs == orig_abs:
            raise ValueError("لا يمكن استعادة القاعدة الأصلية من نفسها.")

        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pre_restore_dir = self.backups_subdir("pre_restore")
        pre_restore_path = os.path.join(
            pre_restore_dir,
            f"pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db",
        )

        with self._lock:
            chk_conn = sqlite3.connect(f"file:{src_abs}?mode=ro", uri=True)
            try:
                integrity = chk_conn.execute("PRAGMA integrity_check;").fetchone()
                if not integrity or str(integrity[0]).lower() != "ok":
                    raise ValueError("ملف النسخة الاحتياطية تالف أو غير صالح للاستعادة.")
                chk_conn.execute("SELECT 1 FROM operation_periods LIMIT 1;").fetchone()
            finally:
                chk_conn.close()

            self._conn.commit()
            pre_conn = sqlite3.connect(pre_restore_path)
            try:
                self._conn.backup(pre_conn)
            finally:
                pre_conn.close()

            try:
                self._conn.close()
            except Exception:
                pass

            restore_src = sqlite3.connect(src_abs)
            target_conn = sqlite3.connect(orig_abs)
            try:
                restore_src.backup(target_conn)
            finally:
                target_conn.close()
                restore_src.close()

            self._conn = sqlite3.connect(orig_abs, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row

        self._initialize()
        pre_digest = compute_file_sha256(pre_restore_path)
        self.register_backup(
            file_path=pre_restore_path,
            name=f"نسخة أمان قبل الاستعادة ({stamp})",
            source_type="pre_restore",
            notes=f"أُنشئت تلقائياً قبل استعادة: {os.path.basename(src_abs)}",
            sha256=pre_digest,
            skip_if_duplicate=False,
        )
        self.record_restore_meta(
            source_path=src_abs,
            timestamp_str=stamp,
            label=os.path.basename(self.db_path) or "القاعدة الرئيسية",
        )
        return pre_restore_path

    # ---------------- Meta, Reports Log & Auth ----------------
    def record_exported_report(
        self,
        file_path: str,
        report_title: str = "",
        period_type: str = "",
        date_range: str = "",
        periods_count: int = 0,
        active_db_label: str = "",
    ) -> int:
        clean_path = os.path.abspath(str(file_path or "").strip())
        size_kb = round(os.path.getsize(clean_path) / 1024.0, 2) if os.path.exists(clean_path) else 0.0
        meta_label = active_db_label or str((self.get_app_meta() or {}).get("active_db_label") or "")
        exported_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            cur = self._conn.execute(
                """
                INSERT INTO exported_reports (
                    report_title, period_type, date_range, periods_count,
                    active_db_label, file_path, file_size_kb, exported_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    str(report_title or os.path.basename(clean_path)),
                    str(period_type or ""),
                    str(date_range or ""),
                    int(periods_count or 0),
                    str(meta_label),
                    clean_path,
                    float(size_kb),
                    exported_at,
                ),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def get_exported_reports(self, limit: int = 200) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM exported_reports ORDER BY id DESC LIMIT ?;",
                (int(limit),),
            ).fetchall()
        result: List[Dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            p = str(item.get("file_path") or "")
            item["exists"] = bool(p and os.path.exists(p))
            result.append(item)
        return result

    def delete_exported_report(self, report_id: int) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM exported_reports WHERE id = ?;", (int(report_id),))
            self._conn.commit()
            return int(cur.rowcount)

    def get_app_meta(self) -> Dict[str, Any]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM app_meta WHERE id = 1;").fetchone()
        return dict(row) if row else {
            "active_db_label": os.path.basename(self.db_path) or "alraabi_mill.db",
            "active_db_path": self.db_path,
        }

    def update_app_meta(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        allowed = {
            "active_db_label", "active_db_path", "last_backup_path", "last_backup_at",
            "last_restored_from", "last_restored_at", "logo_path", "icon_path",
        }
        clean = {k: ("" if v is None else str(v).strip()) for k, v in updates.items() if k in allowed}
        if not clean:
            return self.get_app_meta()
        clause = ", ".join(f"{col} = ?" for col in clean.keys())
        with self._lock:
            self._conn.execute(f"UPDATE app_meta SET {clause}, updated_at = CURRENT_TIMESTAMP WHERE id = 1;", list(clean.values()))
            self._conn.commit()
        return self.get_app_meta()

    def set_active_db_label(self, label: str) -> Dict[str, Any]:
        return self.update_app_meta({"active_db_label": (label or "").strip() or os.path.basename(self.db_path), "active_db_path": self.db_path})

    def set_branding_paths(self, logo_path: Optional[str] = None, icon_path: Optional[str] = None) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        if logo_path is not None:
            updates["logo_path"] = logo_path
        if icon_path is not None:
            updates["icon_path"] = icon_path
        return self.update_app_meta(updates)

    def record_backup_meta(self, backup_path: str, timestamp_str: str) -> None:
        self.update_app_meta({"last_backup_path": backup_path, "last_backup_at": timestamp_str})

    def record_restore_meta(self, source_path: str, timestamp_str: str, label: Optional[str] = None) -> None:
        updates: Dict[str, Any] = {
            "active_db_path": self.db_path,
            "last_restored_from": source_path,
            "last_restored_at": timestamp_str,
        }
        if label:
            updates["active_db_label"] = label
        self.update_app_meta(updates)

    def ensure_auth_table(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS auth_config (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    password_hash TEXT NOT NULL, password_salt TEXT NOT NULL,
                    recovery_hash TEXT NOT NULL, recovery_salt TEXT NOT NULL,
                    recovery_hint TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            self._conn.commit()

    def is_auth_configured(self) -> bool:
        self.ensure_auth_table()
        with self._lock:
            row = self._conn.execute("SELECT password_hash FROM auth_config WHERE id = 1;").fetchone()
        return bool(row and row["password_hash"])

    def get_recovery_hint(self) -> str:
        self.ensure_auth_table()
        with self._lock:
            row = self._conn.execute("SELECT recovery_hint FROM auth_config WHERE id = 1;").fetchone()
        return str(row["recovery_hint"] or "") if row else ""

    def setup_auth_credentials(self, password: str, recovery_code: str, recovery_hint: str = "") -> None:
        self.ensure_auth_table()
        pw_hash, pw_salt = _hash_secret(password)
        rec_hash, rec_salt = _hash_secret(recovery_code.strip())
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO auth_config (id, password_hash, password_salt, recovery_hash, recovery_salt, recovery_hint, updated_at)
                VALUES (1, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    password_hash = excluded.password_hash, password_salt = excluded.password_salt,
                    recovery_hash = excluded.recovery_hash, recovery_salt = excluded.recovery_salt,
                    recovery_hint = excluded.recovery_hint, updated_at = CURRENT_TIMESTAMP;
                """,
                (pw_hash, pw_salt, rec_hash, rec_salt, recovery_hint.strip()),
            )
            self._conn.commit()

    def verify_password(self, password: str) -> bool:
        self.ensure_auth_table()
        with self._lock:
            row = self._conn.execute("SELECT password_hash, password_salt FROM auth_config WHERE id = 1;").fetchone()
        if not row:
            return False
        computed, _ = _hash_secret(password, row["password_salt"])
        return secrets.compare_digest(computed, row["password_hash"])

    def reset_password_with_recovery(self, recovery_code: str, new_password: str) -> bool:
        self.ensure_auth_table()
        with self._lock:
            row = self._conn.execute("SELECT recovery_hash, recovery_salt FROM auth_config WHERE id = 1;").fetchone()
            if not row:
                return False
            computed, _ = _hash_secret(recovery_code.strip(), row["recovery_salt"])
            if not secrets.compare_digest(computed, row["recovery_hash"]):
                return False
            pw_hash, pw_salt = _hash_secret(new_password)
            self._conn.execute(
                "UPDATE auth_config SET password_hash = ?, password_salt = ?, updated_at = CURRENT_TIMESTAMP WHERE id = 1;",
                (pw_hash, pw_salt),
            )
            self._conn.commit()
        return True

    def close(self) -> None:
        with self._lock:
            conn = getattr(self, "_conn", None)
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
                self._conn = None
