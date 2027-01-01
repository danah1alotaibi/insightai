# العرض والسيرة الذاتية

## قبل العرض

شغّلي المشروع قبل بعشر دقائق، وسجلي دخولك، وحمّلي البيانات التجريبية. احتفظي بالصور في
`docs/screenshots` احتياطًا لو انقطع الإنترنت.

## Three-minute demo script

**0:00 – Problem** *(Landing page)*
"Managers have data, but averages hide problems. InsightAI finds them and explains them in Arabic or
English. The data you will see is synthetic."

**0:20 – Dashboard** *(Business analytics, Region: Jeddah)*
"Any CSV or Excel file works, because the system detects the column types. Here is Jeddah. August
looks normal."

**0:50 – Anomalies** *(Anomaly detection, Type: Weeks)*
"It is not. One week in August fell 73% below usual. An Isolation Forest checks transactions, and
each region is compared with its own previous weeks. Notice that what was observed is separate from
possible explanations."

**1:25 – Forecast** *(Forecasting, 90 days)*
"Four models compete on past periods, and the winner is tested on days it never saw. I show the
simple baseline beside it, because a forecast without a baseline proves nothing."

**1:55 – Assistant** *(AI assistant, type: لماذا انخفضت الإيرادات هذا الشهر؟)*
"The assistant picks a tool, and the code calculates. This is demo mode, which uses rules. With a
language model connected, every number it writes is checked against the results."

**2:30 – Report and engineering** *(Reports, then the GitHub Actions page)*
"One click gives an Arabic PDF. Automated tests run on every change."

**2:50 – Close**
"Next, I would test it on real company data."

**أسئلة متوقعة بعد العرض:** ما أصعب خطأ واجهك؟ كيف تعرفين أن الأرقام صحيحة؟ ماذا بنيتِ بنفسك؟

## CV bullets

استخدميها بعد أن تفهمي الكود وتنفذي مهام الأدلة. الأرقام كلها مقيسة في هذا المشروع.

- Developed InsightAI, a bilingual (Arabic/English) business intelligence platform with React,
  TypeScript, FastAPI and PostgreSQL that turns CSV and Excel files into dashboards, alerts,
  forecasts and PDF reports.
- Implemented anomaly detection with Isolation Forest and robust statistics, reaching 91% recall and
  79% precision on ten synthetic datasets with planted anomalies.
- Built a time-validated forecasting pipeline with Hijri-calendar features, a baseline comparison and
  leakage tests.
- Designed a LangGraph agent with eight validated read-only tools and automatic checking of every
  number against calculated results.
- Set up Docker, automated backend and browser tests, and continuous integration with GitHub Actions.

**نسخة قصيرة:** Bilingual BI platform (React, FastAPI, PostgreSQL, scikit-learn, LangGraph) with anomaly
detection, forecasting, a tool-calling assistant and automated PDF reports.

### الأمانة أولًا

- لا تحذفي كلمة **synthetic** من نقطة كشف الشذوذ.
- لا تقولي "production" أو "used by companies" لأن ذلك لم يحدث.
- المشروع بُني بمساعدة الذكاء الاصطناعي. إن سُئلتِ فقولي ذلك بثقة، ثم اشرحي القرارات والمقايضات
  وما عدّلتِه بنفسك: "I built it with AI assistance. I can walk you through any part, and these are
  the parts I changed myself."
- لذلك نفذي **ثلاث مهام على الأقل** من الأدلة قبل إضافته إلى سيرتك. تظهر باسمك في سجل GitHub.
