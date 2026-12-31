# دليل المرحلة الأولى

## 1. الصورة الكبيرة

تخيلي النظام كمبنى: **React** هو الاستقبال، و**FastAPI** الموظف الذي يتحقق من هويتك وينفذ الطلب،
و**PostgreSQL** الأرشيف. الواجهة لا تلمس قاعدة البيانات أبدًا؛ كل شيء يمر عبر الـ API.
نماذج الذكاء الاصطناعي ستدخل من المرحلة 3 كطبقة يستدعيها الباكند.

رحلة طلب واحد (قائمة البيانات):

`Datasets.tsx` ← `lib/api.ts` ← (HTTP مع التوكن) ← `api/datasets.py` ← `api/deps.py`
(من أنت؟) ← استعلام SQLAlchemy مفلتر بـ `owner_id` ← `schemas` (ما الذي يُسمح بإرجاعه؟)

## 2. المفاهيم الأساسية

| المصطلح | المعنى | الفكرة |
|---|---|---|
| Hashing | تجزئة | لا نخزن كلمة المرور، بل بصمة لا يمكن عكسها. Argon2 بطيء عمدًا ليصعّب التخمين |
| Access token (JWT) | توكن الوصول | بطاقة موقعة صالحة 15 دقيقة. أي تعديل عليها يُبطل التوقيع |
| Refresh token | توكن التجديد | مفتاح عشوائي للحصول على بطاقة جديدة، ويُستخدم مرة واحدة |
| httpOnly cookie | كوكي لا تقرؤها JavaScript | تحمي من سرقة التوكن عبر XSS |
| Migration | ترحيل | تاريخ مُرقَّم لتغييرات قاعدة البيانات |
| ORM | ربط الكائنات بالجداول | نكتب Python بدل SQL، والقيم تُمرَّر كمعاملات فتمنع SQL injection |

انتبهي: محتوى JWT **موقَّع وليس مشفرًا**، فأي شخص يقرؤه. لا تضعي فيه أسرارًا.

## 3. وظيفة الملفات المهمة

| الملف | وظيفته |
|---|---|
| `backend/app/main.py` | تشغيل التطبيق، التسجيل (logging)، معالجة الأخطاء |
| `backend/app/core/security.py` | التجزئة وإنشاء التوكنات |
| `backend/app/services/auth.py` | قواعد الجلسات: التدوير والإبطال |
| `backend/app/api/deps.py` | حارس البوابة لكل مسار محمي |
| `backend/app/models/__init__.py` | تعريف الجداول |
| `backend/tests/test_auth.py` | إثبات أن قواعد الأمان تعمل |
| `frontend/src/lib/api.ts` | كل اتصالات HTTP وتجديد الجلسة |
| `frontend/src/features/auth/AuthContext.tsx` | من المستخدم الحالي؟ |
| `frontend/src/i18n/` | اللغة والاتجاه والمظهر |

## 4. قرارات ومقايضات

| القرار | البديل | السبب |
|---|---|---|
| توكن الوصول في الذاكرة | localStorage | أصعب سرقة. الثمن: نحتاج تجديدًا بعد إعادة تحميل الصفحة |
| `token_version` | قائمة سوداء للتوكنات | أبسط. الثمن: يُبطل كل الجلسات معًا |
| 404 لبيانات الغير | 403 | لا نكشف أن المعرّف موجود |
| Argon2id | bcrypt | خيار حديث يقاوم الهجوم بكروت الشاشة |
| تطبيق واحد بطبقات | Microservices | مشروع بمطور واحد لا يبرر التعقيد |

**قصة تستحق الحكي في المقابلة:** لأن توكن التجديد يُستخدم مرة واحدة، فإن طلبين متزامنين
(تبويبان، أو StrictMode في React) يبدوان كسرقة ويخرجان المستخدم. الحل في `api.ts`: طلب مشترك
داخل التبويب، وقفل (Web Lock) بين التبويبات.

## 5. التشغيل والاختبار

الأوامر في `README.md`. بعد التشغيل جربي:

1. أنشئي حسابًا ثم أعيدي تحميل الصفحة. يجب أن تبقي داخلة.
2. افتحي `http://localhost:8000/docs` وجربي `/api/v1/users/me` بدون توكن (401).
3. في أدوات المطور ← Application ← Cookies لاحظي أن قيمة الكوكي تتغير بعد كل تحميل.

## 6. مهام تنفذينها بنفسك

1. **سهلة:** أضيفي `GET /api/v1/version` يُرجع رقم الإصدار، مع اختبار.
2. **متوسطة:** أضيفي حقل `company` للملف الشخصي: model، migration، schema، حقل في الإعدادات، وترجمتان.
3. **متوسطة:** أضيفي زر إظهار/إخفاء كلمة المرور مع `aria-label` بالعربية والإنجليزية.
4. **تحدي:** أضيفي `POST /auth/logout-all` مع اختبار يثبت أن جلسة ثانية انتهت.

جربي كل مهمة أولًا، ثم أرسلي لي الكود للمراجعة.

## 7. أسئلة مقابلة

**Authentication vs authorization?** Authentication proves who you are (`get_current_user`).
Authorization decides what you may access (the `owner_id` filter).

**Why two tokens?** A short access token limits damage if stolen. The refresh token keeps
the user signed in and can be revoked because it is stored server-side.

**Can you log out a JWT?** Not by itself. We revoke the refresh token, and bump
`token_version` to reject all access tokens. Plain logout leaves the access token valid
until it expires.

**How do you prevent user enumeration at login?** Same message for both failures, and a
dummy hash is verified so timing is similar. Registration still reveals it (a known limit).

**Why check email uniqueness with a database constraint?** Two concurrent requests can both
pass an application check. The unique index cannot be raced.

**What would you change for production?** HTTPS with secure cookies, shared rate limiting,
trusted proxy headers, email verification, secrets manager, static frontend behind nginx.

**Why test against PostgreSQL, not SQLite?** Types, locking (`FOR UPDATE`) and constraints
differ. Tests should match production behaviour.
