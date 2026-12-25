
from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, List, Optional, Tuple

if TYPE_CHECKING:
    from database import DatabaseManager


import os
from pathlib import Path
from typing import TYPE_CHECKING, List, Optional, Tuple

if TYPE_CHECKING:
    from database import DatabaseManager

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QScroller,
    QVBoxLayout,
    QWidget,
)



try:
    from .styles import APP_STYLESHEET
except ImportError:
    APP_STYLESHEET = ""


FORMULAS_FAQ: List[Tuple[str, List[Tuple[str, str]]]] = [
    (
        "1. موازنة القمح والإنتاج ونسب الاستخراج",
        [
            (
                "إجمالي الدقيق المنتج (طن)",
                "مجموع كميات كل أصناف الدقيق المسجلة في الفترة (الديناميكية أو التقليدية: 76% + 87% + 95%).",
            ),
            (
                "إجمالي المخرجات الكلية (طن)",
                "إجمالي الدقيق + سميد الأسرة + النخالة + المخلفات.",
            ),
            (
                "نسبة استخراج الدقيق (%)",
                "(إجمالي الدقيق ÷ القمح الخام المعتمد) × 100.",
            ),
            (
                "نسبة الاستخراج الكلي (%)",
                "((إجمالي الدقيق + السميد) ÷ القمح الخام المعتمد) × 100.",
            ),
            (
                "نسبة الفاقد غير المرئي (%)",
                "((القمح الخام + مياه الترطيب − إجمالي المخرجات) ÷ القمح الخام) × 100.",
            ),
            (
                "التحويل بين الوحدات (طن / كيس / كجم)",
                "الطن إلى كجم = × 1000 | الطن إلى كيس = (الطن × 1000) ÷ وزن الكيس بالكجم (الافتراضي: 50 للدقيق، 25 للسميد، 40 للنخالة).",
            ),
        ],
    ),
    (
        "2. التشغيل والتوافر وكفاءة المعدات (OEE)",
        [
            (
                "ساعات التشغيل الفعلية",
                "إذا لم تُدخل يدوياً: الساعات المخططة − إجمالي ساعات التوقف.",
            ),
            (
                "نسبة التوافر (Availability)",
                "(ساعات التشغيل الفعلية ÷ الساعات المخططة) × 100.",
            ),
            (
                "معدل الأداء (Performance)",
                "القمح الخام الفعلي ÷ ((السعة الاسمية بالطن/يوم ÷ ساعات اليوم المخططة) × ساعات التشغيل الفعلية)، بحد أقصى 100%.",
            ),
            (
                "معدل الجودة (Quality)",
                "((إجمالي الدقيق + السميد) ÷ القمح الخام) ÷ 0.86، بحد أقصى 100%.",
            ),
            (
                "الكفاءة الشاملة للمعدات (OEE)",
                "التوافر × الأداء × الجودة (متوسط الفترات في التقرير).",
            ),
        ],
    ),
    (
        "3. الطاقة والمياه والتكاليف",
        [
            (
                "استهلاك الكهرباء (ك.و.س)",
                "القيمة المدخلة للفترة، أو القيمة التقديرية: القمح الخام × معدل الاستهلاك (الافتراضي 64 ك.و.س/طن).",
            ),
            (
                "مياه الترطيب (م³)",
                "القيمة المدخلة للفترة، أو التقديرية: القمح الخام × 0.04.",
            ),
            (
                "تكلفة القمح / الكهرباء / المياه",
                "تكلفة القمح = الكمية × سعر الطن | تكلفة الكهرباء = ك.و.س × التعرفة | تكلفة المياه = م³ × التعرفة.",
            ),
            (
                "تكلفة الأكياس والبريمكس والمناولة",
                "الأكياس = عدد أكياس كل منتج × سعر الكيس | البريمكس = إجمالي الدقيق × معدل الطن | المناولة = إجمالي المخرجات × معدل الطن.",
            ),
            (
                "التكاليف المتغيرة والمباشرة ($)",
                "تكلفة القمح + الكهرباء + المياه + الأكياس + البريمكس + المناولة + المصاريف اليومية الإضافية.",
            ),
            (
                "التكاليف الثابتة المخصصة ($)",
                "عدد الأيام النشطة × ((الرواتب + الصيانة + الإهلاك + الإدارية الشهرية) ÷ أيام العمل المخططة شهرياً).",
            ),
            (
                "إجمالي التكاليف ($)",
                "التكاليف المتغيرة والمباشرة + التكاليف الثابتة المخصصة للفترة.",
            ),
        ],
    ),
    (
        "4. الإيرادات وصافي الربح وتكلفة الطن",
        [
            (
                "إجمالي الإيرادات ($)",
                "إيرادات أصناف الدقيق + (السميد × سعره) + (النخالة × سعرها) + (المخلفات × سعرها).",
            ),
            (
                "الهامش التشغيلي للفترة ($)",
                "إيرادات الفترة − التكاليف المتغيرة والمباشرة لتلك الفترة.",
            ),
            (
                "صافي الربح التشغيلي ($)",
                "إجمالي الإيرادات − إجمالي التكاليف (المباشرة + الثابتة المخصصة).",
            ),
            (
                "هامش صافي الربح (%)",
                "(صافي الربح التشغيلي ÷ إجمالي الإيرادات) × 100.",
            ),
            (
                "صافي تكلفة طن الدقيق ($/طن)",
                "إجمالي التكاليف ÷ إجمالي الدقيق المنتج (وتكلفة الكيس = تكلفة الطن × وزن الكيس ÷ 1000).",
            ),
        ],
    ),
]

from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QWidget


class RoundedLogoWidget(QWidget):
    """يعرض الشعار داخل إطار مستدير بدون إزاحة أو تشوه في الحواف."""

    def __init__(self, size: int = 132, radius: int = 16, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._size = size
        self._radius = radius
        self._pixmap: Optional[QPixmap] = None
        self.setFixedSize(size, size)

    def set_logo(self, path: Optional[str]) -> None:
        if path and os.path.isfile(path):
            pm = QPixmap(path)
            self._pixmap = pm if not pm.isNull() else None
        else:
            self._pixmap = None
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        pen_w = 3
        rect = self.rect().adjusted(pen_w, pen_w, -pen_w, -pen_w)

        clip_path = QPainterPath()
        clip_path.addRoundedRect(float(rect.x()), float(rect.y()), float(rect.width()), float(rect.height()), self._radius, self._radius)

        # خلفية بيضاء كاملة داخل الإطار
        painter.save()
        painter.setClipPath(clip_path)
        painter.fillRect(rect, QColor("#FFFFFF"))

        if self._pixmap is not None:
            # يملأ كامل المساحة مع الحفاظ على النسبة وتوسيط الشعار
            scaled = self._pixmap.scaled(
                rect.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = rect.x() + (rect.width() - scaled.width()) // 2
            y = rect.y() + (rect.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
        else:
            painter.setPen(QColor("#0F294A"))
            font = painter.font()
            font.setBold(True)
            font.setPointSize(16)
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "الراعبي")
        painter.restore()

        # الإطار الذهبي الخارجي النظيف
        pen = QPen(QColor("#D97706"), pen_w)
        painter.setPen(pen)
        painter.drawRoundedRect(rect, self._radius, self._radius)

class AboutTab(QWidget):
    """تبويب حول النظام: يعرض الشعار، بيانات الاعتماد، الوحدات، ودليل حسابات التقرير مع التمرير والبحث."""

    APP_NAME = "نظام مطاحن الراعبي"
    APP_SUBTITLE = "منظومة متكاملة لإدارة التشغيل اليومي، أصناف الدقيق، التقارير المالية، والنسخ الاحتياطي الآمن"
    APP_VERSION = "الإصدار 2.0.1"
    CLIENT_NAME = "محمد عبد الملك"
    DEVELOPER_NAME = "أحمد عبد الملك"
    DEFAULT_LOGO_REL_PATH = Path("./assest") / "logo.png"

    def __init__(self, db_manager: Optional["DatabaseManager"] = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_manager = db_manager
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._faq_cards: List[Tuple[str, QFrame]] = []
        if APP_STYLESHEET:
            self.setStyleSheet(APP_STYLESHEET)
        self._build_ui()
        self.refresh_branding()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        QScroller.grabGesture(
            scroll.viewport(),
            QScroller.ScrollerGestureType.LeftMouseButtonGesture,
        )
        QScroller.grabGesture(
            scroll.viewport(),
            QScroller.ScrollerGestureType.TouchGesture,
        )

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(14)

        # ==================== 1. بطاقة الهوية والشعار ====================
        hero = QFrame()
        hero.setStyleSheet(
            "QFrame { background-color: #0F294A; border-radius: 12px; padding: 18px; }"
        )
        hero_lay = QHBoxLayout(hero)
        hero_lay.setContentsMargins(20, 18, 20, 18)
        hero_lay.setSpacing(18)

        self.logo_widget = RoundedLogoWidget(size=132, radius=16, parent=hero)
        hero_lay.addWidget(self.logo_widget)


        info_lay = QVBoxLayout()
        info_lay.setSpacing(6)

        self.lbl_app_name = QLabel(self.APP_NAME)
        self.lbl_app_name.setStyleSheet(
            "color: #FFFFFF; font-size: 24px; font-weight: 900; background: transparent;"
        )
        lbl_sub = QLabel(self.APP_SUBTITLE)
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet(
            "color: #DBEAFE; font-size: 13px; font-weight: 600; background: transparent;"
        )

        badges_row = QHBoxLayout()
        badges_row.setSpacing(8)
        self.lbl_version = self._make_badge(self.APP_VERSION, "#1E3A8A", "#FFFFFF")
        self.lbl_active_db = self._make_badge("النسخة النشطة: الافتراضية", "#FEF3C7", "#92400E")
        self.lbl_logo_source = self._make_badge("الشعار: assest/logo.png", "#E0E7FF", "#3730A3")
        badges_row.addWidget(self.lbl_version)
        badges_row.addWidget(self.lbl_active_db)
        badges_row.addWidget(self.lbl_logo_source)
        badges_row.addStretch()

        info_lay.addWidget(self.lbl_app_name)
        info_lay.addWidget(lbl_sub)
        info_lay.addSpacing(4)
        info_lay.addLayout(badges_row)

       
        hero_lay.addLayout(info_lay, stretch=1)

        root.addWidget(hero)

        # ==================== 2. نبذة عن النظام ====================
        about_box = QFrame()
        about_box.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1.5px solid #CBD5E1; border-radius: 10px; }"
        )
        a_lay = QVBoxLayout(about_box)
        a_lay.setContentsMargins(18, 14, 18, 14)
        a_lay.setSpacing(6)

        a_title = QLabel("نبذة عن النظام")
        a_title.setStyleSheet("color: #0F294A; font-size: 15px; font-weight: 800; border: none;")
        a_text = QLabel(
            "صُمم نظام مطاحن الراعبي لتبسيط إدارة خطوط الطحن ومتابعة الإنتاج اليومي بدقة عالية؛ "
            "بدءاً من تسجيل الفترات التشغيلية والقمح الخام والكهرباء والمياه، مروراً بحساب نسب الاستخراج "
            "وإنتاج أصناف الدقيق الديناميكية تلقائياً، وصولاً إلى استخراج تقارير Excel مرفقة برسوم بيانية "
            "وحفظ نسخ احتياطية آمنة مع منع التكرار والمعاينة المسبقة قبل أي استعادة."
        )
        a_text.setWordWrap(True)
        a_text.setStyleSheet("color: #334155; font-size: 13px; line-height: 1.8; border: none;")
        a_lay.addWidget(a_title)
        a_lay.addWidget(a_text)
        lay.addWidget(about_box)

        # ==================== 3. أبرز وحدات النظام ====================
        sec_title = QLabel("أبرز وحدات ومميزات النظام")
        sec_title.setStyleSheet("color: #0F294A; font-size: 15px; font-weight: 800; padding-right: 4px;")
        lay.addWidget(sec_title)

        grid = QGridLayout()
        grid.setSpacing(12)
        features = [
            (
                "تسجيل الفترات التشغيلية",
                "إدخال الورديات وساعات التشغيل والتوقف، القمح الخام، المياه، الكهرباء، وأصناف الدقيق الديناميكية مع حساب الإجماليات فورياً.",
                "#EFF6FF",
                "#1E3A8A",
            ),
            (
                "أصناف الدقيق والأسعار",
                "إدارة مرنة لأصناف الدقيق مع توليد الرمز تلقائياً، تحديد نسبة الاستخراج، السعر بالطن، وزن الكيس، وتفعيل أو إيقاف الصنف.",
                "#F0FDF4",
                "#15803D",
            ),
            (
                "التقارير والرسوم البيانية",
                "تقارير يومية وشهرية وسنوية ومخصصة مع بحث فوري، مخطط أعمدة مقارن، وتصدير مباشر إلى ملفات Excel.",
                "#FEF3C7",
                "#92400E",
            ),
            (
                "النسخ الاحتياطي والاستعادة",
                "حفظ نسخ مرجعية داخلية أو خارجية، معاينة بالقراءة فقط، منع التكرار، ونسخ أمان تلقائية قبل أي استعادة.",
                "#FEE2E2",
                "#991B1B",
            ),
            (
                "الإعدادات ووحدات القياس",
                "التحكم في وحدة العرض والإدخال (طن / كيس / كجم)، أوزان الأكياس، تعرفة الطاقة، والتكاليف الثابتة الشهرية.",
                "#F1F5F9",
                "#334155",
            ),
            (
                "الأمان والهوية البصرية",
                "حماية بكلمة مرور ورمز استعادة مع قفل تلقائي عند الخمول، وتخصيص شعار المطحنة وأيقونة البرنامج واسم النسخة النشطة.",
                "#E0E7FF",
                "#3730A3",
            ),
        ]
        for idx, (f_title, f_desc, bg, fg) in enumerate(features):
            card = self._make_feature_card(f_title, f_desc, bg, fg)
            grid.addWidget(card, idx // 2, idx % 2)
        lay.addLayout(grid)

        # ==================== 4. الاستفسارات وشرح معادلات التقرير ====================
        faq_box = QFrame()
        faq_box.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1.5px solid #CBD5E1; border-radius: 10px; }"
        )
        faq_lay = QVBoxLayout(faq_box)
        faq_lay.setContentsMargins(18, 14, 18, 14)
        faq_lay.setSpacing(10)

        faq_title = QLabel("استفسارات وشرح كيفية حساب مؤشرات التقرير")
        faq_title.setStyleSheet("color: #0F294A; font-size: 15px; font-weight: 800; border: none;")
        faq_desc = QLabel(
            "مرجع سريع يوضح المعادلات المعتمدة في النظام لاحتساب التكاليف، الإيرادات، الأرباح، نسب الاستخراج، وكفاءة المعدات (OEE)."
        )
        faq_desc.setWordWrap(True)
        faq_desc.setStyleSheet("color: #475569; font-size: 12px; font-weight: 600; border: none;")

        self.txt_faq_search = QLineEdit()
        self.txt_faq_search.setPlaceholderText("ابحث في المعادلات (مثال: OEE، الربح، الاستخراج، الكهرباء، التكاليف)...")
        self.txt_faq_search.setStyleSheet(
            "QLineEdit { background-color: #F8FAFC; color: #0F172A; border: 1.5px solid #64748B;"
            " border-radius: 7px; padding: 8px 12px; font-size: 13px; font-weight: 600; }"
            "QLineEdit:focus { border: 2px solid #1E3A8A; background-color: #EFF6FF; }"
        )
        self.txt_faq_search.textChanged.connect(self._filter_faq)

        faq_lay.addWidget(faq_title)
        faq_lay.addWidget(faq_desc)
        faq_lay.addWidget(self.txt_faq_search)

        for section_title, items in FORMULAS_FAQ:
            sec_card = QFrame()
            sec_card.setStyleSheet(
                "QFrame { background-color: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 8px; }"
            )
            s_lay = QVBoxLayout(sec_card)
            s_lay.setContentsMargins(12, 10, 12, 10)
            s_lay.setSpacing(6)

            lbl_sec = QLabel(section_title)
            lbl_sec.setStyleSheet(
                "background-color: #DBEAFE; color: #0F294A; font-size: 13px; font-weight: 800;"
                " padding: 6px 10px; border-radius: 6px; border: none;"
            )
            s_lay.addWidget(lbl_sec)

            searchable_parts = [section_title]
            for q_title, q_formula in items:
                item_frame = QFrame()
                item_frame.setStyleSheet(
                    "QFrame { background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 6px; }"
                )
                i_lay = QVBoxLayout(item_frame)
                i_lay.setContentsMargins(10, 7, 10, 7)
                i_lay.setSpacing(2)

                lbl_q = QLabel(f"• {q_title}")
                lbl_q.setStyleSheet("color: #1E3A8A; font-size: 12px; font-weight: 800; border: none; background: transparent;")
                lbl_a = QLabel(q_formula)
                lbl_a.setWordWrap(True)
                lbl_a.setStyleSheet("color: #0F172A; font-size: 12px; font-weight: 600; border: none; background: transparent;")
                i_lay.addWidget(lbl_q)
                i_lay.addWidget(lbl_a)
                s_lay.addWidget(item_frame)
                searchable_parts.extend([q_title, q_formula])

            self._faq_cards.append((" ".join(searchable_parts).lower(), sec_card))
            faq_lay.addWidget(sec_card)

        lay.addWidget(faq_box)

        # ==================== 5. التذييل ====================
        footer = QFrame()
        footer.setStyleSheet(
            "QFrame { background-color: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 8px; }"
        )
        f_lay = QHBoxLayout(footer)
        f_lay.setContentsMargins(14, 10, 14, 10)
        lbl_copy = QLabel(f"© جميع الحقوق محفوظة — مطاحن الراعبي | المبرمج: {self.DEVELOPER_NAME}")
        lbl_copy.setStyleSheet("color: #475569; font-weight: 700; font-size: 12px; border: none;")
        lbl_note = QLabel(f"طلب خاص لـ {self.CLIENT_NAME}")
        lbl_note.setStyleSheet("color: #64748B; font-size: 12px; border: none;")
        f_lay.addWidget(lbl_copy)
        f_lay.addStretch()
        f_lay.addWidget(lbl_note)
        lay.addWidget(footer)

        lay.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll)

    def _filter_faq(self, text: str) -> None:
        query = (text or "").strip().lower()
        for haystack, card in self._faq_cards:
            card.setVisible(not query or query in haystack)

    @staticmethod
    def _make_badge(text: str, bg: str, fg: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"background-color: {bg}; color: {fg}; font-weight: 800; "
            "font-size: 11px; padding: 4px 10px; border-radius: 6px;"
        )
        return lbl

    @staticmethod
    def _make_feature_card(title: str, desc: str, bg: str, fg: str) -> QFrame:
        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ background-color: {bg}; border: 1.5px solid {fg}; border-radius: 8px; }}"
        )
        v = QVBoxLayout(card)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(5)

        lbl_t = QLabel(title)
        lbl_t.setStyleSheet(f"color: {fg}; font-size: 14px; font-weight: 800; border: none; background: transparent;")
        lbl_d = QLabel(desc)
        lbl_d.setWordWrap(True)
        lbl_d.setStyleSheet("color: #0F172A; font-size: 12px; line-height: 1.65; border: none; background: transparent;")

        v.addWidget(lbl_t)
        v.addWidget(lbl_d)
        return card

    def _resolve_default_logo_path(self) -> Optional[Path]:
        project_root = Path(__file__).resolve().parent.parent
        candidates: List[Path] = [
            project_root / self.DEFAULT_LOGO_REL_PATH,
            Path.cwd() / self.DEFAULT_LOGO_REL_PATH,
            self.DEFAULT_LOGO_REL_PATH,
        ]
        for candidate in candidates:
            if candidate.exists() and candidate.is_file():
                return candidate
        return None

    def refresh_branding(self) -> None:
        """تحديث الشعار واسم النسخة النشطة؛ مع اعتماد assest/logo.png كشعار افتراضي."""
        label = ""
        db_logo_path = ""

        if self.db_manager and hasattr(self.db_manager, "get_app_meta"):
            meta = self.db_manager.get_app_meta() or {}
            label = str(meta.get("active_db_label") or "").strip()
            db_logo_path = str(meta.get("logo_path") or "").strip()

        self.lbl_active_db.setText(f"النسخة النشطة: {label or 'الافتراضية'}")

        chosen_path: Optional[str] = None
        source_label = "افتراضي (نص)"

        if db_logo_path and os.path.exists(db_logo_path):
            chosen_path = db_logo_path
            source_label = "الشعار: مخصص"
        else:
            default_logo = self._resolve_default_logo_path()
            if default_logo is not None:
                chosen_path = str(default_logo)
                source_label = "الشعار: assest/logo.png"

        self.lbl_logo_source.setText(source_label)
        if chosen_path:
            pix = QPixmap(chosen_path)
            if not pix.isNull():
                target_w, target_h = 126, 126
                scaled = pix.scaled(
                    target_w,
                    target_h,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                x = max(0, (scaled.width() - target_w) // 2)
                y = max(0, (scaled.height() - target_h) // 2)
                cropped = scaled.copy(x, y, target_w, target_h)
                self.logo_widget.set_logo(chosen_path)
                return

        

        
