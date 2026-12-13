"""Fixed texts the pipeline writes into packs, in every pack language."""
from __future__ import annotations

LANGS = ["ar", "de", "en", "fr", "tr"]

LANG_NAMES = {
    "ar": {"ar": "العربية", "de": "Arabisch", "en": "Arabic", "fr": "arabe", "tr": "Arapça"},
    "de": {"ar": "الألمانية", "de": "Deutsch", "en": "German", "fr": "allemand", "tr": "Almanca"},
    "en": {"ar": "الإنجليزية", "de": "Englisch", "en": "English", "fr": "anglais", "tr": "İngilizce"},
    "fr": {"ar": "الفرنسية", "de": "Französisch", "en": "French", "fr": "français", "tr": "Fransızca"},
    "tr": {"ar": "التركية", "de": "Türkisch", "en": "Turkish", "fr": "turc", "tr": "Türkçe"},
}

SECTION_TITLES = {
    "facts": {"ar": "معلومات أساسية", "de": "Wichtige Fakten", "en": "Key facts", "fr": "L’essentiel", "tr": "Temel bilgiler"},
    "get_in": {"ar": "الوصول", "de": "Anreise", "en": "Getting in", "fr": "Aller", "tr": "Ulaşım ve giriş"},
    "get_around": {"ar": "التنقّل", "de": "Unterwegs", "en": "Getting around", "fr": "Circuler", "tr": "Şehir içi ulaşım"},
    "see": {"ar": "معالم", "de": "Sehenswertes", "en": "Sights", "fr": "À voir", "tr": "Görülecek yerler"},
    "buy": {"ar": "المال والتسوّق", "de": "Geld und Einkaufen", "en": "Money and shopping", "fr": "Argent et achats", "tr": "Para ve alışveriş"},
    "eat": {"ar": "الطعام", "de": "Essen", "en": "Food", "fr": "Manger", "tr": "Yemek"},
    "sleep": {"ar": "الإقامة", "de": "Unterkunft", "en": "Where to stay", "fr": "Se loger", "tr": "Konaklama"},
    "stay_safe": {"ar": "الأمان والاحتيال", "de": "Sicherheit und Betrug", "en": "Safety and scams", "fr": "Sécurité et arnaques", "tr": "Güvenlik ve dolandırıcılık"},
    "stay_healthy": {"ar": "الصحة", "de": "Gesundheit", "en": "Health", "fr": "Santé", "tr": "Sağlık"},
    "respect": {"ar": "العادات والاحترام", "de": "Sitten und Respekt", "en": "Customs and respect", "fr": "Coutumes et respect", "tr": "Gelenekler ve saygı"},
    "connect": {"ar": "الاتصال والإنترنت", "de": "Telefon und Internet", "en": "Phone and internet", "fr": "Téléphone et internet", "tr": "Telefon ve internet"},
}

FACT_LABELS = {
    "capital": {"ar": "العاصمة", "de": "Hauptstadt", "en": "Capital", "fr": "Capitale", "tr": "Başkent"},
    "currency": {"ar": "العملة", "de": "Währung", "en": "Currency", "fr": "Monnaie", "tr": "Para birimi"},
    "emergency": {"ar": "أرقام الطوارئ", "de": "Notrufnummern", "en": "Emergency numbers", "fr": "Numéros d’urgence", "tr": "Acil numaralar"},
    "plugs": {"ar": "المقابس الكهربائية", "de": "Steckdosen", "en": "Power plugs", "fr": "Prises électriques", "tr": "Elektrik prizleri"},
    "voltage": {"ar": "الجهد الكهربائي", "de": "Netzspannung", "en": "Mains voltage", "fr": "Tension", "tr": "Şebeke gerilimi"},
    "frequency": {"ar": "التردد", "de": "Netzfrequenz", "en": "Frequency", "fr": "Fréquence", "tr": "Frekans"},
    "time": {"ar": "التوقيت", "de": "Zeitzone", "en": "Time zone", "fr": "Fuseau horaire", "tr": "Saat dilimi"},
    "driving": {"ar": "جهة القيادة", "de": "Fahrseite", "en": "Driving side", "fr": "Sens de circulation", "tr": "Trafik yönü"},
    "languages": {"ar": "اللغات الرسمية", "de": "Amtssprachen", "en": "Official languages", "fr": "Langues officielles", "tr": "Resmî diller"},
    "calling": {"ar": "رمز الاتصال الدولي", "de": "Ländervorwahl", "en": "Calling code", "fr": "Indicatif téléphonique", "tr": "Ülke telefon kodu"},
}

MISSING = {"ar": "غير متوفر في المصدر", "de": "In der Quelle nicht vorhanden", "en": "Not available in the source", "fr": "Non disponible dans la source", "tr": "Kaynakta yok"}

GUIDE_WORD = {"ar": "دليل", "de": "Reiseführer", "en": "Travel guide", "fr": "Guide", "tr": "Rehber"}
PLACES_WORD = {"ar": "أماكن مفيدة", "de": "Nützliche Orte", "en": "Useful places", "fr": "Lieux utiles", "tr": "Faydalı yerler"}

PLACE_KINDS = {
    "hospital": {"ar": "مستشفيات", "de": "Krankenhäuser", "en": "Hospitals", "fr": "Hôpitaux", "tr": "Hastaneler"},
    "pharmacy": {"ar": "صيدليات", "de": "Apotheken", "en": "Pharmacies", "fr": "Pharmacies", "tr": "Eczaneler"},
    "free_wifi": {"ar": "واي فاي مجاني", "de": "Kostenloses WLAN", "en": "Free WiFi", "fr": "WiFi gratuit", "tr": "Ücretsiz WiFi"},
    "food": {"ar": "طعام سريع وأسواق وسوبرماركت", "de": "Imbisse, Märkte und Supermärkte", "en": "Fast food, markets and supermarkets", "fr": "Restauration rapide, marchés et supermarchés", "tr": "Fast food, pazarlar ve süpermarketler"},
    "transit": {"ar": "محطات ومطارات", "de": "Bahnhöfe und Flughäfen", "en": "Stations and airports", "fr": "Gares et aéroports", "tr": "İstasyonlar ve havalimanları"},
}


def wikivoyage_source(lang: str, edition: str, title: str, date: str, url: str) -> str:
    ed = LANG_NAMES[edition][lang]
    return {
        "ar": f"المصدر: ويكي رحلات ({ed})، مقالة «{title}»، آخر تعديل {date}. الترخيص: CC BY-SA 4.0. {url}",
        "de": f"Quelle: Wikivoyage ({ed}), Artikel „{title}“, zuletzt bearbeitet am {date}. Lizenz: CC BY-SA 4.0. {url}",
        "en": f"Source: Wikivoyage ({ed}), article “{title}”, last edited {date}. Licence: CC BY-SA 4.0. {url}",
        "fr": f"Source : Wikivoyage ({ed}), article « {title} », dernière modification le {date}. Licence : CC BY-SA 4.0. {url}",
        "tr": f"Kaynak: Wikivoyage ({ed}), “{title}” maddesi, son düzenleme {date}. Lisans: CC BY-SA 4.0. {url}",
    }[lang]


def machine_translated(lang: str, model: str) -> str:
    return {
        "ar": f"⚠ ترجمة آلية من الإنجليزية ({model})، وقد تحتوي على أخطاء.",
        "de": f"⚠ Maschinell aus dem Englischen übersetzt ({model}); kann Fehler enthalten.",
        "en": f"⚠ Machine-translated from English ({model}); may contain errors.",
        "fr": f"⚠ Traduit automatiquement de l’anglais ({model}) ; peut contenir des erreurs.",
        "tr": f"⚠ İngilizceden makine çevirisi ({model}); hata içerebilir.",
    }[lang]


def wikidata_source(lang: str, qid: str, date: str, url: str) -> str:
    return {
        "ar": f"المصدر: ويكي بيانات ({qid})، آخر تعديل {date}. الترخيص: CC0. {url}",
        "de": f"Quelle: Wikidata ({qid}), zuletzt bearbeitet am {date}. Lizenz: CC0. {url}",
        "en": f"Source: Wikidata ({qid}), last edited {date}. Licence: CC0. {url}",
        "fr": f"Source : Wikidata ({qid}), dernière modification le {date}. Licence : CC0. {url}",
        "tr": f"Kaynak: Wikidata ({qid}), son düzenleme {date}. Lisans: CC0. {url}",
    }[lang]


def facts_disclaimer(lang: str) -> str:
    return {
        "ar": "تحقّق من أرقام الطوارئ محليًا عند الوصول.",
        "de": "Prüfe die Notrufnummern bei der Ankunft vor Ort.",
        "en": "Double-check emergency numbers locally on arrival.",
        "fr": "Vérifiez les numéros d’urgence sur place à l’arrivée.",
        "tr": "Acil numaraları varışta yerel olarak kontrol edin.",
    }[lang]


def osm_source(lang: str, date: str) -> str:
    return {
        "ar": f"البيانات: © مساهمو OpenStreetMap، بترخيص ODbL 1.0 (https://www.openstreetmap.org/copyright)، عبر Geofabrik بتاريخ {date}.",
        "de": f"Daten: © OpenStreetMap-Mitwirkende, Lizenz ODbL 1.0 (https://www.openstreetmap.org/copyright), über Geofabrik, Stand {date}.",
        "en": f"Data: © OpenStreetMap contributors, licensed under ODbL 1.0 (https://www.openstreetmap.org/copyright), via Geofabrik, as of {date}.",
        "fr": f"Données : © contributeurs OpenStreetMap, licence ODbL 1.0 (https://www.openstreetmap.org/copyright), via Geofabrik, au {date}.",
        "tr": f"Veri: © OpenStreetMap katkıcıları, ODbL 1.0 lisansı (https://www.openstreetmap.org/copyright), Geofabrik üzerinden, {date} itibarıyla.",
    }[lang]
