# دليل المرحلة الثانية

## 1. الصورة الكبيرة

المستخدم يرفع ملفًا لا نعرف شكله، والنظام يحوّله إلى لوحة مؤشرات. الرحلة خمس محطات:

1. **القراءة (Ingest):** نقرأ كل شيء كنص، ثم نكتشف نوع كل عمود من قيمه.
2. **المعنى (Mapping):** نقترح أن `Total Sales` تعني `revenue`، والمستخدم يصحح.
3. **التنظيف (Cleaning):** وصفة تُطبَّق عند القراءة، والأصل لا يتغير.
4. **الفحص (Profiling):** جودة وإحصاءات وارتباط.
5. **التحليل (Analytics):** المؤشرات والرسوم.

## 2. المفاهيم الأساسية

| المصطلح | المعنى | الفكرة |
|---|---|---|
| Type inference | استنتاج النوع | عمود يُعد رقميًا إذا كانت 95% من قيمه أرقامًا، والباقي يُعد مفقودًا ويُحسب |
| Parquet | صيغة تخزين عمودية | أصغر من CSV وتحفظ الأنواع |
| Median | الوسيط | القيمة في المنتصف. أقل تأثرًا بالقيم المتطرفة من المتوسط |
| Correlation | الارتباط | من ‎-1 إلى 1. **لا يعني السببية** |
| Percentage points | نقاط مئوية | هامش ارتفع من 19.4% إلى 20.5% زاد 1.1 **نقطة**، وليس 1.1% |
| Lazy loading | تحميل عند الحاجة | مكتبة Plotly كبيرة، فلا تُحمّل إلا عند عرض رسم |

## 3. وظيفة الملفات المهمة

| الملف | وظيفته |
|---|---|
| `backend/app/services/ingest.py` | قراءة الملف واكتشاف الأنواع ورفض الملفات السيئة |
| `backend/app/services/mapping.py` | ربط أعمدة المستخدم بالأدوار (إيرادات، منطقة...) |
| `backend/app/services/profiling.py` | الجودة والتنظيف والإحصاءات |
| `backend/app/services/analytics.py` | المؤشرات والمقارنات |
| `backend/app/services/demo_data.py` | توليد البيانات السعودية الاصطناعية |
| `backend/app/api/datasets.py` | المسارات. الدالة `owned_dataset` تحرسها كلها |
| `frontend/src/features/datasets/DatasetContext.tsx` | البيانات المختارة في كل الصفحات |
| `frontend/src/components/charts/` | الرسوم البيانية |

## 4. قرارات ومقايضات

| القرار | البديل | السبب |
|---|---|---|
| قراءة كل شيء كنص أولًا | ترك pandas يخمن | التخمين يحوّل `00123` إلى `123` |
| التنظيف وصفة قابلة للتراجع | تعديل البيانات | لا نفقد الأصل. الثمن: حساب بسيط عند كل قراءة |
| Parquet داخل PostgreSQL | S3 أو ملفات على القرص | نسخة احتياطية واحدة وبلا إعداد. غير مناسب للملفات الكبيرة |
| إخفاء النمو إن لم يكتمل التاريخ | عرضه دائمًا | مقارنة سنة بنصف سنة تعطي نموًا وهميًا |
| شهر بلا مبيعات = فراغ | صفر | لا نعرف: هل توقف البيع أم نقصت البيانات؟ |

**قصة تستحق الحكي:** الهامش يُحسب فقط من الصفوف التي فيها إيراد وربح معًا. لو قسمنا مجموع الربح
على مجموع الإيراد مباشرة، فصف بلا ربح يضخم المقام ويُظهر هامشًا أقل من الحقيقي.

## 5. جربي بنفسك

1. اضغطي **Load demo data** وافتحي **Business analytics**.
2. اختاري Region = Jeddah وانظري إلى أغسطس 2026 في الرسم الشهري. يبدو عاديًا. الآن اختاري
   Period = Custom من 2026-08-09 إلى 2026-08-22: الإيرادات أقل بنحو 91% من الأسبوعين السابقين.
3. اختاري Region = Dammam وPeriod = Custom من 2025-10-05 إلى 2025-10-18. لماذا هامش الربح سالب؟

   **الدرس:** المتوسط الشهري أخفى المشكلتين. لن يجرب المدير كل فترة بيده، ولهذا نحتاج كشف الحالات
   الشاذة تلقائيًا في المرحلة الثالثة.
4. في **Data quality** فعّلي إزالة التكرار. كم صفًا بقي؟
5. ارفعي ملف Excel من عندك بأسماء أعمدة مختلفة.

## 6. مهام تنفذينها بنفسك

1. **سهلة:** أضيفي كلمة "وارد" إلى كلمات `revenue` في `mapping.py`، مع اختبار.
2. **متوسطة:** أضيفي مؤشر "متوسط قيمة العملية" = الإيرادات ÷ عدد السجلات التي لها إيراد. لماذا ليس كل السجلات؟
3. **متوسطة:** اجعلي فلتر المنطقة يقبل أكثر من قيمة. الـ API يدعم ذلك، والواجهة لا.
4. **تحدي:** ادعمي صيغة التاريخ `20250131`. انتبهي: النظام يراها رقمًا الآن.

## 7. أسئلة مقابلة

**How do you support files with unknown columns?** Types are detected from values, then the user
maps columns to fixed roles. The analytics code only knows roles, never real column names.

**How do you handle missing values?** They are left out and reported by default. The user may
drop rows or fill with the median, with a warning that this adds estimates to totals.

**Why median and not mean?** Sales have extreme values that pull the mean up. In the demo data
the median sale is about 492 SAR and the mean about 1,290.

**What are the risks of accepting uploads?** Huge files, zip bombs, wrong content behind a valid
extension. We check size before reading, content, uncompressed size, rows and columns.

**Revenue and expenses correlate at 0.99. Does revenue cause expenses?** Correlation alone cannot
say. Here both grow with units and price, so a shared driver explains it.

**How would you handle 10 million rows?** Object storage for files, DuckDB or a warehouse for
queries, and background jobs instead of processing inside the request.

**How do you know the KPIs are right?** Small hand-checked cases in tests, plus a separate script
that recalculated the demo totals without pandas.
