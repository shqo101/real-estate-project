# نشر التطبيق أونلاين (Streamlit Community Cloud)

النشر مجاني، والتطبيق يصير له رابط تفتحه اللجنة من أي جهاز.

## 1. ارفع المشروع على GitHub

1. سوّ حساب في github.com (إذا ما عندك).
2. ثبّت GitHub Desktop من desktop.github.com وسجّل دخول.
3. من القائمة: **File > Add local repository**، واختر مجلد `real-estate-project`.
   إذا قال إنه مو مستودع، اضغط **create a repository**.
4. اكتب وصفاً للتغييرات تحت (مثلاً: النسخة الأولى) واضغط **Commit to main**.
5. اضغط **Publish repository**. تقدر تخليه Private.

ملف `.gitignore` يمنع رفع مجلد `venv` وملف المفاتيح السرية تلقائياً.

## 2. انشر على Streamlit

1. ادخل share.streamlit.io وسجّل دخول بحساب GitHub.
2. اضغط **Create app**، ثم اختر المستودع والفرع `main`.
3. في **Main file path** اكتب: `app.py`
4. افتح **Advanced settings** واختر Python 3.12.
5. اضغط **Deploy**.

أول تشغيل يثبّت المكتبات، وبعدها التطبيق يدرّب النماذج بنفسه إذا احتاج (2-4 دقائق). المرات اللي بعدها تفتح مباشرة.

## 3. فعّل الذكاء الاصطناعي أونلاين (اختياري)

Ollama ما يشتغل على السيرفر المجاني، فنستخدم نموذج سحابي:

1. سوّ مفتاح API من أي مزود متوافق مع OpenAI (مثل Groq أو Google AI Studio أو OpenRouter).
2. في صفحة التطبيق على Streamlit: **Settings > Secrets**، والصق محتوى `.streamlit/secrets.example.toml` بعد ما تحط مفتاحك.
3. احفظ. التطبيق يتعرف على المفتاح تلقائياً، وبيظهر في القائمة الجانبية «نموذج سحابي».

**تنبيه:** لا ترفع المفتاح الحقيقي على GitHub أبداً. مكانه Secrets بس.

## 4. تحديث التطبيق بعد أي تعديل

في GitHub Desktop: **Commit** ثم **Push origin**. والتطبيق أونلاين يتحدث تلقائياً خلال دقيقة.
