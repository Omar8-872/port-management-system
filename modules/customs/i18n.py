"""Language support for the Customs module: English (default) and Arabic (right-to-left).

tr("text")               -> translated text (exact match, or a pattern such as "Container {id} already exists")
tr("Value {v}", v=10)    -> translated template filled with the given values
tr_detail(audit_text)    -> best-effort translation of audit-log detail lines
The chosen language is remembered in a small text file (see load / save).
"""
import re

LANG = "en"
LANGS = ("en", "ar")


def set_lang(lang):
    global LANG
    LANG = lang if lang in LANGS else "en"


def get_lang():
    return LANG


def is_rtl():
    return LANG == "ar"


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            set_lang(f.read().strip())
    except OSError:
        pass


def save(path):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(LANG)
    except OSError:
        pass


AR = {
    # ---- general / login
    "PortCargo": "بورت كارجو",
    "PortCargo - Customs Module": "بورت كارجو - وحدة الجمارك",
    "Port & container management\nCustoms clearance module": "إدارة الميناء والحاويات\nوحدة التخليص الجمركي",
    "Welcome back": "أهلاً بعودتك",
    "Sign in to the Customs module": "سجّل الدخول إلى وحدة الجمارك",
    "Username": "اسم المستخدم",
    "Password": "كلمة السر",
    "Sign in": "تسجيل الدخول",
    "Demo: officer/officer123 · manager/manager123": "حسابات تجريبية: officer/officer123 · manager/manager123",
    "Sign out": "تسجيل الخروج",
    "Customs": "الجمارك",
    "EGP": "ج.م",
    "OK": "مطابق",
    "MISMATCH": "غير مطابق",
    # ---- roles / statuses
    "manager": "مدير", "officer": "ضابط",
    "all": "الكل", "pending": "قيد الانتظار", "cleared": "تم الإفراج", "hold": "معلّقة", "rejected": "مرفوضة",
    # ---- tabs
    "Dashboard": "لوحة المؤشرات", "Containers": "الحاويات", "Inspection": "الفحص",
    "Audit log": "سجل العمليات", "Settings": "الإعدادات",
    # ---- dashboard
    "Cleared": "تم الإفراج", "On hold": "معلّقة", "Rejected": "مرفوضة", "Invoice revenue": "إيرادات الفواتير",
    "Containers by status": "الحاويات حسب الحالة", "Invoice totals (EGP)": "إجماليات الفواتير (ج.م)",
    "Storage alerts": "تنبيهات التخزين", "Refresh": "تحديث", "No data yet": "لا توجد بيانات بعد",
    "No containers over the storage limit.": "لا توجد حاويات تجاوزت حد التخزين.",
    "Over the storage limit ({n} days): ": "تجاوزت حد التخزين ({n} يوم): ",
    # ---- containers
    "Inspect selected": "فحص المحدد", "Export CSV": "تصدير CSV", "Edit": "تعديل", "+ Add container": "+ إضافة حاوية",
    "ID": "الرقم", "Vessel": "السفينة", "Type": "النوع", "Category": "الفئة", "Value": "القيمة",
    "Days": "الأيام", "Status": "الحالة",
    "Select a container first.": "اختر حاوية أولاً.", "Export": "تصدير", "{n} rows exported.": "تم تصدير {n} صف.",
    "Edit container": "تعديل حاوية", "Add container": "إضافة حاوية", "Container ID": "رقم الحاوية",
    "Goods value (EGP)": "قيمة البضاعة (ج.م)", "Declared weight (kg)": "الوزن المُعلن (كجم)",
    "Actual weight (kg)": "الوزن الفعلي (كجم)", "Days in port": "أيام التخزين في الميناء", "Save": "حفظ",
    "normal": "عادية", "reefer": "مبرّدة", "hazard": "خطرة",
    "electronics": "إلكترونيات", "food": "أغذية", "clothes": "ملابس", "chemicals": "كيماويات", "machinery": "ماكينات",
    # ---- inspection / invoice
    "Documents match": "المستندات مطابقة", "Seal intact": "الختم سليم",
    "Hazard labels present (hazard containers)": "ملصقات الخطورة موجودة (للحاويات الخطرة)",
    "Prohibited goods found": "تم العثور على بضائع ممنوعة", "Record inspection result": "تسجيل نتيجة الفحص",
    "Fees & invoice": "الرسوم والفاتورة", "Item": "البند", "Amount": "المبلغ", "Issue invoice": "إصدار الفاتورة",
    "Open printable invoice (save as PDF from browser)": "فتح الفاتورة للطباعة (احفظها PDF من المتصفح)",
    "Customs duty ({p})": "الرسوم الجمركية ({p})", "Customs duty": "الرسوم الجمركية",
    "Inspection fee": "رسوم الفحص", "Storage": "التخزين", "VAT ({p})": "ضريبة القيمة المضافة ({p})",
    "VAT": "ضريبة القيمة المضافة", "TOTAL": "الإجمالي", "Total (EGP)": "الإجمالي (ج.م)",
    "Value {v} · {d} days in port": "القيمة {v} · {d} يوم في الميناء",
    "Weight {d} declared / {a} actual kg": "الوزن {d} مُعلن / {a} فعلي كجم",
    # ---- invoice page
    "Customs Invoice": "فاتورة جمركية", "issued by {x}": "أصدرها {x}", "Container:": "الحاوية:",
    # ---- audit log
    "Time": "الوقت", "User": "المستخدم", "Action": "الإجراء", "Details": "التفاصيل",
    "LOGIN": "تسجيل دخول", "LOGIN_FAILED": "فشل تسجيل الدخول", "LOGOUT": "تسجيل خروج", "DENIED": "محاولة ممنوعة",
    "ADD_CONTAINER": "إضافة حاوية", "EDIT_CONTAINER": "تعديل حاوية", "INSPECT": "فحص", "INVOICE": "فاتورة",
    "EXPORT": "تصدير", "SETTINGS": "إعدادات",
    # ---- settings
    "Duty {k} %": "رسوم جمركية {k} %", "Inspection {k} EGP": "فحص {k} ج.م",
    "Free storage days": "أيام التخزين المجانية", "Storage fee / day": "رسم التخزين لكل يوم",
    "VAT %": "الضريبة %", "Weight tolerance %": "نسبة السماح في الوزن %",
    "Storage alert after (days)": "تنبيه التخزين بعد (أيام)", "Save settings": "حفظ الإعدادات",
    "Please enter numbers only.": "من فضلك أدخل أرقاماً فقط.", "Saved.": "تم الحفظ.",
    # ---- inspection reasons (also stored in the database in English)
    "Prohibited goods": "بضائع ممنوعة", "Documents do not match": "المستندات غير مطابقة",
    "Seal is broken": "الختم مكسور", "Weight difference over tolerance": "فرق الوزن أكبر من المسموح",
    "Hazard labels missing": "ملصقات الخطورة ناقصة",
    # ---- error messages
    "Invalid data": "بيانات غير صالحة",
    "No invoice for a shipment that is not cleared": "لا يمكن إصدار فاتورة لشحنة لم يتم الإفراج عنها",
    "Wrong username or password": "اسم المستخدم أو كلمة السر غير صحيحة",
    "Your role ({role}) cannot do this action": "صلاحية دورك ({role}) لا تسمح بهذا الإجراء",
    "Please fill every field with valid numbers": "من فضلك املأ كل الحقول بأرقام صحيحة",
    "Container ID and vessel are required": "رقم الحاوية واسم السفينة مطلوبان",
    "Unknown container type or category": "نوع الحاوية أو الفئة غير معروف",
    "Value, weights and days must be positive": "القيمة والأوزان والأيام يجب أن تكون موجبة",
    "Container {id} already exists": "الحاوية {id} موجودة بالفعل",
    "Current password is wrong": "كلمة السر الحالية غير صحيحة",
    "This account cannot change its password": "هذا الحساب لا يمكنه تغيير كلمة السر",
    "Password must be at least {n} characters": "كلمة السر يجب ألا تقل عن {n} أحرف",
    "Enter a user name and a valid role": "أدخل اسم مستخدم ودورًا صحيحًا",
    "User {name} already exists": "المستخدم {name} موجود بالفعل",
    "You cannot delete your own account": "لا يمكنك حذف حسابك الحالي",
    "User not found": "المستخدم غير موجود",
    "Invoice PDF": "فاتورة PDF",
    "PDF export needs the reportlab package (pip install reportlab)": "تصدير PDF يحتاج حزمة reportlab (pip install reportlab)",
    "Container not found": "الحاوية غير موجودة",
    "The port database is not connected": "قاعدة بيانات الميناء غير متصلة",
    "Port container {id} is already linked to {other}": "حاوية الميناء {id} مرتبطة بالفعل بالحاوية {other}",
    "This container is not linked": "هذه الحاوية غير مرتبطة بحاوية ميناء",
    "Port container {id} was not found": "حاوية الميناء {id} غير موجودة",
    "Port container {id} is still at sea; it must dock before customs can decide": "حاوية الميناء {id} ما زالت في البحر ويجب أن ترسو قبل قرار الجمارك",
    "Port container {id} is still at sea": "حاوية الميناء {id} ما زالت في البحر",
    "Port container {id} is still in storage and cannot be released": "حاوية الميناء {id} ما زالت في المخزن ولا يمكن إخراجها",
    "Only containers that are not inspected yet can be edited": "يمكن تعديل الحاويات التي لم تُفحص بعد فقط",
    "Inspection is final ({status})": "نتيجة الفحص نهائية ({status})",
    "Invoice already issued for this container": "تم إصدار فاتورة لهذه الحاوية من قبل",
    "No invoice issued yet": "لم تُصدر فاتورة بعد",
    "Settings must be numbers": "قيم الإعدادات يجب أن تكون أرقاماً",
    "Rates must be between 0 and 1": "النسب يجب أن تكون بين 0 و1",
    "Fees and days cannot be negative": "الرسوم والأيام لا يمكن أن تكون سالبة",
    # ---- audit detail fragments
    "fee table updated": "تم تحديث جدول الرسوم",
    # ---- CSV column titles
    "col:id": "الرقم", "col:ship": "السفينة", "col:type": "النوع", "col:cat": "الفئة", "col:value": "القيمة",
    "col:declared": "الوزن المعلن", "col:actual": "الوزن الفعلي", "col:days": "الأيام", "col:status": "الحالة",
    "col:number": "رقم الفاتورة", "col:container_id": "رقم الحاوية", "col:duty": "الرسوم الجمركية",
    "col:insp": "رسوم الفحص", "col:store": "التخزين", "col:vat": "الضريبة", "col:total": "الإجمالي",
    "col:issued_by": "أصدرها", "col:created_at": "التاريخ",
    # ---- admin panel / permissions (added)
    'You cannot change your own account here': 'لا يمكنك تعديل حسابك الحالي من هنا',
    'At least one active manager must remain': 'يجب أن يبقى مدير نشط واحد على الأقل',
    'Unknown permission': 'صلاحية غير معروفة',
    'Backup file not found': 'ملف النسخة الاحتياطية غير موجود',
    'This is not a valid backup file': 'هذا ليس ملف نسخة احتياطية صالحًا',
    'This is not a customs backup file': 'هذا ليس ملف نسخة احتياطية للجمارك',
}


def _pattern(key):
    rx = re.escape(key)
    rx = re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>.+?)", rx)
    return re.compile(rx, re.S)


_PATTERNS = [(_pattern(k), v) for k, v in AR.items() if "{" in k]


def tr(text, **kw):
    """Translate `text` (English source) into the current language."""
    if LANG != "ar":
        return text.format(**kw) if kw else text
    tpl = AR.get(text)
    if tpl is None and not kw:
        for rx, ar_tpl in _PATTERNS:
            m = rx.fullmatch(text)
            if m:
                return ar_tpl.format(**{k: tr(v) for k, v in m.groupdict().items()})
    if tpl is None:
        tpl = text
    return tpl.format(**kw) if kw else tpl


def col_title(col):
    """CSV header: Arabic title in Arabic mode, the plain column key otherwise."""
    return AR.get("col:" + col, col) if LANG == "ar" else col


_DETAIL_PHRASES = ["fee table updated", "Prohibited goods", "Documents do not match", "Seal is broken",
                   "Weight difference over tolerance", "Hazard labels missing"]
_DETAIL_WORDS = ["cleared", "hold", "rejected", "manager", "officer"]


def tr_detail(text):
    """Translate the free-text part of an audit-log row (phrases and status words)."""
    if LANG != "ar" or not text:
        return text or ""
    out = str(text)
    for p in _DETAIL_PHRASES:
        out = out.replace(p, AR[p])
    for w in _DETAIL_WORDS:
        out = re.sub(rf"\b{w}\b", AR[w], out)
    return out.replace("containers ->", "الحاويات ->").replace("invoices ->", "الفواتير ->").replace("total=", "الإجمالي=")
