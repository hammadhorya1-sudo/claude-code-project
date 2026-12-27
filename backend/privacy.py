"""حجب أسماء المرضى وأرقامهم قبل إرسال أي نص إلى Gemini، وإعادتها محليًا في الرد."""
import re

from . import db
from .kb import norm

# كلمات تأتي بعد «احجز لـ» وليست أسماء
NOT_NAMES = set(norm("""بكرة بكره بكرا اليوم غدا غدًا يوم بعد قبل الساعة ساعة موعد مريض مريضة مريضه واحد وحدة السبت الاحد الاثنين
الثلاثاء الاربعاء الخميس الجمعة الاسبوع اسبوع الشهر شهر الظهر العصر المسا مساء تنظيف علاج حشوة تركيب عصب زيركون بورسلان الي النا
جديد قديم عندي عنده عندها بدي بده بدها رقم رقمه رقمها تلفون تلفونه هاتف هاتفه جوال اول اخر هذا هاي كل من في على مع عشان الدكتور دكتور اسنان الاسنان""").split())
CUE = re.compile(r"(?:احجز(?:ي|لي|يلي)?(?:\s+موعد)?\s+ل|موعد\s+ل|باسم\s+|اسمه\s+|اسمها\s+|للمريضة?\s+|مريضة?\s+اسمه?ا?\s+)"
                 r"(?!ل)([\u0621-\u064A]{2,}(?:\s+[\u0621-\u064A]{2,}){0,2})")
PHONE = re.compile(r"\+?[\d\u0660-\u0669](?:[\s\-]?[\d\u0660-\u0669]){6,14}")
TOKEN = re.compile(r"(PATIENT|PHONE)_(\d+)")


class Mask:
    def __init__(self):
        self.values, self.ids = {}, {}
        self.clinic = db.get("clinic")["phone"]
        names = {r["name"] for r in db.rows("SELECT DISTINCT name FROM patients")}
        parts = {w for n in names for w in n.split() if len(w) >= 3 and norm(w) not in NOT_NAMES}
        self.known = sorted(names | parts, key=len, reverse=True)
        self.pattern = re.compile(r"(?<![\u0621-\u064Aa-zA-Z])([ولب]{0,2})(" + "|".join(map(re.escape, self.known)) +
                                  r")(?![\u0621-\u064Aa-zA-Z])") if self.known else None

    def token(self, kind, value):
        k = (kind, value)
        if k not in self.ids:
            self.ids[k] = f"{kind}_{sum(i[0] == kind for i in self.ids) + 1}"
            self.values[self.ids[k]] = value
        return self.ids[k]

    def hide(self, text):
        def phone(m):
            digits = re.sub(r"\D", "", norm(m[0]))
            # التواريخ مثل 2026-12-24 ليست أرقام هواتف
            if digits == self.clinic or re.fullmatch(r"\d{4}-\d{2}-\d{2}(\s\d{1,2})?", norm(m[0])):
                return m[0]
            return self.token("PHONE", m[0])

        def cue(m):
            keep = []
            for w in m[1].split():
                if norm(w) in NOT_NAMES or re.match(r"(ال|لل|ب|ع)", w) and norm(w)[2:] and norm(w).startswith(("الساع", "بكر", "عال")):
                    break
                keep.append(w)
            name = " ".join(keep)
            return m[0].replace(name, " " + self.token("PATIENT", name), 1) if name else m[0]

        text = PHONE.sub(phone, text)
        if self.pattern:
            text = self.pattern.sub(lambda m: (m[1] + " " if m[1] else "") + self.token("PATIENT", m[2]), text)
        return CUE.sub(cue, text)

    def show(self, text):
        return TOKEN.sub(lambda m: self.values.get(m[0], m[0]), text)
