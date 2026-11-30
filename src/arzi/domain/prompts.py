"""What Arzi says, in English, Hindi and Telugu.

Kept short on purpose: users listen rather than read, so every line is one sentence where
possible. Other languages fall back to English (the live agent's model speaks them freely).
"""

from arzi.domain.issues import IssueType

# The languages Arzi talks in, by code.
LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "te": "Telugu",
    "hi": "Hindi",
    "ta": "Tamil",
    "kn": "Kannada",
    "mr": "Marathi",
    "bn": "Bengali",
}

QUESTIONS: dict[str, dict[str, str]] = {
    "en": {
        "name": "What is your full name?",
        "employer": "Who is your employer, or which company did you work for?",
        "employee_id": "Do you have an employee ID there? You can say skip.",
        "amount": "How much money is due to you, in rupees?",
        "period": "For how many months has it not been paid?",
        "location": "Which village, town or city do you live in?",
        "work_type": "What kind of work did you do there?",
        "addressee": "Who should this letter go to? You can say skip.",
        "complaints_made": "How many times have you already asked or complained?",
        "phone": "What phone number can the office reach you on?",
        "pension_office": "Which office or department pays your pension?",
        "ppo_number": "Do you know your PPO number? You can say skip.",
        "consumer_number": "What is your electricity consumer number?",
        "problem": "Please tell me the problem in a few words.",
        "since": "Since when has this been happening?",
        "scheme": "Which scheme is this about?",
        "service": "Which service is this about, like water, road, ration or hospital?",
        "against": "Who is this complaint against?",
    },
    "hi": {
        "name": "आपका पूरा नाम क्या है?",
        "employer": "आपका मालिक कौन है, या आप किस कंपनी में काम करते थे?",
        "employee_id": "क्या वहाँ आपका कोई कर्मचारी आईडी है? आप 'छोड़ो' भी कह सकते हैं।",
        "amount": "आपके कितने रुपये बाकी हैं?",
        "period": "कितने महीनों से पैसा नहीं मिला है?",
        "location": "आप किस गाँव, कस्बे या शहर में रहते हैं?",
        "work_type": "आप वहाँ क्या काम करते थे?",
        "addressee": "यह पत्र किसको भेजना है? आप 'छोड़ो' भी कह सकते हैं।",
        "complaints_made": "आप पहले कितनी बार माँग या शिकायत कर चुके हैं?",
        "phone": "दफ़्तर आपसे किस फ़ोन नंबर पर बात कर सकता है?",
        "pension_office": "आपकी पेंशन किस दफ़्तर या विभाग से आती है?",
        "ppo_number": "क्या आपको अपना पीपीओ नंबर पता है? आप 'छोड़ो' भी कह सकते हैं।",
        "consumer_number": "आपका बिजली उपभोक्ता नंबर क्या है?",
        "problem": "कृपया अपनी समस्या कुछ शब्दों में बताइए।",
        "since": "यह कब से हो रहा है?",
        "scheme": "यह किस योजना के बारे में है?",
        "service": "यह किस सेवा के बारे में है, जैसे पानी, सड़क, राशन या अस्पताल?",
        "against": "यह शिकायत किसके खिलाफ है?",
    },
    "te": {
        "name": "మీ పూర్తి పేరు ఏమిటి?",
        "employer": "మీ యజమాని ఎవరు, లేదా మీరు ఏ కంపెనీలో పని చేశారు?",
        "employee_id": "అక్కడ మీకు ఎంప్లాయీ ఐడీ ఉందా? మీరు 'వదిలేయండి' అని కూడా చెప్పవచ్చు.",
        "amount": "మీకు ఎన్ని రూపాయలు రావాలి?",
        "period": "ఎన్ని నెలలుగా జీతం ఇవ్వలేదు?",
        "location": "మీరు ఏ ఊరు లేదా పట్టణంలో ఉంటారు?",
        "work_type": "మీరు అక్కడ ఏ పని చేశారు?",
        "addressee": "ఈ లేఖ ఎవరికి పంపాలి? మీరు 'వదిలేయండి' అని కూడా చెప్పవచ్చు.",
        "complaints_made": "మీరు ఇంతకు ముందు ఎన్నిసార్లు అడిగారు లేదా ఫిర్యాదు చేశారు?",
        "phone": "ఆఫీసు వాళ్ళు మిమ్మల్ని ఏ ఫోన్ నంబర్‌లో సంప్రదించవచ్చు?",
        "pension_office": "మీ పెన్షన్ ఏ ఆఫీసు లేదా శాఖ నుండి వస్తుంది?",
        "ppo_number": "మీ పీపీఓ నంబర్ తెలుసా? మీరు 'వదిలేయండి' అని కూడా చెప్పవచ్చు.",
        "consumer_number": "మీ కరెంట్ కన్స్యూమర్ నంబర్ ఏమిటి?",
        "problem": "దయచేసి మీ సమస్యను కొన్ని మాటల్లో చెప్పండి.",
        "since": "ఇది ఎప్పటి నుండి జరుగుతోంది?",
        "scheme": "ఇది ఏ పథకం గురించి?",
        "service": "ఇది ఏ సేవ గురించి, నీరు, రోడ్డు, రేషన్ లేదా ఆసుపత్రి?",
        "against": "ఈ ఫిర్యాదు ఎవరి మీద?",
    },
}

PROMPTS: dict[str, dict[str, str]] = {
    # A phone call keeps nothing after it ends, so its line never says anything is saved.
    "en": {
        "session_limit": "We have reached the time limit. Everything you told me is saved.",
        "session_limit_phone": "We have reached the time limit for this call. Thank you for "
        "calling.",
    },
    "hi": {
        "session_limit": "समय सीमा पूरी हो गई। आपकी बताई सारी जानकारी सुरक्षित है।",
        "session_limit_phone": "इस कॉल का समय पूरा हो गया। कॉल करने के लिए धन्यवाद।",
    },
    "te": {
        "session_limit": "సమయం పూర్తయింది. మీరు చెప్పిన వివరాలన్నీ భద్రంగా ఉన్నాయి.",
        "session_limit_phone": "ఈ కాల్ సమయం పూర్తయింది. కాల్ చేసినందుకు ధన్యవాదాలు.",
    },
}

WHERE_TO_SUBMIT: dict[IssueType, str] = {
    IssueType.UNPAID_WAGES: "You can submit this at your district Labour Office, or online "
    "on the government grievance portal.",
    IssueType.PENSION_DELAY: "You can submit this at the office that pays your pension, or "
    "online on the government grievance portal.",
    IssueType.ELECTRICITY: "You can submit this at your local electricity office, or through "
    "your electricity company's complaint line.",
    IssueType.GOV_BENEFIT: "You can submit this at your block or mandal office, or online on "
    "the government grievance portal.",
    IssueType.PUBLIC_SERVICE: "You can submit this at your municipal or panchayat office, or "
    "online on the government grievance portal.",
    IssueType.OTHER: "You can submit this at the office responsible for the matter, or online "
    "on the government grievance portal.",
}


def _lang(lang: str) -> str:
    return lang if lang in QUESTIONS else "en"


def question_for(key: str, lang: str) -> str:
    """The spoken question for a field, in the user's language (English fallback)."""
    return QUESTIONS[_lang(lang)].get(key) or QUESTIONS["en"][key]


def prompt(key: str, lang: str, **values: str) -> str:
    """A fixed line such as the greeting, filled with ``values``."""
    return PROMPTS[_lang(lang)][key].format(**values)
