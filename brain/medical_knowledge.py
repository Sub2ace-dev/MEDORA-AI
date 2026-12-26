
import json
import re
import urllib.parse
import urllib.request
from difflib import get_close_matches


API_URL = "https://clinicaltables.nlm.nih.gov/api/conditions/v3/search"


def clean_text(text):
    text = str(text).lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Common alternative spellings and typing mistakes.
ALIASES = {
    "faty liewr": "fatty liver",
    "faty liver": "fatty liver",
    "fatty liewr": "fatty liver",
    "kwashikwor": "kwashiorkor",
    "kwashi kwor": "kwashiorkor",
    "diabities": "diabetes",
    "diabetis": "diabetes",
    "hypertention": "hypertension",
    "hyper tension": "hypertension",
    "anemia": "anaemia",
    "anaemia": "anaemia",
    "pnumonia": "pneumonia",
    "pneumonea": "pneumonia",
    "tuberculosys": "tuberculosis",
    "tuberculousis": "tuberculosis",
    "asthama": "asthma",
    "asthma": "asthma",
    "migriane": "migraine",
    "migrane": "migraine",
    "hepatitus": "hepatitis",
    "hepatitus b": "hepatitis b",
    "hepatitus c": "hepatitis c",
    "dengue fever": "dengue",
    "malaira": "malaria",
    "malarie": "malaria",
    "cholestrol": "cholesterol",
    "cholestrol": "cholesterol",
    "arthritus": "arthritis",
    "arthrities": "arthritis",
    "osteoporisis": "osteoporosis",
    "osteoprosis": "osteoporosis",
    "appendisitis": "appendicitis",
    "appendicitus": "appendicitis",
    "bronchitus": "bronchitis",
    "bronkitis": "bronchitis",
    "eczema": "eczema",
    "psoraisis": "psoriasis",
    "psoriosis": "psoriasis",
    "alzeimers": "Alzheimer disease",
    "alzheimers": "Alzheimer disease",
    "parkinsons": "Parkinson disease",
    "parkinsons disease": "Parkinson disease",
    "kidney stones": "kidney stone",
    "kidny stones": "kidney stone",
    "ulser": "ulcer",
    "ulcer": "ulcer",
    "dehydrashun": "dehydration",
    "dehydraton": "dehydration",
    "obessity": "obesity",
    "obasity": "obesity",
    "thyriod": "thyroid disease",
    "thyroid": "thyroid disease",
    "heart attak": "heart attack",
    "heart atack": "heart attack",
    "stroke": "stroke",
    "cancer": "cancer",
    "influenza": "influenza",
    "flu": "influenza",
}


def correct_alias(search_term):
    term = clean_text(search_term)

    if not term:
        return None

    if term in ALIASES:
        return ALIASES[term]

    # Only attempt fuzzy matching for short search phrases.
    if len(term) < 4 or len(term.split()) > 4:
        return None

    matches = get_close_matches(
        term,
        list(ALIASES.keys()),
        n=1,
        cutoff=0.86
    )

    if matches:
        return ALIASES[matches[0]]

    return None


def search_conditions(search_term):
    search_term = clean_text(search_term)

    if not search_term:
        return []

    params = {
        "terms": search_term,
        "maxList": 10,
        "df": "consumer_name,primary_name",
        "ef": "icd10cm_codes"
    }

    url = API_URL + "?" + urllib.parse.urlencode(params)

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "MEDORA_AI/1.0"}
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))

        if not isinstance(data, list) or len(data) < 4:
            return []

        codes = data[1] if len(data) > 1 else []
        display = data[3] if len(data) > 3 else []

        results = []

        for index, item in enumerate(display):
            if not isinstance(item, list):
                continue

            name = item[0] if item and item[0] else None

            if not name and len(item) > 1:
                name = item[1]

            if name:
                results.append({
                    "name": name,
                    "code": codes[index] if index < len(codes) else None
                })

        return results

    except Exception as error:
        print("Medical catalogue warning:", error)
        return []


def find_medical_topic(search_term):
    results = []

    # First, check known alternative spellings.
    corrected = correct_alias(search_term)

    if corrected:
        results.append({
            "name": corrected,
            "code": None
        })

    # Then search the medical conditions catalogue.
    search_value = corrected if corrected else search_term
    results.extend(search_conditions(search_value))

    # Remove duplicate names.
    unique = {}

    for item in results:
        name = item.get("name")

        if name:
            unique[name.lower()] = item

    return list(unique.values())[:5]
