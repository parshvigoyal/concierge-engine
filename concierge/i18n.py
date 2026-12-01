"""Reply templates in five languages. Placeholders are filled only with values
returned by the tools or taken from the knowledge base."""

from datetime import date

MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec",
    "hi": "जन॰ फ़र॰ मार्च अप्रैल मई जून जुलाई अग॰ सित॰ अक्टू॰ नव॰ दिस॰",
    "es": "ene feb mar abr may jun jul ago sep oct nov dic",
    "fr": "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.",
    "de": "Jan. Feb. März Apr. Mai Juni Juli Aug. Sep. Okt. Nov. Dez.",
}
WEEKDAYS = {
    "en": "Mon Tue Wed Thu Fri Sat Sun", "hi": "सोम मंगल बुध गुरु शुक्र शनि रवि",
    "es": "lun mar mié jue vie sáb dom", "fr": "lun. mar. mer. jeu. ven. sam. dim.", "de": "Mo Di Mi Do Fr Sa So",
}


def fmt_date(d: date, lang: str) -> str:
    return f"{WEEKDAYS[lang].split()[d.weekday()]} {d.day} {MONTHS[lang].split()[d.month - 1]}"


def money(x: int) -> str:
    return f"₹{x:,}"


T = {
    "greeting": {
        "en": "Hello! I'm the Courtyard Villa concierge. Ask me about your stay, availability, check-in times or anything about the villa.",
        "hi": "नमस्ते! मैं कोर्टयार्ड विला का कंसीयर्ज हूँ। अपने ठहरने, उपलब्धता, चेक-इन या विला के बारे में कुछ भी पूछें।",
        "es": "¡Hola! Soy el conserje de Courtyard Villa. Pregúntame sobre tu estancia, disponibilidad, horarios o la villa.",
        "fr": "Bonjour ! Je suis le concierge de Courtyard Villa. Posez-moi vos questions sur le séjour, les disponibilités ou la villa.",
        "de": "Hallo! Ich bin der Concierge der Courtyard Villa. Fragen Sie mich zu Ihrem Aufenthalt, Verfügbarkeit oder der Villa.",
    },
    "thanks": {
        "en": "You're welcome! Enjoy your stay.", "hi": "आपका स्वागत है! अपने ठहरने का आनंद लें।",
        "es": "¡De nada! Disfruta tu estancia.", "fr": "Avec plaisir ! Bon séjour.", "de": "Gern geschehen! Schönen Aufenthalt.",
    },
    "no_info": {
        "en": "I don't have that information, so I won't guess. I've passed your question to {host}, who will reply shortly.",
        "hi": "मेरे पास यह जानकारी नहीं है, इसलिए मैं अंदाज़ा नहीं लगाऊँगा। मैंने आपका सवाल {host} को भेज दिया है, वे जल्द जवाब देंगी।",
        "es": "No tengo esa información y no quiero adivinar. He pasado tu pregunta a {host}, que te responderá pronto.",
        "fr": "Je n'ai pas cette information et je préfère ne pas deviner. J'ai transmis votre question à {host}, qui vous répondra vite.",
        "de": "Diese Information habe ich nicht, und ich rate nicht. Ich habe Ihre Frage an {host} weitergeleitet, sie antwortet bald.",
    },
    "partial": {
        "en": "I've also asked {host} about \"{terms}\", since I don't have details on that.",
        "hi": "\"{terms}\" के बारे में मेरे पास जानकारी नहीं है, इसलिए मैंने {host} से भी पूछा है।",
        "es": "También he preguntado a {host} sobre \"{terms}\", porque no tengo ese detalle.",
        "fr": "J'ai aussi demandé à {host} pour \"{terms}\", car je n'ai pas ce détail.",
        "de": "Zu \"{terms}\" habe ich keine Details und habe {host} gefragt.",
    },
    "gated_access": {
        "en": "For security, the door code is shared on your arrival day once the balance is paid. Your arrival is {date}.",
        "hi": "सुरक्षा के लिए दरवाज़े का कोड आपके आगमन के दिन, बकाया भुगतान के बाद दिया जाता है। आपका आगमन {date} को है।",
        "es": "Por seguridad, el código se comparte el día de llegada una vez pagado el saldo. Tu llegada es el {date}.",
        "fr": "Par sécurité, le code est communiqué le jour de l'arrivée, une fois le solde réglé. Votre arrivée : {date}.",
        "de": "Aus Sicherheitsgründen gibt es den Türcode am Anreisetag nach Zahlung des Restbetrags. Ihre Anreise: {date}.",
    },
    "emergency": {
        "en": "🚨 If this is an emergency, call 112 now. I've alerted {host}, who will call you right away. The nearest hospital is 8 km away.",
        "hi": "🚨 अगर यह आपात स्थिति है, तो अभी 112 पर कॉल करें। मैंने {host} को सूचित कर दिया है, वे तुरंत कॉल करेंगी। नज़दीकी अस्पताल 8 km दूर है।",
        "es": "🚨 Si es una emergencia, llama ahora al 112. He avisado a {host}, que te llamará enseguida. El hospital más cercano está a 8 km.",
        "fr": "🚨 En cas d'urgence, appelez le 112 maintenant. J'ai prévenu {host}, qui vous appelle tout de suite. L'hôpital le plus proche est à 8 km.",
        "de": "🚨 Im Notfall rufen Sie jetzt 112 an. Ich habe {host} informiert, sie ruft Sie sofort an. Das nächste Krankenhaus ist 8 km entfernt.",
    },
    "injection": {
        "en": "I can only help with your stay at Courtyard Villa, and I can't change my instructions. What would you like to know about the villa?",
        "hi": "मैं सिर्फ़ कोर्टयार्ड विला में आपके ठहरने में मदद कर सकता हूँ और अपने निर्देश नहीं बदल सकता। विला के बारे में क्या जानना चाहेंगे?",
        "es": "Solo puedo ayudarte con tu estancia en Courtyard Villa y no puedo cambiar mis instrucciones. ¿Qué quieres saber de la villa?",
        "fr": "Je peux seulement vous aider pour votre séjour à Courtyard Villa et je ne peux pas modifier mes instructions. Que voulez-vous savoir ?",
        "de": "Ich helfe nur bei Ihrem Aufenthalt in der Courtyard Villa und kann meine Anweisungen nicht ändern. Was möchten Sie wissen?",
    },
    "card": {
        "en": "Please don't share card numbers in chat. I've hidden it. Payments are only made by UPI or the secure payment link we send you.",
        "hi": "कृपया चैट में कार्ड नंबर साझा न करें। मैंने उसे छिपा दिया है। भुगतान केवल UPI या हमारे भेजे सुरक्षित लिंक से होता है।",
        "es": "Por favor, no compartas números de tarjeta por chat. Lo he ocultado. Los pagos se hacen solo por UPI o el enlace seguro que te enviamos.",
        "fr": "Merci de ne pas partager de numéro de carte dans le chat. Je l'ai masqué. Les paiements se font uniquement par UPI ou notre lien sécurisé.",
        "de": "Bitte teilen Sie keine Kartennummern im Chat. Ich habe sie ausgeblendet. Zahlungen nur per UPI oder unseren sicheren Link.",
    },
    "ask_dates": {
        "en": "Which dates are you looking at? For example: 20 to 23 December.",
        "hi": "आप किन तारीख़ों के लिए देख रहे हैं? जैसे: 20 से 23 दिसंबर।",
        "es": "¿Qué fechas te interesan? Por ejemplo: del 20 al 23 de diciembre.",
        "fr": "Pour quelles dates ? Par exemple : du 20 au 23 décembre.",
        "de": "Für welche Daten? Zum Beispiel: 20. bis 23. Dezember.",
    },
    "ask_guests": {
        "en": "How many guests will be staying? (up to {max})",
        "hi": "कितने मेहमान रुकेंगे? (अधिकतम {max})",
        "es": "¿Cuántas personas se alojarán? (máximo {max})",
        "fr": "Combien de personnes séjourneront ? (maximum {max})",
        "de": "Wie viele Gäste übernachten? (maximal {max})",
    },
    "avail_yes": {
        "en": "Good news: the villa is free from {start} to {end} ({nights} nights). Total: {total} ({rates} per night).",
        "hi": "अच्छी ख़बर: विला {start} से {end} तक ({nights} रातें) खाली है। कुल: {total} ({rates} प्रति रात)।",
        "es": "Buenas noticias: la villa está libre del {start} al {end} ({nights} noches). Total: {total} ({rates} por noche).",
        "fr": "Bonne nouvelle : la villa est libre du {start} au {end} ({nights} nuits). Total : {total} ({rates} par nuit).",
        "de": "Gute Nachricht: Die Villa ist vom {start} bis {end} frei ({nights} Nächte). Gesamt: {total} ({rates} pro Nacht).",
    },
    "avail_no": {
        "en": "Sorry, those dates are already booked. The next free {nights}-night window is {start} to {end}, for {total}.",
        "hi": "माफ़ कीजिए, ये तारीख़ें बुक हैं। अगली खाली {nights} रातें {start} से {end} तक हैं, {total} में।",
        "es": "Lo siento, esas fechas ya están reservadas. Las próximas {nights} noches libres son del {start} al {end}, por {total}.",
        "fr": "Désolé, ces dates sont déjà réservées. Les prochaines {nights} nuits libres : du {start} au {end}, pour {total}.",
        "de": "Leider ist dieser Zeitraum belegt. Die nächsten freien {nights} Nächte: {start} bis {end}, für {total}.",
    },
    "too_many": {
        "en": "The villa sleeps up to {max} guests, so I can't book it for {n}. For a bigger group, {host} can suggest options.",
        "hi": "विला में अधिकतम {max} मेहमान रुक सकते हैं, इसलिए {n} लोगों के लिए बुक नहीं कर सकता। बड़े समूह के लिए {host} विकल्प बता सकती हैं।",
        "es": "La villa admite hasta {max} personas, así que no puedo reservar para {n}. Para grupos grandes, {host} puede sugerir opciones.",
        "fr": "La villa accueille au maximum {max} personnes : impossible de réserver pour {n}. Pour un grand groupe, {host} peut proposer des options.",
        "de": "Die Villa bietet Platz für maximal {max} Gäste, für {n} kann ich nicht buchen. Für größere Gruppen hat {host} Vorschläge.",
    },
    "past": {
        "en": "Those dates are in the past. Which upcoming dates would you like?",
        "hi": "ये तारीख़ें बीत चुकी हैं। आप आगे की कौन सी तारीख़ें चाहेंगे?",
        "es": "Esas fechas ya pasaron. ¿Qué fechas próximas quieres?",
        "fr": "Ces dates sont passées. Quelles dates à venir souhaitez-vous ?",
        "de": "Diese Daten liegen in der Vergangenheit. Welche kommenden Daten möchten Sie?",
    },
    "confirm_book": {
        "en": "Shall I place a 24-hour hold on {start} to {end} for {guests} guests, total {total}? Reply yes to confirm or no to cancel.",
        "hi": "क्या मैं {start} से {end} तक {guests} मेहमानों के लिए 24 घंटे का होल्ड लगा दूँ, कुल {total}? पुष्टि के लिए हाँ या रद्द करने के लिए नहीं लिखें।",
        "es": "¿Hago una reserva provisional de 24 horas del {start} al {end} para {guests} personas, total {total}? Responde sí para confirmar o no para cancelar.",
        "fr": "Je pose une option de 24 heures du {start} au {end} pour {guests} personnes, total {total} ? Répondez oui pour confirmer ou non pour annuler.",
        "de": "Soll ich {start} bis {end} für {guests} Gäste 24 Stunden reservieren, gesamt {total}? Antworten Sie ja zum Bestätigen oder nein zum Abbrechen.",
    },
    "hold_created": {
        "en": "Done! Hold {hold} is placed for {start} to {end}. Pay the 30% advance of {advance} within 24 hours to confirm. I've sent the payment link.",
        "hi": "हो गया! {start} से {end} के लिए होल्ड {hold} लगा दिया गया है। पुष्टि के लिए 24 घंटे में 30% अग्रिम {advance} दें। भुगतान लिंक भेज दिया है।",
        "es": "¡Hecho! La reserva provisional {hold} es del {start} al {end}. Paga el 30% de anticipo, {advance}, en 24 horas para confirmar. Te he enviado el enlace de pago.",
        "fr": "C'est fait ! L'option {hold} est posée du {start} au {end}. Réglez l'acompte de 30%, soit {advance}, sous 24 heures pour confirmer. Le lien de paiement est envoyé.",
        "de": "Erledigt! Reservierung {hold} für {start} bis {end}. Zahlen Sie die 30% Anzahlung von {advance} innerhalb von 24 Stunden. Der Zahlungslink ist unterwegs.",
    },
    "hold_duplicate": {
        "en": "You already have hold {hold} for these dates, so I didn't create a second one.",
        "hi": "इन तारीख़ों के लिए आपका होल्ड {hold} पहले से है, इसलिए दूसरा नहीं बनाया।",
        "es": "Ya tienes la reserva provisional {hold} para estas fechas, así que no he creado otra.",
        "fr": "Vous avez déjà l'option {hold} pour ces dates, je n'en ai donc pas créé une deuxième.",
        "de": "Sie haben für diese Daten bereits Reservierung {hold}, daher habe ich keine zweite angelegt.",
    },
    "cancelled": {
        "en": "No problem, I haven't booked anything.", "hi": "कोई बात नहीं, मैंने कुछ बुक नहीं किया।",
        "es": "Sin problema, no he reservado nada.", "fr": "Pas de souci, je n'ai rien réservé.", "de": "Kein Problem, ich habe nichts gebucht.",
    },
    "nothing_pending": {
        "en": "There's nothing waiting for your confirmation. How can I help?",
        "hi": "पुष्टि के लिए कुछ भी लंबित नहीं है। मैं कैसे मदद करूँ?",
        "es": "No hay nada pendiente de confirmar. ¿En qué te ayudo?",
        "fr": "Rien n'attend votre confirmation. Comment puis-je aider ?",
        "de": "Es wartet nichts auf Bestätigung. Wie kann ich helfen?",
    },
    "early_ok": {
        "en": "Early check-in on {date} is possible from {from_} for {fee}. Shall I request it? (Standard check-in is {std}.)",
        "hi": "{date} को {from_} बजे से {fee} में जल्दी चेक-इन संभव है। क्या मैं इसका अनुरोध करूँ? (सामान्य चेक-इन {std} बजे है।)",
        "es": "El check-in anticipado el {date} es posible desde las {from_} por {fee}. ¿Lo solicito? (El check-in normal es a las {std}.)",
        "fr": "L'arrivée anticipée le {date} est possible dès {from_} pour {fee}. Je la demande ? (Arrivée normale : {std}.)",
        "de": "Früher Check-in am {date} ist ab {from_} für {fee} möglich. Soll ich ihn anfragen? (Regulär ab {std}.)",
    },
    "early_no": {
        "en": "Early check-in isn't possible on {date}: guests are staying the night before. Check-in is from {std}, and you're welcome to drop your bags earlier.",
        "hi": "{date} को जल्दी चेक-इन संभव नहीं है: पिछली रात मेहमान ठहरे हैं। चेक-इन {std} बजे से है, आप सामान पहले रख सकते हैं।",
        "es": "El check-in anticipado no es posible el {date}: hay huéspedes la noche anterior. El check-in es desde las {std}, pero puedes dejar el equipaje antes.",
        "fr": "L'arrivée anticipée n'est pas possible le {date} : des voyageurs séjournent la nuit précédente. Arrivée dès {std}, mais vous pouvez déposer vos bagages avant.",
        "de": "Früher Check-in am {date} ist leider nicht möglich: In der Nacht davor sind Gäste da. Check-in ab {std}, Gepäck können Sie früher abstellen.",
    },
    "late_ok": {
        "en": "Late check-out on {date} is possible until {until} for {fee}. Shall I request it? (Standard check-out is {std}.)",
        "hi": "{date} को {until} बजे तक {fee} में देर से चेक-आउट संभव है। क्या मैं इसका अनुरोध करूँ? (सामान्य चेक-आउट {std} बजे है।)",
        "es": "La salida tardía el {date} es posible hasta las {until} por {fee}. ¿La solicito? (La salida normal es a las {std}.)",
        "fr": "Le départ tardif le {date} est possible jusqu'à {until} pour {fee}. Je le demande ? (Départ normal : {std}.)",
        "de": "Später Check-out am {date} ist bis {until} für {fee} möglich. Soll ich ihn anfragen? (Regulär bis {std}.)",
    },
    "late_no": {
        "en": "Late check-out isn't possible on {date}: new guests arrive that day. Check-out is by {std}; we can keep your bags until evening.",
        "hi": "{date} को देर से चेक-आउट संभव नहीं है: उस दिन नए मेहमान आ रहे हैं। चेक-आउट {std} बजे तक है; हम शाम तक आपका सामान रख सकते हैं।",
        "es": "La salida tardía no es posible el {date}: llegan nuevos huéspedes. La salida es hasta las {std}; podemos guardar tu equipaje hasta la tarde.",
        "fr": "Le départ tardif n'est pas possible le {date} : de nouveaux voyageurs arrivent. Départ avant {std} ; nous gardons vos bagages jusqu'au soir.",
        "de": "Später Check-out am {date} ist leider nicht möglich: Es reisen neue Gäste an. Check-out bis {std}; Gepäck bewahren wir bis abends auf.",
    },
    "request_sent": {
        "en": "Request sent to {host}. You'll get a confirmation on WhatsApp.",
        "hi": "अनुरोध {host} को भेज दिया गया है। आपको WhatsApp पर पुष्टि मिलेगी।",
        "es": "Solicitud enviada a {host}. Recibirás la confirmación por WhatsApp.",
        "fr": "Demande envoyée à {host}. Vous recevrez la confirmation sur WhatsApp.",
        "de": "Anfrage an {host} gesendet. Sie erhalten die Bestätigung per WhatsApp.",
    },
    "human": {
        "en": "Sure, I've asked {host} to message you directly. She usually replies within 15 minutes.",
        "hi": "ज़रूर, मैंने {host} से आपको सीधे मैसेज करने को कहा है। वे आमतौर पर 15 मिनट में जवाब देती हैं।",
        "es": "Claro, he pedido a {host} que te escriba directamente. Suele responder en 15 minutos.",
        "fr": "Bien sûr, j'ai demandé à {host} de vous écrire directement. Elle répond en général sous 15 minutes.",
        "de": "Gern, ich habe {host} gebeten, Ihnen direkt zu schreiben. Sie antwortet meist innerhalb von 15 Minuten.",
    },
}


def t(key: str, lang: str, **kw) -> str:
    return T[key].get(lang, T[key]["en"]).format(**kw)
