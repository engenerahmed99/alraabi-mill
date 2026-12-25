APP_STYLESHEET = """
        QPushButton#SidebarToggleBtn {
        background-color: #173B6A;
        color: #FFFFFF;
        border: 1.5px solid #3B82F6;
        border-radius: 6px;
        font-size: 13px;
        font-weight: 800;
        padding: 4px 8px;
    }
    QPushButton#SidebarToggleBtn:hover {
        background-color: #1D4ED8;
        border-color: #93C5FD;
    }
    QFrame#CollapsedSidebarStrip {
        background-color: #0B1F3A;
        border: 1.5px solid #1E3A8A;
        border-radius: 10px;
    }

    QWidget {
        background-color: #E2E8F0;
        color: #0F172A;
        font-size: 12px;
    }
    QMainWindow {
        background-color: #E2E8F0;
        color: #0F172A;
    }
    QFrame#SidebarFrame {
        background-color: #0B1F3A;
        border: 1px solid #1E3A8A;
        border-radius: 10px;
    }
    QFrame#BrandCard {
        background-color: #102A4C;
        border: 1.5px solid #2563EB;
        border-radius: 8px;
    }
    QListWidget#Sidebar {
        background-color: transparent;
        color: #E2E8F0;
        border: none;
        padding: 4px;
        font-size: 13px;
        font-weight: 800;
        outline: none;
    }
    QListWidget#Sidebar::item {
        padding: 11px 14px;
        margin-bottom: 5px;
        border-radius: 7px;
        border-right: 3px solid transparent;
    }
    QListWidget#Sidebar::item:hover {
        background-color: #173B6A;
        color: #FFFFFF;
    }
    QListWidget#Sidebar::item:selected {
        background-color: #1D4ED8;
        color: #FFFFFF;
        border-right: 3px solid #93C5FD;
    }
    QToolBar {
        background-color: #0F294A;
        color: #FFFFFF;
        border-bottom: 2px solid #1D4ED8;
        padding: 5px 10px;
        spacing: 8px;
    }
    QToolBar QToolButton {
        background-color: #173B6A;
        color: #FFFFFF;
        font-weight: 800;
        padding: 6px 12px;
        border-radius: 6px;
        border: 1px solid #2563EB;
    }
    QToolBar QToolButton:hover {
        background-color: #1D4ED8;
        border-color: #93C5FD;
    }
    QToolBar::separator {
        background-color: #334155;
        width: 1px;
        margin: 4px 6px;
    }
    QStatusBar {
        background-color: #0B1F3A;
        color: #F8FAFC;
        border-top: 2px solid #1D4ED8;
        font-weight: 700;
        padding: 3px 8px;
    }
    QStatusBar QLabel {
        color: #F8FAFC;
        background: transparent;
        padding: 0 8px;
    }
    QTabWidget::pane {
        border: 2px solid #0F294A;
        border-radius: 6px;
        background-color: #F8FAFC;
        top: -1px;
    }
    QTabBar::tab {
        background-color: #CBD5E1;
        color: #0F172A;
        font-weight: 800;
        padding: 10px 18px;
        margin-left: 4px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        border: 1.5px solid #475569;
    }
    QTabBar::tab:selected {
        background-color: #0F294A;
        color: #FFFFFF;
        border-color: #0F294A;
    }
    QGroupBox {
        background-color: #FFFFFF;
        border: 2px solid #334155;
        border-radius: 6px;
        margin-top: 14px;
        padding: 16px 12px 12px 12px;
        font-weight: 800;
        color: #0F294A;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        subcontrol-position: top right;
        padding: 4px 12px;
        background-color: #0F294A;
        color: #FFFFFF;
        border-radius: 4px;
    }
    QLabel {
        color: #0F172A;
        font-weight: 700;
        background: transparent;
    }
    QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox {
        background-color: #FFFFFF;
        color: #0F172A;
        border: 1.5px solid #475569;
        border-radius: 4px;
        padding: 6px 8px;
        font-weight: 700;
        selection-background-color: #0F294A;
        selection-color: #FFFFFF;
    }
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDoubleSpinBox:focus {
        border: 2px solid #1D4ED8;
        background-color: #EFF6FF;
    }
    QTableWidget {
        background-color: #FFFFFF;
        alternate-background-color: #E2E8F0;
        color: #0F172A;
        gridline-color: #475569;
        border: 2px solid #0F294A;
        border-radius: 4px;
        font-size: 12px;
        font-weight: 700;
    }
    QTableWidget::item:selected {
        background-color: #0F294A;
        color: #FFFFFF;
    }
    QHeaderView::section {
        background-color: #0F294A;
        color: #FFFFFF;
        font-weight: 800;
        padding: 6px 6px;
        border: 1px solid #1E3A8A;
    }
            /* إزالة الحدود والخلفية المزعجة عن بطاقة الشعار */
    QFrame#BrandCard {
        background-color: transparent;
        border: none;
    }
    QLabel#SideLogo {
        background-color: transparent;
        border: none;
    }

    /* القائمة الجانبية بدون شريط تمرير مرئي */
    QListWidget#Sidebar {
        background-color: transparent;
        border: none;
        outline: none;
    }
    QListWidget#Sidebar QScrollBar:vertical,
    QListWidget#Sidebar QScrollBar:horizontal {
        width: 0px;
        height: 0px;
        background: transparent;
        border: none;
    }

    /* سهم الإخفاء والإظهار بدون أي حدود (مظهر أيقونة احترافية) */
    QPushButton#SidebarArrowBtn {
        background-color: transparent;
        border: none;
        color: #93C5FD;
        font-size: 20px;
        font-weight: 700;
        padding: 0px;
        margin: 0px;
    }
    QPushButton#SidebarArrowBtn:hover {
        color: #FFFFFF;
        background-color: rgba(255, 255, 255, 0.08);
        border-radius: 6px;
    }
    QPushButton#SidebarArrowBtn:pressed {
        color: #BFDBFE;
        background-color: rgba(255, 255, 255, 0.14);
    }

    /* الشريط المصغر عند الإخفاء */
    QFrame#CollapsedSidebarStrip {
        background-color: #0B1F3A;
        border: none;
        border-radius: 10px;
    }
            /* شريط القوائم العلوي - متجانس مع القائمة الجانبية وعالي التباين */
    QMenuBar {
        background-color: #0F294A;
        color: #F8FAFC;
        border-bottom: 1px solid #1E4473;
        padding: 3px 6px;
        font-size: 13px;
        font-weight: 700;
    }
    QMenuBar::item {
        background-color: transparent;
        color: #F8FAFC;
        padding: 6px 14px;
        border-radius: 5px;
    }
    QMenuBar::item:selected {
        background-color: #1D4ED8;
        color: #FFFFFF;
    }
    QMenuBar::item:pressed {
        background-color: #1E40AF;
        color: #FFFFFF;
    }

    /* القوائم المنسدلة المنبثقة من شريط القوائم */
    QMenu {
        background-color: #0F294A;
        color: #F8FAFC;
        border: 1px solid #2B558A;
        border-radius: 6px;
        padding: 4px;
        font-size: 13px;
        font-weight: 600;
    }
    QMenu::item {
        padding: 7px 24px 7px 14px;
        border-radius: 4px;
    }
    QMenu::item:selected {
        background-color: #1D4ED8;
        color: #FFFFFF;
    }
    QMenu::separator {
        height: 1px;
        background-color: #1E4473;
        margin: 4px 8px;
    }

    /* شريط الأدوات السريع - درجة أفتح قليلاً من شريط القوائم لانسجام بصري ممتاز */
    QToolBar {
        background-color: #13345D;
        border: none;
        border-bottom: 2px solid #1E4B82;
        spacing: 6px;
        padding: 4px 8px;
    }
    QToolBar QToolButton {
        background-color: transparent;
        color: #E2E8F0;
        border: 1px solid transparent;
        border-radius: 5px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 700;
    }
    QToolBar QToolButton:hover {
        background-color: #1D4ED8;
        color: #FFFFFF;
        border-color: #60A5FA;
    }
    QToolBar QToolButton:pressed {
        background-color: #1E40AF;
        color: #FFFFFF;
    }
    QToolBar::separator {
        width: 1px;
        background-color: #2B558A;
        margin: 4px 6px;
    }


"""
