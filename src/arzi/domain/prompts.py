"""The questions Arzi asks for each fact, and where each kind of complaint is handed in.

Kept short on purpose: users listen rather than read. Other languages fall back to English;
the voice agent words those itself.
"""

from arzi.domain.issues import IssueType

QUESTIONS: dict[str, dict[str, str]] = {
    "en": {
        "name": "May I have your full name?",
        "employer": "Which company do you work for?",
        "employee_id": "Can you please tell your employee ID?",
        "amount": "Roughly how much money do they owe you?",
        "period": "How many months has it been without pay?",
        "location": "Which village or town do you live in?",
        "work_type": "What kind of work were you doing there?",
        "complaints_made": "Have you asked them about this before? How many times?",
        "phone": "Which number can the office call you on?",
        "pension_office": "Which office pays your pension?",
        "ppo_number": "Do you happen to know your PPO number? It's fine if you don't.",
        "problem": "Could you tell me the problem in a few words?",
        "since": "Since when has this been going on?",
        "scheme": "Which scheme is this about?",
        "against": "Who is the complaint against?",
    },
    "hi": {
        "name": "आपका पूरा नाम क्या है?",
        "employer": "आप किस कंपनी में काम करते हैं?",
        "employee_id": "कृपया अपनी कर्मचारी आईडी बताइए।",
        "amount": "आपके कितने रुपये बाकी हैं?",
        "period": "कितने महीनों से पैसा नहीं मिला है?",
        "location": "आप किस गाँव, कस्बे या शहर में रहते हैं?",
        "work_type": "आप वहाँ क्या काम करते थे?",
        "complaints_made": "आप पहले कितनी बार माँग या शिकायत कर चुके हैं?",
        "phone": "दफ़्तर आपसे किस फ़ोन नंबर पर बात कर सकता है?",
        "pension_office": "आपकी पेंशन किस दफ़्तर या विभाग से आती है?",
        "ppo_number": "क्या आपको अपना पीपीओ नंबर पता है? आप 'छोड़ो' भी कह सकते हैं।",
        "problem": "कृपया अपनी समस्या कुछ शब्दों में बताइए।",
        "since": "यह कब से हो रहा है?",
        "scheme": "यह किस योजना के बारे में है?",
        "against": "यह शिकायत किसके खिलाफ है?",
    },
    "te": {
        "name": "మీ పూర్తి పేరు ఏమిటి?",
        "employer": "మీరు ఏ కంపెనీలో పని చేస్తున్నారు?",
        "employee_id": "దయచేసి మీ ఎంప్లాయీ ఐడీ చెప్పగలరా?",
        "amount": "మీకు ఎన్ని రూపాయలు రావాలి?",
        "period": "ఎన్ని నెలలుగా జీతం ఇవ్వలేదు?",
        "location": "మీరు ఏ ఊరు లేదా పట్టణంలో ఉంటారు?",
        "work_type": "మీరు అక్కడ ఏ పని చేశారు?",
        "complaints_made": "మీరు ఇంతకు ముందు ఎన్నిసార్లు అడిగారు లేదా ఫిర్యాదు చేశారు?",
        "phone": "ఆఫీసు వాళ్ళు మిమ్మల్ని ఏ ఫోన్ నంబర్‌లో సంప్రదించవచ్చు?",
        "pension_office": "మీ పెన్షన్ ఏ ఆఫీసు లేదా శాఖ నుండి వస్తుంది?",
        "ppo_number": "మీ పీపీఓ నంబర్ తెలుసా? మీరు 'వదిలేయండి' అని కూడా చెప్పవచ్చు.",
        "problem": "దయచేసి మీ సమస్యను కొన్ని మాటల్లో చెప్పండి.",
        "since": "ఇది ఎప్పటి నుండి జరుగుతోంది?",
        "scheme": "ఇది ఏ పథకం గురించి?",
        "against": "ఈ ఫిర్యాదు ఎవరి మీద?",
    },
}

# The same fact means different things in different complaints ("since" is the day someone was
# let go, or the day of an accident), so some questions are worded per kind of complaint.
ISSUE_QUESTIONS: dict[str, dict[IssueType, dict[str, str]]] = {
    "en": {
        IssueType.UNPAID_WAGES: {
            "employer": "Which company do you work for, and how long has your salary not "
            "been paid?",
        },
        IssueType.FIRED_WITHOUT_NOTICE: {
            "employer": "Which company did you work for?",
            "since": "When were you asked to leave the job?",
            "period": "How many months had you worked there?",
            "amount": "Do they still owe you any money, like salary or dues? About how much?",
        },
        IssueType.PF_ESI_NOT_DEPOSITED: {
            "scheme": "Is it your PF, your ESI, or both?",
            "period": "For how many months has it not been deposited?",
            "amount": "How much was cut from your salary each month?",
        },
        IssueType.INJURY_AT_WORK: {
            "since": "When did it happen?",
            "problem": "What happened, and how were you hurt?",
        },
        IssueType.UNDERPAID: {
            "problem": "What are you paid now, and what should you be paid?",
            "period": "For how many months has this been going on?",
            "amount": "Roughly how much in total is owed to you?",
        },
        IssueType.OTHER: {
            "problem": "What is the problem at work?",
            "against": "Who is it about: the company, a supervisor, or someone else?",
        },
    },
    "hi": {
        IssueType.UNPAID_WAGES: {
            "employer": "आप किस कंपनी में काम करते हैं, और कितने समय से तनख्वाह नहीं मिली?",
        },
        IssueType.FIRED_WITHOUT_NOTICE: {
            "employer": "आप किस कंपनी में काम करते थे?",
            "since": "आपको काम से कब निकाला गया?",
            "period": "आपने वहाँ कितने महीने काम किया?",
            "amount": "क्या उन पर आपका कोई पैसा बाकी है, जैसे तनख्वाह या बकाया? लगभग कितना?",
        },
        IssueType.PF_ESI_NOT_DEPOSITED: {
            "scheme": "यह आपका पीएफ है, ईएसआई है, या दोनों?",
            "period": "कितने महीनों से जमा नहीं हुआ है?",
            "amount": "हर महीने आपकी तनख्वाह से कितना काटा गया?",
        },
        IssueType.INJURY_AT_WORK: {
            "since": "यह कब हुआ?",
            "problem": "क्या हुआ था, और आपको कहाँ चोट लगी?",
        },
        IssueType.UNDERPAID: {
            "problem": "अभी आपको कितना मिलता है, और कितना मिलना चाहिए?",
            "period": "यह कितने महीनों से चल रहा है?",
            "amount": "कुल मिलाकर लगभग कितना बाकी है?",
        },
        IssueType.OTHER: {
            "problem": "काम पर क्या समस्या है?",
            "against": "यह किसके बारे में है: कंपनी, सुपरवाइज़र, या कोई और?",
        },
    },
    "te": {
        IssueType.UNPAID_WAGES: {
            "employer": "మీరు ఏ కంపెనీలో పని చేస్తున్నారు, ఎంత కాలంగా జీతం రావడం లేదు?",
        },
        IssueType.FIRED_WITHOUT_NOTICE: {
            "employer": "మీరు ఏ కంపెనీలో పని చేశారు?",
            "since": "మిమ్మల్ని పని నుండి ఎప్పుడు తీసేశారు?",
            "period": "మీరు అక్కడ ఎన్ని నెలలు పని చేశారు?",
            "amount": "వాళ్ళు మీకు ఇంకా ఏమైనా డబ్బు ఇవ్వాలా, జీతం లేదా బకాయిలు? సుమారు ఎంత?",
        },
        IssueType.PF_ESI_NOT_DEPOSITED: {
            "scheme": "ఇది పీఎఫ్ గురించా, ఈఎస్ఐ గురించా, లేక రెండింటి గురించా?",
            "period": "ఎన్ని నెలలుగా జమ చేయలేదు?",
            "amount": "ప్రతి నెలా మీ జీతం నుండి ఎంత కట్ చేశారు?",
        },
        IssueType.INJURY_AT_WORK: {
            "since": "ఇది ఎప్పుడు జరిగింది?",
            "problem": "ఏం జరిగింది, మీకు ఎక్కడ దెబ్బ తగిలింది?",
        },
        IssueType.UNDERPAID: {
            "problem": "ఇప్పుడు మీకు ఎంత ఇస్తున్నారు, ఎంత ఇవ్వాలి?",
            "period": "ఇది ఎన్ని నెలలుగా జరుగుతోంది?",
            "amount": "మొత్తం సుమారు ఎంత బకాయి ఉంది?",
        },
        IssueType.OTHER: {
            "problem": "పనిలో ఏం సమస్య ఉంది?",
            "against": "ఇది ఎవరి గురించి: కంపెనీ, సూపర్‌వైజర్, లేక ఇంకెవరైనా?",
        },
    },
}

_LABOUR_OFFICE = "You can submit this at your district Labour Office, or online on the "
WHERE_TO_SUBMIT: dict[IssueType, str] = {
    IssueType.UNPAID_WAGES: _LABOUR_OFFICE + "government grievance portal.",
    IssueType.FIRED_WITHOUT_NOTICE: _LABOUR_OFFICE + "government grievance portal.",
    IssueType.PF_ESI_NOT_DEPOSITED: "You can submit this at the nearest EPFO office for PF, or "
    "the ESIC office for ESI, or online on the EPFO grievance portal.",
    IssueType.INJURY_AT_WORK: _LABOUR_OFFICE + "government grievance portal.",
    IssueType.UNDERPAID: _LABOUR_OFFICE + "government grievance portal.",
    IssueType.PENSION_DELAY: "You can submit this at the office that pays your pension, or "
    "online on the government grievance portal.",
    IssueType.OTHER: _LABOUR_OFFICE + "government grievance portal.",
}


def _lang(lang: str) -> str:
    return lang if lang in QUESTIONS else "en"


def question_for(key: str, lang: str, issue: IssueType | None = None) -> str:
    """The spoken question for a field, worded for the kind of complaint when that matters, in
    the user's language (English fallback)."""
    code = _lang(lang)
    if issue is not None:
        worded = ISSUE_QUESTIONS[code].get(issue, {}).get(key)
        worded = worded or ISSUE_QUESTIONS["en"].get(issue, {}).get(key)
        if worded:
            return worded
    return QUESTIONS[code].get(key) or QUESTIONS["en"][key]
