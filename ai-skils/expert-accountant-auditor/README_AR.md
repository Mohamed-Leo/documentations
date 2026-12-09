# مهارة المحاسب والمراجع الخبير — Expert Accountant & Auditor

## الهدف

حزمة **Agent Skill** قابلة للاستخدام مع المساعدين الذين يدعمون تعليمات وملفات Skills، وتحتوي على قواعد محاسبية ومراجعية، ومراجع تشغيلية، وقوالب أوراق عمل، وسكربتات تحقق حسابية تعمل بدون مكتبات خارجية. الغرض تحسين الانضباط والدقة والشفافية، **وليس** الادعاء بأن الذكاء الاصطناعي محاسب قانوني معتمد أو أن الأخطاء مستحيلة.

## تثبيت الحزمة

1. فك ضغط `expert-accountant-auditor.zip`؛ المجلد الداخلي `expert-accountant-auditor/` هو جذر المهارة، ويجب أن يظل ملف `SKILL.md` فيه.
2. في أي Agent يدعم مواصفة `SKILL.md`: انسخ **المجلد بالكامل** إلى مسار الـSkills الذي تحدده الأداة، ثم أعد تحميلها. بعض الأدوات تستخدم أمثلة مثل `.agents/skills/` أو `.claude/skills/` داخل المشروع. **راجع توثيق وإصدار الأداة قبل الاعتماد على مسار معيّن**.
3. في أدوات لا تدعم Skills بشكل أصلي، ضع محتوى `UNIVERSAL_PROMPT.txt` في تعليمات المشروع/System Instructions، وارفع ملفات `SKILL.md` والمراجع المناسبة عند العمل على ملف حقيقي. هنا قواعد المهارة تعمل كـPrompt وقد لا تكون السكربتات أو قراءة الملفات متاحة.
4. عند استخدام Python وملفات CSV، شغّل اختبارات الوحدة قبل التشغيل الفعلي: `python -m unittest discover -s tests -v` من داخل مجلد المهارة.

## طريقة الاستدعاء

- «استخدم مهارة expert-accountant-auditor وراجع ملف التحصيلات مقابل كشف البنك والفواتير. لا توزّع أي تحويلة من غير دليل، واطلع تقرير بالفروقات والتسويات المثبتة».
- «راجع القيود اليومية واحسب توازن المدين والدائن، ثم اعمل Working Paper بالنتيجة».
- «راجع ملف Excel ده، استخرج كل الفورمولا الغلط، وقارن المجاميع بمستندات المصدر من غير تغيير شكل الشيت».
- «طبّق بروفايل استيراد وتصدير EGP/EUR **بعد تأكيد سياسة الاستخلاص** واظهر تفاصيل كل تحويلة وسعر صرفها».

## أدوات التحقق من CSV

تشغيل المثال الجاهز (من مجلد المهارة):

```bash
python scripts/accounting_controls.py receivables --invoices examples/invoices.csv --payments examples/payments.csv --allocations examples/allocations.csv --require-fully-allocated --require-fully-paid --output examples/report-receivables.json
python scripts/accounting_controls.py journal --input examples/journal.csv --output examples/report-journal.json
python scripts/accounting_controls.py bank --bank examples/bank.csv --ledger examples/cash-ledger.csv --matches examples/bank-matches.csv --require-fully-matched --output examples/report-bank.json
python scripts/accounting_controls.py clearance --input examples/receipts.csv --output examples/report-clearance.json
python -m unittest discover -s tests -v
```

السكربتات لا تعدّل ملفات الإدخال. بتخرج JSON فيه حالة الفحص والمشاكل والأرقام المحسوبة، وبتحتفظ ببصمة SHA-256 للملفات الأصلية المستخدمة. حالة `READY` معناها أن **ضوابط الأداة المحددة** عدّت بنجاح، وليس شهادة بمراجعة شاملة أو تدقيق قانوني. في ملفات Excel الأصلية، لازم الأداة المستخدمة تقرأ كل الشيتات وتعمل مطابقة المصدر قبل استخراج CSV، عشان التصدير نفسه ممكن يكون ناقص.

## هيكل المجلد

- `SKILL.md`: تعليمات تشغيل المهارة الأساسية، وهي نقطة الدخول لأي Agent يدعم Skills.
- `references/`: منهجيات المحاسبة، والمراجعة، والمطابقة، وExcel، والإطار المعياري.
- `scripts/accounting_controls.py`: أربع عمليات تحقق: القيود، التحصيلات وتوزيعات الفواتير، مطابقة البنك مع الأستاذ، وفصل الاستخلاص.
- `tests/`: اختبارات ضد الأخطاء الشائعة.
- `templates/`: قالب ورقة مراجعة، وسجل الاستثناءات، وسجل التعديلات.
- `profiles/`: سياسة اختيارية خاصة بالعملاء والحاويات والعملات؛ **ليست** قاعدة إلزامية لكل شركة.
- `examples/`: أمثلة توضيحية وهمية لتجربة السكربتات.
- `UNIVERSAL_PROMPT.txt`: نسخة تعليمات مختصرة للـAI التي لا تدعم Skills.

## حدودها ومسؤولية المراجعة

- تحتاج الملفات الأصلية للحصول على نتيجة تخص أرقام الشركة. لا يوجد إجراء عام يثبت أن مبلغًا حقيقيًا دُفع بمجرد تشابه الأرقام.
- القانون الضريبي والمعايير وتاريخ السريان يجب التحقق منها رسميًا، خصوصًا عند اختلاف مصر/الاتحاد الأوروبي/دولة تسجيل الشركة.
- الادعاء بأن المراجع القانوني «اعتمد» ملفًا أو أن القيود «مقفولة 100%» يحتاج مستندات فعلية ومراجعة بشرية مسؤولة.
- المراجع الأساسية المستخدمة كمرجع للمزيد والتحقق: IFRS Foundation (https://www.ifrs.org/issued-standards/)، IAASB (https://www.iaasb.org/)، IESBA (https://www.ethicsboard.org/)، COSO (https://www.coso.org/). الروابط للتوثيق الرسمي لا تعني مراجعة أحدث إصدار في هذه الجلسة.
