"""The privacy policy at /privacy, in every interface language.

What it says must stay true to the code: what is kept (models.py), where it
goes (Render and Supabase in Frankfurt, audio on Cloudflare R2, encrypted
backups as GitHub artifacts, the AI provider of the person's own key, Google
and Telegram when they log in with them, the browser's push service and
Telegram for the reading reminders), the cookies (security.py, i18n)
and the account's deletion (users.routes.delete_account). Change it with
them, and the date: UPDATED.

The site is run by the project's team unless LEGAL_NAME names someone.
Bodies are HTML; ``{name}``, ``{email}``, ``{account}``, ``{export}`` and
``{aepd}`` are filled in by ``sections()``.
"""

from flask import current_app, url_for

from flaskblog.i18n import get_locale

UPDATED = '2027-01-02'

UK = [
    ('who', 'Хто відповідає за ваші дані',
     '<p>Сайт веде {name}. З будь-яким питанням про ваші дані пишіть на '
     '<a href="mailto:{email}">{email}</a>.</p>'),
    ('what', 'Які дані ми зберігаємо і навіщо',
     '<ul>'
     '<li><strong>Акаунт:</strong> ім’я користувача, email, пароль (лише у вигляді незворотного хешу bcrypt), '
     'фото профілю, якщо ви його завантажили. Потрібні, щоб ви могли входити й мати свій словник.</li>'
     '<li><strong>Вхід через Telegram або Google:</strong> номер вашого акаунта в Telegram або Google, ім’я й '
     'username, які вони передають, і email від Google. Лише щоб упізнати вас під час входу.</li>'
     '<li><strong>Навчання:</strong> слова в «Моєму словнику», розклад їх повторення, ваші конспекти '
     '(текст і слова з них) і нотатки до книг. Це ваші матеріали: їх бачите тільки ви.</li>'
     '<li><strong>Читання й нагадування:</strong> які книги ви читаєте і скільки прочитали, щоб продовжити з '
     'того самого місця. Якщо ви поставили нагадування: його розклад, ваш часовий пояс і адреса сповіщень '
     'вашого браузера. Це теж бачите тільки ви. Якщо ви читаєте книжку разом '
     'з кимось, ця людина бачить ваше ім’я, фото й скільки ви прочитали саме в цій книжці, доки один із вас '
     'не припинить. Повідомлення, які ви пишете одне одному під розділами, бачите лише ви двоє; коли хтось '
     'припиняє читати разом або видаляє акаунт, вони зникають.</li>'
     '<li><strong>Ваші ключі ШІ:</strong> якщо ви додали власний ключ до сервісу ШІ, ми зберігаємо його '
     'зашифрованим і показуємо лише останні символи.</li>'
     '<li><strong>Те, що ви надсилаєте на сайт:</strong> пропозиції слів і перекладів, коментарі. Вони '
     'можуть бути видимі іншим. Запропоновані книги, відео, уроки та інше й повідомлення про помилки бачите лише ви й редактори сайту.</li>'
     '<li><strong>Анкета викладача й запити на уроки:</strong> анкету (ім’я, фото, досвід, ціна) після '
     'перевірки бачать усі; запит із вашим повідомленням і контактом бачить лише викладач, якому ви його '
     'надіслали.</li>'
     '<li><strong>Технічні дані:</strong> IP-адреса й адреса сторінки в журналах сервера, лічильник невдалих '
     'спроб входу (у пам’яті сервера, кілька хвилин). Потрібні для безпеки й пошуку помилок.</li>'
     '</ul>'
     '<p>Фото конспектів ми не зберігаємо: їх надсилають сервісу ШІ, отримують текст, і фото зникає. '
     'Розмов із ШІ-помічником сайт теж не зберігає: вони лишаються у вкладці вашого браузера. PDF, який ви '
     'відкриваєте на сторінці «Текст», і його текст ми не зберігаємо: лише список слів, яких немає в нашому '
     'словнику, без вашого імені.</p>'),
    ('basis', 'На якій підставі',
     '<p>Акаунт і навчальні функції: це послуга, яку ви просите (виконання договору, ст. 6(1)(b) GDPR). '
     'Безпека й журнали сервера: наш законний інтерес захищати сайт (ст. 6(1)(f)). Вхід через Telegram '
     'чи Google і надсилання тексту або фото сервісу ШІ: тільки коли ви самі це робите.</p>'),
    ('share', 'Кому передаються дані',
     '<p>Ми не продаємо дані, не показуємо рекламу і не ставимо рекламних чи аналітичних трекерів. Дані '
     'обробляють лише сервіси, без яких сайт не працює:</p>'
     '<ul>'
     '<li><strong>Render</strong> (сервер сайту) і <strong>Supabase</strong> (база даних): обидва у '
     'Франкфурті, ЄС.</li>'
     '<li><strong>Cloudflare</strong> і <strong>GitHub</strong>: віддають аудіофайли; GitHub також зберігає '
     'зашифровані нічні копії бази (90 днів).</li>'
     '<li><strong>Google</strong> і <strong>Telegram</strong>: лише якщо ви входите через них або '
     'відкриваєте сайт у Telegram.</li>'
     '<li><strong>YouTube</strong> (Google): лише якщо ви запускаєте відео в уроці чи анкеті викладача; до натискання нічого '
     'звідти не завантажується.</li>'
     '<li><strong>Сервіс сповіщень вашого браузера</strong> (Google, Mozilla, Apple або Microsoft): лише якщо '
     'ви ввімкнули нагадування; він отримує порожній сигнал без тексту. Якщо ви вибрали Telegram, текст '
     'нагадування з назвою книги надсилає він.</li>'
     '<li><strong>Сервіс ШІ, ключ якого ви додали</strong> (наприклад, Google Gemini, OpenAI, Anthropic): '
     'отримує фото конспекту, виділений текст або вашу розмову з ШІ-помічником (і назву '
     'сторінки, на якій ви його відкрили), тільки коли ви натискаєте '
     'кнопку, і обробляє їх за '
     'власними умовами.</li>'
     '<li><strong>Поштовий сервіс:</strong> надсилає листи для підтвердження email, зміни пароля '
     'й про запити на уроки.</li>'
     '</ul>'
     '<p>Деякі з цих сервісів розташовані поза ЄС (зокрема в США). Тоді передача спирається на рішення '
     'Єврокомісії про адекватність (EU-US Data Privacy Framework) або на стандартні договірні положення.</p>'),
    ('cookies', 'Cookie',
     '<p>Сайт ставить лише потрібні для роботи cookie: сесію входу, «запам’ятати мене» (до року) і вибрану '
     'мову інтерфейсу (рік). У сховищі браузера він тримає вибрану тему і позначку, що сайт відкрито в '
     'Telegram. Рекламних і аналітичних cookie немає, тож згода на них не потрібна. На сторінках входу '
     'кнопки Google і Telegram завантажуються з їхніх серверів.</p>'),
    ('keep', 'Скільки ми зберігаємо',
     '<p>Акаунт і все, що з ним пов’язано, поки ви його не видалите. Після видалення дані зникають із '
     'бази одразу, а з зашифрованих копій — протягом 90 днів. Журнали сервера зберігаються недовго, як '
     'встановлює хостинг.</p>'),
    ('rights', 'Ваші права',
     '<p>Ви можете отримати копію своїх даних, виправити їх, видалити, обмежити або заперечити проти '
     'обробки, забрати свої дані (свій словник можна завантажити як <a href="{export}">CSV</a>) і відкликати '
     'згоду. Більшість змін — на сторінці <a href="{account}">«Моя сторінка»</a>, там же кнопка «Видалити '
     'акаунт». Для решти напишіть на <a href="mailto:{email}">{email}</a>. Якщо вважаєте, що ми порушуємо '
     'ваші права, можете поскаржитися до Іспанського агентства із захисту даних (AEPD, '
     '<a href="{aepd}" rel="noopener">aepd.es</a>).</p>'),
    ('security', 'Безпека',
     '<p>З’єднання з сайтом зашифроване (HTTPS), паролі зберігаються лише як хеш, ключі ШІ і копії бази '
     'зашифровані, а вхід через Telegram і Google перевіряється їхніми підписами.</p>'),
    ('children', 'Діти',
     '<p>Щоб створити акаунт, вам має бути щонайменше 14 років; молодшим — лише зі згоди батьків.</p>'),
    ('changes', 'Зміни',
     '<p>Коли ця політика зміниться, ми оновимо дату нижче, а про суттєві зміни повідомимо на сайті.</p>'),
]

EN = [
    ('who', 'Who is responsible for your data',
     '<p>The site is run by {name}. For any question about your data, write to '
     '<a href="mailto:{email}">{email}</a>.</p>'),
    ('what', 'What we keep and why',
     '<ul>'
     '<li><strong>Account:</strong> username, email, password (only as an irreversible bcrypt hash), and a '
     'profile photo if you uploaded one. Needed so that you can log in and keep your dictionary.</li>'
     '<li><strong>Logging in with Telegram or Google:</strong> your Telegram or Google account number, the '
     'name and username they pass on, and the email from Google. Only to recognise you when you log in.</li>'
     '<li><strong>Learning:</strong> the words in “My dictionary”, their review schedule, your notes (their '
     'text and words) and your notes on the books you read. These are your materials: only you see them.</li>'
     '<li><strong>Reading and reminders:</strong> which books you read and how far you have got, so that you '
     'can go on from the same place. If you set a reminder: its schedule, your time zone and the '
     'notification address of your browser. Only you see this too. If you read a book together with '
     'someone, that person sees your name, photo and how far you have got in that one book, until either of '
     'you stops. The messages you write to each other under the chapters are seen only by the two of you, and '
     'are deleted when either stops reading together or deletes the account.</li>'
     '<li><strong>Your AI keys:</strong> if you added a key of your own for an AI service, we keep it '
     'encrypted and show only its last characters.</li>'
     '<li><strong>What you send to the site:</strong> suggested words and translations, comments. Others '
     'may see them. The books, videos, lessons and other things you propose and the mistakes you report are seen only by you and the site’s editors.</li>'
     '<li><strong>Teacher pages and lesson requests:</strong> once reviewed, a teacher’s page (name, '
     'photo, experience, price) is visible to everyone; a request with your message and contact is seen '
     'only by the teacher you sent it to.</li>'
     '<li><strong>Technical data:</strong> the IP address and the page address in the server logs, a count '
     'of failed login attempts (in the server’s memory, for a few minutes). Needed for security and for '
     'finding faults.</li>'
     '</ul>'
     '<p>We do not keep photos of notes: they are sent to the AI service, the text comes back, and the photo '
     'is gone. Nor does the site keep conversations with the AI assistant: they stay in your browser tab. We do '
     'not keep a PDF you open on the “Text” page or its text either: only a list of the words our dictionary '
     'lacks, without your name.</p>'),
    ('basis', 'On what basis',
     '<p>The account and the learning features: a service you ask for (performance of a contract, Art. '
     '6(1)(b) GDPR). Security and server logs: our legitimate interest in protecting the site (Art. 6(1)(f)). '
     'Logging in with Telegram or Google and sending text or photos to an AI service: only when you do it '
     'yourself.</p>'),
    ('share', 'Who receives data',
     '<p>We do not sell data, show ads or use advertising or analytics trackers. Data is handled only by '
     'the services the site cannot work without:</p>'
     '<ul>'
     '<li><strong>Render</strong> (the site’s server) and <strong>Supabase</strong> (the database): both '
     'in Frankfurt, EU.</li>'
     '<li><strong>Cloudflare</strong> and <strong>GitHub</strong>: serve the audio files; GitHub also keeps '
     'encrypted nightly copies of the database (90 days).</li>'
     '<li><strong>Google</strong> and <strong>Telegram</strong>: only if you log in with them or open the '
     'site in Telegram.</li>'
     '<li><strong>YouTube</strong> (Google): only if you play a video in a lesson or on a teacher’s page; nothing loads from there '
     'before you press it.</li>'
     '<li><strong>Your browser’s notification service</strong> (Google, Mozilla, Apple or Microsoft): only if '
     'you turned reminders on; it gets an empty signal without text. If you chose Telegram, it delivers '
     'the text of the reminder with the title of the book.</li>'
     '<li><strong>The AI service whose key you added</strong> (for example Google Gemini, OpenAI, '
     'Anthropic): receives a photo of notes, the text you selected or your conversation with the AI assistant '
     '(and the title of the page you opened it on), '
     'only when you press the button, and '
     'handles it under its own terms.</li>'
     '<li><strong>An email service:</strong> sends the letters that confirm your email, change your '
     'password and tell you about lesson requests.</li>'
     '</ul>'
     '<p>Some of these services are outside the EU (including the USA). Such transfers rest on the European '
     'Commission’s adequacy decision (EU-US Data Privacy Framework) or on standard contractual clauses.</p>'),
    ('cookies', 'Cookies',
     '<p>The site sets only the cookies it needs to work: the login session, “remember me” (up to a year) '
     'and the interface language you chose (a year). In the browser’s storage it keeps the theme you chose '
     'and a mark that the site was opened in Telegram. There are no advertising or analytics cookies, so no '
     'consent is needed for them. On the login pages the Google and Telegram buttons load from their '
     'servers.</p>'),
    ('keep', 'How long we keep it',
     '<p>The account and everything tied to it, until you delete it. After deletion the data leaves the '
     'database at once, and the encrypted copies within 90 days. Server logs are kept briefly, as the host '
     'sets.</p>'),
    ('rights', 'Your rights',
     '<p>You can get a copy of your data, correct it, delete it, restrict or object to its processing, take '
     'your data with you (your dictionary downloads as <a href="{export}">CSV</a>) and withdraw consent. Most '
     'changes are on the <a href="{account}">“My account”</a> page, with the “Delete account” button. For the '
     'rest, write to <a href="mailto:{email}">{email}</a>. If you believe we breach your rights, you can '
     'complain to the Spanish Data Protection Agency (AEPD, <a href="{aepd}" rel="noopener">aepd.es</a>).</p>'),
    ('security', 'Security',
     '<p>The connection to the site is encrypted (HTTPS), passwords are kept only as a hash, AI keys and '
     'database copies are encrypted, and logins with Telegram and Google are checked by their signatures.</p>'),
    ('children', 'Children',
     '<p>To create an account you must be at least 14; younger people only with their parents’ consent.</p>'),
    ('changes', 'Changes',
     '<p>When this policy changes we update the date below, and we announce important changes on the '
     'site.</p>'),
]

ES = [
    ('who', 'Quién es responsable de tus datos',
     '<p>El sitio lo gestiona {name}. Para cualquier pregunta sobre tus datos, escribe a '
     '<a href="mailto:{email}">{email}</a>.</p>'),
    ('what', 'Qué datos guardamos y para qué',
     '<ul>'
     '<li><strong>Cuenta:</strong> nombre de usuario, email, contraseña (solo como hash irreversible bcrypt) '
     'y la foto de perfil si la subiste. Necesarios para que puedas entrar y tener tu diccionario.</li>'
     '<li><strong>Entrar con Telegram o Google:</strong> el número de tu cuenta de Telegram o Google, el '
     'nombre y el usuario que transmiten, y el email de Google. Solo para reconocerte al entrar.</li>'
     '<li><strong>Aprendizaje:</strong> las palabras de «Mi diccionario», su calendario de repaso, tus '
     'apuntes (su texto y sus palabras) y tus notas de los libros. Son tus materiales: solo los ves tú.</li>'
     '<li><strong>Lectura y recordatorios:</strong> qué libros lees y cuánto has leído, para seguir desde el '
     'mismo punto. Si creaste un recordatorio: su horario, tu zona horaria y la dirección de '
     'notificaciones de tu navegador. Esto también lo ves solo tú. Si lees un libro junto con alguien, '
     'esa persona ve tu nombre, tu foto y cuánto has leído de ese libro, hasta que uno de los dos lo '
     'deje. Los mensajes que os escribís en los capítulos solo los veis vosotros dos, y se borran cuando uno '
     'deja de leer en común o elimina su cuenta.</li>'
     '<li><strong>Tus claves de IA:</strong> si añadiste una clave propia de un servicio de IA, la guardamos '
     'cifrada y mostramos solo sus últimos caracteres.</li>'
     '<li><strong>Lo que envías al sitio:</strong> propuestas de palabras y traducciones, comentarios. Otras '
     'personas pueden verlos. Los libros, vídeos, lecciones y demás que propones solo los ven tú y los editores del sitio.</li>'
     '<li><strong>Fichas de profesor y solicitudes de clases:</strong> una vez revisada, la ficha (nombre,'
     ' foto, experiencia, precio) la ve todo el mundo; la solicitud con tu mensaje y tu contacto solo la '
     've el profesor al que la envías.</li>'
     '<li><strong>Datos técnicos:</strong> la dirección IP y la página en los registros del servidor, y un '
     'contador de intentos de entrada fallidos (en la memoria del servidor, unos minutos). Necesarios para '
     'la seguridad y para encontrar errores.</li>'
     '</ul>'
     '<p>No guardamos las fotos de los apuntes: se envían al servicio de IA, vuelve el texto y la foto '
     'desaparece. El sitio tampoco guarda las conversaciones con el asistente de IA: se quedan en la pestaña '
     'de tu navegador. Tampoco guardamos el PDF que abres en la página «Texto» ni su texto: solo una lista de '
     'las palabras que faltan en nuestro diccionario, sin tu nombre.</p>'),
    ('basis', 'Con qué base legal',
     '<p>La cuenta y las funciones de aprendizaje: un servicio que tú pides (ejecución de un contrato, art. '
     '6.1.b RGPD). La seguridad y los registros del servidor: nuestro interés legítimo en proteger el sitio '
     '(art. 6.1.f). Entrar con Telegram o Google y enviar texto o fotos a un servicio de IA: solo cuando lo '
     'haces tú.</p>'),
    ('share', 'A quién se comunican los datos',
     '<p>No vendemos datos, no mostramos publicidad ni usamos rastreadores publicitarios o de analítica. Los '
     'datos solo los tratan los servicios sin los que el sitio no funciona:</p>'
     '<ul>'
     '<li><strong>Render</strong> (el servidor del sitio) y <strong>Supabase</strong> (la base de datos): '
     'ambos en Fráncfort, UE.</li>'
     '<li><strong>Cloudflare</strong> y <strong>GitHub</strong>: sirven los archivos de audio; GitHub '
     'también guarda copias nocturnas cifradas de la base de datos (90 días).</li>'
     '<li><strong>Google</strong> y <strong>Telegram</strong>: solo si entras con ellos o abres el sitio en '
     'Telegram.</li>'
     '<li><strong>YouTube</strong> (Google): solo si reproduces un vídeo de una lección o de un profesor; antes de pulsarlo no '
     'se carga nada de allí.</li>'
     '<li><strong>El servicio de notificaciones de tu navegador</strong> (Google, Mozilla, Apple o Microsoft): '
     'solo si activaste los recordatorios; recibe una señal vacía, sin texto. Si elegiste Telegram, este '
     'entrega el texto del recordatorio con el título del libro.</li>'
     '<li><strong>El servicio de IA cuya clave añadiste</strong> (por ejemplo Google Gemini, OpenAI, '
     'Anthropic): recibe la foto de los apuntes, el texto seleccionado o tu conversación con el asistente de '
     'IA (y el título de la página donde lo abriste), solo cuando pulsas el botón, y los '
     'trata según sus propias condiciones.</li>'
     '<li><strong>Un servicio de correo:</strong> envía los correos para confirmar tu email, cambiar la '
     'contraseña y avisarte de solicitudes de clases.</li>'
     '</ul>'
     '<p>Algunos de estos servicios están fuera de la UE (también en EE. UU.). Esas transferencias se basan '
     'en la decisión de adecuación de la Comisión Europea (EU-US Data Privacy Framework) o en cláusulas '
     'contractuales tipo.</p>'),
    ('cookies', 'Cookies',
     '<p>El sitio solo usa las cookies necesarias para funcionar: la sesión de entrada, «recordarme» (hasta '
     'un año) y el idioma de la interfaz que elegiste (un año). En el almacenamiento del navegador guarda el '
     'tema elegido y una marca de que el sitio se abrió en Telegram. No hay cookies publicitarias ni de '
     'analítica, así que no hace falta consentimiento para ellas. En las páginas de entrada los botones de '
     'Google y Telegram se cargan desde sus servidores.</p>'),
    ('keep', 'Cuánto tiempo los guardamos',
     '<p>La cuenta y todo lo vinculado a ella, hasta que la elimines. Tras eliminarla, los datos salen de la '
     'base de datos al momento y de las copias cifradas en 90 días. Los registros del servidor se guardan '
     'poco tiempo, según el alojamiento.</p>'),
    ('rights', 'Tus derechos',
     '<p>Puedes obtener una copia de tus datos, rectificarlos, suprimirlos, limitar u oponerte a su '
     'tratamiento, llevártelos (tu diccionario se descarga en <a href="{export}">CSV</a>) y retirar el '
     'consentimiento. La mayoría de cambios están en <a href="{account}">«Mi cuenta»</a>, junto con el botón '
     '«Eliminar cuenta». Para lo demás, escribe a <a href="mailto:{email}">{email}</a>. Si crees que '
     'vulneramos tus derechos, puedes reclamar ante la Agencia Española de Protección de Datos (AEPD, '
     '<a href="{aepd}" rel="noopener">aepd.es</a>).</p>'),
    ('security', 'Seguridad',
     '<p>La conexión con el sitio está cifrada (HTTPS), las contraseñas se guardan solo como hash, las claves '
     'de IA y las copias de la base de datos están cifradas, y la entrada con Telegram y Google se comprueba '
     'con sus firmas.</p>'),
    ('children', 'Menores',
     '<p>Para crear una cuenta debes tener al menos 14 años; los menores, solo con el consentimiento de sus '
     'padres.</p>'),
    ('changes', 'Cambios',
     '<p>Cuando cambie esta política actualizaremos la fecha de abajo y avisaremos de los cambios '
     'importantes en el sitio.</p>'),
]

FR = [
    ('who', 'Qui est responsable de vos données',
     '<p>Le site est géré par {name}. Pour toute question sur vos données, écrivez à '
     '<a href="mailto:{email}">{email}</a>.</p>'),
    ('what', 'Ce que nous conservons et pourquoi',
     '<ul>'
     '<li><strong>Compte :</strong> nom d’utilisateur, e-mail, mot de passe (uniquement sous forme de hachage '
     'bcrypt irréversible) et photo de profil si vous en avez envoyé une. Nécessaires pour vous connecter et '
     'garder votre dictionnaire.</li>'
     '<li><strong>Connexion avec Telegram ou Google :</strong> le numéro de votre compte Telegram ou Google, '
     'le nom et le pseudo qu’ils transmettent, et l’e-mail de Google. Uniquement pour vous reconnaître à la '
     'connexion.</li>'
     '<li><strong>Apprentissage :</strong> les mots de « Mon dictionnaire », leur calendrier de révision, '
     'vos notes (leur texte et leurs mots) et vos notes sur les livres. Ce sont vos documents : vous seul les voyez.</li>'
     '<li><strong>Lecture et rappels :</strong> les livres que vous lisez et où vous en êtes, pour reprendre '
     'au même endroit. Si vous avez créé un rappel : son horaire, votre fuseau horaire et l’adresse de '
     'notification de votre navigateur. Cela aussi, vous seul le voyez. Si vous lisez un livre avec '
     'quelqu’un, cette personne voit votre nom, votre photo et où vous en êtes dans ce livre, jusqu’à ce que '
     'l’un de vous arrête. Les messages que vous vous écrivez sous les chapitres ne sont visibles que de vous '
     'deux et sont supprimés quand l’un de vous arrête ou supprime son compte.</li>'
     '<li><strong>Vos clés d’IA :</strong> si vous avez ajouté votre propre clé d’un service d’IA, nous la '
     'conservons chiffrée et n’en montrons que les derniers caractères.</li>'
     '<li><strong>Ce que vous envoyez au site :</strong> propositions de mots et de traductions, '
     'commentaires. D’autres personnes peuvent les voir. Les livres, vidéos, leçons et autres idées que vous '
     'proposez ne sont vus que par vous et les éditeurs du site.</li>'
     '<li><strong>Fiches de professeur et demandes de cours :</strong> une fois vérifiée, la fiche (nom, '
     'photo, expérience, prix) est visible par tous ; la demande avec votre message et vos coordonnées '
     'n’est vue que par le professeur à qui vous l’envoyez.</li>'
     '<li><strong>Données techniques :</strong> l’adresse IP et la page dans les journaux du serveur, un '
     'compteur de tentatives de connexion échouées (dans la mémoire du serveur, quelques minutes). '
     'Nécessaires pour la sécurité et pour trouver les erreurs.</li>'
     '</ul>'
     '<p>Nous ne conservons pas les photos de notes : elles sont envoyées au service d’IA, le texte revient '
     'et la photo disparaît. Le site ne conserve pas non plus les conversations avec l’assistant IA : elles '
     'restent dans l’onglet de votre navigateur. Nous ne conservons pas non plus le PDF que vous ouvrez sur la '
     'page « Texte », ni son texte : seulement une liste des mots absents de notre dictionnaire, sans votre '
     'nom.</p>'),
    ('basis', 'Sur quelle base',
     '<p>Le compte et les fonctions d’apprentissage : un service que vous demandez (exécution d’un contrat, '
     'art. 6, par. 1, b) du RGPD). La sécurité et les journaux du serveur : notre intérêt légitime à protéger '
     'le site (art. 6, par. 1, f). La connexion avec Telegram ou Google et l’envoi de texte ou de photos à un '
     'service d’IA : uniquement quand vous le faites vous-même.</p>'),
    ('share', 'À qui les données sont transmises',
     '<p>Nous ne vendons pas de données, n’affichons pas de publicité et n’utilisons pas de traceurs '
     'publicitaires ou d’analyse. Les données ne sont traitées que par les services sans lesquels le site ne '
     'fonctionne pas :</p>'
     '<ul>'
     '<li><strong>Render</strong> (le serveur du site) et <strong>Supabase</strong> (la base de données) : '
     'tous deux à Francfort, UE.</li>'
     '<li><strong>Cloudflare</strong> et <strong>GitHub</strong> : diffusent les fichiers audio ; GitHub '
     'conserve aussi des copies nocturnes chiffrées de la base de données (90 jours).</li>'
     '<li><strong>Google</strong> et <strong>Telegram</strong> : seulement si vous vous connectez avec eux ou '
     'ouvrez le site dans Telegram.</li>'
     '<li><strong>YouTube</strong> (Google) : seulement si vous lancez une vidéo dans une leçon ou une fiche de professeur ; rien n’en est '
     'chargé avant que vous appuyiez dessus.</li>'
     '<li><strong>Le service de notifications de votre navigateur</strong> (Google, Mozilla, Apple ou '
     'Microsoft) : seulement si vous avez activé les rappels ; il reçoit un signal vide, sans texte. Si '
     'vous avez choisi Telegram, c’est lui qui remet le texte du rappel avec le titre du livre.</li>'
     '<li><strong>Le service d’IA dont vous avez ajouté la clé</strong> (par exemple Google Gemini, OpenAI, '
     'Anthropic) : reçoit la photo de vos notes, le texte sélectionné ou votre conversation avec l’assistant '
     'IA (et le titre de la page où vous l’avez ouvert), seulement quand vous appuyez sur le '
     'bouton, et les traite selon ses propres conditions.</li>'
     '<li><strong>Un service d’e-mail :</strong> envoie les messages de confirmation d’adresse, de '
     'changement de mot de passe et sur les demandes de cours.</li>'
     '</ul>'
     '<p>Certains de ces services se trouvent hors de l’UE (notamment aux États-Unis). Ces transferts '
     'reposent sur la décision d’adéquation de la Commission européenne (EU-US Data Privacy Framework) ou sur '
     'des clauses contractuelles types.</p>'),
    ('cookies', 'Cookies',
     '<p>Le site ne dépose que les cookies nécessaires à son fonctionnement : la session de connexion, « se '
     'souvenir de moi » (jusqu’à un an) et la langue d’interface choisie (un an). Dans le stockage du '
     'navigateur, il garde le thème choisi et un repère indiquant que le site a été ouvert dans Telegram. Il '
     'n’y a pas de cookies publicitaires ni d’analyse, aucun consentement n’est donc nécessaire. Sur les pages '
     'de connexion, les boutons Google et Telegram se chargent depuis leurs serveurs.</p>'),
    ('keep', 'Combien de temps nous les conservons',
     '<p>Le compte et tout ce qui y est lié, jusqu’à sa suppression. Après la suppression, les données '
     'quittent la base aussitôt, et les copies chiffrées sous 90 jours. Les journaux du serveur sont gardés '
     'peu de temps, selon l’hébergeur.</p>'),
    ('rights', 'Vos droits',
     '<p>Vous pouvez obtenir une copie de vos données, les rectifier, les effacer, limiter leur traitement ou '
     'vous y opposer, les emporter (votre dictionnaire se télécharge en <a href="{export}">CSV</a>) et retirer '
     'votre consentement. La plupart des changements se font sur <a href="{account}">« Mon compte »</a>, avec le '
     'bouton « Supprimer le compte ». Pour le reste, écrivez à <a href="mailto:{email}">{email}</a>. Si vous '
     'estimez que nous ne respectons pas vos droits, vous pouvez saisir l’Agence espagnole de protection des '
     'données (AEPD, <a href="{aepd}" rel="noopener">aepd.es</a>).</p>'),
    ('security', 'Sécurité',
     '<p>La connexion au site est chiffrée (HTTPS), les mots de passe ne sont conservés que sous forme de '
     'hachage, les clés d’IA et les copies de la base sont chiffrées, et les connexions avec Telegram et '
     'Google sont vérifiées par leurs signatures.</p>'),
    ('children', 'Enfants',
     '<p>Pour créer un compte, vous devez avoir au moins 14 ans ; les plus jeunes, uniquement avec l’accord '
     'de leurs parents.</p>'),
    ('changes', 'Modifications',
     '<p>Quand cette politique change, nous mettons à jour la date ci-dessous et annonçons les changements '
     'importants sur le site.</p>'),
]

CA = [
    ('who', 'Qui és responsable de les teves dades',
     '<p>El lloc el gestiona {name}. Per a qualsevol pregunta sobre les teves dades, escriu a '
     '<a href="mailto:{email}">{email}</a>.</p>'),
    ('what', 'Quines dades guardem i per a què',
     '<ul>'
     '<li><strong>Compte:</strong> nom d’usuari, correu, contrasenya (només com a hash irreversible bcrypt) '
     'i la foto de perfil si l’has pujada. Necessaris perquè puguis entrar i tenir el teu diccionari.</li>'
     '<li><strong>Entrar amb Telegram o Google:</strong> el número del teu compte de Telegram o Google, el '
     'nom i l’usuari que transmeten, i el correu de Google. Només per reconèixer-te quan entres.</li>'
     '<li><strong>Aprenentatge:</strong> les paraules de «El meu diccionari», el calendari de repàs, els '
     'teus apunts (el text i les paraules) i les teves notes dels llibres. Són els teus materials: només els veus tu.</li>'
     '<li><strong>Lectura i recordatoris:</strong> quins llibres llegeixes i quant n’has llegit, per continuar '
     'des del mateix lloc. Si has creat un recordatori: l’horari, la teva zona horària i l’adreça de '
     'notificacions del teu navegador. Això també només ho veus tu. Si llegeixes un llibre amb algú, '
     'aquesta persona veu el teu nom, la teva foto i quant has llegit d’aquell llibre, fins que un dels dos ho '
     'deixi. Els missatges que us escriviu als capítols només els veieu vosaltres dos, i s’esborren quan un '
     'dels dos ho deixa o elimina el compte.</li>'
     '<li><strong>Les teves claus d’IA:</strong> si has afegit una clau pròpia d’un servei d’IA, la guardem '
     'xifrada i només en mostrem els últims caràcters.</li>'
     '<li><strong>El que envies al lloc:</strong> propostes de paraules i traduccions, comentaris. Altres '
     'persones els poden veure. Els llibres, vídeos, lliçons i altres coses que proposes només els veieu tu i els editors del lloc.</li>'
     '<li><strong>Fitxes de professor i sol·licituds de classes:</strong> un cop revisada, la fitxa (nom, '
     'foto, experiència, preu) la veu tothom; la sol·licitud amb el teu missatge i el teu contacte només '
     'la veu el professor a qui l’envies.</li>'
     '<li><strong>Dades tècniques:</strong> l’adreça IP i la pàgina als registres del servidor, i un '
     'comptador d’intents d’entrada fallits (a la memòria del servidor, uns minuts). Necessaris per a la '
     'seguretat i per trobar errors.</li>'
     '</ul>'
     '<p>No guardem les fotos dels apunts: s’envien al servei d’IA, torna el text i la foto desapareix. '
     'El lloc tampoc no desa les converses amb l’assistent d’IA: es queden a la pestanya del teu navegador. '
     'Tampoc no desem el PDF que obres a la pàgina «Text» ni el seu text: només una llista de les paraules que '
     'falten al nostre diccionari, sense el teu nom.</p>'),
    ('basis', 'Amb quina base legal',
     '<p>El compte i les funcions d’aprenentatge: un servei que tu demanes (execució d’un contracte, art. '
     '6.1.b RGPD). La seguretat i els registres del servidor: el nostre interès legítim a protegir el lloc '
     '(art. 6.1.f). Entrar amb Telegram o Google i enviar text o fotos a un servei d’IA: només quan ho fas '
     'tu.</p>'),
    ('share', 'A qui es comuniquen les dades',
     '<p>No venem dades, no mostrem publicitat ni fem servir rastrejadors publicitaris o d’analítica. Les '
     'dades només les tracten els serveis sense els quals el lloc no funciona:</p>'
     '<ul>'
     '<li><strong>Render</strong> (el servidor del lloc) i <strong>Supabase</strong> (la base de dades): '
     'tots dos a Frankfurt, UE.</li>'
     '<li><strong>Cloudflare</strong> i <strong>GitHub</strong>: serveixen els fitxers d’àudio; GitHub també '
     'guarda còpies nocturnes xifrades de la base de dades (90 dies).</li>'
     '<li><strong>Google</strong> i <strong>Telegram</strong>: només si hi entres o obres el lloc a '
     'Telegram.</li>'
     '<li><strong>YouTube</strong> (Google): només si reprodueixes un vídeo d’una lliçó o d’un professor; abans de prémer-lo no '
     'se’n carrega res.</li>'
     '<li><strong>El servei de notificacions del teu navegador</strong> (Google, Mozilla, Apple o Microsoft): '
     'només si has activat els recordatoris; rep un senyal buit, sense text. Si has triat Telegram, és ell '
     'qui lliura el text del recordatori amb el títol del llibre.</li>'
     '<li><strong>El servei d’IA la clau del qual has afegit</strong> (per exemple Google Gemini, OpenAI, '
     'Anthropic): rep la foto dels apunts, el text seleccionat o la teva conversa amb l’assistent d’IA (i el '
     'títol de la pàgina on l’has obert), només '
     'quan prems el botó, i els tracta '
     'segons les seves pròpies condicions.</li>'
     '<li><strong>Un servei de correu:</strong> envia els correus per confirmar l’adreça, canviar la '
     'contrasenya i avisar-te de sol·licituds de classes.</li>'
     '</ul>'
     '<p>Alguns d’aquests serveis són fora de la UE (també als EUA). Aquestes transferències es basen en la '
     'decisió d’adequació de la Comissió Europea (EU-US Data Privacy Framework) o en clàusules contractuals '
     'tipus.</p>'),
    ('cookies', 'Galetes',
     '<p>El lloc només fa servir les galetes necessàries per funcionar: la sessió d’entrada, «recorda’m» '
     '(fins a un any) i l’idioma de la interfície que has triat (un any). A l’emmagatzematge del navegador '
     'guarda el tema triat i una marca que indica que el lloc s’ha obert a Telegram. No hi ha galetes '
     'publicitàries ni d’analítica, així que no cal consentiment. A les pàgines d’entrada, els botons de '
     'Google i Telegram es carreguen des dels seus servidors.</p>'),
    ('keep', 'Quant de temps les guardem',
     '<p>El compte i tot el que hi està vinculat, fins que l’eliminis. Després, les dades surten de la base '
     'de dades de seguida i de les còpies xifrades en 90 dies. Els registres del servidor es guarden poc '
     'temps, segons l’allotjament.</p>'),
    ('rights', 'Els teus drets',
     '<p>Pots obtenir una còpia de les teves dades, rectificar-les, suprimir-les, limitar-ne el tractament o '
     'oposar-t’hi, endur-te-les (el teu diccionari es descarrega en <a href="{export}">CSV</a>) i retirar el '
     'consentiment. La majoria de canvis són a <a href="{account}">«El meu compte»</a>, amb el botó '
     '«Elimina el compte». Per a la resta, escriu a <a href="mailto:{email}">{email}</a>. Si creus que no '
     'respectem els teus drets, pots reclamar a l’Agència Espanyola de Protecció de Dades (AEPD, '
     '<a href="{aepd}" rel="noopener">aepd.es</a>).</p>'),
    ('security', 'Seguretat',
     '<p>La connexió amb el lloc és xifrada (HTTPS), les contrasenyes només es guarden com a hash, les claus '
     'd’IA i les còpies de la base de dades són xifrades, i l’entrada amb Telegram i Google es comprova amb '
     'les seves signatures.</p>'),
    ('children', 'Menors',
     '<p>Per crear un compte cal tenir com a mínim 14 anys; els menors, només amb el consentiment dels '
     'pares.</p>'),
    ('changes', 'Canvis',
     '<p>Quan aquesta política canviï, actualitzarem la data de sota i avisarem dels canvis importants al '
     'lloc.</p>'),
]

DE = [
    ('who', 'Wer für Ihre Daten verantwortlich ist',
     '<p>Die Website wird von {name} betrieben. Bei allen Fragen zu Ihren Daten schreiben Sie an '
     '<a href="mailto:{email}">{email}</a>.</p>'),
    ('what', 'Was wir speichern und wozu',
     '<ul>'
     '<li><strong>Konto:</strong> Benutzername, E-Mail-Adresse, Passwort (nur als nicht umkehrbarer '
     'bcrypt-Hash) und ein Profilbild, falls Sie eines hochgeladen haben. Nötig, damit Sie sich anmelden und '
     'Ihr Wörterbuch führen können.</li>'
     '<li><strong>Anmeldung mit Telegram oder Google:</strong> die Nummer Ihres Telegram- oder Google-Kontos, '
     'der Name und Benutzername, die diese Dienste übermitteln, und die E-Mail-Adresse von Google. Nur, um Sie '
     'bei der Anmeldung wiederzuerkennen.</li>'
     '<li><strong>Lernen:</strong> die Wörter in „Mein Wörterbuch“, ihr Wiederholungsplan, Ihre Notizen (Text '
     'und Wörter) und Ihre Notizen zu Büchern. Das sind Ihre Materialien: Nur Sie sehen sie.</li>'
     '<li><strong>Lesen und Erinnerungen:</strong> welche Bücher Sie lesen und wie weit Sie gekommen sind, '
     'damit Sie an derselben Stelle weiterlesen können. Wenn Sie eine Erinnerung eingerichtet haben: ihr '
     'Zeitplan, Ihre Zeitzone und die Benachrichtigungsadresse Ihres Browsers. Auch das sehen nur Sie. '
     'Wenn Sie ein Buch gemeinsam mit jemandem lesen, sieht diese Person Ihren Namen, Ihr Foto und wie weit Sie '
     'in diesem einen Buch sind, bis einer von Ihnen aufhört. '
     'Die Nachrichten, die Sie sich unter den Kapiteln schreiben, sehen nur Sie beide; sie werden gelöscht, '
     'wenn einer von Ihnen aufhört oder das Konto löscht.</li>'
     '<li><strong>Ihre KI-Schlüssel:</strong> Wenn Sie einen eigenen Schlüssel für einen KI-Dienst hinzugefügt '
     'haben, speichern wir ihn verschlüsselt und zeigen nur seine letzten Zeichen an.</li>'
     '<li><strong>Was Sie an die Website senden:</strong> vorgeschlagene Wörter und Übersetzungen, Kommentare. '
     'Andere können sie sehen. Vorgeschlagene Bücher, Videos, Lektionen und Sonstiges sehen nur Sie und die '
     'Redaktion der Website.</li>'
     '<li><strong>Lehrprofile und Unterrichtsanfragen:</strong> Nach der Prüfung ist ein Lehrprofil (Name,'
     ' Foto, Erfahrung, Preis) für alle sichtbar; eine Anfrage mit Ihrer Nachricht und Ihrem Kontakt sieht'
     ' nur die Lehrkraft, an die Sie sie senden.</li>'
     '<li><strong>Technische Daten:</strong> die IP-Adresse und die Seitenadresse in den Serverprotokollen, die '
     'Zahl fehlgeschlagener Anmeldeversuche (im Arbeitsspeicher des Servers, für einige Minuten). Nötig für die '
     'Sicherheit und die Fehlersuche.</li>'
     '</ul>'
     '<p>Fotos von Notizen speichern wir nicht: Sie werden an den KI-Dienst gesendet, der Text kommt zurück, '
     'und das Foto ist weg. Auch Gespräche mit dem KI-Assistenten speichert die Website nicht: Sie bleiben im '
     'Tab Ihres Browsers. Auch eine PDF-Datei, die Sie auf der Seite „Text“ öffnen, und ihren Text speichern '
     'wir nicht: nur eine Liste der Wörter, die in unserem Wörterbuch fehlen, ohne Ihren Namen.</p>'),
    ('basis', 'Auf welcher Grundlage',
     '<p>Konto und Lernfunktionen: ein Dienst, den Sie anfordern (Erfüllung eines Vertrags, Art. 6 Abs. 1 '
     'Buchst. b DSGVO). Sicherheit und Serverprotokolle: unser berechtigtes Interesse am Schutz der Website '
     '(Art. 6 Abs. 1 Buchst. f). Anmeldung mit Telegram oder Google und das Senden von Text oder Fotos an einen '
     'KI-Dienst: nur, wenn Sie es selbst tun.</p>'),
    ('share', 'Wer Daten erhält',
     '<p>Wir verkaufen keine Daten, zeigen keine Werbung und verwenden keine Werbe- oder Analyse-Tracker. Daten '
     'verarbeiten nur die Dienste, ohne die die Website nicht funktioniert:</p>'
     '<ul>'
     '<li><strong>Render</strong> (der Server der Website) und <strong>Supabase</strong> (die Datenbank): beide '
     'in Frankfurt, EU.</li>'
     '<li><strong>Cloudflare</strong> und <strong>GitHub</strong>: liefern die Audiodateien; GitHub bewahrt '
     'außerdem verschlüsselte nächtliche Kopien der Datenbank auf (90 Tage).</li>'
     '<li><strong>Google</strong> und <strong>Telegram</strong>: nur, wenn Sie sich damit anmelden oder die '
     'Website in Telegram öffnen.</li>'
     '<li><strong>YouTube</strong> (Google): nur, wenn Sie in einer Lektion oder einem Lehrprofil ein Video abspielen; vorher wird von '
     'dort nichts geladen.</li>'
     '<li><strong>Der Benachrichtigungsdienst Ihres Browsers</strong> (Google, Mozilla, Apple oder Microsoft): '
     'nur, wenn Sie Erinnerungen eingeschaltet haben; er erhält ein leeres Signal ohne Text. Wenn Sie '
     'Telegram gewählt haben, stellt es den Text der Erinnerung mit dem Buchtitel zu.</li>'
     '<li><strong>Der KI-Dienst, dessen Schlüssel Sie hinzugefügt haben</strong> (zum Beispiel Google Gemini, '
     'OpenAI, Anthropic): erhält ein Foto der Notizen, den markierten Text oder Ihr Gespräch mit dem '
     'KI-Assistenten (und den Titel der Seite, auf der Sie ihn geöffnet haben), nur wenn Sie die Schaltfläche '
     'drücken, und verarbeitet sie nach seinen eigenen Bedingungen.</li>'
     '<li><strong>Ein E-Mail-Dienst:</strong> verschickt die Nachrichten zur Bestätigung Ihrer E-Mail-Adresse, '
     'zur Änderung des Passworts und zu Unterrichtsanfragen.</li>'
     '</ul>'
     '<p>Einige dieser Dienste befinden sich außerhalb der EU (auch in den USA). Solche Übermittlungen stützen '
     'sich auf den Angemessenheitsbeschluss der Europäischen Kommission (EU-US Data Privacy Framework) oder auf '
     'Standardvertragsklauseln.</p>'),
    ('cookies', 'Cookies',
     '<p>Die Website setzt nur Cookies, die sie zum Funktionieren braucht: die Anmeldesitzung, „Angemeldet '
     'bleiben“ (bis zu einem Jahr) und die gewählte Sprache der Oberfläche (ein Jahr). Im Speicher des Browsers '
     'merkt sie sich das gewählte Design und dass die Website in Telegram geöffnet wurde. Es gibt keine Werbe- '
     'oder Analyse-Cookies, deshalb ist dafür keine Einwilligung nötig. Auf den Anmeldeseiten werden die '
     'Schaltflächen von Google und Telegram von deren Servern geladen.</p>'),
    ('keep', 'Wie lange wir sie speichern',
     '<p>Das Konto und alles, was dazugehört: bis Sie es löschen. Danach verschwinden die Daten sofort aus der '
     'Datenbank und innerhalb von 90 Tagen aus den verschlüsselten Kopien. Serverprotokolle werden nur kurz '
     'aufbewahrt, so wie es der Hosting-Anbieter festlegt.</p>'),
    ('rights', 'Ihre Rechte',
     '<p>Sie können eine Kopie Ihrer Daten erhalten, sie berichtigen oder löschen, ihre Verarbeitung '
     'einschränken oder ihr widersprechen, Ihre Daten mitnehmen (Ihr Wörterbuch lässt sich als '
     '<a href="{export}">CSV</a> herunterladen) und eine Einwilligung widerrufen. Das meiste ändern Sie auf der '
     'Seite <a href="{account}">„Mein Konto“</a>, dort ist auch die Schaltfläche „Konto löschen“. Für alles '
     'Übrige schreiben Sie an <a href="mailto:{email}">{email}</a>. Wenn Sie meinen, dass wir Ihre Rechte '
     'verletzen, können Sie sich bei der spanischen Datenschutzbehörde beschweren (AEPD, '
     '<a href="{aepd}" rel="noopener">aepd.es</a>).</p>'),
    ('security', 'Sicherheit',
     '<p>Die Verbindung zur Website ist verschlüsselt (HTTPS), Passwörter werden nur als Hash gespeichert, '
     'KI-Schlüssel und Datenbankkopien sind verschlüsselt, und Anmeldungen mit Telegram und Google werden '
     'anhand ihrer Signatur geprüft.</p>'),
    ('children', 'Kinder',
     '<p>Um ein Konto zu erstellen, müssen Sie mindestens 14 Jahre alt sein; Jüngere nur mit Einwilligung der '
     'Eltern.</p>'),
    ('changes', 'Änderungen',
     '<p>Wenn sich diese Erklärung ändert, aktualisieren wir das Datum unten; wichtige Änderungen kündigen wir '
     'auf der Website an.</p>'),
]

BY_LANGUAGE = {'uk': UK, 'en': EN, 'es': ES, 'fr': FR, 'ca': CA, 'de': DE}

# Who runs the site when LEGAL_NAME is not set: the project, not a person.
TEAM = {'uk': 'команда Learn Catalan', 'en': 'the Learn Catalan team', 'es': 'el equipo de Learn Catalan',
        'fr': 'l’équipe de Learn Catalan', 'ca': 'l’equip de Learn Catalan',
        'de': 'dem Team von Learn Catalan'}


def values(locale):
    """What the placeholders of the policy and the terms stand for."""
    config = current_app.config
    return {
        'name': config.get('LEGAL_NAME') or TEAM[locale],
        'email': config.get('CONTACT_EMAIL') or 'support@learn-catalan.com',
        'account': url_for('users.account'),
        'export': url_for('vocabulary.export_my_dictionary'),
        'privacy': url_for('main.privacy'),
        'terms': url_for('main.terms'),
        'developers': url_for('api_docs.developers'),
        'aepd': 'https://www.aepd.es',
    }


def fill(by_language, locale=None):
    """[(id, title, html)] in the interface language (English otherwise),
    the placeholders filled in."""
    locale = locale or get_locale()
    if locale not in by_language:
        locale = 'en'
    filled = values(locale)
    return [(key, title, body.format(**filled)) for key, title, body in by_language[locale]]


def sections(locale=None):
    """The policy's sections in the interface language."""
    return fill(BY_LANGUAGE, locale)
