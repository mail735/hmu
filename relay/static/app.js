// HMU PWA — Stand B2 20.11.2026 (Android Chrome, Windows Edge; iPhone als Rückfall)
// Oberfläche nach design/SPEC_Design.md (Strang B3): ein Bildschirm, ein Schalter.
// SPEC_Design.md und _KONTEXT.md liegen im privaten Projektordner, nicht im Repo.
// Handschlag (Stand 04.12.2026): Gespräch öffnet erst, wenn beide „Jetzt verbinden“ tippen (/matches/<id>/ready).
//
// Leitplanken (_KONTEXT.md §3): Das Gerät schickt nur „frei/nicht frei“ +
// Gültigkeit. Namen der Kontakte bleiben auf diesem Gerät (localStorage).
// Das Match ist gemeinsam und doppel-blind; „Lieber nicht“ schickt nichts.
// Token nur im Header (Authorization: Bearer …), nie in einer Adresse.

"use strict";

const K = {
  token: "ks_token",
  names: "hmu_names",          // { pair_id | "code:XXXXXX": name }
  hand: "bedienung",           // right | left | both (wie native App)
  lang: "hmu_lang",            // auto | de | en | fr
  dur: "hmu_duration",
  sound: "hmu_sound",
  vibe: "hmu_vibe",
  seen: "hmu_seen_match",      // room_url, das schon weggeklickt wurde
  mode: "hmu_mode",            // reden | arbeiten (nur mit Kreis „Arbeiten“)
};
const POLL_MS = 20000;

const TEXTS = {
  de: {
    welcomeTitle: "Reden, wenn ihr beide Zeit habt",
    welcomeText: "Tippe, wenn du gerade einen Moment hast. Hat jemand aus deiner Liste auch einen, bekommt ihr beide einen Anstoß zum Telefonieren. Ohne Termin, ohne Planen.",
    privacyShort: "Nur „frei“ und eine Zeitspanne verlassen dieses Gerät. Niemand sieht es, außer ihr habt beide Zeit. Du kannst jederzeit alles löschen (Einstellungen).",
    consent: "Ich bin einverstanden, dass die App meine Frei-Signale und die Codes meiner Kontakte auf dem Server speichert, bis ich sie lösche.",
    handQ: "Mit welcher Hand hältst du dein Handy meistens?",
    handLeft: "Links",
    handBoth: "Beidseitig",
    handRight: "Rechts",
    handHint: "Die Knöpfe rücken auf diese Seite. Das kannst du später ändern.",
    handLabel: "Bedienung mit",
    codeLabel: "Code von der Person, die dich eingeladen hat",
    startOwn: "Selbst einladen",
    joinBtn: "Beitreten",
    inviteReady: "✅ {von}Dein Code {code} ist schon eingetragen. Haken setzen, dann unten auf „Beitreten“ tippen.",
    inviteFrom: "{name} lädt dich ein. ",
    openInApp: "📱 Ich habe die HMU-App: dort öffnen",
    selfHint: "Du siehst zuerst nur dich selbst. Bleib dran, die andere Person kommt in ein paar Sekunden dazu.",
    tabSettings: "Einstellungen",
    offline: "Gerade keine Verbindung. Dein Status zählt als „aus“, bis sie wieder da ist.",
    pushOff: "Mitteilungen sind aus. Ohne sie erfährst du nicht, wenn ihr beide Zeit habt.",
    allowNotif: "Mitteilungen erlauben",
    installHint: "Installiere die App, damit Mitteilungen auch ankommen, wenn dieser Tab zu ist.",
    install: "Installieren",
    emptyTitle: "Noch niemand verbunden",
    emptyText: "HMU braucht eine zweite Person. Lade jemanden ein, mit dem du gern mal spontan telefonieren würdest.",
    managePeople: "Leute verwalten",
    people: "Leute",
    swOffT: "Ich hätte gerade Zeit",
    swOffS: "Tippen. Niemand sieht es, außer ihr habt beide Zeit.",
    swOnT: "Du hast gerade Zeit",
    swOnS: "Endet von selbst um {time}",
    clear: "Doch nicht",
    howLong: "Für",
    durOrMin: "oder",
    durMinUnit: "Min",
    durUntil: "bis",
    talkUntil: "Gespräche bis {time} möglich.",
    talkUntilBuf: "Gespräche bis {time} möglich ({buf} Min Puffer vor {until}).",
    durTooShort: "Mindestens {min} Minuten.",
    durTooShortUntil: "Zu knapp: Mit {buf} Min Puffer vor {until} bleiben keine {min} Minuten.",
    durTooLong: "Höchstens {max} Minuten.",
    sentFreeUntil: "An. Gespräche bis {time} möglich.",
    joinedOff: "Viel Spaß! Dein „frei“ ist jetzt aus.",
    matchWith: "{name} hat auch gerade Zeit",
    matchSome: "Jemand aus deiner Liste hat auch gerade Zeit",
    matchLeft: "Mögt ihr reden? Gilt noch {min} Min.",
    callNow: "Jetzt verbinden",
    // Handschlag (26.11.2026): Gespräch öffnet erst, wenn beide getippt haben.
    hsOtherWaiting: "Die andere Person wartet schon. Tippe auch, dann geht das Gespräch auf.",
    hsWaiting: "Du bist bereit. Wir warten noch {time} auf die andere Person.",
    hsWaitingBtn: "Wartet …",
    hsCancel: "Doch nicht warten",
    hsGo: "Ihr seid beide bereit.",
    hsOpen: "Gespräch öffnen",
    hsTimeout: "Die andere Person kam nicht dazu. Du kannst nochmal tippen, solange der Treffer gilt.",
    no_active_match: "Dieser Treffer gilt nicht mehr.",
    notNow: "Lieber nicht",
    missed: "Hat diesmal nicht gepasst. Kein Problem.",
    loading: "Lädt …",
    openInvites: "Noch nicht benutzte Codes",
    enterCode: "Code eingeben",
    invite: "Person einladen",
    back: "Zurück",
    sound: "Ton",
    vibration: "Vibration",
    language: "Sprache",
    langAuto: "Wie das Gerät",
    installApp: "Als App installieren",
    otherDevice: "Auf einem weiteren Gerät nutzen",
    otherDeviceText: "Öffne diesen Link auf deinem anderen Gerät. Er wirkt wie ein Schlüssel: Wer ihn hat, handelt als du. Nicht weitergeben.",
    copyLink: "Link kopieren",
    privacyTitle: "Was der Server weiß",
    privacyLong: "Deinen Schlüssel, mit wem du verbunden bist (als Zufallsnummern) und deinen letzten Frei-Tipp mit Zeitspanne und Art (Reden oder Arbeiten). Bei Kreisen zusätzlich: den Namen des Kreises, wer dazugehört und den Namen, den sich jede Person im Kreis gibt – nie, wer gerade frei ist. Dein „frei“ bleibt auf dem Server; nur die eine Person, mit der ihr beide gleichzeitig frei seid, bekommt einen Anstoß. Keine Namen deiner Einzelkontakte (die bleiben auf diesem Gerät), kein Kalender, kein Ort, keine Nachrichten. Gespräche in dieser Web-App laufen über den Videodienst {room_host} (Jitsi), nicht über diesen Server. Mitteilungen laufen je nach Gerät über Google, Microsoft oder Apple.",
    osA11y: "Schriftgröße, Kontrast und Farbfilter stellst du für alle Apps in den Bedienungshilfen deines Geräts ein.",
    deleteAccount: "Mein Konto löschen",
    testerLink: "Testseite",
    invTitle: "Dein Code",
    invNameLabel: "Für wen? (wird nur auf diesem Gerät gespeichert)",
    done: "Fertig",
    share: "Code teilen",
    cancel: "Abbrechen",
    nameTitle: "Wer ist das?",
    nameLabel: "Name (wird nur auf diesem Gerät gespeichert)",
    save: "Speichern",
    sentFree: "An. Endet um {time}.",
    sentClear: "Aus.",
    notifOnState: "🔔 Mitteilungen sind an",
    notifOffState: "🔕 Mitteilungen sind aus",
    notifBlocked: "🔕 Im Browser blockiert. Erlaube sie in den Website-Einstellungen.",
    notifUnsupported: "Dieser Browser kann keine Mitteilungen. Die App fragt alle 20 Sekunden selbst nach, solange sie offen ist.",
    contactFromCode: "Kontakt über Code {code}",
    contactUnnamed: "Kontakt ohne Namen",
    paused: "Pausiert: keine Anstöße mit dieser Person. Sie sieht das nicht.",
    active: "Aktiv",
    pausedTag: "Pausiert",
    pause: "Pausieren",
    resume: "Fortsetzen",
    rename: "Umbenennen",
    remove: "Entfernen",
    removeQ: "{name} entfernen?",
    removeX: "Ihr werdet euch nicht mehr vorgeschlagen. {name} erfährt nicht, warum. Zum Wiederverbinden braucht es einen neuen Code.",
    removeYes: "Entfernen",
    keep: "Behalten",
    withdraw: "Zurückziehen",
    validUntil: "Gültig bis {time}",
    deleteQ: "Konto löschen?",
    deleteX: "Deine Kontakte, Codes und Signale werden sofort vom Server gelöscht. Das lässt sich nicht rückgängig machen.",
    deleteYes: "Konto löschen",
    keepAccount: "Konto behalten",
    deleted: "Dein Konto ist gelöscht.",
    gone: "Dieses Konto gibt es auf dem Server nicht mehr. Du kannst neu beitreten.",
    copied: "Kopiert.",
    shareText: "Hier ist mein Code für {app}: {code} (24 Stunden gültig). Öffne {url} und gib ihn ein.",
    unknown_invite_code: "Diesen Code kennt der Server nicht. Prüfe die Schreibweise (6 Zeichen).",
    invite_already_used: "Dieser Code wurde schon benutzt. Bitte um einen neuen.",
    invite_expired: "Dieser Code ist abgelaufen (7 Tage). Bitte um einen neuen.",
    own_invite: "Das ist dein eigener Code. Schick ihn der anderen Person.",
    forbidden: "Neue Konten gehen auf diesem Server nur mit einem Code. Bitte die Person, die dich eingeladen hat.",
    netError: "Keine Verbindung zum Server. Versuch es gleich noch mal.",
    needConsent: "Bitte setze zuerst den Haken beim Einverständnis.",
    needCode: "Gib den Code ein (6 Zeichen für eine Person, 8 für einen Kreis).",
    alreadyPaired: "Ihr seid schon verbunden.",
    joined: "Verbunden. Ihr seid jetzt in euren Listen.",
    modeQ: "Frei zum",
    modeTalk: "Reden",
    modeWork: "Arbeiten",
    swOnWorkT: "Du bist frei zum Arbeiten",
    matchWorkWith: "{name} ist auch frei zum Arbeiten",
    matchWorkSome: "Jemand aus deinem Kreis ist auch frei zum Arbeiten",
    matchWorkLeft: "Arbeitet ihr zusammen? Gilt noch {min} Min.",
    matchCircle: "{name} aus „{circle}“ hat auch gerade Zeit",
    circles: "Kreise",
    circlesHint: "Ein Kreis hat bis zu 7 Personen. Ihr werdet immer nur zu zweit verbunden. Niemand im Kreis sieht, wer gerade frei ist.",
    newCircle: "Kreis anlegen",
    circleNameLabel: "Name des Kreises (sehen alle im Kreis)",
    circleKindQ: "Wofür ist der Kreis?",
    kindNormal: "Reden",
    kindWork: "Zusammen arbeiten",
    kindNormalHint: "Wer gerade Zeit hat, wird mit einer Person aus dem Kreis zum Reden verbunden.",
    kindWorkHint: "Stilles Mitarbeiten per Video, immer zu zweit, ohne Thema. Jede Seite arbeitet an ihrem eigenen Kram.",
    myNameLabel: "Dein Name in diesem Kreis",
    myNameHint: "Die anderen im Kreis sehen diesen Namen. Niemand sieht, wann du frei bist.",
    createCircle: "Anlegen",
    joinCircle: "Kreis beitreten",
    circleTag: "Kreis",
    workTag: "Arbeiten",
    members: "{n} von {max}",
    inviteToCircle: "Einladen",
    leave: "Verlassen",
    leaveQ: "„{name}“ verlassen?",
    leaveX: "Du wirst niemandem aus diesem Kreis mehr vorgeschlagen. Die anderen erfahren nicht, warum. Zum Zurückkommen braucht es einen neuen Code.",
    circleFull: "Der Kreis ist voll (7 Personen).",
    needCircleName: "Gib dem Kreis einen Namen.",
    circleCodeTitle: "Code für „{name}“",
    circleShareText: "Komm in meinen Kreis „{circle}“ bei {app}: Code {code} (7 Tage gültig). Öffne {url}",
    joinedCircle: "Du bist jetzt im Kreis „{name}“.",
    alreadyMember: "Du bist schon in diesem Kreis.",
    unknown_circle_code: "Diesen Kreis-Code kennt der Server nicht. Prüfe die Schreibweise (8 Zeichen).",
    circle_invite_expired: "Dieser Kreis-Code ist abgelaufen (7 Tage). Bitte um einen neuen.",
    circle_full: "Dieser Kreis ist voll (7 Personen).",
    me_name: "ich",
    pausedCircle: "Pausiert: keine Anstöße aus diesem Kreis. Niemand sieht das.",
  },
  en: {
    welcomeTitle: "Talk when you both have time",
    welcomeText: "Tap when you have a moment. If someone you added has one too, you both get a nudge to call. No appointments, no planning.",
    privacyShort: "Only “free” and a time limit leave this device. Nobody sees it unless you're both free. Delete everything at any time in Settings.",
    consent: "I agree that this app stores my free signals and my contacts' codes on the server until I delete them.",
    handQ: "Which hand do you usually hold your phone with?",
    handLeft: "Left",
    handBoth: "Both",
    handRight: "Right",
    handHint: "Buttons move to that side. You can change this later.",
    handLabel: "Use with",
    codeLabel: "Code from the person who invited you",
    startOwn: "Invite someone",
    joinBtn: "Join",
    inviteReady: "✅ {von}Your code {code} is already filled in. Tick the box, then tap “Join” below.",
    inviteFrom: "{name} invites you. ",
    openInApp: "📱 I have the HMU app: open it there",
    selfHint: "At first you only see yourself. Stay on, the other person joins within a few seconds.",
    tabSettings: "Settings",
    offline: "No connection right now. You count as “off” until it's back.",
    pushOff: "Notifications are off. Without them you won't hear when you're both free.",
    allowNotif: "Allow notifications",
    installHint: "Install the app so notifications reach you even when this tab is closed.",
    install: "Install",
    emptyTitle: "No one connected yet",
    emptyText: "HMU needs a second person. Invite someone you'd happily have a spontaneous call with.",
    managePeople: "Manage people",
    people: "People",
    swOffT: "I'm free right now",
    swOffS: "Tap. Nobody sees it unless you're both free.",
    swOnT: "You're free right now",
    swOnS: "Ends by itself at {time}",
    clear: "Never mind",
    howLong: "For",
    durOrMin: "or",
    durMinUnit: "min",
    durUntil: "until",
    talkUntil: "Calls possible until {time}.",
    talkUntilBuf: "Calls possible until {time} ({buf} min buffer before {until}).",
    durTooShort: "At least {min} minutes.",
    durTooShortUntil: "Too tight: with a {buf} min buffer before {until}, there aren't {min} minutes left.",
    durTooLong: "At most {max} minutes.",
    sentFreeUntil: "On. Calls possible until {time}.",
    joinedOff: "Have fun! You're no longer marked as free.",
    matchWith: "{name} is free too",
    matchSome: "Someone on your list is free too",
    matchLeft: "Up for a chat? Open for {min} more min.",
    callNow: "Connect now",
    hsOtherWaiting: "The other person is already waiting. Tap too and the call opens.",
    hsWaiting: "You're ready. Waiting {time} more for the other person.",
    hsWaitingBtn: "Waiting …",
    hsCancel: "Stop waiting",
    hsGo: "You're both ready.",
    hsOpen: "Open the call",
    hsTimeout: "The other person didn't make it. You can tap again while the match is open.",
    no_active_match: "This match isn't open anymore.",
    notNow: "Not now",
    missed: "Didn't line up this time. No worries.",
    loading: "Loading…",
    openInvites: "Codes not used yet",
    enterCode: "Enter a code",
    invite: "Invite someone",
    back: "Back",
    sound: "Sound",
    vibration: "Vibration",
    language: "Language",
    langAuto: "Like this device",
    installApp: "Install as app",
    otherDevice: "Use on another device",
    otherDeviceText: "Open this link on your other device. It works like a key: whoever has it acts as you. Don't share it.",
    copyLink: "Copy link",
    privacyTitle: "What the server knows",
    privacyLong: "Your key, who you're connected with (as random numbers), and your last free tap with its time limit and kind (talk or work). For circles also: the circle's name, who belongs to it and the name each person uses in it – never who is free right now. Your “free” stays on the server; only the one person who is free at the same time as you gets a nudge. No names of your single contacts (they stay on this device), no calendar, no location, no messages. Calls in this web app run on the video service {room_host} (Jitsi), not through this server. Notifications go through Google, Microsoft or Apple, depending on your device.",
    osA11y: "Text size, contrast and colour filters: set them for all apps in your device's accessibility settings.",
    deleteAccount: "Delete my account",
    testerLink: "Tester page",
    invTitle: "Your code",
    invNameLabel: "Who is it for? (only saved on this device)",
    done: "Done",
    share: "Share code",
    cancel: "Cancel",
    nameTitle: "Who is this?",
    nameLabel: "Name (only saved on this device)",
    save: "Save",
    sentFree: "On. Ends at {time}.",
    sentClear: "Off.",
    notifOnState: "🔔 Notifications are on",
    notifOffState: "🔕 Notifications are off",
    notifBlocked: "🔕 Blocked in this browser. Allow them in the site settings.",
    notifUnsupported: "This browser can't show notifications. The app checks every 20 seconds while it's open.",
    contactFromCode: "Contact from code {code}",
    contactUnnamed: "Unnamed contact",
    paused: "Paused: no nudges with this person. They don't see this.",
    active: "Active",
    pausedTag: "Paused",
    pause: "Pause",
    resume: "Resume",
    rename: "Rename",
    remove: "Remove",
    removeQ: "Remove {name}?",
    removeX: "You won't be suggested to each other any more. {name} won't learn why. To reconnect you'll need a new code.",
    removeYes: "Remove",
    keep: "Keep",
    withdraw: "Withdraw",
    validUntil: "Valid until {time}",
    deleteQ: "Delete your account?",
    deleteX: "Your contacts, codes and signals are removed from the server right away. This can't be undone.",
    deleteYes: "Delete account",
    keepAccount: "Keep account",
    deleted: "Your account is deleted.",
    gone: "This account no longer exists on the server. You can join again.",
    copied: "Copied.",
    shareText: "Here's my code for {app}: {code} (valid for 24 hours). Open {url} and enter it.",
    unknown_invite_code: "The server doesn't know this code. Check the spelling (6 characters).",
    invite_already_used: "This code has already been used. Ask for a new one.",
    invite_expired: "This code has expired (7 days). Ask for a new one.",
    own_invite: "That's your own code. Send it to the other person.",
    forbidden: "New accounts on this server need a code. Ask the person who invited you.",
    netError: "No connection to the server. Try again in a moment.",
    needConsent: "Please tick the consent box first.",
    needCode: "Enter the code (6 characters for a person, 8 for a circle).",
    alreadyPaired: "You're already connected.",
    joined: "Connected. You're now on each other's list.",
    modeQ: "Free to",
    modeTalk: "Talk",
    modeWork: "Work",
    swOnWorkT: "You're free to work",
    matchWorkWith: "{name} is free to work too",
    matchWorkSome: "Someone in your circle is free to work too",
    matchWorkLeft: "Work together? Open for {min} more min.",
    matchCircle: "{name} from “{circle}” is free too",
    circles: "Circles",
    circlesHint: "A circle has up to 7 people. You're always connected two at a time. Nobody in the circle sees who is free.",
    newCircle: "New circle",
    circleNameLabel: "Name of the circle (everyone in it sees this)",
    circleKindQ: "What is the circle for?",
    kindNormal: "Talking",
    kindWork: "Working together",
    kindNormalHint: "Whoever has time gets connected with one person from the circle for a chat.",
    kindWorkHint: "Quiet co-working on video, always two at a time, no topic. Each of you works on your own stuff.",
    myNameLabel: "Your name in this circle",
    myNameHint: "The others in the circle see this name. Nobody sees when you're free.",
    createCircle: "Create",
    joinCircle: "Join a circle",
    circleTag: "Circle",
    workTag: "Work",
    members: "{n} of {max}",
    inviteToCircle: "Invite",
    leave: "Leave",
    leaveQ: "Leave “{name}”?",
    leaveX: "You won't be suggested to anyone in this circle any more. The others won't learn why. To come back you'll need a new code.",
    circleFull: "The circle is full (7 people).",
    needCircleName: "Give the circle a name.",
    circleCodeTitle: "Code for “{name}”",
    circleShareText: "Join my circle “{circle}” on {app}: code {code} (valid for 7 days). Open {url}",
    joinedCircle: "You're now in the circle “{name}”.",
    alreadyMember: "You're already in this circle.",
    unknown_circle_code: "The server doesn't know this circle code. Check the spelling (8 characters).",
    circle_invite_expired: "This circle code has expired (7 days). Ask for a new one.",
    circle_full: "This circle is full (7 people).",
    me_name: "me",
    pausedCircle: "Paused: no nudges from this circle. Nobody sees this.",
  },
  fr: {
    welcomeTitle: "Se parler quand vous avez tous les deux le temps",
    welcomeText: "Touche quand tu as un moment. Si quelqu'un de ta liste en a un aussi, vous recevez tous les deux un signal pour vous appeler. Sans rendez-vous, sans rien planifier.",
    privacyShort: "Seuls « dispo » et une durée quittent cet appareil. Personne ne le voit, sauf si vous êtes dispo tous les deux. Tu peux tout supprimer à tout moment (Réglages).",
    consent: "J'accepte que l'app enregistre mes signaux « dispo » et les codes de mes contacts sur le serveur jusqu'à ce que je les supprime.",
    handQ: "Avec quelle main tiens-tu ton téléphone d'habitude ?",
    handLeft: "Gauche",
    handBoth: "Les deux",
    handRight: "Droite",
    handHint: "Les boutons passent de ce côté. Tu pourras changer ça plus tard.",
    handLabel: "Utiliser avec",
    codeLabel: "Code de la personne qui t'a invité·e",
    startOwn: "Inviter quelqu'un",
    joinBtn: "Rejoindre",
    inviteReady: "✅ {von}Ton code {code} est déjà saisi. Coche la case, puis touche « Rejoindre » en bas.",
    inviteFrom: "{name} t'invite. ",
    openInApp: "📱 J'ai l'app HMU : l'ouvrir là",
    selfHint: "Au début tu ne vois que toi. Reste, l'autre personne arrive dans quelques secondes.",
    tabSettings: "Réglages",
    offline: "Pas de connexion pour l'instant. Tu comptes comme « pas dispo » jusqu'à son retour.",
    pushOff: "Les notifications sont désactivées. Sans elles, tu ne sauras pas quand vous êtes dispo tous les deux.",
    allowNotif: "Autoriser les notifications",
    installHint: "Installe l'app pour que les notifications arrivent même quand cet onglet est fermé.",
    install: "Installer",
    emptyTitle: "Personne de connecté pour l'instant",
    emptyText: "HMU a besoin d'une deuxième personne. Invite quelqu'un avec qui tu aimerais bien t'appeler spontanément.",
    managePeople: "Gérer les contacts",
    people: "Contacts",
    swOffT: "J'ai du temps, là",
    swOffS: "Touche. Personne ne le voit, sauf si vous êtes dispo tous les deux.",
    swOnT: "Tu as du temps",
    swOnS: "S'arrête tout seul à {time}",
    clear: "Finalement non",
    howLong: "Pour",
    durOrMin: "ou",
    durMinUnit: "min",
    durUntil: "jusqu'à",
    talkUntil: "Appels possibles jusqu'à {time}.",
    talkUntilBuf: "Appels possibles jusqu'à {time} ({buf} min de marge avant {until}).",
    durTooShort: "Au moins {min} minutes.",
    durTooShortUntil: "Trop juste : avec {buf} min de marge avant {until}, il ne reste pas {min} minutes.",
    durTooLong: "Au maximum {max} minutes.",
    sentFreeUntil: "Activé. Appels possibles jusqu'à {time}.",
    joinedOff: "Bon appel ! Tu n'es plus marqué·e comme dispo.",
    matchWith: "{name} est dispo aussi",
    matchSome: "Quelqu'un de ta liste est dispo aussi",
    matchLeft: "Envie de parler ? Encore {min} min.",
    callNow: "Se connecter",
    hsOtherWaiting: "L'autre personne attend déjà. Touche aussi et l'appel s'ouvre.",
    hsWaiting: "Tu es prêt·e. On attend encore {time} l'autre personne.",
    hsWaitingBtn: "On attend …",
    hsCancel: "Ne plus attendre",
    hsGo: "Vous êtes prêts tous les deux.",
    hsOpen: "Ouvrir l'appel",
    hsTimeout: "L'autre personne n'est pas venue. Tu peux retoucher tant que la rencontre est ouverte.",
    no_active_match: "Cette rencontre n'est plus ouverte.",
    notNow: "Pas maintenant",
    missed: "Ça n'a pas collé cette fois. Pas de souci.",
    loading: "Chargement…",
    openInvites: "Codes pas encore utilisés",
    enterCode: "Saisir un code",
    invite: "Inviter quelqu'un",
    back: "Retour",
    sound: "Son",
    vibration: "Vibration",
    language: "Langue",
    langAuto: "Comme l'appareil",
    installApp: "Installer l'application",
    otherDevice: "Utiliser sur un autre appareil",
    otherDeviceText: "Ouvre ce lien sur ton autre appareil. Il fonctionne comme une clé : qui l'a agit en ton nom. Ne le partage pas.",
    copyLink: "Copier le lien",
    privacyTitle: "Ce que sait le serveur",
    privacyLong: "Ta clé, avec qui tu es relié·e (sous forme de numéros aléatoires) et ton dernier signal « dispo » avec sa durée et son type (parler ou travailler). Pour les cercles en plus : le nom du cercle, qui en fait partie et le nom que chacun·e s'y donne – jamais qui est dispo en ce moment. Ton « dispo » reste sur le serveur ; seule la personne dispo en même temps que toi reçoit un signal. Aucun nom de tes contacts individuels (ils restent sur cet appareil), ni agenda, ni lieu, ni message. Dans cette appli web, les appels passent par le service vidéo {room_host} (Jitsi), pas par ce serveur. Les notifications passent par Google, Microsoft ou Apple selon ton appareil.",
    osA11y: "Taille du texte, contraste et filtres de couleur : règle-les pour toutes les apps dans l'accessibilité de ton appareil.",
    deleteAccount: "Supprimer mon compte",
    testerLink: "Page de test",
    invTitle: "Ton code",
    invNameLabel: "Pour qui ? (enregistré seulement sur cet appareil)",
    done: "Terminé",
    share: "Partager le code",
    cancel: "Annuler",
    nameTitle: "Qui est-ce ?",
    nameLabel: "Nom (enregistré seulement sur cet appareil)",
    save: "Enregistrer",
    sentFree: "Activé. Jusqu'à {time}.",
    sentClear: "Désactivé.",
    notifOnState: "🔔 Notifications activées",
    notifOffState: "🔕 Notifications désactivées",
    notifBlocked: "🔕 Bloquées dans ce navigateur. Autorise-les dans les paramètres du site.",
    notifUnsupported: "Ce navigateur ne gère pas les notifications. L'app vérifie toutes les 20 secondes tant qu'elle est ouverte.",
    contactFromCode: "Contact du code {code}",
    contactUnnamed: "Contact sans nom",
    paused: "En pause : pas de signal avec cette personne. Elle ne le voit pas.",
    active: "Actif",
    pausedTag: "En pause",
    pause: "Mettre en pause",
    resume: "Reprendre",
    rename: "Renommer",
    remove: "Retirer",
    removeQ: "Retirer {name} ?",
    removeX: "Vous ne serez plus proposé·es l'un·e à l'autre. {name} ne saura pas pourquoi. Pour vous reconnecter, il faudra un nouveau code.",
    removeYes: "Retirer",
    keep: "Garder",
    withdraw: "Retirer le code",
    validUntil: "Valable jusqu'à {time}",
    deleteQ: "Supprimer ton compte ?",
    deleteX: "Tes contacts, codes et signaux sont supprimés du serveur tout de suite. C'est irréversible.",
    deleteYes: "Supprimer le compte",
    keepAccount: "Garder le compte",
    deleted: "Ton compte est supprimé.",
    gone: "Ce compte n'existe plus sur le serveur. Tu peux rejoindre à nouveau.",
    copied: "Copié.",
    shareText: "Voici mon code pour {app} : {code} (valable 24 heures). Ouvre {url} et saisis-le.",
    unknown_invite_code: "Le serveur ne connaît pas ce code. Vérifie l'orthographe (6 caractères).",
    invite_already_used: "Ce code a déjà été utilisé. Demande-en un nouveau.",
    invite_expired: "Ce code a expiré (7 jours). Demande-en un nouveau.",
    own_invite: "C'est ton propre code. Envoie-le à l'autre personne.",
    forbidden: "Sur ce serveur, un nouveau compte demande un code. Demande à la personne qui t'a invité·e.",
    netError: "Pas de connexion au serveur. Réessaie dans un instant.",
    needConsent: "Coche d'abord la case d'accord.",
    needCode: "Saisis le code (6 caractères pour une personne, 8 pour un cercle).",
    alreadyPaired: "Vous êtes déjà reliés.",
    joined: "C'est fait. Vous êtes maintenant dans vos listes.",
    modeQ: "Dispo pour",
    modeTalk: "Parler",
    modeWork: "Travailler",
    swOnWorkT: "Tu es dispo pour travailler",
    matchWorkWith: "{name} est dispo pour travailler aussi",
    matchWorkSome: "Quelqu'un de ton cercle est dispo pour travailler aussi",
    matchWorkLeft: "Vous travaillez ensemble ? Encore {min} min.",
    matchCircle: "{name} de « {circle} » est dispo aussi",
    circles: "Cercles",
    circlesHint: "Un cercle compte jusqu'à 7 personnes. Vous êtes toujours reliés à deux. Personne dans le cercle ne voit qui est dispo.",
    newCircle: "Nouveau cercle",
    circleNameLabel: "Nom du cercle (visible par tout le cercle)",
    circleKindQ: "À quoi sert ce cercle ?",
    kindNormal: "Parler",
    kindWork: "Travailler ensemble",
    kindNormalHint: "Qui a du temps est relié·e à une personne du cercle pour parler.",
    kindWorkHint: "Travail silencieux en vidéo, toujours à deux, sans sujet. Chacun·e avance sur ses propres affaires.",
    myNameLabel: "Ton nom dans ce cercle",
    myNameHint: "Les autres du cercle voient ce nom. Personne ne voit quand tu es dispo.",
    createCircle: "Créer",
    joinCircle: "Rejoindre un cercle",
    circleTag: "Cercle",
    workTag: "Travail",
    members: "{n} sur {max}",
    inviteToCircle: "Inviter",
    leave: "Quitter",
    leaveQ: "Quitter « {name} » ?",
    leaveX: "Tu ne seras plus proposé·e à personne de ce cercle. Les autres ne sauront pas pourquoi. Pour revenir, il faudra un nouveau code.",
    circleFull: "Le cercle est complet (7 personnes).",
    needCircleName: "Donne un nom au cercle.",
    circleCodeTitle: "Code pour « {name} »",
    circleShareText: "Rejoins mon cercle « {circle} » sur {app} : code {code} (valable 7 jours). Ouvre {url}",
    joinedCircle: "Tu es maintenant dans le cercle « {name} ».",
    alreadyMember: "Tu es déjà dans ce cercle.",
    unknown_circle_code: "Le serveur ne connaît pas ce code de cercle. Vérifie l'orthographe (8 caractères).",
    circle_invite_expired: "Ce code de cercle a expiré (7 jours). Demande-en un nouveau.",
    circle_full: "Ce cercle est complet (7 personnes).",
    me_name: "moi",
    pausedCircle: "En pause : aucun signal de ce cercle. Personne ne le voit.",
  },
};

// ---------------------------------------------------------------------------
// Speicher (immer mit try/catch: privater Modus, blockierte Daten)
// ---------------------------------------------------------------------------
const store = {
  get(k, d = null) { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* egal */ } },
  del(k) { try { localStorage.removeItem(k); } catch { /* egal */ } },
  json(k, d) { try { return JSON.parse(store.get(k)) ?? d; } catch { return d; } },
};

function deviceLang() {
  const l = (navigator.language || "en").toLowerCase();
  return l.startsWith("de") ? "de" : l.startsWith("fr") ? "fr" : "en";
}
let LANG = deviceLang();
function t(key, params = {}) {
  const text = TEXTS[LANG][key] ?? TEXTS.en[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, k) => params[k] ?? "");
}
const $ = (id) => document.getElementById(id);
let APP = { app_name: "HMU", room_host: "meet.ffmuc.net", invite_needs_secret: false, match_ttl_seconds: 600 };

function applyTexts() {
  const pref = store.get(K.lang, "auto");
  LANG = pref === "auto" ? deviceLang() : pref;
  document.documentElement.lang = LANG;
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n, { room_host: APP.room_host }); });
  document.querySelectorAll("[data-i18n-aria]").forEach((el) => { el.setAttribute("aria-label", t(el.dataset.i18nAria)); });
  ["appName", "appNameFoot"].forEach((id) => { $(id).textContent = APP.app_name; });
  document.title = APP.app_name;
}
const fmtClock = (ms) => new Date(ms).toLocaleTimeString(LANG, { hour: "2-digit", minute: "2-digit" });

// ---------------------------------------------------------------------------
// Bedienung Rechts / Links / Beidseitig (Muster aus Kiezschatten FR6)
// ---------------------------------------------------------------------------
function storedHand() {
  const v = store.get(K.hand);
  return ["right", "left", "both"].includes(v) ? v : "right";
}
function effectiveHand() {
  const landscapeTouch = window.matchMedia("(orientation: landscape) and (pointer: coarse)").matches;
  return landscapeTouch ? "both" : storedHand();
}
function applyHand() {
  const hand = effectiveHand();
  document.body.classList.remove("hand-right", "hand-left", "hand-both");
  document.body.classList.add(`hand-${hand}`);
  // DOM-Reihenfolge statt CSS-Spiegelung: Tab-Reihenfolge = Sichtreihenfolge.
  document.querySelectorAll(".thumb-row").forEach((row) => {
    const kids = [...row.children];
    if (kids.length < 2) return;
    const primary = kids.find((k) => k.classList.contains("primary")) || kids[kids.length - 1];
    const rest = kids.filter((k) => k !== primary);
    const order = hand === "left" ? [primary, ...rest] : [...rest, primary];
    order.forEach((el) => row.appendChild(el));
  });
  document.querySelectorAll("[data-hand-seg] button").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.hand === storedHand()));
  });
}

// ---------------------------------------------------------------------------
// Server
// ---------------------------------------------------------------------------
const token = () => store.get(K.token);

async function api(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  const tok = token();
  if (tok) headers.Authorization = `Bearer ${tok}`;
  let resp;
  try {
    resp = await fetch(path, { method, headers, body: body ? JSON.stringify(body) : undefined, cache: "no-store" });
  } catch {
    setOffline(true);
    throw new Error("netError");
  }
  setOffline(false);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    if (data.error === "unknown_token" && tok) accountGone();
    throw new Error(data.error || `HTTP ${resp.status}`);
  }
  return data;
}
function errText(err) {
  return TEXTS[LANG][err.message] ? t(err.message) : `${t("netError")} (${err.message})`;
}
function setOffline(on) { $("offline").hidden = !on; }

function announce(msg) {
  const el = $("toast");
  el.textContent = "";
  setTimeout(() => { el.textContent = msg; }, 30);
}

// ---------------------------------------------------------------------------
// Ansichten
// ---------------------------------------------------------------------------
function show(viewId) {
  document.querySelectorAll("section.view").forEach((s) => s.classList.toggle("active", s.id === viewId));
  $("gearBtn").hidden = viewId !== "viewNow";
  if (viewId === "viewPeople") loadContacts();
  if (viewId === "viewSettings") renderSettings();
  if (viewId === "viewNow") { refreshMe(); renderPush(); }
  window.scrollTo(0, 0);
}

// ---------------------------------------------------------------------------
// Hauptschalter
// ---------------------------------------------------------------------------
let me = { state: "unknown", remaining_seconds: null };
let meFetchedAt = 0;
let contactsCache = null;
let circlesCache = null;      // GET /circles: nur Mitglieder + Namen, nie wer frei ist
let lastContacts = null;

const hasWorkCircle = () => (circlesCache || []).some((c) => c.kind === "arbeiten");
function freeMode() {
  if (!hasWorkCircle()) return "reden";
  return store.get(K.mode, "reden") === "arbeiten" ? "arbeiten" : "reden";
}
function renderMode() {
  const show = hasWorkCircle();
  document.querySelectorAll("#modeSeg button").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.mode === freeMode()));
  });
  return show;
}

function isOn() {
  if (me.state !== "available" || me.remaining_seconds == null) return false;
  return me.remaining_seconds - (Date.now() - meFetchedAt) / 1000 > 0;
}
function renderState() {
  const on = isOn();
  const sw = $("switchBtn");
  sw.setAttribute("aria-pressed", String(on));
  const working = (on ? me.mode : freeMode()) === "arbeiten";
  $("swTitle").textContent = on ? (working ? t("swOnWorkT") : t("swOnT")) : t("swOffT");
  $("swSub").textContent = on ? t("swOnS", { time: fmtClock(meFetchedAt + me.remaining_seconds * 1000) }) : t("swOffS");
  const matchOpen = $("matchCard").classList.contains("visible");
  $("clearBtn").hidden = !on || matchOpen;
  $("durationSet").hidden = on || matchOpen;
  $("modeSet").hidden = !renderMode() || on || matchOpen;
  $("durCustom").hidden = on || matchOpen;
  $("durHint").hidden = on || matchOpen;
  if (!on && !matchOpen) renderDurHint();   // Uhrzeit im Hinweis läuft mit
}

async function refreshMe() {
  if (!token()) return;
  try {
    me = await api("GET", "/me");
    meFetchedAt = Date.now();
  } catch { /* Banner zeigt es */ }
  renderState();
}

// Dauer (Tester-Feedback 23.11.2026): Vorauswahl, freie Minutenzahl oder
// „bis HH:MM“. Bei „bis“ enden Gespräche FREE_BUFFER_MIN vorher: Wer bis
// 18:46 Zeit hat, bekommt ab 18:36 keinen Treffer mehr.
// Gespeichert in K.dur: "15" | "30" | "60" | "90" | "m:NN" | "u:HH:MM".
const FREE_BUFFER_MIN = 10;
const DUR_PRESETS = [15, 30, 60, 90];
function freeLimits() {
  return { min: APP.free_min_minutes || 5, max: APP.free_max_minutes || 1080 };
}
function durChoice() {
  const v = String(store.get(K.dur, "60"));
  if (v.startsWith("m:")) {
    const n = parseInt(v.slice(2), 10);
    if (n > 0) return { kind: "min", min: n };
  }
  if (v.startsWith("u:") && /^\d{2}:\d{2}$/.test(v.slice(2))) return { kind: "until", until: v.slice(2) };
  const n = parseInt(v, 10);
  return { kind: "preset", min: DUR_PRESETS.includes(n) ? n : 60 };
}
// { seconds, endMs, untilMs? } oder { error, … }. endMs = letzter Moment für Gespräche.
function freeWindow(now = Date.now()) {
  const c = durChoice();
  const lim = freeLimits();
  if (c.kind === "until") {
    const [h, m] = c.until.split(":").map(Number);
    const d = new Date(now);
    d.setHours(h, m, 0, 0);
    // Schon vorbei? Dann ist morgen gemeint (abends „bis 07:00“ = nächster Morgen; max. 18 h, Jakob 25.11.2026).
    if (d.getTime() <= now) d.setDate(d.getDate() + 1);
    const untilMs = d.getTime();
    const endMs = untilMs - FREE_BUFFER_MIN * 60000;
    const seconds = Math.floor((endMs - now) / 1000);
    if (seconds < lim.min * 60) return { error: "durTooShortUntil", untilMs, endMs };
    if (seconds > lim.max * 60) return { error: "durTooLong", untilMs, endMs };
    return { seconds, endMs, untilMs };
  }
  if (c.min < lim.min) return { error: "durTooShort" };
  if (c.min > lim.max) return { error: "durTooLong" };
  return { seconds: c.min * 60, endMs: now + c.min * 60000 };
}
function durErrText(w) {
  const lim = freeLimits();
  return t(w.error, { min: lim.min, max: lim.max, buf: FREE_BUFFER_MIN, until: w.untilMs ? fmtClock(w.untilMs) : "" });
}
function renderDurHint() {
  const el = $("durHint");
  if (!el) return;
  const w = freeWindow();
  el.classList.toggle("err", Boolean(w.error));
  if (w.error) el.textContent = durErrText(w);
  else if (w.untilMs) el.textContent = t("talkUntilBuf", { time: fmtClock(w.endMs), until: fmtClock(w.untilMs), buf: FREE_BUFFER_MIN });
  else el.textContent = t("talkUntil", { time: fmtClock(w.endMs) });
}
function renderDuration() {
  const c = durChoice();
  document.querySelectorAll("#durationSeg button").forEach((b) => {
    b.setAttribute("aria-pressed", String(c.kind === "preset" && parseInt(b.dataset.min, 10) === c.min));
  });
  const mi = $("durMinInput");
  const ui = $("durUntilInput");
  if (mi) {
    mi.classList.toggle("on", c.kind === "min");
    if (document.activeElement !== mi) mi.value = c.kind === "min" ? String(c.min) : "";
  }
  if (ui) {
    ui.classList.toggle("on", c.kind === "until");
    if (document.activeElement !== ui) ui.value = c.kind === "until" ? c.until : "";
  }
  renderDurHint();
}

// offMsg: Text-Schlüssel für die Ansage beim Ausschalten (Vorgabe „Aus.“).
async function setFree(on, offMsg) {
  let seconds = 60;
  let win = null;
  if (on) {
    win = freeWindow();
    if (win.error) {
      announce(durErrText(win));
      renderDuration();
      return;
    }
    seconds = win.seconds;
  }
  const state = on ? "available" : "unavailable";
  // Sofortige Rückmeldung (< 100 ms, P3); der Server bestätigt danach.
  me = on ? { state, remaining_seconds: seconds } : { state: "unknown", remaining_seconds: null };
  meFetchedAt = Date.now();
  renderState();
  if (on) chime([523.25], 0.12);
  try {
    // „Doch nicht“ = 1 Minute nicht frei, danach wieder unbekannt.
    const sig = { source: "gesture", state, ttl_seconds: seconds };
    // Art nur mitschicken, wenn es einen Kreis „Arbeiten“ gibt (sonst wie bisher).
    if (on && hasWorkCircle()) sig.mode = freeMode();
    if (on) me.mode = sig.mode || "reden";
    const r = await api("POST", "/signal", sig);
    if (on && r.me) { me = r.me; meFetchedAt = Date.now(); renderState(); }
    const endTime = fmtClock(Date.now() + seconds * 1000);
    announce(on ? t(win.untilMs ? "sentFreeUntil" : "sentFree", { time: endTime }) : t(offMsg || "sentClear"));
  } catch (err) {
    announce(errText(err));
    refreshMe();
  }
}

// ---------------------------------------------------------------------------
// Match
// ---------------------------------------------------------------------------
function contactName(c) {
  const names = store.json(K.names, {});
  return names[c.pair_id] || (c.invite_code && names[`code:${c.invite_code}`]) || null;
}

async function pollOnce() {
  if (!token()) return;
  try {
    const d = await api("GET", "/poll");
    if (d.matched && store.get(K.seen) !== d.room_url) showMatch(d);
    else if (!d.matched && match) closeMatch(true);
  } catch { /* nächster Takt */ }
}

// Handschlag (26.11.2026): Ein Treffer öffnet noch kein Gespräch. Wer
// „Jetzt verbinden“ tippt, meldet /matches/<id>/ready und wartet höchstens
// ready_wait_seconds auf die andere Seite. Erst bei go = true gibt es den Raum.
// Ältere Server ohne Handschlag (config.handshake fehlt): Raum sofort wie bisher.
const handshakeOn = () => APP.handshake === true;
let match = null;
let matchTimer = null;
let waitTimer = null;       // Sekunden-Countdown + schnelles Nachfragen beim Warten
let readyBusy = false;
let wasWaiting = false;     // eigener Tipp lief ohne „go“ ab → Hinweis zeigen

function showMatch(d) {
  if (match && match.room_url === d.room_url) { updateMatch(d); return; }
  match = d;
  wasWaiting = false;
  $("missedNote").hidden = true;
  $("matchCard").classList.add("visible");
  renderMatch();
  renderState();
  tickMatch();
  clearInterval(matchTimer);
  matchTimer = setInterval(tickMatch, 15000);
  show("viewNow");
  chime([392, 587.33], 0.16);           // tief–hoch: „zwei Punkte treffen sich“
  vibrate([30, 60, 30]);
  $("joinLink").focus({ preventScroll: true });
}
// Neuer Handschlag-Stand für denselben Treffer (aus /poll oder /ready).
function updateMatch(d) {
  if (!match) return;
  const before = { other: !!match.other_ready, go: !!match.go };
  if (match.self_ready && !match.go && !d.self_ready && !d.go) wasWaiting = true;
  const { room_url: roomUrl, ...rest } = d;   // /ready liefert room_url nur bei go
  match = { ...match, ...rest };
  if (roomUrl) match.room_url = roomUrl;
  if (match.self_ready || match.go) wasWaiting = false;
  if (!before.other && match.other_ready && !match.self_ready) vibrate([30, 60, 30]);
  if (!before.go && match.go) { chime([587.33, 784], 0.12); vibrate([40, 40, 40]); }
  renderMatch();
}
function hsPhase() {
  if (!match || !handshakeOn()) return "legacy";
  if (match.go) return "go";
  if (match.self_ready) return "waiting";
  return match.other_ready ? "other" : "ask";
}
function renderMatch() {
  if (!match) return;
  const phase = hsPhase();
  const link = $("joinLink");
  const card = $("matchCard");
  card.classList.toggle("hs", phase !== "legacy");
  card.querySelector(".pair .me").classList.toggle("ready", phase === "waiting" || phase === "go");
  card.querySelector(".pair .other").classList.toggle("ready", phase === "other" || phase === "go");
  const roomReady = phase === "legacy" || phase === "go";
  link.href = roomReady ? match.room_url : "#";   // „#“ hält den Knopf per Tastatur bedienbar
  link.setAttribute("aria-disabled", String(phase === "waiting"));
  link.classList.toggle("waiting", phase === "waiting");
  link.textContent = phase === "go" ? t("hsOpen") : phase === "waiting" ? t("hsWaitingBtn") : t("callNow");
  $("dismissBtn").textContent = phase === "waiting" ? t("hsCancel") : t("notNow");
  clearInterval(waitTimer);
  waitTimer = phase === "waiting" ? setInterval(tickWait, 1000) : null;
  matchTitle();
  tickMatch();
}
// Beim Warten: Countdown jede Sekunde, alle 3 s beim Server nachfragen.
let waitTicks = 0;
function tickWait() {
  if (!match || hsPhase() !== "waiting") return;
  tickMatch();
  waitTicks += 1;
  if (match.wait_until && Date.now() >= match.wait_until * 1000) {
    // Frist um: Tipp gilt als zurückgenommen (Server sieht es genauso).
    updateMatch({ self_ready: false, wait_until: null });
    return;
  }
  if (waitTicks % 3 === 0 && document.visibilityState === "visible") pollOnce();
}
function fmtLeft(sec) {
  const s = Math.max(0, Math.ceil(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
async function sendReady() {
  if (!match || readyBusy) return;
  readyBusy = true;
  try {
    const d = await api("POST", `/matches/${match.pair_id}/ready`, {});
    updateMatch(d);
    // Zweiter Tipp: Raum gleich öffnen. Klappt das nicht (Pop-up-Sperre),
    // bleibt „Gespräch öffnen“ als Knopf stehen.
    if (d.state === "go" && d.room_url) {
      const w = window.open(d.room_url, "_blank");
      if (w) { try { w.opener = null; } catch { /* egal */ } joined(); }
    }
  } catch (err) {
    if (err.message === "no_active_match") closeMatch(true);
    announce(errText(err));
  } finally { readyBusy = false; }
}
async function cancelReady() {
  if (!match) return;
  try { await api("POST", `/matches/${match.pair_id}/cancel`, {}); } catch { /* Frist räumt sowieso auf */ }
  updateMatch({ self_ready: false, wait_until: null });
  wasWaiting = false;
  renderMatch();
}
// Raum geöffnet: Treffer schließen und das eigene „frei“ beenden
// (Tester-Feedback 23.11.2026), damit nach dem Gespräch kein zweiter Treffer kommt.
function joined() {
  setTimeout(() => {
    closeMatch(false);
    if (isOn()) setFree(false, "joinedOff");
  }, 300);
}
function matchTitle() {
  if (!match) return;
  const work = match.kind === "arbeiten";
  if (match.circle_id) {
    // Kreis-Treffer: Name, den sich die andere Person im Kreis gegeben hat.
    const name = match.partner_name;
    if (work) $("matchTitle").textContent = name ? t("matchWorkWith", { name }) : t("matchWorkSome");
    else $("matchTitle").textContent = name ? t("matchCircle", { name, circle: match.circle_name || "" }) : t("matchSome");
    return;
  }
  const c = (contactsCache || []).find((x) => x.pair_id === match.pair_id);
  const name = c && contactName(c);
  $("matchTitle").textContent = name ? t("matchWith", { name }) : t("matchSome");
}
function tickMatch() {
  if (!match) return;
  const left = Math.ceil((match.created_at * 1000 + APP.match_ttl_seconds * 1000 - Date.now()) / 60000);
  if (left <= 0) { closeMatch(true); return; }
  const leftText = t(match.kind === "arbeiten" ? "matchWorkLeft" : "matchLeft", { min: left });
  const phase = hsPhase();
  let text;
  if (phase === "legacy") text = `${leftText} ${t("selfHint")}`;
  else if (phase === "go") text = `${t("hsGo")} ${t("selfHint")}`;
  else if (phase === "waiting") text = t("hsWaiting", { time: fmtLeft(match.wait_until - Date.now() / 1000) });
  else if (phase === "other") text = t("hsOtherWaiting");
  else text = wasWaiting ? `${t("hsTimeout")} ${leftText}` : leftText;
  $("matchText").textContent = text;
  matchTitle();
}
function closeMatch(expired) {
  if (match) store.set(K.seen, match.room_url);
  match = null;
  wasWaiting = false;
  clearInterval(matchTimer);
  clearInterval(waitTimer);
  waitTimer = null;
  $("matchCard").classList.remove("visible");
  renderState();
  if (expired) {
    $("missedNote").hidden = false;
    setTimeout(() => { $("missedNote").hidden = true; }, 4000);
  }
}

// Ton + Vibration (P5): jedes Muster genau eine Bedeutung, beides abschaltbar.
function vibrate(p) { if (store.get(K.vibe, "1") === "1" && navigator.vibrate) { try { navigator.vibrate(p); } catch { /* egal */ } } }
let audioCtx = null;
function chime(freqs, step) {
  if (store.get(K.sound, "1") !== "1") return;
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    audioCtx = audioCtx || new Ctx();
    const ctx = audioCtx;
    freqs.forEach((f, i) => {
      const at = ctx.currentTime + i * step;
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, at);
      g.gain.exponentialRampToValueAtTime(0.18, at + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, at + 0.35);
      o.connect(g).connect(ctx.destination);
      o.start(at); o.stop(at + 0.4);
    });
  } catch { /* ohne Ton weiter */ }
}

// Knopf „Verbinden“ in der Mitteilung = „Jetzt verbinden“ tippen (Handschlag).
async function connectFromNotification() {
  await pollOnce();
  const phase = hsPhase();
  if (phase === "ask" || phase === "other") sendReady();
}

let pollTimer = null;
function startPolling() {
  if (pollTimer) return;
  pollOnce();
  pollTimer = setInterval(() => { if (document.visibilityState === "visible") { pollOnce(); renderState(); } }, POLL_MS);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") { pollOnce(); refreshMe(); renderPush(); }
  });
  navigator.serviceWorker?.addEventListener("message", (e) => {
    if (e.data && e.data.type === "ks-notification-click") {
      if (e.data.connect) connectFromNotification(); else pollOnce();
    }
  });
}

// ---------------------------------------------------------------------------
// Leute
// ---------------------------------------------------------------------------
function fmtTime(ts) {
  return new Date(ts * 1000).toLocaleString(LANG, { weekday: "short", hour: "2-digit", minute: "2-digit" });
}

async function loadContacts() {
  if (!token()) return;
  $("peopleLoading").hidden = contactsCache !== null;
  try {
    const [d, cd] = await Promise.all([
      api("GET", "/contacts"),
      api("GET", "/circles").catch(() => ({ circles: [] })),   // älterer Server: keine Kreise
    ]);
    contactsCache = d.contacts;
    circlesCache = cd.circles || [];
    lastContacts = d;
    if (d.me) { me = d.me; meFetchedAt = Date.now(); }
    renderState();
    renderContacts(d);
    renderCircles();
  } catch (err) {
    $("peopleLoading").hidden = false;
    $("peopleLoading").textContent = errText(err);
    return;
  }
  $("peopleLoading").hidden = true;
}

function labelFor(c) {
  return contactName(c) || (c.invite_code ? t("contactFromCode", { code: c.invite_code }) : t("contactUnnamed"));
}

function renderContacts(d) {
  const has = d.contacts.length > 0 || (circlesCache || []).length > 0;
  // Hauptbildschirm: Leerzustand oder Punkte (nur Namen, nie ein Status)
  $("emptyState").hidden = has;
  $("inviteEmptyRow").hidden = has;
  $("switchArea").hidden = !has;
  $("peopleWrap").hidden = !has;
  const dots = $("dots");
  dots.replaceChildren();
  for (const c of d.contacts) {
    const li = document.createElement("li");
    const dot = document.createElement("span"); dot.className = `dot-p${c.paused ? " paused" : ""}`; dot.setAttribute("aria-hidden", "true");
    const name = document.createElement("span"); name.textContent = labelFor(c) + (c.paused ? ` (${t("pausedTag")})` : "");
    li.append(dot, name);
    dots.append(li);
  }
  for (const c of circlesCache || []) {
    const li = document.createElement("li");
    const dot = document.createElement("span"); dot.className = `dot-p${c.paused ? " paused" : ""}`; dot.setAttribute("aria-hidden", "true");
    const name = document.createElement("span");
    name.textContent = `${c.name} (${c.member_count})${c.kind === "arbeiten" ? " · " + t("workTag") : ""}`;
    li.append(dot, name);
    dots.append(li);
  }
  // Leute-Ansicht
  const list = $("contactList");
  list.replaceChildren();
  $("peopleEmpty").hidden = d.contacts.length > 0 || (circlesCache || []).length > 0;
  for (const c of d.contacts) {
    const label = labelFor(c);
    const li = document.createElement("li");
    li.className = "card contact";
    const row1 = document.createElement("div"); row1.className = "row1";
    const who = document.createElement("span"); who.className = "who";
    const dot = document.createElement("span"); dot.className = `dot-p${c.paused ? " paused" : ""}`; dot.setAttribute("aria-hidden", "true");
    who.append(dot, document.createTextNode(label));
    const tag = document.createElement("span"); tag.className = "tag";
    tag.textContent = c.paused ? `⏸ ${t("pausedTag")}` : t("active");
    row1.append(who, tag);
    li.append(row1);
    if (c.paused) { const p = document.createElement("p"); p.className = "small muted"; p.textContent = t("paused"); li.append(p); }
    const actions = document.createElement("div"); actions.className = "actions";
    actions.append(
      mkBtn(c.paused ? t("resume") : t("pause"), "secondary", async () => {
        try { await api("POST", `/contacts/${c.pair_id}/pause`, { paused: !c.paused }); loadContacts(); } catch (err) { announce(errText(err)); }
      }),
      mkBtn(t("rename"), "secondary", () => askName(c)),
      mkBtn(t("remove"), "danger", () => confirmBox(
        t("removeQ", { name: label }), t("removeX", { name: label }), t("removeYes"), t("keep"),
        async () => { try { await api("DELETE", `/contacts/${c.pair_id}`); loadContacts(); } catch (err) { announce(errText(err)); } },
      )),
    );
    li.append(actions);
    list.append(li);
  }
  const inv = $("inviteList");
  inv.replaceChildren();
  $("invitesWrap").hidden = d.open_invites.length === 0;
  const names = store.json(K.names, {});
  for (const i of d.open_invites) {
    const li = document.createElement("li");
    li.className = "card contact";
    const row1 = document.createElement("div"); row1.className = "row1";
    const who = document.createElement("span"); who.className = "who";
    who.textContent = `${i.code}${names[`code:${i.code}`] ? " · " + names[`code:${i.code}`] : ""}`;
    const tag = document.createElement("span"); tag.className = "tag"; tag.textContent = t("validUntil", { time: fmtTime(i.expires_at) });
    row1.append(who, tag);
    const actions = document.createElement("div"); actions.className = "actions";
    actions.append(
      mkBtn(t("share"), "secondary", () => shareCode(i.code)),
      mkBtn(t("withdraw"), "danger", async () => { try { await api("DELETE", `/invites/${i.code}`); loadContacts(); } catch (err) { announce(errText(err)); } }),
    );
    li.append(row1, actions);
    inv.append(li);
  }
  matchTitle();
  // Neuer Kontakt ohne Namen: einmal nach dem Namen fragen.
  const unnamed = d.contacts.find((c) => !contactName(c) && !askedFor.has(c.pair_id));
  if (unnamed && !document.querySelector("dialog[open]")) { askedFor.add(unnamed.pair_id); askName(unnamed); }
}
const askedFor = new Set();

// ---------------------------------------------------------------------------
// Kreise (bis 7 Personen; Treffer immer zu zweit, niemand sieht, wer frei ist)
// ---------------------------------------------------------------------------
function renderCircles() {
  const list = $("circleList");
  list.replaceChildren();
  for (const c of circlesCache || []) {
    const li = document.createElement("li");
    li.className = "card contact";
    const row1 = document.createElement("div"); row1.className = "row1";
    const who = document.createElement("span"); who.className = "who";
    const dot = document.createElement("span"); dot.className = `dot-p${c.paused ? " paused" : ""}`; dot.setAttribute("aria-hidden", "true");
    who.append(dot, document.createTextNode(c.name));
    const tag = document.createElement("span"); tag.className = "tag";
    tag.textContent = `${c.kind === "arbeiten" ? t("workTag") : t("circleTag")} · ${t("members", { n: c.member_count, max: c.max_members })}`;
    row1.append(who, tag);
    li.append(row1);
    const mem = document.createElement("p"); mem.className = "small muted";
    mem.textContent = c.members.map((m) => (m.is_me ? `${m.name || t("me_name")} (${t("me_name")})` : (m.name || "–"))).join(" · ");
    li.append(mem);
    if (c.paused) { const p = document.createElement("p"); p.className = "small muted"; p.textContent = t("pausedCircle"); li.append(p); }
    const actions = document.createElement("div"); actions.className = "actions";
    const full = c.member_count >= c.max_members;
    const inv = mkBtn(t("inviteToCircle"), "secondary", () => circleInvite(c));
    if (full) { inv.disabled = true; inv.title = t("circleFull"); }
    actions.append(
      inv,
      mkBtn(c.paused ? t("resume") : t("pause"), "secondary", async () => {
        try { await api("POST", `/circles/${c.circle_id}/me`, { paused: !c.paused }); loadContacts(); } catch (err) { announce(errText(err)); }
      }),
      mkBtn(t("leave"), "danger", () => confirmBox(
        t("leaveQ", { name: c.name }), t("leaveX"), t("leave"), t("keep"),
        async () => { try { await api("POST", `/circles/${c.circle_id}/leave`, {}); loadContacts(); } catch (err) { announce(errText(err)); } },
      )),
    );
    li.append(actions);
    list.append(li);
  }
}

let circleKind = "normal";
function renderCircleKind() {
  document.querySelectorAll("#circleKindSeg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.kind === circleKind)));
  $("circleKindHint").textContent = t(circleKind === "arbeiten" ? "kindWorkHint" : "kindNormalHint");
}
function openNewCircle() {
  circleKind = "normal";
  $("circleName").value = ""; $("circleMyName").value = ""; $("circleError").textContent = "";
  renderCircleKind();
  $("circleDialog").showModal();
  $("circleName").focus();
}
async function submitNewCircle() {
  const name = $("circleName").value.trim();
  if (!name) { $("circleError").textContent = t("needCircleName"); $("circleName").focus(); return; }
  try {
    const d = await api("POST", "/circles", { name, kind: circleKind, my_name: $("circleMyName").value.trim() });
    if (!token()) store.set(K.token, d.token);
    $("circleDialog").close();
    showCircleCode(d.circle.name, d.invite_code, d.expires_at);
    loadContacts();
  } catch (err) { $("circleError").textContent = errText(err); }
}
let lastCircleInvite = null;
function showCircleCode(circleName, code, expiresAt) {
  lastInvite = null;
  lastCircleInvite = { code, name: circleName };
  $("invNameWrap").hidden = true;
  $("invTitle").textContent = t("circleCodeTitle", { name: circleName });
  $("invCode").textContent = code;
  $("invExpires").textContent = t("validUntil", { time: fmtTime(expiresAt) });
  const dlg = $("inviteDialog");
  if (!dlg.open) dlg.showModal();
}
async function circleInvite(c) {
  try {
    const d = await api("POST", `/circles/${c.circle_id}/invites`, {});
    showCircleCode(c.name, d.invite_code, d.expires_at);
  } catch (err) { announce(errText(err)); }
}
async function shareCircleCode(code, circle) {
  const url = `${location.origin}/?kreis=${code}`;
  const text = t("circleShareText", { app: APP.app_name, circle, code, url });
  if (navigator.share) {
    try { await navigator.share({ title: APP.app_name, text }); return; } catch { /* abgebrochen */ }
  }
  try { await navigator.clipboard.writeText(text); announce(t("copied")); } catch { prompt("", text); }
}
let pendingCircleCode = null;
let afterCircleJoin = null;
function openCircleJoin(code, then) {
  pendingCircleCode = code;
  afterCircleJoin = then || null;
  $("cjName").value = ""; $("cjError").textContent = "";
  $("circleJoinDialog").showModal();
  $("cjName").focus();
}
async function submitCircleJoin() {
  try {
    const d = await api("POST", `/circles/join/${pendingCircleCode}`, { my_name: $("cjName").value.trim() });
    store.set(K.token, d.token);
    $("circleJoinDialog").close();
    announce(d.already_member ? t("alreadyMember") : t("joinedCircle", { name: d.circle.name }));
    const then = afterCircleJoin; afterCircleJoin = null;
    if (then) then(); else loadContacts();
  } catch (err) { $("cjError").textContent = errText(err); }
}

function mkBtn(label, cls, fn) {
  const b = document.createElement("button");
  b.type = "button"; b.className = cls; b.textContent = label;
  b.addEventListener("click", fn);
  return b;
}

function askName(c) {
  const dlg = $("nameDialog");
  $("nameInput").value = contactName(c) || "";
  dlg.dataset.pair = c.pair_id;
  dlg.showModal();
  $("nameInput").focus();
}

function confirmBox(title, text, yes, no, onYes) {
  $("confTitle").textContent = title;
  $("confText").textContent = text;
  $("confYes").textContent = yes;
  $("confNo").textContent = no;
  const dlg = $("confirmDialog");
  $("confYes").onclick = () => { dlg.close(); onYes(); };
  $("confNo").onclick = () => dlg.close();
  dlg.showModal();
  $("confNo").focus();
}

let lastInvite = null;
async function createInvite() {
  const dlg = $("inviteDialog");
  lastCircleInvite = null;
  $("invNameWrap").hidden = false;
  $("invTitle").textContent = t("invTitle");
  $("invCode").textContent = "······";
  $("invName").value = "";
  $("invExpires").textContent = "";
  dlg.showModal();
  try {
    const d = await api("POST", "/invites", {});
    if (!token()) store.set(K.token, d.token);
    lastInvite = d.invite_code;
    $("invCode").textContent = d.invite_code;
    $("invExpires").textContent = t("validUntil", { time: fmtTime(d.expires_at) });
  } catch (err) {
    $("invCode").textContent = "–";
    $("invExpires").textContent = errText(err);
  }
}
function saveInviteName() {
  const n = $("invName").value.trim();
  if (!n || !lastInvite) return;
  const names = store.json(K.names, {});
  names[`code:${lastInvite}`] = n;
  store.set(K.names, JSON.stringify(names));
}
async function shareCode(code) {
  const url = `${location.origin}/?code=${code}`;
  const text = t("shareText", { app: APP.app_name, code, url });
  if (navigator.share) {
    try { await navigator.share({ title: APP.app_name, text }); return; } catch { /* abgebrochen */ }
  }
  try { await navigator.clipboard.writeText(text); announce(t("copied")); } catch { prompt("", text); }
}

async function joinWithCode(code, errEl, then) {
  const raw = code.trim();
  const clean = raw.toUpperCase();
  if (/^[A-Z0-9]{8}$/.test(clean)) {
    // 8 Zeichen = Kreis-Code: erst den eigenen Namen im Kreis erfragen.
    errEl.textContent = "";
    openCircleJoin(clean, then);
    return false;
  }
  if (!/^[A-Z0-9]{6}$/.test(clean)) {
    // Ein langer Wert ist ein Schlüssel von einem anderen Gerät.
    if (/^[A-Za-z0-9_-]{20,}$/.test(raw)) {
      store.set(K.token, raw);
      try { await api("GET", "/me"); return true; } catch (err) { store.del(K.token); errEl.textContent = errText(err); return false; }
    }
    errEl.textContent = t("needCode");
    return false;
  }
  try {
    const d = await api("POST", `/invites/${clean}/join`, {});
    store.set(K.token, d.token);
    // Name der einladenden Person vom Server übernehmen, damit niemand den eigenen Namen einträgt
    // (Testbefund 25.11.2026: Dialog „Wer ist das?“ wurde mit dem eigenen Namen gefüllt).
    if (d.inviter_name && d.pair_id) {
      const names = store.json(K.names, {});
      if (!names[d.pair_id]) { names[d.pair_id] = d.inviter_name; store.set(K.names, JSON.stringify(names)); }
    }
    announce(d.already_paired ? t("alreadyPaired") : t("joined"));
    errEl.textContent = "";
    return true;
  } catch (err) {
    errEl.textContent = errText(err);
    return false;
  }
}

// ---------------------------------------------------------------------------
// Einstellungen, Mitteilungen, Installation
// ---------------------------------------------------------------------------
function renderSettings() {
  const tok = token();
  $("deviceLink").textContent = tok ? `${location.origin}/#t=${tok}` : "";
  $("langSelect").value = store.get(K.lang, "auto");
  $("soundToggle").checked = store.get(K.sound, "1") === "1";
  $("vibeToggle").checked = store.get(K.vibe, "1") === "1";
  renderNotif();
}
const pushSupported = () => "Notification" in window && "serviceWorker" in navigator && "PushManager" in window;
function renderNotif() {
  const btn = $("notifyBtn");
  if (!pushSupported()) { $("notifState").textContent = t("notifUnsupported"); btn.hidden = true; return; }
  const p = Notification.permission;
  $("notifState").textContent = p === "granted" ? t("notifOnState") : p === "denied" ? t("notifBlocked") : t("notifOffState");
  btn.hidden = p !== "default";
}
function renderPush() {
  $("pushOff").hidden = !pushSupported() || Notification.permission === "granted" || !token();
  $("pushOff").querySelector("button").hidden = pushSupported() && Notification.permission === "denied";
}

function b64ToBytes(s) {
  const pad = "=".repeat((4 - (s.length % 4)) % 4);
  const raw = atob((s + pad).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}
async function subscribePush() {
  if (!pushSupported() || Notification.permission !== "granted") return;
  try {
    const reg = await navigator.serviceWorker.ready;
    const keyResp = await fetch("/vapid_public_key");
    if (!keyResp.ok) return;
    const { publicKey } = await keyResp.json();
    let sub = await reg.pushManager.getSubscription();
    if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToBytes(publicKey) });
    await api("POST", "/push/subscribe", { subscription: sub.toJSON(), lang: LANG });
  } catch (err) { console.warn("Push", err); }
}

let deferredInstall = null;
function setupInstall() {
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredInstall = e;
    $("installBtn").hidden = false;
    $("installHint").hidden = false;
  });
  window.addEventListener("appinstalled", () => { $("installBtn").hidden = true; $("installHint").hidden = true; deferredInstall = null; });
  document.querySelectorAll('[data-action="install"]').forEach((b) => b.addEventListener("click", async () => {
    if (!deferredInstall) return;
    deferredInstall.prompt();
    await deferredInstall.userChoice.catch(() => null);
    deferredInstall = null;
    $("installBtn").hidden = true; $("installHint").hidden = true;
  }));
}

function accountGone() {
  store.del(K.token);
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  contactsCache = null;
  show("viewWelcome");
  $("joinError").textContent = t("gone");
}

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------
function importTokenFromHash() {
  const m = location.hash.match(/^#t=([A-Za-z0-9_-]+)$/);
  if (!m) return;
  store.set(K.token, m[1]);
  history.replaceState(null, "", location.pathname + location.search);
}

function enterApp() {
  show("viewNow");
  startPolling();
  subscribePush();
  loadContacts();
}

function wire() {
  $("gearBtn").addEventListener("click", () => show("viewSettings"));
  $("managePeople").addEventListener("click", () => show("viewPeople"));
  $("peopleBtn2").addEventListener("click", () => show("viewPeople"));
  document.querySelectorAll('[data-action="back"]').forEach((b) => b.addEventListener("click", () => show("viewNow")));
  document.querySelectorAll('[data-action="invite"]').forEach((b) => b.addEventListener("click", createInvite));
  document.querySelectorAll('[data-action="notify"]').forEach((b) => b.addEventListener("click", async () => {
    // Als Erstes im Tipp fragen (Safari verlangt die Geste).
    await Notification.requestPermission();
    await subscribePush();
    renderNotif(); renderPush();
  }));
  document.querySelectorAll("[data-hand-seg] button").forEach((b) => b.addEventListener("click", () => {
    store.set(K.hand, b.dataset.hand); applyHand();
  }));
  window.matchMedia("(orientation: landscape)").addEventListener?.("change", applyHand);

  $("joinForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!$("consent").checked) { $("joinError").textContent = t("needConsent"); $("consent").focus(); return; }
    if (await joinWithCode($("codeInput").value, $("joinError"), enterApp)) enterApp();
  });
  $("startOwnBtn").addEventListener("click", async () => {
    if (!$("consent").checked) { $("joinError").textContent = t("needConsent"); $("consent").focus(); return; }
    if (APP.invite_needs_secret) { $("joinError").textContent = t("forbidden"); return; }
    await createInvite();
    if (token()) enterApp();
  });

  document.querySelectorAll("#durationSeg button").forEach((b) => b.addEventListener("click", () => {
    store.set(K.dur, b.dataset.min); renderDuration();
  }));
  $("durMinInput").addEventListener("input", (e) => {
    const n = parseInt(e.target.value, 10);
    if (n > 0) { store.set(K.dur, `m:${n}`); renderDuration(); }
  });
  const onUntil = (e) => {
    const v = (e.target.value || "").slice(0, 5);
    if (/^\d{2}:\d{2}$/.test(v)) { store.set(K.dur, `u:${v}`); renderDuration(); }
  };
  $("durUntilInput").addEventListener("input", onUntil);
  $("durUntilInput").addEventListener("change", onUntil);
  [$("durMinInput"), $("durUntilInput")].forEach((el) => el.addEventListener("blur", renderDuration));
  $("switchBtn").addEventListener("click", () => setFree(!isOn()));
  $("clearBtn").addEventListener("click", () => setFree(false));
  $("dismissBtn").addEventListener("click", () => {
    if (hsPhase() === "waiting") { cancelReady(); return; }
    closeMatch(false);
  });
  // „Jetzt verbinden“: Mit Handschlag erst „bereit“ melden; den Raum öffnet der
  // Link nur, wenn beide getippt haben (go) oder der Server keinen Handschlag kennt.
  $("joinLink").addEventListener("click", (e) => {
    const phase = hsPhase();
    if (phase === "legacy" || phase === "go") { joined(); return; }
    e.preventDefault();
    if (phase !== "waiting") sendReady();
  });

  $("invShare").addEventListener("click", () => {
    if (lastCircleInvite) { shareCircleCode(lastCircleInvite.code, lastCircleInvite.name); return; }
    saveInviteName(); if (lastInvite) shareCode(lastInvite);
  });
  $("newCircleBtn").addEventListener("click", openNewCircle);
  $("circleCancel").addEventListener("click", () => $("circleDialog").close());
  $("circleForm").addEventListener("submit", (e) => { e.preventDefault(); submitNewCircle(); });
  document.querySelectorAll("#circleKindSeg button").forEach((b) => b.addEventListener("click", () => { circleKind = b.dataset.kind; renderCircleKind(); }));
  $("cjCancel").addEventListener("click", () => $("circleJoinDialog").close());
  $("circleJoinForm").addEventListener("submit", (e) => { e.preventDefault(); submitCircleJoin(); });
  document.querySelectorAll("#modeSeg button").forEach((b) => b.addEventListener("click", () => {
    store.set(K.mode, b.dataset.mode); renderState();
  }));
  $("invClose").addEventListener("click", () => { saveInviteName(); $("inviteDialog").close(); loadContacts(); });
  $("enterCodeBtn").addEventListener("click", () => { $("codeInput2").value = ""; $("codeError").textContent = ""; $("codeDialog").showModal(); $("codeInput2").focus(); });
  $("codeCancel").addEventListener("click", () => $("codeDialog").close());
  $("codeForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = $("codeInput2").value;
    if (/^[A-Za-z0-9]{8}$/.test(v.trim())) $("codeDialog").close();
    if (await joinWithCode(v, $("codeError"))) { $("codeDialog").close(); loadContacts(); }
  });
  $("nameCancel").addEventListener("click", () => $("nameDialog").close());
  $("nameForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const dlg = $("nameDialog");
    const names = store.json(K.names, {});
    const n = $("nameInput").value.trim();
    if (n) names[dlg.dataset.pair] = n; else delete names[dlg.dataset.pair];
    store.set(K.names, JSON.stringify(names));
    dlg.close();
    loadContacts();
  });

  $("soundToggle").addEventListener("change", (e) => store.set(K.sound, e.target.checked ? "1" : "0"));
  $("vibeToggle").addEventListener("change", (e) => store.set(K.vibe, e.target.checked ? "1" : "0"));
  $("langSelect").addEventListener("change", (e) => {
    store.set(K.lang, e.target.value); applyTexts(); renderState(); renderSettings(); loadContacts(); subscribePush();
  });
  $("copyLinkBtn").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("deviceLink").textContent); announce(t("copied")); } catch { /* manuell markierbar */ }
  });
  $("deleteBtn").addEventListener("click", () => confirmBox(t("deleteQ"), t("deleteX"), t("deleteYes"), t("keepAccount"), async () => {
    try {
      await api("DELETE", "/account");
      try { const reg = await navigator.serviceWorker?.ready; const sub = await reg?.pushManager.getSubscription(); await sub?.unsubscribe(); } catch { /* egal */ }
      store.del(K.token); store.del(K.names); store.del(K.seen); store.del(K.mode);
      circlesCache = null;
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
      contactsCache = null;
      show("viewWelcome");
      $("joinError").textContent = t("deleted");
    } catch (err) { announce(errText(err)); }
  }));
  // Schlüssel-Link auf demselben Tab (#t=…) ohne Neuladen übernehmen.
  window.addEventListener("hashchange", () => { if (/^#t=/.test(location.hash)) { importTokenFromHash(); enterApp(); } });
}

async function init() {
  try { APP = { ...APP, ...(await (await fetch("/config.json", { cache: "no-store" })).json()) }; } catch { /* Vorgabe */ }
  applyTexts();
  applyHand();
  renderDuration();
  renderState();
  wire();
  setupInstall();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  importTokenFromHash();
  const qs = new URLSearchParams(location.search);
  const code = qs.get("code") || qs.get("kreis");
  if (code) $("codeInput").value = code;
  if (qs.get("code") && !token()) showInviteBanner(qs.get("code").trim().toUpperCase());
  // Bereits angemeldet + Kreis-Link: direkt beitreten (Name erfragen).
  if (qs.get("kreis") && token()) setTimeout(() => openCircleJoin(qs.get("kreis").trim().toUpperCase()), 300);
  if (token()) enterApp(); else show("viewWelcome");
  if (qs.get("verbinden") && token()) {
    history.replaceState(null, "", location.pathname + location.hash);
    connectFromNotification();
  }
  setInterval(() => { if (document.visibilityState === "visible") renderState(); }, 30000);
}

// Einladungs-Banner: Zustand und Einlader-Name kommen vom Server, nie aus dem Link
// (Testbefund 25.11.2026: ?von= war fälschbar; abgelaufener Code zeigte trotzdem ✅).
async function showInviteBanner(c) {
  let info = null;
  try { info = await (await fetch(`/invites/${encodeURIComponent(c)}`, { cache: "no-store" })).json(); } catch { /* offline: ohne Banner */ }
  if (!info || !info.state) return;
  const banner = $("inviteBanner");
  if (info.state !== "ok") {
    const key = { expired: "invite_expired", used: "invite_already_used", unknown: "unknown_invite_code" }[info.state];
    $("inviteBannerText").textContent = t(key);
    $("openAppLink").hidden = true;
    $("codeInput").value = "";
    banner.hidden = false;
    return;
  }
  const von = (info.inviter_name || "").slice(0, 40);
  $("inviteBannerText").textContent = t("inviteReady", { code: c, von: von ? t("inviteFrom", { name: von }) : "" });
  banner.hidden = false;
  if (/iPhone|iPad|Macintosh/.test(navigator.userAgent)) {
    const q = new URLSearchParams({ c, r: location.origin });
    if (von) q.set("n", von);
    $("openAppLink").href = "hmu://join?" + q.toString();
    $("openAppLink").hidden = false;
  }
}

init();
