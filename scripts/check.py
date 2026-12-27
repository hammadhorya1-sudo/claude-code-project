"""فحص الجهاز فقط: لا يثبت ولا يغيّر أي شيء."""
import platform
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from backend.run import browser

free = shutil.disk_usage(ROOT).free / 1e9
checks = [
    ("النظام", platform.platform(), True, ""),
    ("بايثون", platform.python_version(), sys.version_info >= (3, 11), "ثبّت Python 3.12 أو أحدث من python.org"),
    ("المتصفح", browser() or "غير موجود", bool(browser()), "ثبّت Google Chrome أو استخدم المتصفح الافتراضي"),
    ("المساحة المتاحة", f"{free:.1f} GB", free > 1, "وفّر 1 جيجابايت على الأقل"),
]
for name, value, ok, fix in checks:
    print(("✓ " if ok else "✗ ") + f"{name}: {value}" + ("" if ok else f"  ←  {fix}"))
print("\nعند أول تشغيل سيتم تنزيل: مكونات بايثون المذكورة في requirements.txt داخل مجلد التطبيق (.venv) فقط.")
