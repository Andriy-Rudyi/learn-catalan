"""The terms of use at /terms, in every interface language.

They must stay true to the site: free, no payments (teachers and learners
agree on theirs between themselves, flaskblog/teachers); accounts from 14 (as
the privacy policy); the open API and its limit (API_RATE_LIMIT, the
developers page); data from open sources keeps its licence (README, "Data
sources and licences"), so only the site's own material is "all rights
reserved"; contributions (suggested words, translations, comments) stay
after an account is deleted (users/accounts.py). Change them with the
code, and the date: UPDATED. Placeholders as in privacy.values().
"""

from flaskblog.main import privacy

UPDATED = '2026-12-28'

UK = [
    ('about', 'Про сайт',
     '<p>Learn Catalan — безкоштовний сайт для вивчення мов, який веде {name}. Користуючись сайтом, ви '
     'погоджуєтеся з цими умовами. Як ми працюємо з вашими даними, описано в '
     '<a href="{privacy}">політиці приватності</a>.</p>'),
    ('account', 'Акаунт',
     '<ul>'
     '<li>Створити акаунт можна з 14 років; молодшим — лише зі згоди батьків.</li>'
     '<li>Один акаунт — для однієї людини. Бережіть свій пароль і вхід через Telegram чи Google: дії з '
     'вашого акаунта вважаються вашими.</li>'
     '<li>Видалити акаунт можна будь-коли на сторінці <a href="{account}">«Моя сторінка»</a>.</li>'
     '<li>Ми можемо обмежити або закрити акаунт, який порушує ці умови.</li>'
     '</ul>'),
    ('rules', 'Що не можна робити',
     '<ul>'
     '<li>Масово копіювати сайт: автоматично завантажувати сторінки, словник чи аудіо в обхід '
     '<a href="{developers}">API для розробників</a> або понад його ліміти.</li>'
     '<li>Створювати акаунти автоматично, підбирати чужі паролі, навантажувати чи ламати сайт.</li>'
     '<li>Надсилати незаконне, образливе, чуже без дозволу або рекламу в пропозиціях, перекладах і '
     'коментарях.</li>'
     '</ul>'),
    ('content', 'Чий контент',
     '<p>Уроки, вправи, тексти, переклади, озвучка, дизайн і код сайту належать проєкту: їх не можна '
     'копіювати чи поширювати без дозволу. Уроки, які сайт пропонує завантажити в PDF, можна друкувати '
     'й роздавати для навчання і занять у класі, безкоштовно й з указанням джерела; продавати їх чи '
     'викладати на інших сайтах не можна. Частина даних (наприклад, слова й переклади з Вікісловника, '
     'Apertium, Softcatalà, дієвідміна) походить з відкритих джерел: вони лишаються під своїми ліцензіями, '
     'і ці частини можна використовувати за їхніми умовами. Перелік джерел — на сторінці '
     '<a href="{developers}">API для розробників</a>.</p>'),
    ('yours', 'Ваш контент',
     '<p>Ваш словник і конспекти належать вам; ми зберігаємо їх лише для того, щоб вони були у вас. '
     'Надсилаючи пропозиції слів, переклади або коментарі, ви підтверджуєте, що маєте на них право, і '
     'дозволяєте проєкту безкоштовно, безстроково й без обмежень за територією використовувати, редагувати '
     'й публікувати їх як частину сайту та його матеріалів. Після видалення акаунта вони лишаються на сайті '
     'без вашого імені.</p>'),
    ('teachers', 'Викладачі й учні',
     '<p>Сайт лише знайомить викладачів з учнями. Викладати можна з 18 років, а в анкеті треба писати '
     'правду. Редактори читають анкети перед публікацією, але не перевіряють документів і можуть зняти '
     'анкету. Про час, ціну, оплату й скасування уроку викладач і учень домовляються між собою: сайт не є '
     'стороною цієї домовленості, не приймає оплати й не бере комісії. Податки зі свого заробітку викладач'
     ' сплачує сам. Учень до 18 років пише викладачу лише з відома батьків.</p>'),
    ('api', 'API для розробників',
     '<p>Відкрите API можна використовувати в межах лімітів, описаних на сторінці '
     '<a href="{developers}">API для розробників</a>, і з указанням джерела. Ми можемо змінити ліміти або '
     'закрити доступ тому, хто ними зловживає.</p>'),
    ('ai', 'Функції ШІ з вашим ключем',
     '<p>Розпізнавання конспектів, переклад виділеного тексту і ШІ-помічник працюють лише з вашим власним ключем до '
     'сервісу ШІ. Ви користуєтеся цим сервісом за його умовами й самі оплачуєте його рахунки. Відповіді ШІ '
     'можуть бути неточними.</p>'),
    ('warranty', 'Без гарантій',
     '<p>Сайт безкоштовний і надається «як є». Ми стараємося, щоб матеріали були правильні, але в них '
     'можуть траплятися помилки, а сайт може бути тимчасово недоступний. Наскільки дозволяє закон, ми не '
     'відповідаємо за непрямі збитки від користування сайтом. Ваші права споживача, які закон не дозволяє '
     'обмежити, від цього не змінюються.</p>'),
    ('law', 'Право і зміни',
     '<p>Ці умови регулює право Іспанії; якщо ви споживач, у вас лишається захист, який дає закон вашої '
     'країни. Коли умови зміняться, ми оновимо дату нижче, а про суттєві зміни повідомимо на сайті. Питання '
     'надсилайте на <a href="mailto:{email}">{email}</a>.</p>'),
]

EN = [
    ('about', 'About the site',
     '<p>Learn Catalan is a free site for learning languages, run by {name}. By using the site you agree to '
     'these terms. How we handle your data is described in the <a href="{privacy}">privacy policy</a>.</p>'),
    ('account', 'Your account',
     '<ul>'
     '<li>You can create an account from the age of 14; younger people only with their parents’ consent.</li>'
     '<li>One account is for one person. Keep your password and your Telegram or Google login safe: what is '
     'done from your account counts as done by you.</li>'
     '<li>You can delete your account at any time on the <a href="{account}">“My account”</a> page.</li>'
     '<li>We may limit or close an account that breaks these terms.</li>'
     '</ul>'),
    ('rules', 'What is not allowed',
     '<ul>'
     '<li>Copying the site in bulk: downloading pages, the dictionary or audio automatically, around the '
     '<a href="{developers}">developer API</a> or beyond its limits.</li>'
     '<li>Creating accounts automatically, guessing other people’s passwords, overloading or breaking the '
     'site.</li>'
     '<li>Sending anything illegal, offensive, someone else’s without permission, or advertising in '
     'suggestions, translations and comments.</li>'
     '</ul>'),
    ('content', 'Whose content',
     '<p>The lessons, exercises, texts, translations, audio, design and code of the site belong to the '
     'project: they may not be copied or shared without permission. Lessons the site offers as PDF may be '
     'printed and handed out for learning and in class, free of charge and naming the source; they may not '
     'be sold or put on other websites. Some data (for example words and '
     'translations from Wiktionary, Apertium, Softcatalà, the verb conjugations) comes from open sources: it '
     'keeps its own licences, and those parts may be used under their terms. The sources are listed on the '
     '<a href="{developers}">developer API</a> page.</p>'),
    ('yours', 'Your content',
     '<p>Your dictionary and notes are yours; we keep them only so that you have them. By sending suggested '
     'words, translations or comments you confirm that you have the right to them, and you allow the project '
     'to use, edit and publish them as part of the site and its materials, free of charge, without time limit '
     'and worldwide. After your account is deleted they stay on the site without your name.</p>'),
    ('teachers', 'Teachers and students',
     '<p>The site only introduces teachers and students to each other. Teachers must be at least 18 and '
     'tell the truth on their page. Editors read the pages before publishing them but do not check '
     'documents, and may take a page down. The time, price, payment and cancellation of a lesson are '
     'agreed between the teacher and the student: the site is not a party to that agreement, takes no '
     'payments and no commission. Teachers pay the taxes on what they earn. A student under 18 writes to a'
     ' teacher only with their parents’ knowledge.</p>'),
    ('api', 'The developer API',
     '<p>The open API may be used within the limits described on the <a href="{developers}">developer '
     'API</a> page, crediting the source. We may change the limits or close access to anyone who abuses '
     'them.</p>'),
    ('ai', 'AI features with your own key',
     '<p>Reading notes from photos, translating selected text and the AI assistant work only with your own key for an AI '
     'service. You use that service under its terms and pay its bills yourself. AI answers may be '
     'inaccurate.</p>'),
    ('warranty', 'No guarantees',
     '<p>The site is free and provided “as is”. We do our best for the material to be correct, but it may '
     'contain mistakes, and the site may be unavailable at times. As far as the law allows, we are not liable '
     'for indirect damage from using the site. Your consumer rights that the law does not allow to be limited '
     'are not affected.</p>'),
    ('law', 'Law and changes',
     '<p>These terms are governed by Spanish law; if you are a consumer, you keep the protection the law of '
     'your country gives you. When the terms change we update the date below, and we announce important '
     'changes on the site. Send questions to <a href="mailto:{email}">{email}</a>.</p>'),
]

ES = [
    ('about', 'Sobre el sitio',
     '<p>Learn Catalan es un sitio gratuito para aprender idiomas, gestionado por {name}. Al usar el sitio '
     'aceptas estas condiciones. Cómo tratamos tus datos se describe en la '
     '<a href="{privacy}">política de privacidad</a>.</p>'),
    ('account', 'Tu cuenta',
     '<ul>'
     '<li>Puedes crear una cuenta a partir de los 14 años; los menores, solo con el consentimiento de sus '
     'padres.</li>'
     '<li>Una cuenta es para una persona. Protege tu contraseña y tu acceso con Telegram o Google: lo que se '
     'hace desde tu cuenta cuenta como hecho por ti.</li>'
     '<li>Puedes eliminar tu cuenta en cualquier momento en <a href="{account}">«Mi cuenta»</a>.</li>'
     '<li>Podemos limitar o cerrar una cuenta que incumpla estas condiciones.</li>'
     '</ul>'),
    ('rules', 'Qué no está permitido',
     '<ul>'
     '<li>Copiar el sitio de forma masiva: descargar páginas, el diccionario o el audio automáticamente, '
     'sorteando la <a href="{developers}">API para desarrolladores</a> o superando sus límites.</li>'
     '<li>Crear cuentas automáticamente, adivinar contraseñas ajenas, sobrecargar o dañar el sitio.</li>'
     '<li>Enviar contenido ilegal, ofensivo, ajeno sin permiso o publicidad en propuestas, traducciones y '
     'comentarios.</li>'
     '</ul>'),
    ('content', 'De quién es el contenido',
     '<p>Las lecciones, ejercicios, textos, traducciones, audio, diseño y código del sitio pertenecen al '
     'proyecto: no se pueden copiar ni difundir sin permiso. Las lecciones que el sitio ofrece en PDF se '
     'pueden imprimir y repartir para aprender y en clase, gratis y citando la fuente; no se pueden vender '
     'ni publicar en otros sitios web. Algunos datos (por ejemplo palabras y '
     'traducciones de Wikcionario, Apertium, Softcatalà, la conjugación de verbos) proceden de fuentes '
     'abiertas: conservan sus licencias, y esas partes pueden usarse según sus condiciones. Las fuentes '
     'figuran en la página de la <a href="{developers}">API para desarrolladores</a>.</p>'),
    ('yours', 'Tu contenido',
     '<p>Tu diccionario y tus apuntes son tuyos; los guardamos solo para que los tengas. Al enviar propuestas '
     'de palabras, traducciones o comentarios confirmas que tienes derecho sobre ellos y permites al proyecto '
     'usarlos, editarlos y publicarlos como parte del sitio y sus materiales, de forma gratuita, sin límite de '
     'tiempo y en todo el mundo. Si eliminas tu cuenta, se quedan en el sitio sin tu nombre.</p>'),
    ('teachers', 'Profesores y alumnos',
     '<p>El sitio solo pone en contacto a profesores y alumnos. Los profesores deben tener al menos 18 '
     'años y decir la verdad en su ficha. Los editores leen las fichas antes de publicarlas, pero no '
     'comprueban documentos, y pueden retirarlas. El horario, el precio, el pago y la cancelación de una '
     'clase los acuerdan el profesor y el alumno: el sitio no es parte de ese acuerdo, no gestiona pagos '
     'ni cobra comisión. Cada profesor paga los impuestos de lo que gana. Un alumno menor de 18 años '
     'escribe a un profesor solo si sus padres lo saben.</p>'),
    ('api', 'La API para desarrolladores',
     '<p>La API abierta puede usarse dentro de los límites descritos en la página de la '
     '<a href="{developers}">API para desarrolladores</a>, citando la fuente. Podemos cambiar los límites o '
     'cerrar el acceso a quien abuse de ellos.</p>'),
    ('ai', 'Funciones de IA con tu clave',
     '<p>El reconocimiento de apuntes, la traducción del texto seleccionado y el asistente de IA solo funcionan con tu propia '
     'clave de un servicio de IA. Usas ese servicio según sus condiciones y pagas tú sus facturas. Las '
     'respuestas de la IA pueden ser inexactas.</p>'),
    ('warranty', 'Sin garantías',
     '<p>El sitio es gratuito y se ofrece «tal cual». Procuramos que los materiales sean correctos, pero '
     'pueden contener errores, y el sitio puede no estar disponible a veces. En la medida en que lo permita '
     'la ley, no respondemos de daños indirectos por el uso del sitio. Esto no afecta a tus derechos como '
     'consumidor que la ley no permite limitar.</p>'),
    ('law', 'Ley aplicable y cambios',
     '<p>Estas condiciones se rigen por la ley española; si eres consumidor, conservas la protección que te '
     'da la ley de tu país. Cuando cambien, actualizaremos la fecha de abajo y avisaremos de los cambios '
     'importantes en el sitio. Envía tus preguntas a <a href="mailto:{email}">{email}</a>.</p>'),
]

FR = [
    ('about', 'À propos du site',
     '<p>Learn Catalan est un site gratuit d’apprentissage des langues, géré par {name}. En utilisant le '
     'site, vous acceptez ces conditions. La façon dont nous traitons vos données est décrite dans la '
     '<a href="{privacy}">politique de confidentialité</a>.</p>'),
    ('account', 'Votre compte',
     '<ul>'
     '<li>Vous pouvez créer un compte à partir de 14 ans ; les plus jeunes, uniquement avec l’accord de '
     'leurs parents.</li>'
     '<li>Un compte est destiné à une seule personne. Protégez votre mot de passe et votre connexion Telegram '
     'ou Google : ce qui est fait depuis votre compte est considéré comme fait par vous.</li>'
     '<li>Vous pouvez supprimer votre compte à tout moment sur <a href="{account}">« Mon compte »</a>.</li>'
     '<li>Nous pouvons limiter ou fermer un compte qui enfreint ces conditions.</li>'
     '</ul>'),
    ('rules', 'Ce qui est interdit',
     '<ul>'
     '<li>Copier le site en masse : télécharger automatiquement des pages, le dictionnaire ou l’audio en '
     'contournant l’<a href="{developers}">API pour les développeurs</a> ou au-delà de ses limites.</li>'
     '<li>Créer des comptes automatiquement, deviner les mots de passe d’autrui, surcharger ou endommager le '
     'site.</li>'
     '<li>Envoyer des contenus illégaux, offensants, appartenant à autrui sans autorisation, ou de la '
     'publicité dans les propositions, traductions et commentaires.</li>'
     '</ul>'),
    ('content', 'À qui appartient le contenu',
     '<p>Les leçons, exercices, textes, traductions, enregistrements audio, la conception et le code du site '
     'appartiennent au projet : ils ne peuvent être copiés ni diffusés sans autorisation. Les leçons que le '
     'site propose en PDF peuvent être imprimées et distribuées pour apprendre et en classe, gratuitement '
     'et en citant la source ; elles ne peuvent être ni vendues ni publiées sur d’autres sites. Certaines données '
     '(par exemple des mots et traductions du Wiktionnaire, d’Apertium, de Softcatalà, la conjugaison des '
     'verbes) proviennent de sources ouvertes : elles gardent leurs licences, et ces parties peuvent être '
     'utilisées selon leurs conditions. Les sources sont indiquées sur la page de l’'
     '<a href="{developers}">API pour les développeurs</a>.</p>'),
    ('yours', 'Votre contenu',
     '<p>Votre dictionnaire et vos notes vous appartiennent ; nous les conservons uniquement pour que vous '
     'les ayez. En envoyant des propositions de mots, des traductions ou des commentaires, vous confirmez en '
     'avoir le droit et autorisez le projet à les utiliser, les modifier et les publier dans le cadre du site '
     'et de ses contenus, gratuitement, sans limite de durée et dans le monde entier. Après la suppression de '
     'votre compte, ils restent sur le site sans votre nom.</p>'),
    ('teachers', 'Professeurs et élèves',
     '<p>Le site met seulement en relation professeurs et élèves. Les professeurs doivent avoir au moins '
     '18 ans et dire la vérité dans leur fiche. Les éditeurs lisent les fiches avant de les publier mais '
     'ne vérifient pas les documents, et peuvent les retirer. L’horaire, le prix, le paiement et '
     'l’annulation d’un cours sont convenus entre le professeur et l’élève : le site n’est pas partie à '
     'cet accord, n’encaisse aucun paiement et ne prend pas de commission. Chaque professeur paie les '
     'impôts sur ses revenus. Un élève de moins de 18 ans n’écrit à un professeur que si ses parents le '
     'savent.</p>'),
    ('api', 'L’API pour les développeurs',
     '<p>L’API ouverte peut être utilisée dans les limites décrites sur la page de l’'
     '<a href="{developers}">API pour les développeurs</a>, en citant la source. Nous pouvons modifier les '
     'limites ou couper l’accès à quiconque en abuse.</p>'),
    ('ai', 'Fonctions d’IA avec votre clé',
     '<p>La lecture des notes en photo, la traduction du texte sélectionné et l’assistant IA ne fonctionnent qu’avec votre '
     'propre clé d’un service d’IA. Vous utilisez ce service selon ses conditions et payez vous-même ses '
     'factures. Les réponses de l’IA peuvent être inexactes.</p>'),
    ('warranty', 'Sans garantie',
     '<p>Le site est gratuit et fourni « en l’état ». Nous faisons de notre mieux pour que les contenus '
     'soient exacts, mais ils peuvent contenir des erreurs, et le site peut être parfois indisponible. Dans '
     'la mesure permise par la loi, nous ne sommes pas responsables des dommages indirects liés à '
     'l’utilisation du site. Vos droits de consommateur que la loi ne permet pas de limiter ne sont pas '
     'affectés.</p>'),
    ('law', 'Droit applicable et modifications',
     '<p>Ces conditions sont régies par le droit espagnol ; si vous êtes consommateur, vous gardez la '
     'protection que vous accorde la loi de votre pays. Quand elles changent, nous mettons à jour la date '
     'ci-dessous et annonçons les changements importants sur le site. Envoyez vos questions à '
     '<a href="mailto:{email}">{email}</a>.</p>'),
]

CA = [
    ('about', 'Sobre el lloc',
     '<p>Learn Catalan és un lloc gratuït per aprendre idiomes, gestionat per {name}. Si fas servir el lloc, '
     'acceptes aquestes condicions. Com tractem les teves dades es descriu a la '
     '<a href="{privacy}">política de privacitat</a>.</p>'),
    ('account', 'El teu compte',
     '<ul>'
     '<li>Pots crear un compte a partir dels 14 anys; els menors, només amb el consentiment dels pares.</li>'
     '<li>Un compte és per a una persona. Protegeix la contrasenya i l’accés amb Telegram o Google: el que '
     'es fa des del teu compte compta com a fet per tu.</li>'
     '<li>Pots eliminar el compte en qualsevol moment a <a href="{account}">«El meu compte»</a>.</li>'
     '<li>Podem limitar o tancar un compte que incompleixi aquestes condicions.</li>'
     '</ul>'),
    ('rules', 'Què no es pot fer',
     '<ul>'
     '<li>Copiar el lloc de manera massiva: baixar pàgines, el diccionari o l’àudio automàticament, saltant-se '
     'l’<a href="{developers}">API per a desenvolupadors</a> o superant-ne els límits.</li>'
     '<li>Crear comptes automàticament, endevinar contrasenyes d’altres, sobrecarregar o fer malbé el '
     'lloc.</li>'
     '<li>Enviar contingut il·legal, ofensiu, d’altres sense permís o publicitat en propostes, traduccions i '
     'comentaris.</li>'
     '</ul>'),
    ('content', 'De qui és el contingut',
     '<p>Les lliçons, exercicis, textos, traduccions, àudio, disseny i codi del lloc són del projecte: no es '
     'poden copiar ni difondre sense permís. Les lliçons que el lloc ofereix en PDF es poden imprimir i '
     'repartir per aprendre i a classe, de franc i citant la font; no es poden vendre ni publicar en altres '
     'llocs web. Algunes dades (per exemple paraules i traduccions del '
     'Viccionari, Apertium, Softcatalà, la conjugació verbal) provenen de fonts obertes: conserven les seves '
     'llicències, i aquestes parts es poden fer servir segons les seves condicions. Les fonts es detallen a '
     'la pàgina de l’<a href="{developers}">API per a desenvolupadors</a>.</p>'),
    ('yours', 'El teu contingut',
     '<p>El teu diccionari i els teus apunts són teus; els guardem només perquè els tinguis. En enviar '
     'propostes de paraules, traduccions o comentaris, confirmes que en tens el dret i permets al projecte '
     'fer-los servir, editar-los i publicar-los com a part del lloc i dels seus materials, de manera '
     'gratuïta, sense límit de temps i a tot el món. Si elimines el compte, es queden al lloc sense el teu '
     'nom.</p>'),
    ('teachers', 'Professors i alumnes',
     '<p>El lloc només posa en contacte professors i alumnes. Els professors han de tenir almenys 18 anys '
     'i dir la veritat a la fitxa. Els editors llegeixen les fitxes abans de publicar-les, però no '
     'comproven documents, i poden retirar-les. L’horari, el preu, el pagament i la cancel·lació d’una '
     'classe els acorden el professor i l’alumne: el lloc no és part d’aquest acord, no gestiona pagaments'
     ' ni cobra comissió. Cada professor paga els impostos del que guanya. Un alumne menor de 18 anys '
     'escriu a un professor només si els pares ho saben.</p>'),
    ('api', 'L’API per a desenvolupadors',
     '<p>L’API oberta es pot fer servir dins dels límits descrits a la pàgina de l’'
     '<a href="{developers}">API per a desenvolupadors</a>, citant la font. Podem canviar els límits o tancar '
     'l’accés a qui n’abusi.</p>'),
    ('ai', 'Funcions d’IA amb la teva clau',
     '<p>El reconeixement d’apunts, la traducció del text seleccionat i l’assistent d’IA només funcionen amb la teva pròpia '
     'clau d’un servei d’IA. Fas servir aquest servei segons les seves condicions i en pagues tu les '
     'factures. Les respostes de la IA poden ser inexactes.</p>'),
    ('warranty', 'Sense garanties',
     '<p>El lloc és gratuït i s’ofereix «tal com és». Procurem que els materials siguin correctes, però hi '
     'pot haver errors, i el lloc pot no estar disponible de vegades. En la mesura que ho permeti la llei, no '
     'responem dels danys indirectes de l’ús del lloc. Això no afecta els teus drets com a consumidor que la '
     'llei no permet limitar.</p>'),
    ('law', 'Llei aplicable i canvis',
     '<p>Aquestes condicions es regeixen per la llei espanyola; si ets consumidor, conserves la protecció que '
     'et dona la llei del teu país. Quan canviïn, actualitzarem la data de sota i avisarem dels canvis '
     'importants al lloc. Envia les preguntes a <a href="mailto:{email}">{email}</a>.</p>'),
]

DE = [
    ('about', 'Über die Website',
     '<p>Learn Catalan ist eine kostenlose Website zum Sprachenlernen, betrieben von {name}. Mit der Nutzung '
     'der Website stimmen Sie diesen Bedingungen zu. Wie wir mit Ihren Daten umgehen, steht in der '
     '<a href="{privacy}">Datenschutzerklärung</a>.</p>'),
    ('account', 'Ihr Konto',
     '<ul>'
     '<li>Ein Konto können Sie ab 14 Jahren erstellen; Jüngere nur mit Einwilligung der Eltern.</li>'
     '<li>Ein Konto ist für eine Person. Schützen Sie Ihr Passwort und Ihre Anmeldung über Telegram oder '
     'Google: Was über Ihr Konto geschieht, gilt als von Ihnen getan.</li>'
     '<li>Sie können Ihr Konto jederzeit auf der Seite <a href="{account}">„Mein Konto“</a> löschen.</li>'
     '<li>Ein Konto, das gegen diese Bedingungen verstößt, können wir einschränken oder schließen.</li>'
     '</ul>'),
    ('rules', 'Was nicht erlaubt ist',
     '<ul>'
     '<li>Die Website massenhaft zu kopieren: Seiten, das Wörterbuch oder Audiodateien automatisch '
     'herunterzuladen, an der <a href="{developers}">API für Entwickler</a> vorbei oder über ihre Grenzen '
     'hinaus.</li>'
     '<li>Konten automatisch zu erstellen, fremde Passwörter zu erraten, die Website zu überlasten oder zu '
     'beschädigen.</li>'
     '<li>In Vorschlägen, Übersetzungen und Kommentaren Rechtswidriges, Beleidigendes, Fremdes ohne Erlaubnis '
     'oder Werbung zu senden.</li>'
     '</ul>'),
    ('content', 'Wem die Inhalte gehören',
     '<p>Lektionen, Übungen, Texte, Übersetzungen, Audiodateien, Gestaltung und Code der Website gehören dem '
     'Projekt: Sie dürfen ohne Erlaubnis nicht kopiert oder verbreitet werden. Lektionen, die die Website '
     'als PDF anbietet, dürfen zum Lernen und im Unterricht ausgedruckt und verteilt werden, kostenlos und '
     'mit Quellenangabe; verkaufen oder auf anderen Websites veröffentlichen darf man sie nicht. Ein Teil der Daten (zum Beispiel '
     'Wörter und Übersetzungen aus Wiktionary, Apertium, Softcatalà, die Verbkonjugationen) stammt aus offenen '
     'Quellen: Für sie gelten deren Lizenzen, und diese Teile dürfen zu deren Bedingungen genutzt werden. Die '
     'Quellen sind auf der Seite <a href="{developers}">API für Entwickler</a> aufgeführt.</p>'),
    ('yours', 'Ihre Inhalte',
     '<p>Ihr Wörterbuch und Ihre Notizen gehören Ihnen; wir speichern sie nur, damit Sie sie haben. Wenn Sie '
     'Wörter, Übersetzungen oder Kommentare einsenden, bestätigen Sie, dass Sie die Rechte daran haben, und '
     'erlauben dem Projekt, sie als Teil der Website und ihrer Materialien kostenlos, zeitlich unbegrenzt und '
     'weltweit zu nutzen, zu bearbeiten und zu veröffentlichen. Nach der Löschung Ihres Kontos bleiben sie ohne '
     'Ihren Namen auf der Website.</p>'),
    ('teachers', 'Lehrkräfte und Lernende',
     '<p>Die Website bringt Lehrkräfte und Lernende nur in Kontakt. Lehrkräfte müssen mindestens 18 Jahre '
     'alt sein und in ihrem Profil die Wahrheit angeben. Die Redaktion liest die Profile vor der '
     'Veröffentlichung, prüft aber keine Dokumente, und kann Profile entfernen. Zeit, Preis, Bezahlung und'
     ' Absage einer Stunde vereinbaren Lehrkraft und lernende Person untereinander: Die Website ist nicht '
     'Partei dieser Vereinbarung, nimmt keine Zahlungen an und verlangt keine Provision. Ihre Einkünfte '
     'versteuern Lehrkräfte selbst. Lernende unter 18 Jahren schreiben einer Lehrkraft nur mit Wissen '
     'ihrer Eltern.</p>'),
    ('api', 'Die API für Entwickler',
     '<p>Die offene API darf innerhalb der Grenzen genutzt werden, die auf der Seite '
     '<a href="{developers}">API für Entwickler</a> beschrieben sind, mit Angabe der Quelle. Wir können die '
     'Grenzen ändern oder den Zugang bei Missbrauch sperren.</p>'),
    ('ai', 'KI-Funktionen mit Ihrem eigenen Schlüssel',
     '<p>Das Einlesen von Notizen aus Fotos, die Übersetzung markierter Stellen und der KI-Assistent funktionieren nur mit Ihrem '
     'eigenen Schlüssel für einen KI-Dienst. Sie nutzen diesen Dienst zu seinen Bedingungen und bezahlen seine '
     'Rechnungen selbst. Antworten der KI können ungenau sein.</p>'),
    ('warranty', 'Keine Gewährleistung',
     '<p>Die Website ist kostenlos und wird so bereitgestellt, wie sie ist. Wir bemühen uns, dass die Inhalte '
     'stimmen, aber sie können Fehler enthalten, und die Website kann zeitweise nicht erreichbar sein. Soweit '
     'das Gesetz es erlaubt, haften wir nicht für mittelbare Schäden aus der Nutzung der Website. Ihre '
     'Verbraucherrechte, die gesetzlich nicht eingeschränkt werden dürfen, bleiben unberührt.</p>'),
    ('law', 'Anwendbares Recht und Änderungen',
     '<p>Für diese Bedingungen gilt spanisches Recht; als Verbraucher behalten Sie den Schutz, den Ihnen das '
     'Recht Ihres Landes gewährt. Wenn sich die Bedingungen ändern, aktualisieren wir das Datum unten; wichtige '
     'Änderungen kündigen wir auf der Website an. Fragen senden Sie an '
     '<a href="mailto:{email}">{email}</a>.</p>'),
]

BY_LANGUAGE = {'uk': UK, 'en': EN, 'es': ES, 'fr': FR, 'ca': CA, 'de': DE}


def sections(locale=None):
    """The terms' sections in the interface language (English otherwise)."""
    return privacy.fill(BY_LANGUAGE, locale)
