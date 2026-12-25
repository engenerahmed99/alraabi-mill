from dataclasses import dataclass
from typing import Dict, List, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

try:
    from .styles import APP_STYLESHEET
except ImportError:
    APP_STYLESHEET = ""


@dataclass(frozen=True)
class HelpItem:
    category: str
    question: str
    summary: str
    steps: List[str]
    tips: List[str]
    warning: str = ""


HELP_ITEMS: List[HelpItem] = [
    HelpItem(
        category="النسخ والاستعادة",
        question="كيف أنسخ قاعدة البيانات احتياطياً؟",
        summary="يمكنك أخذ نسخة مرجعية داخل النظام أو تصدير ملف SQLite (<code>.db</code>) إلى مجلد خارجي أو فلاش ميموري.",
        steps=[
            "افتح تبويب <b>النسخ الاحتياطي</b>.",
            "اكتب اسماً وصفياً للنسخة المرجعية في خانة الاسم (اختياري).",
            "اضغط <b>حفظ نسخة مرجعية</b> لحفظها داخل سجل النظام، أو اضغط <b>تصدير إلى مجلد خارجي...</b> لحفظها في مسار تختاره بنفسك.",
        ],
        tips=[
            "النظام يفحص التطابق تلقائياً لتجنب إضافة نسخ مكررة إذا لم تتغير البيانات.",
            "يُفضّل تصدير نسخة خارجية في نهاية كل أسبوع أو قبل التحديثات الكبيرة.",
        ],
    ),
    HelpItem(
        category="النسخ والاستعادة",
        question=" كيف أستعيد قاعدة البيانات وكيف أحمي البيانات من الفقد؟",
        summary="تتيح الاستعادة إرجاع النظام إلى نسخة سابقة أو ملف خارجي مع إنشاء نسخة أمان تلقائية قبل التنفيذ.",
        steps=[
            "في تبويب <b>النسخ الاحتياطي</b>، اختر النسخة المطلوبة من الجدول أو اضغط <b>استعادة من ملف...</b> لاختيار ملف <code>.db</code>.",
            "انقر نقراً مزدوجاً أو اضغط <b>معاينة</b> للتحقق من عدد الفترات والكميات في وضع القراءة فقط.",
            "اضغط <b>استعادة إلى الأصلية</b> وأكد العملية.",
        ],
        tips=[
            "بعد الاستعادة يتم تحديث واجهات النظام تلقائياً عبر إشارة <code>data_restored</code>.",
        ],
        warning="سيتم استبدال القاعدة النشطة بالنسخة المختارة؛ تأكد من مراجعة المعاينة أولاً، علماً أن النظام يحتفظ بنسخة أمان (pre_restore) عند تغيّر البيانات.",
    ),
    HelpItem(
        category="النسخ والاستعادة",
        question="كيف أنظف النسخ المكررة والتلقائية؟",
        summary="يمكنك تقليل استهلاك المساحة عبر إزالة النسخ المتطابقة أو القديمة من الأنواع التلقائية.",
        steps=[
            "افتح تبويب <b>النسخ الاحتياطي</b> واستخدم قائمة التصفية لعرض (مرجعية / أمان / يومية).",
            "اضغط <b>حذف المكرر الآن</b> لإزالة النسخ الداخلية المتطابقة فوراً.",
            "اضغط <b>تنظيف التكرار والتلقائيات</b> لتطبيق سياسة الاحتفاظ بالنسخ التلقائية.",
        ],
        tips=[
            "لحذف نسخة بعينها مع ملفها من القرص، حددها ثم اضغط <b>حذف النسخة والملف</b>.",
        ],
    ),
    HelpItem(
        category="تسجيل الفترات",
        question="كيف أسجل فترة تشغيلية جديدة؟",
        summary="يتم إدخال بيانات الوردية أو الفترة ثم حساب ساعات التشغيل الفعلية وإجماليات الدقيق والمخرجات تلقائياً.",
        steps=[
            "انتقل إلى تبويب <b>تسجيل الفترات</b> وتأكد من أن الوضع الحالي هو <b>تسجيل فترة جديدة</b>.",
            "حدد التاريخ، اسم الفترة، ونوع القمح أو الخلطة.",
            "أدخل الساعات المخططة وساعات التوقف (يُحسب التشغيل الفعلي تلقائياً)، ثم القمح الخام، المياه، والكهرباء.",
            "أدخل كميات أصناف الدقيق النشطة وباقي المخرجات والمصروفات المباشرة، ثم اضغط <b>حفظ الفترة الجديدة</b>.",
        ],
        tips=[
            "إذا أردت تفريغ الحقول والبدء من جديد في أي لحظة، اضغط <b>فترة جديدة / تفريغ الحقول</b>.",
        ],
    ),
    HelpItem(
        category="تسجيل الفترات",
        question="كيف أعدّل فترة محفوظة أو أحذف فترات؟",
        summary="يمكن تحميل أي فترة من سجل الفترات المحفوظة لتعديلها، أو تحديد فترة/عدة فترات لحذفها.",
        steps=[
            "في جدول <b>سجل الفترات المحفوظة</b>، انقر نقراً مزدوجاً على الفترة أو حددها واضغط <b>تحميل الفترة المحددة للتعديل</b>.",
            "عدّل القيم المطلوبة ثم اضغط <b>حفظ التعديلات على الفترة</b>.",
            "للحذف: حدد صفاً أو أكثر واضغط <b>حذف الفترات المحددة</b> (أو <b>حذف الكل</b> لإعادة الترقيم).",
        ],
        tips=[
            "يتتبع التبويب التعديلات غير المحفوظة (<code>dirty_changed</code>) لتنبيهك قبل مغادرة السجل.",
        ],
        warning="حذف الفترات نهائي ولا يمكن التراجع عنه إلا عبر استعادة نسخة احتياطية.",
    ),
    HelpItem(
        category="تسجيل الفترات",
        question="كيف تعمل وحدات القياس (طن / كيس / كجم) داخل التسجيل؟",
        summary="التخزين الداخلي في قاعدة البيانات يتم بالطن، بينما تتغير حقول الإدخال والعرض حسب الوحدة المختارة.",
        steps=[
            "اذهب إلى تبويب <b>الإعدادات</b> واختر وحدة العرض والإدخال (طن / كيس / كجم).",
            "راجع أوزان الأكياس المعتمدة للدقيق والسميد والنخالة واحفظ الإعدادات.",
            "عد إلى تبويب التسجيل؛ ستتحدث العناوين والجدول تلقائياً.",
        ],
        tips=[
            "عند اختيار (كيس)، يعتمد التحويل على وزن الكيس المحدد لكل صنف أو إعداد.",
        ],
    ),
    HelpItem(
        category="الأصناف والأسعار",
        question="كيف أضيف صنف دقيق جديد أو أعدّل سعره ووزن كيسه؟",
        summary="أصناف الدقيق ديناميكية وتنعكس مباشرة في شاشة تسجيل الفترات والتقارير.",
        steps=[
            "افتح تبويب <b>أصناف الدقيق</b> (أو من الإدارة).",
            "أدخل اسم الصنف؛ سيُولد الرمز تلقائياً مع إمكانية تعديله يدوياً أو الضغط على <b>توليد رمز</b>.",
            "حدد نسبة الاستخراج، السعر بالطن، وزن الكيس، وحالة التفعيل (نشط / موقوف)، ثم اضغط <b>حفظ الصنف</b>.",
        ],
        tips=[
            "لتعديل صنف قائم، انقر عليه نقراً مزدوجاً في الجدول ثم احفظ التغييرات.",
        ],
    ),
    HelpItem(
        category="التقارير والرسوم",
        question="كيف أستخرج تقريراً وأبحث داخل الفترات؟",
        summary="يمكن استعراض تقارير يومية أو مخصصة أو شهرية أو سنوية وتصديرها إلى Excel مع الرسم البياني.",
        steps=[
            "افتح تبويب <b>التقارير</b> واختر نوع التقرير والتاريخ أو النطاق الزمني.",
            "راجع بطاقات الملخص في <b>الملخص والفترة</b>، ثم انتقل إلى <b>الرسوم البيانية</b> أو <b>تفاصيل الفترات</b>.",
            "استخدم خانة البحث لتصفية الفترات، ثم اضغط <b>تصدير إلى Excel</b> أو <b>تصدير الفترات الظاهرة فقط</b>.",
        ],
        tips=[
            "النقر المزدوج على عمود في الرسم البياني يعرض تفاصيل الفترة الكاملة، والنقر المزدوج على صف في الجدول يطلب فتح اليوم للتعديل.",
            "تُحفظ ملفات التصدير في <b>التقارير المستخرجة</b> لفتحها أو فتح مجلدها بضغطة واحدة.",
        ],
    ),
    HelpItem(
        category="الإعدادات والمظهر",
        question="كيف أغيّر الشعار والأيقونة واسم النسخة النشطة؟",
        summary="تخصيص الهوية البصرية للبرنامج يتم من تبويب المظهر وينعكس على الواجهة والتقارير المصدرة.",
        steps=[
            "افتح تبويب <b>المظهر والهوية</b>.",
            "عدّل اسم النسخة النشطة واضغط <b>حفظ اسم النسخة</b>.",
            "اختر شعار المطحنة وأيقونة التطبيق (أو أزل أي منهما)، وسيُبث التحديث فوراً عبر <code>branding_updated</code>.",
        ],
        tips=[
            "استخدم صوراً واضحة بخلفية متناسقة لضمان ظهور جيد في معاينة الشعار وملفات Excel.",
        ],
    ),
    HelpItem(
        category="الإعدادات والمظهر",
        question="كيف أضبط التكاليف الثابتة والقفل التلقائي عند الخمول؟",
        summary="تُستخدم هذه القيم في احتساب التكاليف والهوامش التشغيلية وحماية الجلسة.",
        steps=[
            "افتح تبويب <b>الإعدادات</b>.",
            "اضبط مدة القفل التلقائي عند الخمول (بالدقائق)، الطاقة الاسمية، تعرفة الكهرباء، تكلفة الماء، وأسعار البيع.",
            "أدخل الرواتب والصيانة والإهلاك والمصاريف الإدارية الشهرية، ثم اضغط <b>حفظ الإعدادات التشغيلية</b>.",
        ],
        tips=[
            "تعيين القفل التلقائي على 0 (إن كان مسموحاً في بيئتك) يقلل المقاطعات أثناء الإدخال المستمر.",
        ],
    ),
    HelpItem(
        category="الأمان والحسابات",
        question="كيف أغيّر كلمة المرور ورمز الاستعادة؟",
        summary="إدارة بيانات الدخول تتم عبر نافذة تغيير كلمة المرور المدمجة في تبويب الأمان.",
        steps=[
            "افتح تبويب <b>الأمان</b>.",
            "اضغط <b>تغيير كلمة المرور ورمز الاستعادة</b>.",
            "أدخل البيانات المطلوبة واحفظ التغييرات.",
        ],
        tips=[
            "احتفظ برمز الاستعادة في مكان آمن خارج الجهاز لتفادي تعطل الدخول.",
        ],
    ),
]


class HelpTab(QWidget):
    """تبويب المساعدة التفاعلي على هيئة أسئلة وشروحات شاملة منسقة."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        if APP_STYLESHEET:
            self.setStyleSheet(APP_STYLESHEET)
        self._filtered_items: List[HelpItem] = list(HELP_ITEMS)
        self._build_ui()
        self._populate_categories()
        self._apply_filters()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # شريط العنوان والبحث
        header = QFrame()
        header.setStyleSheet(
            "QFrame { background-color: #0F294A; border-radius: 8px; padding: 12px; }"
        )
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(14, 10, 14, 10)

        title_box = QVBoxLayout()
        lbl_title = QLabel("مركز المساعدة ودليل الاستخدام — نظام مطاحن الراعبي")
        lbl_title.setStyleSheet("color: #FFFFFF; font-size: 18px; font-weight: 800; background: transparent;")
        lbl_sub = QLabel("اختر سؤالاً من القائمة لعرض الشرح التفصيلي، الخطوات العملية، والتنبيهات.")
        lbl_sub.setStyleSheet("color: #DBEAFE; font-size: 12px; background: transparent;")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)

        self.lbl_count = QLabel(f"{len(HELP_ITEMS)} سؤال")
        self.lbl_count.setStyleSheet(
            "background-color: #1E3A8A; color: #FFFFFF; font-weight: 800; "
            "padding: 6px 12px; border-radius: 6px; font-size: 12px;"
        )

        h_lay.addLayout(title_box, stretch=1)
        h_lay.addWidget(self.lbl_count)
        root.addWidget(header)

        # شريط الفلترة والبحث
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(8)

        self.cmb_category = QComboBox()
        self.cmb_category.setMinimumWidth(190)
        self.cmb_category.setStyleSheet(
            "QComboBox { background-color: #FFFFFF; color: #0F172A; border: 1.5px solid #64748B; "
            "border-radius: 6px; padding: 7px 10px; font-weight: 700; }"
        )
        self.cmb_category.currentIndexChanged.connect(lambda _i: self._apply_filters())

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("ابحث عن سؤال أو إجراء (مثال: نسخ، استعادة، فترة، صنف، Excel)...")
        self.txt_search.setClearButtonEnabled(True)
        self.txt_search.setStyleSheet(
            "QLineEdit { background-color: #FFFFFF; color: #0F172A; border: 1.5px solid #64748B; "
            "border-radius: 6px; padding: 7px 12px; font-weight: 600; }"
            "QLineEdit:focus { border: 2px solid #1E3A8A; background-color: #EFF6FF; }"
        )
        self.txt_search.textChanged.connect(lambda _t: self._apply_filters())

        btn_reset = QPushButton("إظهار الكل")
        btn_reset.setStyleSheet(
            "QPushButton { background-color: #334155; color: #FFFFFF; font-weight: 700; "
            "padding: 7px 14px; border-radius: 6px; }"
            "QPushButton:hover { background-color: #475569; }"
        )
        btn_reset.clicked.connect(self._reset_filters)

        filter_bar.addWidget(QLabel("القسم:"))
        filter_bar.addWidget(self.cmb_category)
        filter_bar.addWidget(self.txt_search, stretch=1)
        filter_bar.addWidget(btn_reset)
        root.addLayout(filter_bar)

        # تقسيم الشاشة: قائمة الأسئلة + لوحة الشرح الشامل
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        left_panel = QFrame()
        left_panel.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1.5px solid #CBD5E1; border-radius: 8px; }"
        )
        left_lay = QVBoxLayout(left_panel)
        left_lay.setContentsMargins(8, 8, 8, 8)
        left_lay.setSpacing(6)

        lbl_list = QLabel("الأسئلة الشائعة والتعليمية")
        lbl_list.setStyleSheet("color: #0F294A; font-weight: 800; font-size: 13px; padding: 2px 4px;")
        left_lay.addWidget(lbl_list)

        self.lst_questions = QListWidget()
        self.lst_questions.setAlternatingRowColors(True)
        self.lst_questions.setWordWrap(True)
        self.lst_questions.setStyleSheet(
            "QListWidget { border: 1px solid #CBD5E1; border-radius: 6px; background-color: #F8FAFC; font-size: 12.5px; }"
            "QListWidget::item { padding: 10px 12px; border-bottom: 1px solid #E2E8F0; color: #0F172A; font-weight: 700; }"
            "QListWidget::item:selected { background-color: #0F294A; color: #FFFFFF; border-radius: 4px; }"
            "QListWidget::item:hover:!selected { background-color: #EFF6FF; }"
        )
        self.lst_questions.currentRowChanged.connect(self._on_question_selected)
        left_lay.addWidget(self.lst_questions)

        right_panel = QFrame()
        right_panel.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1.5px solid #CBD5E1; border-radius: 8px; }"
        )
        right_lay = QVBoxLayout(right_panel)
        right_lay.setContentsMargins(10, 10, 10, 10)

        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        self.browser.setStyleSheet(
            "QTextBrowser { background-color: #FFFFFF; border: none; padding: 6px; font-size: 13px; color: #0F172A; }"
        )
        right_lay.addWidget(self.browser)

        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([380, 720])
        root.addWidget(splitter, stretch=1)

    def _populate_categories(self) -> None:
        categories = ["الكل"] + sorted({item.category for item in HELP_ITEMS})
        self.cmb_category.blockSignals(True)
        self.cmb_category.clear()
        for cat in categories:
            self.cmb_category.addItem(cat)
        self.cmb_category.blockSignals(False)

    def _reset_filters(self) -> None:
        self.cmb_category.setCurrentIndex(0)
        self.txt_search.clear()
        self._apply_filters()

    def _apply_filters(self) -> None:
        cat = self.cmb_category.currentText().strip()
        query = self.txt_search.text().strip().lower()

        items: List[HelpItem] = []
        for item in HELP_ITEMS:
            if cat and cat != "الكل" and item.category != cat:
                continue
            if query:
                haystack = " ".join(
                    [item.category, item.question, item.summary, *item.steps, *item.tips, item.warning]
                ).lower()
                if query not in haystack:
                    continue
            items.append(item)

        self._filtered_items = items
        self.lbl_count.setText(f"{len(items)} سؤال")

        self.lst_questions.blockSignals(True)
        self.lst_questions.clear()
        for idx, item in enumerate(items, start=1):
            row_item = QListWidgetItem(f"{idx}. {item.question}\n[{item.category}]")
            row_item.setData(Qt.ItemDataRole.UserRole, item)
            self.lst_questions.addItem(row_item)
        self.lst_questions.blockSignals(False)

        if items:
            self.lst_questions.setCurrentRow(0)
            self._render_item(items[0])
        else:
            self.browser.setHtml(self._render_empty_state())

    def _on_question_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._filtered_items):
            return
        self._render_item(self._filtered_items[row])

    def _render_empty_state(self) -> str:
        return """
        <div dir="rtl" style="font-family: 'Segoe UI', Tahoma, Arial, sans-serif; padding: 24px; text-align: center;">
            <div style="background:#EFF6FF; border:1.5px solid #93C5FD; border-radius:10px; padding:24px;">
                <h3 style="color:#0F294A; margin:0 0 8px 0;">لا توجد نتائج مطابقة</h3>
                <p style="color:#334155; margin:0;">جرّب كلمة بحث أخرى أو اضغط <b>إظهار الكل</b> لاستعراض جميع الأسئلة.</p>
            </div>
        </div>
        """

    def _render_item(self, item: HelpItem) -> None:
        steps_html = "".join(
            f"<li style='margin-bottom:8px; line-height:1.8;'>{step}</li>" for step in item.steps
        )
        tips_html = ""
        if item.tips:
            tips_li = "".join(f"<li style='margin-bottom:6px;'>{tip}</li>" for tip in item.tips)
            tips_html = f"""
            <div style="background:#F0FDF4; border-right:4px solid #15803D; border-radius:6px; padding:12px 16px; margin-top:14px;">
                <div style="color:#14532D; font-weight:800; margin-bottom:6px;">💡 نصائح عملية</div>
                <ul style="margin:0; padding-right:18px; color:#14532D;">{tips_li}</ul>
            </div>
            """

        warning_html = ""
        if item.warning:
            warning_html = f"""
            <div style="background:#FEF2F2; border-right:4px solid #B91C1C; border-radius:6px; padding:12px 16px; margin-top:14px;">
                <div style="color:#991B1B; font-weight:800; margin-bottom:4px;">⚠️ تنبيه مهم</div>
                <div style="color:#7F1D1D; line-height:1.7;">{item.warning}</div>
            </div>
            """

        html = f"""
        <div dir="rtl" style="font-family: 'Segoe UI', Tahoma, Arial, sans-serif; padding: 6px 10px;">
            <div style="margin-bottom:10px;">
                <span style="display:inline-block; background:#DBEAFE; color:#0F294A; font-weight:800;
                             padding:4px 12px; border-radius:999px; font-size:12px;">
                    {item.category}
                </span>
            </div>
            <h2 style="color:#0F294A; margin:0 0 12px 0; font-size:20px; line-height:1.4;">
                {item.question}
            </h2>
            <div style="background:#F8FAFC; border:1px solid #CBD5E1; border-radius:8px; padding:14px 16px; margin-bottom:16px;">
                <div style="color:#1E3A8A; font-weight:800; margin-bottom:4px;">ملخص الإجابة</div>
                <div style="color:#0F172A; line-height:1.8;">{item.summary}</div>
            </div>
            <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:8px; padding:14px 18px;">
                <div style="color:#0F294A; font-weight:800; font-size:14px; margin-bottom:8px;">الخطوات التفصيلية</div>
                <ol style="margin:0; padding-right:20px; color:#0F172A;">{steps_html}</ol>
            </div>
            {tips_html}
            {warning_html}
        </div>
        """
        self.browser.setHtml(html)
