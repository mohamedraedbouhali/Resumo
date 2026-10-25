"""What the script writes for the interface (fit analysis, recruiter feedback, list of CV changes), in
the language of the interface: English, French or Arabic.

The English text is the key, like frontend/src/i18n: tr("fr", "missing: {items}", items=...) gives the
French template filled with the values. A text without a translation stays in English. The documents
themselves (CV, letter, LinkedIn note) are written in the CV language, not here.
"""

from __future__ import annotations

UI_LANGS = ("en", "fr", "ar")

FR: dict[str, str] = {
    # ---- assessment: dimensions
    "no must-have skill found in the offer": "aucune compétence indispensable trouvée dans l'offre",
    "no nice-to-have skill found in the offer": "aucune compétence souhaitée trouvée dans l'offre",
    "proven: {items}": "prouvé : {items}",
    "only listed or related: {items}": "seulement listé ou proche : {items}",
    "missing: {items}": "manquant : {items}",
    "'{role}' is a role you do not want ({hit})": "« {role} » est un poste que vous ne voulez pas ({hit})",
    "'{role}' matches your target role ({hit})": "« {role} » correspond à votre poste cible ({hit})",
    "'{role}' is an acceptable role for you ({hit})": "« {role} » est un poste acceptable pour vous ({hit})",
    "'{role}' is not in your target roles ({targets}), judged on the skills overlap ({pct} of the must-haves)":
        "« {role} » ne fait pas partie de vos postes cibles ({targets}), jugé sur les compétences en commun "
        "({pct} des compétences indispensables)",
    "none set": "aucun défini",
    "{type}, {years} year(s) of experience asked": "{type}, {years} an(s) d'expérience demandé(s)",
    "{type}, no experience asked": "{type}, aucune expérience demandée",
    "{n} months": "{n} mois",
    "{lo} to {hi} months": "{lo} à {hi} mois",
    "start {start}, duration {duration} (you: {window}, {months})": "début {start}, durée {duration} (vous : {window}, {months})",
    "no start set": "aucun début défini",
    "{language} {required} (you: {candidate})": "{language} {required} (vous : {candidate})",
    "none asked": "aucune demandée",
    "stipend {stipend}": "gratification {stipend}",
    # ---- assessment: hard criteria
    "{type}, {years}+ years of experience": "{type}, {years} ans d'expérience ou plus",
    "far more experience than you have": "bien plus d'expérience que vous n'en avez",
    "this is a job, you are looking for: {contract}": "c'est un emploi, vous cherchez : {contract}",
    "you are looking for: {contract}": "vous cherchez : {contract}",
    "matches what you are looking for": "correspond à ce que vous cherchez",
    "start {start}, {duration}": "début {start}, {duration}",
    "fits your availability": "correspond à vos disponibilités",
    "start date negotiable for you": "date de début négociable pour vous",
    "start date or duration outside your preferences": "date de début ou durée hors de vos préférences",
    "residency required or abroad, which you do not want": "résidence exigée ou poste à l'étranger, ce que vous ne voulez pas",
    "work authorization asked: check it": "autorisation de travail demandée : vérifiez-la",
    "another city than yours": "une autre ville que la vôtre",
    "abroad": "à l'étranger",
    "fits your location preferences": "correspond à vos préférences de lieu",
    "your levels match": "vos niveaux correspondent",
    "{language}: {required} asked, you have {candidate}": "{language} : {required} demandé, vous avez {candidate}",
    "a completed degree is asked: check your graduation date": "un diplôme obtenu est demandé : vérifiez votre date de diplôme",
    "no blocking requirement": "aucune exigence bloquante",
    "deadline {deadline}": "date limite {deadline}",
    "the offer looks closed or its deadline has passed": "l'offre semble fermée ou sa date limite est passée",
    "only {n} day(s) left: apply now": "plus que {n} jour(s) : postulez maintenant",
    "open": "ouverte",
    "no red flag": "aucun signal d'alerte",
    "the offer asks you for money: a likely scam": "l'offre vous demande de l'argent : probablement une arnaque",
    "the offer hides instructions for AI tools: write your application yourself and follow only the real instructions":
        "l'offre cache des instructions pour les outils d'IA : rédigez votre candidature vous-même et suivez "
        "seulement les vraies consignes",
    "looks legitimate": "semble légitime",
    # ---- assessment: summary
    "Apply: this offer matches your profile well.": "Postulez : cette offre correspond bien à votre profil.",
    "Worth applying: most of what the offer asks is in your profile.":
        "Cela vaut la peine de postuler : l'essentiel de ce que demande l'offre est dans votre profil.",
    "A stretch: apply only if this role really interests you.":
        "Un défi : postulez seulement si ce poste vous intéresse vraiment.",
    "Not suitable for you.": "Cette offre ne vous convient pas.",
    "You have {n} of the {total} must-have skills": "Vous avez {n} des {total} compétences indispensables",
    ", {items} only in a related form": ", {items} seulement sous une forme proche",
    " and lack {items}.": " et il vous manque {items}.",
    "The offer lists no technical must-have that the script recognises: read it yourself.":
        "L'offre ne liste aucune compétence technique indispensable que le script reconnaît : lisez-la vous-même.",
    "Blocking point: {comment}.": "Point bloquant : {comment}.",
    "To check: {items}.": "À vérifier : {items}.",
    "Contract, dates, location and languages fit your preferences.":
        "Le contrat, les dates, le lieu et les langues correspondent à vos préférences.",
    "{skill} (nice-to-have): {where}": "{skill} (souhaitée) : {where}",
    "{skill}: {where}": "{skill} : {where}",
    "Location fits you: {location}": "Le lieu vous convient : {location}",
    # ---- assessment: evidence
    "used at {org} ({role})": "utilisé chez {org} ({role})",
    "used at {org}": "utilisé chez {org}",
    "project {name}": "projet {name}",
    "listed in your skills": "listé dans vos compétences",
    "in your certifications": "dans vos certifications",
    "from your studies": "dans vos études",
    "in your profile": "dans votre profil",
    "related: {where}": "proche : {where}",
    # ---- assessment: gaps and questions
    "Not in your profile: do not claim it. If you have used it somewhere (course, project), add it to your "
    "profile first, otherwise say how you would learn it.":
        "Absent de votre profil : ne le revendiquez pas. Si vous l'avez utilisé quelque part (cours, projet), "
        "ajoutez-le d'abord à votre profil, sinon expliquez comment vous l'apprendriez.",
    "Only listed, never shown in an experience or project: be ready to give a concrete example in the interview.":
        "Seulement listé, jamais montré dans une expérience ou un projet : préparez un exemple concret pour l'entretien.",
    "Not on your CV as such, but close to what you did ({what}): explain the link in your own words, never write "
    "the keyword if it is not true.":
        "Pas sur votre CV tel quel, mais proche de ce que vous avez fait ({what}) : expliquez le lien avec vos mots, "
        "n'écrivez jamais le mot-clé si ce n'est pas vrai.",
    "Nice-to-have only: it does not block the application.": "Seulement souhaitée : cela ne bloque pas la candidature.",
    "Is the internship paid, and how much is the stipend?":
        "Le stage est-il rémunéré, et quel est le montant de la gratification ?",
    "What is the salary range for this position?": "Quelle est la fourchette de salaire pour ce poste ?",
    "When does the position start, and is the start date flexible?":
        "Quand le poste commence-t-il, et la date de début est-elle flexible ?",
    "How long is the internship?": "Quelle est la durée du stage ?",
    "Is remote or hybrid work possible?": "Le télétravail ou le travail hybride est-il possible ?",
    "Is there a possibility of a job offer at the end?": "Y a-t-il une possibilité d'embauche à la fin ?",
    "Which team would I join, and who would supervise my work?":
        "Quelle équipe rejoindrais-je, et qui encadrerait mon travail ?",
    # ---- feedback
    "headline, one-sentence profile, availability and a number at the top, as recruiter_review.py measured them":
        "titre, profil en une phrase, disponibilité et un chiffre en haut, mesurés par recruiter_review.py",
    "{found}/{total} must-have keywords on the CV, headline aimed at the role":
        "{found}/{total} mots-clés indispensables sur le CV, titre orienté vers le poste",
    "{q} of bullets with a number, {act} start with an action verb":
        "{q} des puces avec un chiffre, {act} commencent par un verbe d'action",
    "availability in the profile, education, languages listed": "disponibilité dans le profil, formation, langues listées",
    ", open points: {items}": ", points ouverts : {items}",
    "only your own facts, skills shown in bullets, no clichés or vague words":
        "seulement vos propres faits, compétences montrées dans les puces, ni clichés ni mots vagues",
    "the fit is low ({fit}/100)": "l'adéquation est faible ({fit}/100)",
    "strong fit ({fit}/100) and {found}/{total} must-have keywords visible on a clean CV":
        "très bonne adéquation ({fit}/100) et {found}/{total} mots-clés indispensables visibles sur un CV propre",
    "the CV itself scores {doc}/100": "le CV lui-même obtient {doc}/100",
    "missing must-have skills: {items}": "compétences indispensables manquantes : {items}",
    "the fit is {fit}/100": "l'adéquation est de {fit}/100",
    "the CV scores {doc}/100": "le CV obtient {doc}/100",
    "One page, single column, ATS score {n}/100": "Une page, une seule colonne, score ATS {n}/100",
    "The profile states the contract, the start month and the duration in one sentence":
        "Le profil indique le contrat, le mois de début et la durée en une phrase",
    "{found}/{total} must-have keywords appear on the CV": "{found}/{total} mots-clés indispensables apparaissent sur le CV",
    "No language or punctuation error": "Aucune erreur de langue ou de ponctuation",
    "{check}: {detail}": "{check} : {detail}",
    "If you have a true number for it (volume, time saved, users, accuracy), add it to: '{text}…'":
        "Si vous avez un vrai chiffre (volume, temps gagné, utilisateurs, précision), ajoutez-le à : « {text}… »",
    "The offer asks for {skill} and it is not on your CV: expect a question on it":
        "L'offre demande {skill} et ce n'est pas sur votre CV : attendez-vous à une question à ce sujet",
    "{criterion}: {comment}": "{criterion} : {comment}",
    "The letter still has {n} language error(s): read it before sending":
        "La lettre contient encore {n} erreur(s) de langue : relisez-la avant de l'envoyer",
    "Apply on LinkedIn, then send the connection note below to the recruiter or the hiring manager (find them on "
    "the company page).":
        "Postulez sur LinkedIn, puis envoyez la note de connexion ci-dessous au recruteur ou au manager "
        "(trouvez-les sur la page de l'entreprise).",
    "Apply through the posting ({host}), then find the hiring manager or the recruiter on LinkedIn and send the "
    "note below.":
        "Postulez via l'annonce ({host}), puis trouvez le manager ou le recruteur sur LinkedIn et envoyez-lui "
        "la note ci-dessous.",
    "Apply through the company's careers page or the original posting, then send the note below to the recruiter "
    "on LinkedIn.":
        "Postulez via la page carrières de l'entreprise ou l'annonce d'origine, puis envoyez la note ci-dessous "
        "au recruteur sur LinkedIn.",
    "Apply before {deadline} ({n} days left)": "Postulez avant le {deadline} ({n} jours restants)",
    "No deadline stated: apply this week, early applications are read first":
        "Aucune date limite indiquée : postulez cette semaine, les premières candidatures sont lues en premier",
    "Send the CV PDF and the motivation letter (Word versions are in the Export menu if you want to edit them)":
        "Envoyez le CV en PDF et la lettre de motivation (les versions Word sont dans le menu Exporter si vous "
        "voulez les modifier)",
    "Send the LinkedIn note after applying": "Envoyez la note LinkedIn après avoir postulé",
    "Prepare an answer to each interview question below": "Préparez une réponse à chaque question d'entretien ci-dessous",
    "Do you have a true number for: '{text}…'? (volume, time saved, accuracy, users)":
        "Avez-vous un vrai chiffre pour : « {text}… » ? (volume, temps gagné, précision, utilisateurs)",
    "Have you used {skill} anywhere (course, project, internship) that is not in your profile yet?":
        "Avez-vous utilisé {skill} quelque part (cours, projet, stage) qui n'est pas encore dans votre profil ?",
    # ---- CV changes
    "Headline aimed at the offer: '{headline}'.": "Titre orienté vers l'offre : « {headline} ».",
    "Profile written as one sentence: your studies, the contract, the start month and the city.":
        "Profil écrit en une phrase : vos études, le contrat, le mois de début et la ville.",
    "Bullets reordered so the proof of the offer's skills comes first ({items}).":
        "Puces réordonnées pour que la preuve des compétences de l'offre vienne en premier ({items}).",
    "Projects kept: {kept}. Left out (no link with the offer): {dropped}.":
        "Projets gardés : {kept}. Écartés (sans lien avec l'offre) : {dropped}.",
    "Most relevant project first: {name}.": "Le projet le plus pertinent en premier : {name}.",
    "Added to your skills (they are in your profile and the offer asks for them): {items}.":
        "Ajoutées à vos compétences (elles sont dans votre profil et l'offre les demande) : {items}.",
    "Skills written the way the offer writes them: {items}.": "Compétences écrites comme l'offre les écrit : {items}.",
    "Skills reordered: the offer's keywords first ({items}).":
        "Compétences réordonnées : les mots-clés de l'offre en premier ({items}).",
    "Left out of the skills (shown nowhere else on the CV and not asked by the offer): {items}.":
        "Retirées des compétences (montrées nulle part ailleurs sur le CV et non demandées par l'offre) : {items}.",
    "Left out of the skills (shown nowhere else on the CV and not asked by the offer): {items} and {n} more.":
        "Retirées des compétences (montrées nulle part ailleurs sur le CV et non demandées par l'offre) : {items} "
        "et {n} autres.",
    "Cut to fit one page: {items}.": "Coupé pour tenir sur une page : {items}.",
}

AR: dict[str, str] = {
    "no must-have skill found in the offer": "لم يُعثر على أي مهارة أساسية في العرض",
    "no nice-to-have skill found in the offer": "لم يُعثر على أي مهارة مرغوبة في العرض",
    "proven: {items}": "مُثبتة: {items}",
    "only listed or related: {items}": "مذكورة فقط أو قريبة: {items}",
    "missing: {items}": "غير موجودة: {items}",
    "'{role}' is a role you do not want ({hit})": "«{role}» دور لا ترغب فيه ({hit})",
    "'{role}' matches your target role ({hit})": "«{role}» يطابق الدور الذي تستهدفه ({hit})",
    "'{role}' is an acceptable role for you ({hit})": "«{role}» دور مقبول بالنسبة إليك ({hit})",
    "'{role}' is not in your target roles ({targets}), judged on the skills overlap ({pct} of the must-haves)":
        "«{role}» ليس من الأدوار التي تستهدفها ({targets})، والتقييم مبني على المهارات المشتركة ({pct} من المهارات الأساسية)",
    "none set": "لم تحدد أي دور",
    "{type}, {years} year(s) of experience asked": "{type}، سنوات الخبرة المطلوبة: {years}",
    "{type}, no experience asked": "{type}، لا تُشترط خبرة",
    "{n} months": "{n} أشهر",
    "{lo} to {hi} months": "من {lo} إلى {hi} أشهر",
    "start {start}, duration {duration} (you: {window}, {months})": "البداية {start}، المدة {duration} (أنت: {window}، {months})",
    "no start set": "لم تحدد تاريخ بداية",
    "{language} {required} (you: {candidate})": "{language} {required} (أنت: {candidate})",
    "none asked": "لا توجد لغة مطلوبة",
    "stipend {stipend}": "المنحة: {stipend}",
    "{type}, {years}+ years of experience": "{type}، خبرة {years} سنوات أو أكثر",
    "far more experience than you have": "خبرة أكثر بكثير مما لديك",
    "this is a job, you are looking for: {contract}": "هذه وظيفة، وأنت تبحث عن: {contract}",
    "you are looking for: {contract}": "أنت تبحث عن: {contract}",
    "matches what you are looking for": "يطابق ما تبحث عنه",
    "start {start}, {duration}": "البداية {start}، {duration}",
    "fits your availability": "يناسب تاريخ توفرك",
    "start date negotiable for you": "تاريخ البداية قابل للتفاوض بالنسبة إليك",
    "start date or duration outside your preferences": "تاريخ البداية أو المدة خارج تفضيلاتك",
    "residency required or abroad, which you do not want": "الإقامة مطلوبة أو العمل في الخارج، وهذا لا تريده",
    "work authorization asked: check it": "تصريح العمل مطلوب: تحقق منه",
    "another city than yours": "مدينة غير مدينتك",
    "abroad": "في الخارج",
    "fits your location preferences": "يناسب تفضيلاتك للمكان",
    "your levels match": "مستوياتك مطابقة",
    "{language}: {required} asked, you have {candidate}": "{language}: المستوى المطلوب {required}، ولديك {candidate}",
    "a completed degree is asked: check your graduation date": "شهادة مكتملة مطلوبة: تحقق من تاريخ تخرجك",
    "no blocking requirement": "لا يوجد شرط مانع",
    "deadline {deadline}": "آخر أجل {deadline}",
    "the offer looks closed or its deadline has passed": "يبدو أن العرض مغلق أو أن آخر أجل قد انقضى",
    "only {n} day(s) left: apply now": "الأيام المتبقية: {n} فقط، قدّم الآن",
    "open": "مفتوح",
    "no red flag": "لا توجد إشارة تحذير",
    "the offer asks you for money: a likely scam": "العرض يطلب منك مالًا: على الأرجح احتيال",
    "the offer hides instructions for AI tools: write your application yourself and follow only the real instructions":
        "العرض يخفي تعليمات موجهة لأدوات الذكاء الاصطناعي: اكتب طلبك بنفسك واتبع التعليمات الحقيقية فقط",
    "looks legitimate": "يبدو موثوقًا",
    "Apply: this offer matches your profile well.": "قدّم: هذا العرض يناسب ملفك جيدًا.",
    "Worth applying: most of what the offer asks is in your profile.": "يستحق التقديم: معظم ما يطلبه العرض موجود في ملفك.",
    "A stretch: apply only if this role really interests you.": "تحدٍّ: قدّم فقط إذا كان هذا الدور يهمك فعلًا.",
    "Not suitable for you.": "هذا العرض غير مناسب لك.",
    "You have {n} of the {total} must-have skills": "لديك {n} من أصل {total} من المهارات الأساسية",
    ", {items} only in a related form": "، و{items} بشكل قريب فقط",
    " and lack {items}.": "، وينقصك {items}.",
    "The offer lists no technical must-have that the script recognises: read it yourself.":
        "لا يذكر العرض أي مهارة تقنية أساسية يتعرف عليها السكربت: اقرأه بنفسك.",
    "Blocking point: {comment}.": "نقطة مانعة: {comment}.",
    "To check: {items}.": "للتحقق: {items}.",
    "Contract, dates, location and languages fit your preferences.": "العقد والتواريخ والمكان واللغات تناسب تفضيلاتك.",
    "{skill} (nice-to-have): {where}": "{skill} (مرغوبة): {where}",
    "{skill}: {where}": "{skill}: {where}",
    "Location fits you: {location}": "المكان يناسبك: {location}",
    "used at {org} ({role})": "استُعملت في {org} ({role})",
    "used at {org}": "استُعملت في {org}",
    "project {name}": "مشروع {name}",
    "listed in your skills": "مذكورة في مهاراتك",
    "in your certifications": "في شهاداتك",
    "from your studies": "من دراستك",
    "in your profile": "في ملفك",
    "related: {where}": "قريبة: {where}",
    "Not in your profile: do not claim it. If you have used it somewhere (course, project), add it to your "
    "profile first, otherwise say how you would learn it.":
        "غير موجودة في ملفك: لا تدّعِها. إذا استعملتها في مكان ما (درس، مشروع)، أضفها أولًا إلى ملفك، وإلا فاشرح كيف ستتعلمها.",
    "Only listed, never shown in an experience or project: be ready to give a concrete example in the interview.":
        "مذكورة فقط ولم تظهر في أي تجربة أو مشروع: كن مستعدًا لتقديم مثال ملموس في المقابلة.",
    "Not on your CV as such, but close to what you did ({what}): explain the link in your own words, never write "
    "the keyword if it is not true.":
        "غير موجودة في سيرتك بهذا الاسم، لكنها قريبة مما قمت به ({what}): اشرح العلاقة بكلماتك، ولا تكتب الكلمة المفتاحية أبدًا إن لم تكن صحيحة.",
    "Nice-to-have only: it does not block the application.": "مرغوبة فقط: لا تمنع التقديم.",
    "Is the internship paid, and how much is the stipend?": "هل التربص مدفوع الأجر، وكم قيمة المنحة؟",
    "What is the salary range for this position?": "ما هو نطاق الراتب لهذا المنصب؟",
    "When does the position start, and is the start date flexible?": "متى يبدأ العمل، وهل تاريخ البداية مرن؟",
    "How long is the internship?": "ما هي مدة التربص؟",
    "Is remote or hybrid work possible?": "هل العمل عن بعد أو العمل الهجين ممكن؟",
    "Is there a possibility of a job offer at the end?": "هل هناك إمكانية انتداب في النهاية؟",
    "Which team would I join, and who would supervise my work?": "إلى أي فريق سأنضم، ومن سيؤطر عملي؟",
    "headline, one-sentence profile, availability and a number at the top, as recruiter_review.py measured them":
        "العنوان، والملف في جملة واحدة، وتاريخ التوفر، ورقم في الأعلى، كما قاسها recruiter_review.py",
    "{found}/{total} must-have keywords on the CV, headline aimed at the role":
        "{found}/{total} من الكلمات المفتاحية الأساسية في السيرة، والعنوان موجّه إلى الدور",
    "{q} of bullets with a number, {act} start with an action verb":
        "{q} من النقاط تحتوي على رقم، و{act} تبدأ بفعل",
    "availability in the profile, education, languages listed": "تاريخ التوفر في الملف، والتعليم، واللغات مذكورة",
    ", open points: {items}": "، نقاط مفتوحة: {items}",
    "only your own facts, skills shown in bullets, no clichés or vague words":
        "حقائقك فقط، والمهارات ظاهرة في النقاط، دون عبارات مستهلكة أو كلمات مبهمة",
    "the fit is low ({fit}/100)": "التوافق ضعيف ({fit}/100)",
    "strong fit ({fit}/100) and {found}/{total} must-have keywords visible on a clean CV":
        "توافق قوي ({fit}/100) و{found}/{total} من الكلمات المفتاحية الأساسية ظاهرة في سيرة نظيفة",
    "the CV itself scores {doc}/100": "السيرة نفسها تحصل على {doc}/100",
    "missing must-have skills: {items}": "مهارات أساسية ناقصة: {items}",
    "the fit is {fit}/100": "التوافق {fit}/100",
    "the CV scores {doc}/100": "السيرة تحصل على {doc}/100",
    "One page, single column, ATS score {n}/100": "صفحة واحدة، عمود واحد، نتيجة ATS ‏{n}/100",
    "The profile states the contract, the start month and the duration in one sentence":
        "الملف يذكر العقد وشهر البداية والمدة في جملة واحدة",
    "{found}/{total} must-have keywords appear on the CV": "{found}/{total} من الكلمات المفتاحية الأساسية تظهر في السيرة",
    "No language or punctuation error": "لا توجد أخطاء لغوية أو في علامات الترقيم",
    "{check}: {detail}": "{check}: {detail}",
    "If you have a true number for it (volume, time saved, users, accuracy), add it to: '{text}…'":
        "إذا كان لديك رقم حقيقي (حجم، وقت تم توفيره، مستخدمون، دقة)، أضفه إلى: «{text}…»",
    "The offer asks for {skill} and it is not on your CV: expect a question on it":
        "العرض يطلب {skill} وهي غير موجودة في سيرتك: توقع سؤالًا عنها",
    "{criterion}: {comment}": "{criterion}: {comment}",
    "The letter still has {n} language error(s): read it before sending":
        "الأخطاء اللغوية المتبقية في الرسالة: {n}، اقرأها قبل الإرسال",
    "Apply on LinkedIn, then send the connection note below to the recruiter or the hiring manager (find them on "
    "the company page).":
        "قدّم عبر LinkedIn، ثم أرسل رسالة التواصل أدناه إلى المسؤول عن التوظيف أو المدير المعني (تجدهم في صفحة الشركة).",
    "Apply through the posting ({host}), then find the hiring manager or the recruiter on LinkedIn and send the "
    "note below.":
        "قدّم عبر الإعلان ({host})، ثم ابحث عن المدير المعني أو المسؤول عن التوظيف في LinkedIn وأرسل له الرسالة أدناه.",
    "Apply through the company's careers page or the original posting, then send the note below to the recruiter "
    "on LinkedIn.":
        "قدّم عبر صفحة التوظيف في موقع الشركة أو عبر الإعلان الأصلي، ثم أرسل الرسالة أدناه إلى المسؤول عن التوظيف في LinkedIn.",
    "Apply before {deadline} ({n} days left)": "قدّم قبل {deadline} (الأيام المتبقية: {n})",
    "No deadline stated: apply this week, early applications are read first":
        "لا يوجد آخر أجل محدد: قدّم هذا الأسبوع، فالطلبات الأولى تُقرأ أولًا",
    "Send the CV PDF and the motivation letter (Word versions are in the Export menu if you want to edit them)":
        "أرسل السيرة الذاتية بصيغة PDF ورسالة التحفيز (نسخ Word موجودة في قائمة التصدير إذا أردت تعديلها)",
    "Send the LinkedIn note after applying": "أرسل رسالة LinkedIn بعد التقديم",
    "Prepare an answer to each interview question below": "حضّر إجابة لكل سؤال من أسئلة المقابلة أدناه",
    "Do you have a true number for: '{text}…'? (volume, time saved, accuracy, users)":
        "هل لديك رقم حقيقي لـ: «{text}…»؟ (حجم، وقت تم توفيره، دقة، مستخدمون)",
    "Have you used {skill} anywhere (course, project, internship) that is not in your profile yet?":
        "هل استعملت {skill} في مكان ما (درس، مشروع، تربص) غير مذكور بعد في ملفك؟",
    "Headline aimed at the offer: '{headline}'.": "عنوان موجّه إلى العرض: «{headline}».",
    "Profile written as one sentence: your studies, the contract, the start month and the city.":
        "الملف مكتوب في جملة واحدة: دراستك، والعقد، وشهر البداية، والمدينة.",
    "Bullets reordered so the proof of the offer's skills comes first ({items}).":
        "أُعيد ترتيب النقاط لتأتي أدلة مهارات العرض أولًا ({items}).",
    "Projects kept: {kept}. Left out (no link with the offer): {dropped}.":
        "المشاريع المحتفظ بها: {kept}. المستبعدة (لا علاقة لها بالعرض): {dropped}.",
    "Most relevant project first: {name}.": "المشروع الأكثر صلة أولًا: {name}.",
    "Added to your skills (they are in your profile and the offer asks for them): {items}.":
        "أُضيفت إلى مهاراتك (موجودة في ملفك والعرض يطلبها): {items}.",
    "Skills written the way the offer writes them: {items}.": "المهارات مكتوبة كما يكتبها العرض: {items}.",
    "Skills reordered: the offer's keywords first ({items}).": "أُعيد ترتيب المهارات: الكلمات المفتاحية للعرض أولًا ({items}).",
    "Left out of the skills (shown nowhere else on the CV and not asked by the offer): {items}.":
        "حُذفت من المهارات (لا تظهر في أي مكان آخر في السيرة ولا يطلبها العرض): {items}.",
    "Left out of the skills (shown nowhere else on the CV and not asked by the offer): {items} and {n} more.":
        "حُذفت من المهارات (لا تظهر في أي مكان آخر في السيرة ولا يطلبها العرض): {items} و{n} أخرى.",
    "Cut to fit one page: {items}.": "حُذف ليتسع في صفحة واحدة: {items}.",
}

# Values measured by tools/offer_metrics.py and labels the script puts inside its sentences.
VALUES: dict[str, dict[str, str]] = {
    "fr": {
        "PFE / end-of-study internship": "stage PFE / de fin d'études", "internship": "stage",
        "work-study (alternance)": "alternance", "job (full-time / CDI-CDD)": "emploi (temps plein / CDI-CDD)",
        "not stated": "non précisé", "none stated": "non précisé", "unknown": "inconnu",
        "home area": "votre région", "home country (other city)": "votre pays (autre ville)",
        "home country (city not stated)": "votre pays (ville non précisée)", "abroad": "étranger",
        "remote": "télétravail", "hybrid": "hybride", "on-site": "sur site", "remote option": "télétravail possible",
        "ASAP": "dès que possible", "unpaid": "non rémunéré", "none": "aucun",
        "french": "français", "english": "anglais", "german": "allemand", "arabic": "arabe", "spanish": "espagnol",
        "italian": "italien",
        "hiring possibility": "possibilité d'embauche", "mentoring": "encadrement",
        "training / certifications": "formations / certifications", "international": "international",
        "asks the candidate for money": "demande de l'argent au candidat",
        "contact only via WhatsApp/Telegram": "contact seulement par WhatsApp/Telegram",
        "very short / vague offer": "offre très courte / vague",
        "hidden instructions for AI tools (application trap)": "instructions cachées pour les outils d'IA (piège)",
        "PhD mentioned": "doctorat mentionné", "Bac+5 (engineering / master)": "Bac+5 (ingénieur / master)",
        "Bac+3 (bachelor)": "Bac+3 (licence)", "degree": "diplôme", " - completed degree required": " - diplôme obtenu exigé",
        "Contract & level": "Contrat et niveau", "Dates": "Dates", "Location & work permit": "Lieu et permis de travail",
        "Languages": "Langues", "Education": "Formation", "Status": "Statut", "Legitimacy": "Fiabilité",
        "our company": "notre entreprise",
    },
    "ar": {
        "PFE / end-of-study internship": "تربص ختم الدروس (PFE)", "internship": "تربص",
        "work-study (alternance)": "تكوين بالتداول", "job (full-time / CDI-CDD)": "وظيفة (دوام كامل / CDI-CDD)",
        "not stated": "غير محدد", "none stated": "غير محدد", "unknown": "غير معروف",
        "home area": "منطقتك", "home country (other city)": "بلدك (مدينة أخرى)",
        "home country (city not stated)": "بلدك (المدينة غير محددة)", "abroad": "الخارج",
        "remote": "عن بعد", "hybrid": "هجين", "on-site": "حضوري", "remote option": "العمل عن بعد ممكن",
        "ASAP": "في أقرب وقت", "unpaid": "غير مدفوع الأجر", "none": "لا شيء",
        "french": "الفرنسية", "english": "الإنجليزية", "german": "الألمانية", "arabic": "العربية", "spanish": "الإسبانية",
        "italian": "الإيطالية",
        "hiring possibility": "إمكانية الانتداب", "mentoring": "التأطير",
        "training / certifications": "تكوين / شهادات", "international": "دولي",
        "asks the candidate for money": "يطلب مالًا من المترشح",
        "contact only via WhatsApp/Telegram": "التواصل فقط عبر WhatsApp/Telegram",
        "very short / vague offer": "عرض قصير جدًا / مبهم",
        "hidden instructions for AI tools (application trap)": "تعليمات مخفية لأدوات الذكاء الاصطناعي (فخ)",
        "PhD mentioned": "الدكتوراه مذكورة", "Bac+5 (engineering / master)": "باكالوريا + 5 (مهندس / ماجستير)",
        "Bac+3 (bachelor)": "باكالوريا + 3 (إجازة)", "degree": "شهادة", " - completed degree required": " - شهادة مكتملة مطلوبة",
        "Contract & level": "العقد والمستوى", "Dates": "التواريخ", "Location & work permit": "المكان وتصريح العمل",
        "Languages": "اللغات", "Education": "التعليم", "Status": "الحالة", "Legitimacy": "المصداقية",
        "our company": "شركتنا",
    },
}


def lang_of(ui: str | None) -> str:
    ui = (ui or "en").lower()[:2]
    return ui if ui in UI_LANGS else "en"


def tr(ui: str | None, template: str, /, **values) -> str:
    """The translated template, filled with the values ({name} placeholders; any name works, "text" too)."""
    table = {"fr": FR, "ar": AR}.get(lang_of(ui), {})
    s = table.get(template, template)
    return s.format(**values) if values else s


def val(ui: str | None, value) -> str:
    """A measured value ('internship', 'hybrid', 'not stated'...) in the interface language."""
    v = str(value if value is not None else "")
    table = VALUES.get(lang_of(ui))
    if not table:
        return v
    if v in table:
        return table[v]
    suffix = " - completed degree required"
    if v.endswith(suffix) and v[: -len(suffix)] in table:
        return table[v[: -len(suffix)]] + table[suffix]
    return v


def join(items: list[str], ui: str | None) -> str:
    """'a, b and c' in the interface language."""
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    ui = lang_of(ui)
    if ui == "ar":
        return "، ".join(items[:-1]) + " و" + items[-1]
    return ", ".join(items[:-1]) + (" et " if ui == "fr" else " and ") + items[-1]


def comma(items: list[str], ui: str | None) -> str:
    return ("، " if lang_of(ui) == "ar" else ", ").join(i for i in items if i)


def pct(ui: str | None, ratio: float) -> str:
    """60 % in French, 60% elsewhere."""
    n = round(100 * ratio)
    return f"{n} %" if lang_of(ui) == "fr" else f"{n}%"


def months(ui: str | None, lo, hi) -> str:
    """'6 months' / '4 to 6 months' in the interface language ('' when unknown)."""
    if not lo and not hi:
        return ""
    lo, hi = lo or hi, hi or lo
    return tr(ui, "{n} months", n=lo) if lo == hi else tr(ui, "{lo} to {hi} months", lo=lo, hi=hi)


def evidence(ui: str | None, where: str) -> str:
    """'used at Acme (Data intern)' / 'project X' / 'related: …' in the interface language."""
    if lang_of(ui) == "en" or not where:
        return where
    if where.startswith("related: "):
        return tr(ui, "related: {where}", where=evidence(ui, where[9:]))
    if where.startswith("used at "):
        rest = where[8:]
        if rest.endswith(")") and " (" in rest:
            org, role = rest[:-1].split(" (", 1)
            return tr(ui, "used at {org} ({role})", org=org, role=role)
        return tr(ui, "used at {org}", org=rest)
    if where.startswith("project "):
        return tr(ui, "project {name}", name=where[8:])
    return tr(ui, where)
