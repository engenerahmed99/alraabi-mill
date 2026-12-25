from .tab_about import AboutTab
from .tab_appearance import AppearanceTab
from .tab_backups import BackupsTab
from .tab_grades import GradesTab
from .tab_help import HelpTab
from .tab_reports import ReportsTab
from .tab_security import SecurityTab
from .tab_settings import SettingsTab

try:
    from .tab_daily_entry import DailyEntryTab
except ImportError:
    DailyEntryTab = None

__all__ = [
    "AboutTab",
    "AppearanceTab",
    "BackupsTab",
    "DailyEntryTab",
    "GradesTab",
    "HelpTab",
    "ReportsTab",
    "SecurityTab",
    "SettingsTab",
]
