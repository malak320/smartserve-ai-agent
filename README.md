# SmartServe AI — Ionbit Task 2

مشروع وكيل خدمة عملاء يدعم العربية والإنجليزية باستخدام Python وStreamlit وSQLite وGemini Function Calling. البيانات كلها افتراضية للتدريب، وليست بيانات أو أسعار شركة Ionbit.

## التشغيل على Windows

1. فك ضغط الملف ZIP وافتح المجلد `SmartServe_Agent` في VS Code.
2. ثبّت Python 3.11 أو 3.12 إذا لم يكن موجوداً.
3. من Terminal (PowerShell) داخل المجلد:

```powershell
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

أو انقر مرتين على `run_windows.bat` (يثبت المكتبات ثم يشغل التطبيق).

4. افتح الرابط المحلي الذي يظهر في Terminal، عادة `http://localhost:8501`.
5. ضع مفتاح Gemini API في الحقل المخفي في الشريط الجانبي أو انسخ `.env.example` إلى `.env` وضع المفتاح هناك. رابط إنشاء مفتاح: https://aistudio.google.com/apikey . لا ترسل المفتاح في المحادثات ولا ترفعه إلى GitHub.
6. النموذج الافتراضي `gemini-3.8-flash` قابل للتغيير من الواجهة وفق النماذج المتاحة لحسابك؛ يحتاج إلى نموذج يدعم Function Calling.
7. الحساب الافتراضي التجريبي هو عميل 1، رقمه `0791234567`، وطلبه `1024`. لتجربة إنشاء عميل اختر حساب ضيف.

## بنية المشروع

- `app.py`: واجهة المحادثة، التأكيد/الرفض، عرض السجلات، لوحة موظف اختيارية.
- `agent.py`: التعليمات وسجل المحادثة، واستدعاء Gemini الحقيقي. النموذج يختار الأداة ويعيد مدخلاتها ثم يستلم نتيجة تنفيذها.
- `tools.py`: تعريفات الأدوات وعمليات SQLite وفحوص الملكية والتأكيد. يحتوي جميع الأدوات الست عشرة المطلوبة وأداة مساندة إضافية لعرض مواعيد العميل. أداة تحديث حالة الطلب مستبعدة من الأدوات المعروضة لنموذج العميل وتتاح عبر لوحة الموظف فقط.
- `database.py`: إنشاء الجداول والبيانات التجريبية تلقائياً؛ 10 عملاء، 5 خدمات، 15 طلباً، ومواعيد متجددة لـ15 يوماً تشمل السبت غير المتاح.
- `test_tools.py`: اختبارات محلية لا تحتاج API key ولا تعدّل قاعدة العرض.
- `test_results.txt`: ناتج تشغيل الاختبارات في بيئة إعداد المشروع.
- `VIDEO_GUIDE.md`: سيناريوهات التصوير والتسليم.

## الأدوات المطلوبة ومخرجاتها

كل أداة تعيد JSON يحتوي `ok` ومخرجات واضحة أو `error`. سجل النشاط يظهر في الواجهة وفي Terminal.

| الأداة | المخرجات عند النجاح |
|---|---|
| search_customer | customer |
| create_customer | customer_id |
| update_customer | customer_id, updated |
| get_available_slots | date, slots, alternatives |
| book_appointment | confirmation_required أو appointment_id وdatetime والإشعار |
| reschedule_appointment | confirmation_required أو appointment_id وdatetime والإشعار |
| cancel_appointment | confirmation_required أو appointment_id وstatus |
| search_orders | orders |
| get_order_status | order |
| update_order_status | order_id, status (موظف فقط) |
| send_notification | notification_id, delivery |
| send_confirmation | notification_id, delivery |
| send_reminder | notification_id, delivery |
| get_services | services, currency |
| create_ticket | ticket_id, status |
| handoff_to_human | handoff_id, status |
| get_my_appointments | appointments (أداة مساعدة إضافية) |

## تدفق العمل

رسالة العميل ← Gemini ← قرار استدعاء الأداة ← تحقق الهوية والمدخلات ← SQLite ← نتيجة الأداة ← Gemini ← الرد. العمليات التي تغير المواعيد تقترح العملية أولاً؛ زر التأكيد يمنح إذناً لمرة واحدة مطابقاً للأداة ومدخلاتها. إذا غيّر النموذج المدخلات لا تنفذ العملية دون تأكيد جديد. قاعدة البيانات تمنع حجز موعد مشغول لنفس الخدمة. بعد حجز أو تعديل ناجح يُسجل إشعار تأكيد.

## حدود النسخة التجريبية

- اختيار حساب تجريبي في الواجهة هو محاكاة للهوية وليس تسجيل دخول آمناً للإنتاج. لا تستخدم بيانات عملاء حقيقية. الوصول داخل الأدوات محصور بالحساب المحدد. سجلات Terminal تحتوي مدخلات الأدوات، لذلك هي للتجربة فقط.
- الإشعارات والتذكيرات تحفظ داخل التطبيق، لا ترسل SMS أو بريداً. التحويل لموظف يسجل طلباً بقائمة انتظار ولا يتصل بموظف فعلي.
- لوحة الموظف تظهر إذا وضعت `ADMIN_PASSWORD` في `.env` أو Streamlit secrets. لا تشارك كلمة المرور.
- سعر الخدمات، ساعات العمل، حسابات العملاء وبيانات الطلبات افتراضية. السبت غير متاح وفق سيناريو الاختبار.
- اختبارات وظائف البيانات ناجحة؛ تشغيل واجهة Streamlit واتصال Gemini واختبارات اللغة الطبيعية كاملة تحتاج المكتبات والمفتاح الحقيقي. لا تُعتبر السيناريوهات العشرة مجتازة قبل تجربتها.
- ملف SQLite ينشأ أول مرة. إذا احتجت إعادة العرض من البداية، أوقف التطبيق واحذف `smartserve.db` ثم أعد تشغيله. لا تفعل ذلك إذا أردت الحفاظ على سجلاتك.
- عند النشر على Streamlit Community Cloud ضع المفتاح في Secrets وليس GitHub. تخزين SQLite المحلي على الاستضافة ليس دائماً عند إعادة التشغيل أو إعادة النشر.

## الاختبارات

```powershell
py test_tools.py
```

تغطي عدد البيانات، الأسعار، هوية العميل، منع التداخل، التأكيد المطابق، الحجز والتعديل والإلغاء، بدائل السبت، الشكوى، التحويل، الإشعارات، وإنشاء/تعديل عميل ومنع تعديل حالة الطلب من العميل.

مرجع النموذج: https://aistudio.google.com/docs/models/gemini-3.8-flash
