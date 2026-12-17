# AI-Orchestrator

[![Verify](https://github.com/waelalsayed07/AI-Orchestrator/actions/workflows/check.yml/badge.svg)](https://github.com/waelalsayed07/AI-Orchestrator/actions/workflows/check.yml) · [MIT](LICENSE) · [C# example](examples/dotnet) · [12 skills](plugin/skills)

An Antigravity plugin and Linux CLI for pair programming with Codex and Claude Code. One agent edits a temporary Git snapshot, tests run locally, and the other agent reviews the patch. You decide whether to apply it.

## 0.3.0 • اختيار الموديلات لكل مشروع

راجع [دليل المعاينة والإعداد والتراجع](PROFILES.md) أولاً. تحتاج أوامر الملف الشخصي إلى المشغّل الجديد. يحتفظ المثبّت بالإضافة المسجلة سابقًا. استخدم CLI مباشرة إلى حين تحديث تعريفات أوامر Antigravity. افتراضيًا يظل اختيار الموديلات القديم فعالًا حتى تختار ملفًا أو تفعّل السياسة المحلية. استخدم `team-task debate "Design a SQL Server ERD" --profile auto --dry-run` من جذر مشروع Git نظيف لمراجعة الطلبات دون تشغيل الموديلات.

## 0.2.1 • ربط القرار باسم دالة

لو فيه أكتر من دالة في ملف واحد، اربط القرار الخاص بدالة باسمها الدقيق من الفهرس. سيب القواعد العامة مرتبطة بالملف كله. لتحديث المشغّل استخدم `git pull --ff-only && bash setup.sh --install` من نسخة AI-Orchestrator. أوامر الذاكرة بتشتغل من جذر المشروع المستهدف وهو نظيف.

```bash
team-task memory | jq .
team-task bind DECISION_ID --symbol Divide
team-task context "Explain Divide" | jq .
```

استبدل DECISION_ID برقم قرار خاص بالدالة. الأمر بيحتفظ بنفس الرقم والنص والملف وبصمته. ينفع تعيد الربط باسم صحيح لو أخطأت. لإنشاء قرار جديد مرتبط بدالة من البداية استخدم مثلًا:

```bash
team-task remember "Subtract preserves operand order." --scope Calculator.cs --symbol Subtract
```

- الربط متاح لقرار ACTIVE مرتبط بملف واحد. الاسم لازم يظهر بنفس حالة الحروف في الفهرس. الدوال اللي ليها نفس الاسم وتوقيعات مختلفة بتتعامل كاسم واحد.
- لو السؤال ذكر اسم دالة محددة في الملف، بيتم استبعاد قرارات الدوال الأخرى من نفس الملف. السؤال اللي يذكر دالتين ممكن يختار قرارات الاتنين. لو مفيش اسم محدد، البحث بالكلمات ونطاق الملفات لسه متاح. ملف القرار المطابق بياخد أولوية في ترشيح الملفات.
- الربط بيحسن اختيار القرارات. اكتشاف التغييرات لسه على مستوى بصمة الملف بالكامل. التحديث ما بيعدلش قراراتك القديمة تلقائيًا.

## 0.2.0 • ذاكرة المشروع وفهرسة الملفات

الإصدار ده بيحدّث مشغّل `team-task`. إضافة Antigravity نفسها ما زالت 0.1.3 وفيها 12 أمر. الأوامر الجديدة بتتكتب في Bash. مهام الإضافة اللي بتستدعي المشغّل بتستفيد من السياق تلقائيًا. مفيش خدمة جديدة أو قاعدة بيانات خارجية.

لو النسخة متثبتة، من جذر AI-Orchestrator وبعد انتهاء أي مهام نشطة شغّل:

```bash
git pull --ff-only && bash setup.sh --install && team-task --version && team-task doctor
```

### تجربة محلية من غير استدعاء موديل

ادخل جذر مشروع Git موثوق فيه أول commit وشجرة نظيفة. جرّب على مثال الحاسبة بعد إنشائه. الأوامر دي بتشتغل محليًا. عند تشغيل مهمة ذكاء اصطناعي لاحقًا، القرارات المختارة بتُرسل للمزودين المشاركين. اكتب معلومات مسموح بمشاركتها فقط.

```bash
team-task index | jq .
team-task remember "Use decimal for Divide. Division by zero throws DivideByZeroException." --scope Calculator.cs
team-task memory | jq .
team-task context "Explain Divide" | jq .
```

| الأمر | النتيجة |
|---|---|
| `team-task index` | عدد الملفات المفهرسة والمُعاد استخدامها والمحدّثة والمحذوفة. بيتحدّث تلقائيًا مع المهام. |
| `team-task remember "Decision and reason" --scope file.cs` | يسجل قرارًا صريحًا مرتبطًا ببصمات ملف أو أكثر. الحد 800 بايت للنص. احتفظ برقم القرار. |
| `team-task memory` | يعرض القرارات وحالتها. ACTIVE لو بصمات الملفات مطابقة، STALE لو ملف اتغيّر أو اتمسح، RETIRED لو القرار اتلغى. |
| `team-task context "question" --scope file.cs` | معاينة لجزء الذاكرة اللي بيتضاف للسؤال. حقل stale للمستبعد بسبب التغيير، وomitted للقرارات المطابقة اللي ماوسعتش. |
| `team-task retire ID` | يلغي استخدام القرار ويحفظ تاريخه. استبدل ID بمعرّف القرار. |

لو ملف اتغيّر في commit جديد حتى لو التعديل خارج الدالة، راجع القرار قبل تسجيل نسخة جديدة. التراجع لنفس بصمة الملف ممكن يعيد تفعيل قرار قديم، فاستخدم retire للقرارات الملغاة. البيانات محلية لكل checkout، مش بتتنقل مع clone أو push. مفيش تحويل تلقائي لاقتراحات الموديل لقرارات. ملفات السجل القديمة بتفضل موجودة.

### تجربة حية اختيارية

من شات Antigravity استخدم الأمر التالي بعد تسجيل قرار الحاسبة. بيستهلك من الحسابات المتصلة.

```text
/ai-orchestrator:ai-debate Ask both providers to identify the supplied decision ID about Divide, check it against Calculator.cs and cite the relevant line. No changes or tests.
```

راجع `context.json` في مجلد Private run وقارن مع `codex-ask.md` و`claude-ask.md`. في البناء والمراجعة، handoff.json بيعرض decision_ids وoriginal_base_commit وsnapshot_base_commit. المراجع يقارن بـ HEAD داخل النسخة المؤقتة. القيمة base الأصلية بتفضل مرجع التحقق عند التطبيق.

### حدود الفهرس

الفهرس بيستخدم بصمات Git لإعادة تحليل الملفات المتغيرة فقط. بيتفحص مسار كل ملف في كل مرة. بيلتقط أسماء وتعريفات تقريبية بقواعد نصية خصوصًا C# وPython ومراجع csproj. ده مش تحليل compiler أو تتبّع كامل للاعتماديات. ملفات Markdown والملفات الأكبر من 512 KiB بتظهر بالمسار فقط. الحد 128 إشارة للملف. الاسترجاع بيرتب التطابقات بالكلمات والرموز ونطاق الملفات، وبيخصص 1500 بايت للجزء الجديد من السياق، مش للطلب كله. النسخة المؤقتة لسه بتضم كل ملفات المشروع المؤهلة. مفيش ضمان لتوفير نسبة معينة من التوكنز.

## تحسينات سابقة في 0.1.4

الإضافة بتحتفظ بالأوامر الـ١٢ وإصدارها 0.1.3. التحديث بيخص مشغّل الأوامر والجسر مع Claude. من داخل نسخة المستودع اللي ثبتّ منها، استخدم نفس حساب التطوير بعد انتهاء أي مهمة نشطة.

```bash
git pull --ff-only && bash setup.sh --install
team-task --version && team-task doctor
```

- تقدر تشغّل `team-task status` أو `team-task usage` أثناء البناء. الحالة بتعرض المرحلة الحالية والاستهلاك يعرض الاستدعاءات اللي اتسجلت لحد آخر تحديث. القفل لسه بيمنع تشغيل مهمتين على نفس النسخة.
- اكتب طلب متعدد الأسطر كوسيط واحد بين علامتي اقتباس. المشغّل بيجمع الأسطر بمسافات قبل إنشاء المواصفات. الحد ٢٥٩٩ حرف ولسه فيه حد لحجم مواصفات Claude.
- عند استخدام `--test dotnet` المشغّل بيطلب من الكاتب تأجيل تشغيل الاختبارات له. بعد فحص التغييرات بيشغّل `dotnet test --no-restore` في النسخة المؤقتة بصلاحيات مستخدم التشغيل. ده مش عزل أمني. استخدم كود موثوق فقط. نتائج Make وPython لها قواعد تحقق منفصلة.
- ملف `runner.json` بيوثق أمر الاختبار وحالته وكود الخروج عند توفره وملخص VSTest بالإنجليزية. لازم كل ملخص معروف يتضمن نجاح اختبار واحد على الأقل، من غير فشل، ومجموع الحالات يطابق الإجمالي. المخرجات غير المدعومة بتوقف المراجعة. التفاصيل في `tests.log`.
- داخل `handoff.json` هتلاقي تقرير الكاتب الكامل في `summary`، وسياسة الاختبار في `writer_report.policy` ونتائج المشغّل في `runner`. حقل `writer_report.checks` بيحتوي على ما أبلغه Claude أو محاولات dotnet test/vstest اللي اتعرف عليها المشغّل في أحداث Codex. القايمة الفاضية معناها مفيش دليل مسجل من الكاتب. اعتمد على نتيجة المشغّل للتحقق. المراجعة المنفصلة بتشير لرقم مهمة الاختبار الأصلية. مفيش إعادة كتابة تلقائية للسجلات القديمة.
- العرض في الطرفية مختصر. لو رسالة المراجعة عدّت 96000 بايت، المهمة بتتوقف برسالة واضحة وبيفضل التقرير الكامل محليًا. ملفات السجل ممكن تحتوي على كود خاص.
- جرب `bash tests/check.sh` لفحص محلي بمزودين وهميين. GitHub Actions بيختبر نفس المسار باستخدام .NET 10 الحقيقي وحسابات وهمية.

## ابدأ هنا

الإضافة بتشتغل على Linux. لو بتستخدم Windows مع Remote-SSH نفّذ الأوامر على السيرفر بحساب تطوير عادي. كل شخص بيسجل بحساباته الخاصة. مش محتاج بيانات صاحب المشروع. اختبارات المحاكاة مجانية، أما الطلبات الحية فبتستخدم حصة الحساب أو الفوترة المفعّلة عندك.

### 1. نزّل المشروع واختبره

على Ubuntu ثبّت المتطلبات الناقصة من حساب الإدارة. حزمة SDK مطلوبة لمثال C# فقط. راجع [دليل Microsoft](https://learn.microsoft.com/dotnet/core/install/linux-ubuntu-install) لو الحزمة مش متاحة على إصدارك.

```bash
sudo apt-get update && sudo apt-get install -y git jq python3 curl tar util-linux
sudo apt-get install -y dotnet-sdk-10.0
```

ارجع لحساب التطوير. راجع السكربتات قبل تشغيلها. استخدم جهاز أو بيئة تطوير معزولة عن الإنتاج والأسرار.

```bash
git clone https://github.com/waelalsayed07/AI-Orchestrator.git
cd AI-Orchestrator
bash tests/check.sh
```

المتوقع ظهور PASS لفحص ملفات الإضافة، واختبارات توزيع الأدوار، ومحاكاة التثبيت. المحاكاة لا تتحقق من الحسابات الحقيقية.

### 2. اختار طريقة تثبيت واحدة

لو عندك agy وcodex وclaude مثبتين ومسجل دخول، استخدم المسار ده. بيشغّل agy plugin validate وبيثبت الإضافة للمستخدم الحالي فقط.

```bash
bash setup.sh --install
export PATH="$HOME/.local/bin:$PATH"
team-task doctor
agy plugin list
```

لو بتبدأ من الصفر، راجع setup.sh ثم شغّل الأمر التالي بدل --install. بيحمّل أدوات CLI الناقصة من مواقعها، وبيطلب تسجيل الدخول، وبينشئ مثال Python اختياريًا عند عدم وجود مجلده. لا تشغّله باستخدام sudo.

```bash
bash setup.sh --connect
```

النتيجة المطلوبة signed-in لكل أداة وplugin listed. لو ظهر check-install قبل التثبيت فده متوقع. لو ظهر بعده افحص agy plugin list وتأكد إنك بنفس المستخدم. تثبيت الإضافة في CLI على السيرفر لا يضمن ظهورها في واجهة سطح المكتب المحلية. جرّب agy على السيرفر من جذر المشروع. الأمر team-task يشتغل مباشرة من Bash كمان.

| الحساب | طريقة الربط لو احتجت تعملها يدوي | فحصه |
|---|---|---|
| OpenAI / ChatGPT | `codex login --device-auth` افتح الرابط الرسمي على اللابتوب وأدخل الكود هناك. لو الخيار معطل فعّل Device code login في إعدادات الأمان لو حسابك بيدعمها | `codex login status` |
| Anthropic / Claude | `claude auth login` افتح الرابط اللي هيظهر لك بنفس حساب Claude اللي عايز تستخدمه وأكمل التفويض | `claude auth status --text` |
| Google / Antigravity | `agy login --no-browser` افتح الرابط وسجّل بحساب Google وارجع أدخل كود التفويض في التيرمينال نفسه | `agy login --status` |

لو أداة مسجّلة دخول بالفعل، السكربت بيسيبها زي ما هي. اختار بنفسك الحساب المقصود وتأكد إنك مخوّل باستخدامه. ما تبعتش أي رمز أو صورة شاشة فيها روابط الدخول لأي مساعد. لو فشل اختبار صلاحية بأداة قديمة راجع إصدارها. أعد تشغيل --connect بعد حل المشكلة. لو مدير النظام منع وسيلة دخول التزم بالإعدادات المسموحة.

### الترقية من alsayed-orchestrator 0.1.0 أو 0.1.1

من جذر مستودع AI-Orchestrator وبنفس حساب Linux شغّل الأوامر دي. اقفل أي مهمة شغالة قبل التبديل.

```bash
git pull --ff-only
bash setup.sh --install
readlink -f "$HOME/.local/bin/team-task"
team-task doctor
agy plugin list
```

المثبّت بيتعرف على الرابط القديم المطابق وملف تعريف الإضافة. بيفحص المشغّل الجديد قبل تبديل الرابط. لو فشل الفحص الرابط القديم بيفضل في مكانه، وممكن تحتاج تراجع تسجيل الإضافة الجديدة في agy plugin list. ما تمسحش أي رابط غير معروف.

بعد ظهور مسار ai-orchestrator الجديد وحالة enabled للإضافة الجديدة، شيل تسجيل النسخة القديمة فقط لتجنب تكرار الأوامر.

```bash
agy plugin uninstall alsayed-orchestrator
agy plugin list
```

احتفظ بمجلد النسخة القديمة. لو احتجت ترجع بعد الترقية مباشرة، وقبل أي تحديث تاني، تأكد من وجود النسخة القديمة. لو شلت تسجيلها أعد تثبيتها بالأمر الأول. نفّذ الأمر الثاني بعد التأكد إن القديمة مفعلة وإن الرابط الحالي تابع للمشروع. أزل تسجيل ai-orchestrator فقط بعد التحقق من الرجوع.

```bash
agy plugin install "$HOME/.local/share/alsayed-orchestrator/current/plugin"
backup="$HOME/.local/share/ai-orchestrator/current/previous-team-task" && test -x "$backup" && test "$(readlink "$HOME/.local/bin/team-task")" = "$HOME/.local/share/ai-orchestrator/current/bin/team-task" && ln -sfnT "$(readlink "$backup")" "$HOME/.local/bin/team-task"
team-task doctor
agy plugin list
```

## ٣. تجربة الحاسبة بلغة C#

بعد تثبيت الإضافة شغّل الأوامر التالية من جذر الحزمة. كل شخص يستخدم حساباته الخاصة. السكربت بيختار SDK 10 أو 8 حسب المتاح وبيعمل مستودع Git محلي جديد. أول restore محتاج اتصال بمصدر NuGet. لو المجلد موجود اختار مسار جديد كأول وسيط للسكربت. في حالة فشل الشبكة بعد إنشاء المشروع شغّل dotnet restore ثم dotnet test داخل مجلد المثال بعد إصلاح الاتصال.

```bash
bash demo-dotnet.sh
cd "$HOME/alsayed-dotnet-demo"
team-task build "Add decimal Power(decimal value, int exponent) for nonnegative exponents. Zero exponent returns 1. Reject negative exponents with ArgumentOutOfRangeException. Add xUnit tests and preserve existing tests." --writer codex --test dotnet --mode team --scope Calculator.cs CalculatorTests.cs
```

راجع نتيجة الاختبارات والتعديلات قبل التطبيق. للتجربة من شات Antigravity افتح agy في نفس مجلد الحاسبة وجرّب الأمر التالي بدل أمر البناء السابق.

```text
/team-build Use Codex as writer and Claude as reviewer. Add Power with nonnegative integer exponent and xUnit tests. Only Calculator.cs and CalculatorTests.cs. Use dotnet in team mode. Do not apply.
```

### مراجعة النتيجة

داخل مجلد المشروع، استخدم الأوامر التالية لعرض حالة المهمة. استبدل RUN_ID بالرقم اللي ظهر بعد REVIEWED. راجع change.patch وtests.log في مجلد Private run قبل التطبيق.

```bash
team-task status
team-task usage
cat ".git/alsayed/RUN_ID/change.patch"
cat ".git/alsayed/RUN_ID/tests.log"
```

لو موافق، طبّق التغيير محليًا وراجع الفرق. التطبيق لا يعمل commit أو push. لو عملت review منفصل، راجع tests.log في مجلد المهمة الأصلية.

```bash
team-task apply RUN_ID
git diff
git status --short
dotnet test --no-restore
```

## تجربة Python الاختيارية بعد تشغيل --connect

أول تجربة من شات Antigravity داخل مجلد المثال. كل سطر طلب مستقل. أول سطر بيفحص الحالة وباقي الأسطر ممكن تستهلك من حساباتك.

```text
/team-status
/codex-ask Explain calc.py in Egyptian Arabic without making changes.
/ai-debate How should we test adding a negative number in this module?
/team-build Use Claude as writer and Codex as reviewer. Add subtract(a,b) in calc.py and a test in test_calc.py. Preserve existing tests. Use python in team mode. Do not apply.
```

لو الأوامر متشابهة اختَر AI-Orchestrator من قائمة /. لو شات الـIDE مش شايف الإضافة على السيرفر، استخدم agy من السيرفر نفسه وتحقق من `agy plugin list`. تسجيل دخول Google محلي على جهاز Windows ممكن يختلف عن حساب agy على السيرفر.

لتجربة الاتجاه العكسي من التيرمينال داخل المثال شغّل الأمر ده. ده تشغيل حي مستقل وتقدر تأجله لتقليل الاستهلاك.

```bash
team-task build "Add multiply(a,b) and a passing unit test. Preserve existing tests." --writer codex --test python --mode team --scope calc.py test_calc.py
```

ده بيخلّي Codex يكتب، والبرنامج يشغّل الاختبار ثم Claude يراجع. الناتج المطلوب REVIEWED ورقم المهمة. مفيش تغيير تلقائي في شجرة المشروع. راجع ملف change.patch في مسار Private run المطبوع. لو راضي عن التغيير استخدم `team-task apply RUN_ID` مع استبدال RUN_ID برقم المهمة الفعلي. ده يطبّق التعديلات محليًا فقط بعد فحص البصمة ونسخة الأساس. استخدم `git diff` و`git status --short` لمراجعة الملفات. الملفات الجديدة غير المضافة مش بتظهر في git diff. قبل مهمة جديدة لازم تخلّص مراجعة أي تغييرات سابقة وتبدأ من نسخة نظيفة. تطبيق Patch واحد قد يجعل أي اقتراح مبني على النسخة القديمة غير صالح.

## ٤. أوامر الاستخدام

| الأمر داخل Antigravity | سلوكه |
|---|---|
| /team-status | حالة الربط وأحدث المهام |
| /team-map | خريطة كود مصرح به مع أدلة من الملفات بدون تشغيل التطبيق |
| /codex-ask | سؤال عن الكود |
| /codex-architect | مقارنة حلول التصميم |
| /codex-teacher | شرح بالمصري وربط بـC# |
| /ai-debate | رأيين مستقلين وبعدهم Antigravity يلخّص الاختلافات |
| /team-build | Antigravity يحدد منفذ واحد ومراجع مختلف بترتيب واضح |
| /codex-build | Codex ينفذ وClaude يراجع في وضع الفريق |
| /codex-review | مراجعة Codex لتغيير نفذه Claude من خلال team-task |
| /team-review | مراجعة اقتراح محفوظ عن طريق المراجع المقابل |
| /team-apply | تطبيق اقتراح تمت مراجعته بطلب صريح |
| /team-usage | مؤشرات استهلاك آخر ١٢ مهمة في النسخة الحالية |

الوضع team فيه منفّذ ومراجع مختلف. الوضع economy بيشغّل المنفذ والاختبارات وبيقف عند TESTED. استخدم `team-task review RUN_ID` عشان تتم المراجعة وتاخد رقم جديد قبل التطبيق. وضع learning بيضيف شرح من المراجع بعد الموافقة. أوقفنا إعادة المحاولة التلقائية عند فشل الحساب أو رفض التغيير عشان التكلفة تبقى واضحة. ما فيش تحويل تلقائي بين مزودي الخدمة.

## ٥. فصل المشاريع والذاكرة

ابدأ كل مشروع بمستودع Git منفصل ونسخة أساس محلية نظيفة. لو المشروع جديد لازم تعمل أول نسخة Git فيها تعليمات المشروع وأبسط كود واختبار. ما تشغّلش الأمر على مجلد كل المشاريع مرة واحدة. راجع examples/AGENTS.md وخد منه قواعد الفريق المناسبة وادمجها مع تعليمات المشروع بدون استبدالها. وثّق قرارات التصميم المهمة في docs/DECISIONS.md وحدّثها كجزء من مراجعة الكود.

الأدوات بتستلم لقطة من الملفات المتتبعة في Git بدون التاريخ. بنستبعد ملفات معروفة زي .env وملفات المفاتيح وبعض صيغ الصور والإعدادات والروابط الرمزية والـsubmodules. الفلتر مش ماسح أسرار. ملفات زي appsettings.json ممكن يكون فيها أسرار. استخدم نسخة منقّحة ومصرح بمشاركتها مع خدمات الذكاء الاصطناعي. المجلد المؤقت مش عزل أمني لنظام Linux، وممكن للأدوات والاختبارات الوصول لصلاحيات مستخدم التشغيل. كل مستخدم لازم يتأكد من سلامة الكود والأدوات والإضافات قبل تشغيلها. لا تستخدم وضع البناء على كود غير موثوق.

بيحفظ البرنامج سجل مستقل داخل مسار Git الخاص بكل checkout تحت alsayed. اعرف المسار من `team-task status`. ملف state.json يسجل الحالة، وhandoff.json ينقل ملخص المنفذ والملفات والفحص للمراجع. من 0.2.0 المشغّل بيختار قرارات ومراجع مرتبطة بالمهمة بدل تمرير آخر ملخص تلقائيًا. داخل سجل المشروع هتلاقي index.json وdecisions.json بعد تسجيل أول قرار. للقرارات المحلية الاختيارية استخدم knowledge.md في مسار السجل، أول ٦٠٠ حرف منه بيدخلوا مع كل مهمة. مفيش مزامنة تلقائية مع محادثات ChatGPT. السجل محلي وممكن يحتوي كود ونتائج خاصة. حدّد سياسة احتفاظ مناسبة. القفل يمنع عمليتين عن طريق team-task في نفس checkout. لا يحمي من محرر خارجي أو نسخة منفصلة.

## ٦. القيود والتشخيص

- اختبارات بايثون بتستخدم unittest discovery من جذر المشروع. وضع make يعتمد على نتيجة make test. تجربة dotnet تحتاج SDK ومشروع أو Solution واضح في الجذر وNuGet cache جاهز، ومجلدات bin وobj مستبعدة في .gitignore. بتعمل restore من الكاش المحلي ثم اختبار بدون restore، وبتتحقق من ملخص اختبار باللغة الإنجليزية. الـSDK والأدوات الإضافية مش مرفقة. مشاريع .NET الخاصة ممكن تحتاج تعديل المشغّل حسب الـfeed والـtest runner.
- النطاق أسماء ملفات محددة، بدون مسافات في الإصدار ده. حجم الاقتراح أقل من ٢ ميجابايت ونصي. لا يوجد نشر تلقائي. الفحص يحمي الملفات في الـpatch، ولا يضمن صحة جميع التغييرات أو يمنع آثار تشغيل اختبار على النظام. استخدم بيئة معزولة لو فيه كود مش موثوق.
- عند BLOCKED راجع ملفات السجل محليًا. لا تنسخ سجلات كاملة فيها بيانات خاصة. لو ظهرت مشكلة صلاحيات أو Sandbox ما تعطلش الحماية، استخدم بيئة متوافقة. لو حصل تعليق فالحد الزمني لاستدعاء كل مزود ١٠ دقائق. للمراجعة شغّل `team-task usage` لعرض بيانات الاستهلاك اللي رجعت من الأدوات.
- المثبّت بينشئ إصدار جديد تحت ~/.local/share/ai-orchestrator ووصلة ~/.local/bin/team-task. لو الإضافة مسجلة بالفعل، بيترك ملف تعريف Antigravity كما هو. لتحديث أوامر الـPlugin فقط بعد مراجعة النسخة شغّل `agy plugin uninstall ai-orchestrator` ثم `bash setup.sh --install` من مجلد النسخة الجديدة. ده مستقل عن الإضافة الأصلية وحساباتك. البرنامج لا يحذف أي إصدارات سابقة تلقائيًا.

## مصادر رسمية

- [OpenAI Codex authentication](https://developers.openai.com/codex/auth)
- [Codex non-interactive usage](https://developers.openai.com/codex/noninteractive/)
- [Claude Code CLI](https://code.claude.com/docs/en/cli-reference)
- [Antigravity CLI](https://antigravity.google/docs/cli/reference/)
- [Antigravity plugin guide](https://antigravity.google/docs/build-plugins/)


## Attribution

The Claude bridge adapts [OsamaM0/antigravity-claude-remote-server](https://github.com/OsamaM0/antigravity-claude-remote-server/tree/07366da649e53f88be6b0850ddf1c05bc0d3140f). The original MIT license is retained. The upstream directory is a reference copy. Use the top-level setup.sh for AI-Orchestrator. The original claude-task installation is independent.

This plugin runs inside Antigravity and calls Codex CLI. It does not register slash commands inside Codex itself.
