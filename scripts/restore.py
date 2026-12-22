"""استعادة نسخة احتياطية. أغلق التطبيق أولًا.
الاستخدام: python scripts/restore.py            (يعرض النسخ)
           python scripts/restore.py اسم_النسخة"""
import socket
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
from backend import db
from backend.run import PORT


def main():
    files = sorted(db.BACKUPS.glob("clinic-*.db"))
    if len(sys.argv) < 2:
        print("\n".join(f.name for f in files) or "لا توجد نسخ احتياطية.")
        return
    src = db.BACKUPS / Path(sys.argv[1]).name
    if not src.exists():
        sys.exit("النسخة غير موجودة.")
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit("أغلق التطبيق أولًا ثم أعد المحاولة.")
    a = sqlite3.connect(src)
    if a.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        sys.exit("النسخة تالفة. اختر نسخة أخرى.")
    if db.DB.exists():
        print("حُفظت البيانات الحالية في:", db.backup("before-restore").name)
    db.DB.parent.mkdir(parents=True, exist_ok=True)
    b = sqlite3.connect(db.DB)
    a.backup(b)
    b.close()
    a.close()
    print("تمت الاستعادة من:", src.name)


if __name__ == "__main__":
    main()
