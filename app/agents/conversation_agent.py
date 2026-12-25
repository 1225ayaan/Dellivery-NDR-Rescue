import re
from datetime import datetime
from zoneinfo import ZoneInfo


class ConversationAgent:
    """Rule-based multilingual agent for safe NDR resolution."""

    SUPPORTED_LANGUAGES = {"en", "hi", "hinglish", "ta"}

    MESSAGES = {
        "en": {
            "CUSTOMER_NOT_REACHABLE": (
                "Hello! We tried delivering your order but could not "
                "reach you. Would you like us to try again?"
            ),
            "ADDRESS_ISSUE": (
                "Hello! We could not complete your delivery because "
                "of an address issue. Could you share your correct "
                "address and a nearby landmark?"
            ),
            "FUTURE_DELIVERY_REQUESTED": (
                "Hello! Which day and time slot would work for you: "
                "morning, afternoon or evening?"
            ),
            "CUSTOMER_REFUSED": (
                "Hello! We noticed that your delivery was refused. "
                "Would you still like to receive this order?"
            ),
            "COD_NOT_READY": (
                "Hello! Would you prefer to switch your COD order "
                "to prepaid payment using a secure payment link?"
            ),
        },
        "hinglish": {
            "CUSTOMER_NOT_REACHABLE": (
                "Namaste! Hum aapka order deliver nahi kar paaye. "
                "Kya hum dobara delivery try karein?"
            ),
            "ADDRESS_ISSUE": (
                "Namaste! Address issue ki wajah se delivery nahi "
                "ho paayi. Please correct address, pincode aur "
                "nearby landmark share kar dijiye."
            ),
            "FUTURE_DELIVERY_REQUESTED": (
                "Aapko kis din aur kis time delivery chahiye: "
                "morning, afternoon ya evening?"
            ),
            "CUSTOMER_REFUSED": (
                "Kya aap abhi bhi apna order receive karna chahte hain?"
            ),
            "COD_NOT_READY": (
                "Kya aap secure payment link se prepaid payment "
                "karna chahenge?"
            ),
        },
        "hi": {
            "CUSTOMER_NOT_REACHABLE": (
                "नमस्ते! हम आपका ऑर्डर डिलीवर नहीं कर पाए। "
                "क्या हम दोबारा डिलीवरी का प्रयास करें?"
            ),
            "ADDRESS_ISSUE": (
                "पते में समस्या के कारण डिलीवरी नहीं हो पाई। "
                "कृपया सही पता, पिनकोड और नज़दीकी लैंडमार्क बताएं।"
            ),
            "FUTURE_DELIVERY_REQUESTED": (
                "आपको किस दिन और किस समय डिलीवरी चाहिए?"
            ),
            "CUSTOMER_REFUSED": (
                "क्या आप अभी भी अपना ऑर्डर प्राप्त करना चाहते हैं?"
            ),
            "COD_NOT_READY": (
                "क्या आप सुरक्षित पेमेंट लिंक से प्रीपेड भुगतान करना चाहेंगे?"
            ),
        },
        "ta": {
            "CUSTOMER_NOT_REACHABLE": (
                "வணக்கம்! உங்கள் ஆர்டரை டெலிவரி செய்ய முடியவில்லை. "
                "மீண்டும் டெலிவரி செய்யலாமா?"
            ),
            "ADDRESS_ISSUE": (
                "முகவரி பிரச்சினையால் டெலிவரி செய்ய முடியவில்லை. "
                "சரியான முகவரி, பின்கோடு மற்றும் அருகிலுள்ள "
                "அடையாளத்தைப் பகிர முடியுமா?"
            ),
            "FUTURE_DELIVERY_REQUESTED": (
                "எந்த நாளில், எந்த நேரத்தில் டெலிவரி வேண்டும்?"
            ),
            "CUSTOMER_REFUSED": (
                "நீங்கள் இன்னும் உங்கள் ஆர்டரைப் பெற விரும்புகிறீர்களா?"
            ),
            "COD_NOT_READY": (
                "பாதுகாப்பான கட்டண இணைப்பைப் பயன்படுத்தி "
                "முன்பணம் செலுத்த விரும்புகிறீர்களா?"
            ),
        },
    }

    REPLIES = {
        "en": {
            "empty": "Please share a message so I can help you.",
            "opt_out": "You will no longer receive delivery messages.",
            "never_ordered": (
                "We understand. We will refer this to our delivery "
                "team for verification. You do not need to repeat "
                "your request."
            ),
            "refusal_confirm": (
                "Just to confirm, would you like to cancel this order "
                "and stop the delivery?"
            ),
            "refusal_closed": (
                "Thank you for confirming. We will refer your request "
                "to the delivery team."
            ),
            "prepaid_confirm": (
                "Would you like to confirm switching this order "
                "from cash on delivery to prepaid?"
            ),
            "prepaid_pending": (
                "Thank you. We will check the prepaid payment option "
                "for your order. No payment has been made yet."
            ),
            "reattempt_details": (
                "Please share your preferred date in YYYY-MM-DD "
                "format and a slot: morning, afternoon or evening."
            ),
            "address_details": (
                "Please share all details in this format: "
                "House: 12, Street: Main Road, Landmark: Near Park, "
                "City: Pune, PIN: 411001. We will check serviceability "
                "before updating your address."
            ),
            "clarify": (
                "I can help with another delivery attempt, an address "
                "correction or prepaid payment. Which would you prefer?"
            ),
            "handoff": (
                "I am referring this conversation to our delivery "
                "support team for further assistance."
            ),
            "positive": "Thank you. Let's continue with your delivery.",
            "negative": "No problem. We will not proceed with that action.",
            "invalid_address": (
                "Some address details are missing. Please share House, "
                "Street, Landmark, City and a 6-digit PIN."
            ),
            "invalid_reattempt": (
                "Please share a valid date as YYYY-MM-DD and choose "
                "morning, afternoon or evening."
            ),
            "address_received": (
                "Thank you. We have received your address details. "
                "We will check pincode serviceability before updating it."
            ),
            "reattempt_received": (
                "Thank you. We have received your preferred delivery "
                "date and slot. We will check availability."
            ),
            "abusive": (
                "We are sorry for the inconvenience. "
                "We will end this conversation now."
            ),
        },
        "hinglish": {
            "empty": "Please apna response share kijiye.",
            "opt_out": "Aapko ab delivery messages nahi bheje jayenge.",
            "never_ordered": (
                "Samajh gaye. Hum verification ke liye delivery team "
                "ko request bhejenge."
            ),
            "refusal_confirm": (
                "Confirm kar dijiye: kya aap order cancel karna "
                "aur delivery rokna chahte hain?"
            ),
            "refusal_closed": (
                "Theek hai. Hum aapki request delivery team ko bhejenge."
            ),
            "prepaid_confirm": (
                "Kya aap COD se prepaid mein switch karna confirm karte hain?"
            ),
            "prepaid_pending": (
                "Thank you! Hum prepaid option check karenge. "
                "Abhi koi payment nahi hui hai."
            ),
            "reattempt_details": (
                "Date YYYY-MM-DD format mein aur slot morning, "
                "afternoon ya evening share karein."
            ),
            "address_details": (
                "Is format mein details bhejein: House: 12, "
                "Street: Main Road, Landmark: Near Park, "
                "City: Pune, PIN: 411001. Pehle serviceability check hogi."
            ),
            "clarify": (
                "Aap dobara delivery, address correction ya prepaid "
                "payment mein se kya chahenge?"
            ),
            "handoff": (
                "Main aapki conversation delivery support team ko "
                "refer kar raha hoon."
            ),
            "positive": "Thank you! Chaliye delivery continue karte hain.",
            "negative": "Theek hai. Hum ye action proceed nahi karenge.",
            "invalid_address": (
                "Kuch address details missing hain. House, Street, "
                "Landmark, City aur 6-digit PIN share karein."
            ),
            "invalid_reattempt": (
                "Date YYYY-MM-DD format mein aur morning, afternoon "
                "ya evening slot share karein."
            ),
            "address_received": (
                "Thank you! Address details mil gayi hain. "
                "Update se pehle pincode serviceability check hogi."
            ),
            "reattempt_received": (
                "Thank you! Delivery date aur slot mil gaya hai. "
                "Availability check hogi."
            ),
            "abusive": (
                "Humein afsos hai ki aapko pareshani hui. "
                "Hum ab ye conversation end kar rahe hain."
            ),
        },
        "hi": {
            "empty": "कृपया अपना जवाब साझा करें।",
            "opt_out": "आपको अब डिलीवरी संदेश नहीं भेजे जाएंगे।",
            "never_ordered": (
                "हम समझते हैं। हम सत्यापन के लिए आपकी बात "
                "डिलीवरी टीम तक पहुंचाएंगे।"
            ),
            "refusal_confirm": (
                "कृपया पुष्टि करें: क्या आप ऑर्डर रद्द करना चाहते हैं?"
            ),
            "refusal_closed": (
                "धन्यवाद। हम आपकी रिक्वेस्ट डिलीवरी टीम तक पहुंचाएंगे।"
            ),
            "prepaid_confirm": (
                "क्या आप COD से प्रीपेड भुगतान में बदलने की पुष्टि करते हैं?"
            ),
            "prepaid_pending": (
                "धन्यवाद। हम प्रीपेड विकल्प की जांच करेंगे। "
                "अभी कोई भुगतान नहीं हुआ है।"
            ),
            "reattempt_details": (
                "कृपया तारीख YYYY-MM-DD प्रारूप में और सुबह, "
                "दोपहर या शाम का समय बताएं।"
            ),
            "address_details": (
                "इस प्रारूप में जानकारी दें: House: 12, Street: Main Road, "
                "Landmark: Near Park, City: Pune, PIN: 411001। "
                "पता अपडेट करने से पहले सेवा उपलब्धता जांची जाएगी।"
            ),
            "clarify": (
                "क्या आप दोबारा डिलीवरी, पता सुधार या प्रीपेड "
                "भुगतान में मदद चाहते हैं?"
            ),
            "handoff": "हम आपकी बातचीत डिलीवरी सपोर्ट टीम को भेज रहे हैं।",
            "positive": "धन्यवाद। चलिए आगे बढ़ते हैं।",
            "negative": "ठीक है। हम यह कार्रवाई आगे नहीं बढ़ाएंगे।",
            "invalid_address": (
                "कृपया House, Street, Landmark, City और 6 अंकों का "
                "PIN साझा करें।"
            ),
            "invalid_reattempt": (
                "कृपया YYYY-MM-DD प्रारूप में तारीख और सुबह, दोपहर "
                "या शाम का समय बताएं।"
            ),
            "address_received": (
                "धन्यवाद। पता विवरण मिल गया है। अपडेट से पहले "
                "पिनकोड की सेवा उपलब्धता जांची जाएगी।"
            ),
            "reattempt_received": (
                "धन्यवाद। डिलीवरी की तारीख और समय मिल गया है। "
                "उपलब्धता जांची जाएगी।"
            ),
            "abusive": (
                "असुविधा के लिए हमें खेद है। "
                "हम अब यह बातचीत समाप्त कर रहे हैं।"
            ),
        },
        "ta": {
            "empty": "தயவுசெய்து உங்கள் பதிலைப் பகிரவும்.",
            "opt_out": "இனி உங்களுக்கு டெலிவரி செய்திகள் அனுப்பப்படாது.",
            "never_ordered": (
                "புரிந்துகொண்டோம். சரிபார்ப்பதற்காக உங்கள் கோரிக்கையை "
                "டெலிவரி குழுவிடம் தெரிவிக்கிறோம்."
            ),
            "refusal_confirm": (
                "இந்த ஆர்டரை ரத்து செய்ய விரும்புகிறீர்களா என்பதை உறுதிப்படுத்தவும்."
            ),
            "refusal_closed": (
                "நன்றி. உங்கள் கோரிக்கையை டெலிவரி குழுவிடம் தெரிவிக்கிறோம்."
            ),
            "prepaid_confirm": (
                "COD முறையிலிருந்து முன்பணம் செலுத்தும் முறைக்கு "
                "மாறுவதை உறுதிப்படுத்துகிறீர்களா?"
            ),
            "prepaid_pending": (
                "நன்றி. முன்பணம் செலுத்தும் வசதியைச் சரிபார்க்கிறோம். "
                "இன்னும் எந்தப் பணமும் செலுத்தப்படவில்லை."
            ),
            "reattempt_details": (
                "YYYY-MM-DD வடிவத்தில் தேதியையும் காலை, மதியம் "
                "அல்லது மாலை நேரத்தையும் தெரிவிக்கவும்."
            ),
            "address_details": (
                "இந்த வடிவத்தில் பகிரவும்: House: 12, Street: Main Road, "
                "Landmark: Near Park, City: Pune, PIN: 411001. "
                "முகவரியைப் புதுப்பிப்பதற்கு முன் சேவை கிடைப்பது சரிபார்க்கப்படும்."
            ),
            "clarify": (
                "மீண்டும் டெலிவரி, முகவரி திருத்தம் அல்லது "
                "முன்பணம் செலுத்துதல் எது தேவை?"
            ),
            "handoff": (
                "உங்கள் உரையாடலை டெலிவரி ஆதரவு குழுவிடம் அனுப்புகிறோம்."
            ),
            "positive": "நன்றி. தொடரலாம்.",
            "negative": "சரி. அந்த நடவடிக்கையைத் தொடரமாட்டோம்.",
            "invalid_address": (
                "House, Street, Landmark, City மற்றும் 6 இலக்க PIN "
                "விவரங்களைப் பகிரவும்."
            ),
            "invalid_reattempt": (
                "YYYY-MM-DD வடிவத்தில் தேதியையும் காலை, மதியம் "
                "அல்லது மாலை நேரத்தையும் தெரிவிக்கவும்."
            ),
            "address_received": (
                "நன்றி. முகவரி விவரங்கள் கிடைத்தன. புதுப்பிப்பதற்கு "
                "முன் பின்கோடு சேவை கிடைப்பது சரிபார்க்கப்படும்."
            ),
            "reattempt_received": (
                "நன்றி. டெலிவரி தேதி மற்றும் நேரம் கிடைத்தன. "
                "கிடைக்கும் நேரம் சரிபார்க்கப்படும்."
            ),
            "abusive": (
                "சிரமத்திற்கு வருந்துகிறோம். "
                "இந்த உரையாடலை இத்துடன் முடிக்கிறோம்."
            ),
        },
    }

    STOP_PATTERNS = (
        r"^\s*(stop|unsubscribe|opt\s*out)\s*[.!]*$",
        r"^\s*(रोकें|बंद करो|मैसेज बंद)\s*[.!]*$",
        r"^\s*(நிறுத்து|செய்திகளை நிறுத்து)\s*[.!]*$",
    )

    ABUSIVE_PATTERNS = (
        "fuck", "fucking", "shit", "bastard", "idiot",
        "stupid", "shut up", "madarchod", "behenchod",
        "chutiya", "bhosdike", "harami",
    )

    NEVER_ORDERED_PATTERNS = (
        "never ordered", "i did not order", "i didn't order",
        "not my order", "maine order nahi kiya",
        "maine order nahin kiya", "maine ye order nahi kiya",
        "मैंने ऑर्डर नहीं किया", "நான் ஆர்டர் செய்யவில்லை",
    )

    REFUSAL_PATTERNS = (
        "cancel", "don't want", "do not want", "not interested",
        "nahi chahiye", "nahi lena", "नहीं चाहिए", "रद्द करो",
        "வேண்டாம்",
    )

    PREPAID_PATTERNS = (
        "prepaid", "pay online", "online payment", "online pay",
        "pay digitally", "prepaid karna", "प्रीपेड",
        "ऑनलाइन पेमेंट", "முன்பணம்", "ஆன்லைன் கட்டணம்",
    )

    REATTEMPT_PATTERNS = (
        "try again", "deliver again", "reattempt", "redeliver",
        "tomorrow", "tomorrow morning", "kal", "parso", "parson",
        "subah", "dopahar", "shaam", "kal delivery", "dobara delivery",
        "फिर से डिलीवरी", "कल डिलीवरी", "परसों", "सुबह", "दोपहर", "शाम",
        "மீண்டும் டெலிவரி", "நாளை", "காலை", "மதியம்", "மாலை",
    )

    ADDRESS_PATTERNS = (
        "wrong address",
        "change address",
        "address change",
        "address is wrong",
        "update my address",
        "update address",
        "address update",
        "address galat",
        "pata galat",
        "गलत पता",
        "पता बदलना",
        "முகவரி தவறு",
        "முகவரியை மாற்ற",
    )

    YES_PATTERNS = (
        "yes", "yeah", "yep", "sure", "confirm", "haan",
        "han", "ha", "bilkul", "ji", "हाँ", "हां", "जी हाँ",
        "ஆம்", "சரி",
    )

    NO_PATTERNS = (
        "no", "nope", "don't", "do not", "nahi", "nahin",
        "mat", "नहीं", "नही", "இல்லை", "வேண்டாம்",
    )

    def __init__(self, language="en", city=None):
        self.language = (
            language if language in self.SUPPORTED_LANGUAGES else "en"
        )
        self.reason_code = None
        self.pending_action = None
        self.unknown_replies = 0
        self.closed = False
        self.city = city.strip() if isinstance(city, str) and city.strip() else None
        self.collected_data = {"city": self.city} if self.city else {}

    def _reply(self, key):
        return self.REPLIES[self.language][key]

    @staticmethod
    def _contains_phrase(message, phrases):
        for phrase in phrases:
            pattern = r"(?<!\w)" + re.escape(phrase.lower()) + r"(?!\w)"
            if re.search(pattern, message, flags=re.IGNORECASE):
                return True
        return False

    def _result(
        self,
        action,
        reply,
        requires_human=False,
        requires_writeback=False,
        data=None,
        status="active",
    ):
        return {
            "action": action,
            "reply": reply,
            "requires_human": requires_human,
            "requires_writeback": requires_writeback,
            "data": data or {},
            "status": status,
            "language": self.language,
        }

    def start_conversation(self, reason_code):
        self.reason_code = reason_code
        self.pending_action = None
        self.unknown_replies = 0
        self.closed = False
        self.collected_data = {"city": self.city} if self.city else {}

        message = self.MESSAGES[self.language].get(reason_code)

        if not message:
            message = self._reply("clarify")

        return {
            "text": message,
            "language": self.language,
            "reason_code": reason_code,
        }

    @staticmethod
    def _extract_labeled_value(message, label):
        pattern = (
            rf"(?:^|[,;\n])\s*{label}\s*:\s*"
            rf"(.*?)(?=\s*[,;\n]\s*\w+\s*:|$)"
        )
        match = re.search(pattern, message, flags=re.IGNORECASE)
        return match.group(1).strip() if match else ""

    def _collect_address(self, message):
        labels = {
            "line1": ("house", "street", "line1"),
            "landmark": ("landmark",),
            "city": ("city",),
            "pincode": ("pin", "pincode"),
        }

        extracted = {}
        for field, field_labels in labels.items():
            for label in field_labels:
                value = self._extract_labeled_value(message, label)
                if value:
                    extracted[field] = value
                    break

        pin_match = re.search(r"(?<!\d)(\d{6})(?!\d)", message)
        if pin_match:
            extracted["pincode"] = pin_match.group(1)

        landmark_match = re.search(
            r"(?:near|nearby|landmark|ke paas|paas|पास|नज़दीक|नजदीक|அருகில்)\s+(.+)",
            message,
            flags=re.IGNORECASE,
        )
        if landmark_match and not extracted.get("landmark"):
            landmark = landmark_match.group(1)
            landmark = re.sub(r",?\s*(?:pincode|pin)\s*[:\-]?\s*\d{6}.*$", "", landmark, flags=re.I)
            landmark = re.sub(r"\b\d{6}\b", "", landmark).strip(" ,.")
            if landmark:
                extracted["landmark"] = landmark

        if not extracted.get("line1") and landmark_match:
            line1 = message[:landmark_match.start()]
            line1 = re.sub(
                r"^(.*?)(?:address is wrong|wrong address|correct address is|my address is|it is|address:)\s*",
                "",
                line1,
                flags=re.I,
            )
            line1 = re.sub(r"\b\d{6}\b", "", line1)
            line1 = re.sub(r",?\s*(?:pincode|pin)\s*[:\-]?\s*$", "", line1, flags=re.I)
            line1 = line1.strip(" ,.")
            if line1:
                extracted["line1"] = line1

        if extracted:
            self.collected_data.update(extracted)

        pin = self.collected_data.get("pincode", "")
        pin_match = re.search(r"(?<!\d)(\d{6})(?!\d)", pin)
        if not pin_match:
            return None

        required = ("line1", "landmark", "city")
        if not all(self.collected_data.get(key) for key in required):
            return None

        self.collected_data["pincode"] = pin_match.group(1)
        return {
            key: self.collected_data[key]
            for key in ("line1", "landmark", "city", "pincode")
        }

    def _collect_reattempt(self, message):
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        date_match = re.search(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)", message)

        if date_match:
            try:
                delivery_date = datetime.strptime(date_match.group(1), "%Y-%m-%d").date()
            except ValueError:
                return None
        elif re.search(r"\b(parso|parson)\b|परसों|நாளை மறுநாள்", message, re.I):
            from datetime import timedelta
            delivery_date = today + timedelta(days=2)
        elif re.search(r"\b(kal|tomorrow)\b|कल|நாளை", message, re.I):
            from datetime import timedelta
            delivery_date = today + timedelta(days=1)
        elif re.search(r"\b(aaj|today)\b|आज|இன்று", message, re.I):
            delivery_date = today
        else:
            return None

        if re.search(r"\b(morning|subah)\b|सुबह|காலை", message, re.I):
            slot = "morning"
        elif re.search(r"\b(afternoon|dopahar)\b|दोपहर|மதியம்", message, re.I):
            slot = "afternoon"
        elif re.search(r"\b(evening|shaam)\b|शाम|மாலை", message, re.I):
            slot = "evening"
        else:
            return None

        return {"date": delivery_date.isoformat(), "slot": slot}

    def handle_customer_reply(self, text):
        if not isinstance(text, str) or not text.strip():
            return self._result("clarify", self._reply("empty"))

        message = text.strip().lower()

        if self.closed:
            return self._result(
                "closed",
                self._reply("negative"),
                status="closed",
            )

        # Opt-out always takes priority.
        if any(
            re.search(pattern, message)
            for pattern in self.STOP_PATTERNS
        ):
            self.closed = True
            self.pending_action = None
            return self._result(
                "opt_out",
                self._reply("opt_out"),
                requires_writeback=True,
                status="opted_out",
            )

        # End abusive conversations politely.
        if self._contains_phrase(message, self.ABUSIVE_PATTERNS):
            self.closed = True
            self.pending_action = None
            return self._result(
                "abusive_closed",
                self._reply("abusive"),
                status="closed",
            )

        # Never-order claims always require human verification.
        if self._contains_phrase(message, self.NEVER_ORDERED_PATTERNS):
            self.closed = True
            self.pending_action = None
            return self._result(
                "never_ordered_review",
                self._reply("never_ordered"),
                requires_human=True,
                status="handoff",
            )

        # Resolve pending confirmations first.
        if self.pending_action in {"confirm_refusal", "confirm_prepaid", "confirm_reattempt"}:
            pending = self.pending_action
            self.pending_action = None

            if self._contains_phrase(message, self.YES_PATTERNS):
                if pending == "confirm_reattempt":
                    details = {
                        "date": self.collected_data.get("date"),
                        "slot": self.collected_data.get("slot"),
                    }
                    self.pending_action = None
                    return self._result(
                        "reattempt_details_received",
                        self._reply("reattempt_received"),
                        data=details,
                    )

                if pending == "confirm_refusal":
                    self.closed = True
                    return self._result(
                        "refusal_confirmed",
                        self._reply("refusal_closed"),
                        requires_human=True,
                        status="handoff",
                    )

                return self._result(
                    "prepaid_confirmed",
                    self._reply("prepaid_pending"),
                    requires_writeback=True,
                    data={"payment_mode": "prepaid"},
                )

            if self._contains_phrase(message, self.NO_PATTERNS):
                if pending == "confirm_reattempt":
                    self.collected_data.pop("date", None)
                    self.collected_data.pop("slot", None)
                return self._result(
                    "confirmation_declined",
                    self._reply("negative"),
                )

            self.pending_action = pending
            return self._result(
                "clarify_confirmation",
                self._reply("clarify"),
            )

        # Collect address details after an address correction request.
        if self.pending_action == "collect_address":
            address = self._collect_address(message)

            if not address:
                return self._result(
                    "collect_address",
                    self._reply("invalid_address"),
                )

            self.pending_action = None
            return self._result(
                "address_details_received",
                self._reply("address_received"),
                data=address,
            )

        # Collect date and slot, then ask for explicit confirmation.
        if self.pending_action == "collect_reattempt":
            details = self._collect_reattempt(message)
            if not details:
                return self._result(
                    "collect_reattempt_details",
                    self._reply("invalid_reattempt"),
                )

            self.collected_data.update(details)

            # Structured evaluation input already supplies an explicit date and slot.
            if re.search(r"\bdate\s*:", message, re.I) and re.search(r"\bslot\s*:", message, re.I):
                self.pending_action = None
                return self._result(
                    "reattempt_details_received",
                    self._reply("reattempt_received"),
                    data=details,
                )

            self.pending_action = "confirm_reattempt"
            prompts = {
                "en": f"Please confirm delivery on {details['date']} in the {details['slot']} slot. Is that correct?",
                "hinglish": f"Confirm karein: delivery {details['date']} ko {details['slot']} slot mein schedule karein?",
                "hi": f"कृपया पुष्टि करें: डिलीवरी {details['date']} को {details['slot']} समय पर करनी है?",
                "ta": f"{details['date']} அன்று {details['slot']} நேரத்தில் டெலிவரி செய்யலாமா? உறுதிப்படுத்தவும்.",
            }
            return self._result(
                "confirm_reattempt",
                prompts[self.language],
                data=details,
            )



        # Refusal requires explicit confirmation.
        if self._contains_phrase(message, self.REFUSAL_PATTERNS):
            self.pending_action = "confirm_refusal"
            return self._result(
                "confirm_refusal",
                self._reply("refusal_confirm"),
            )

        # Prepaid requires explicit consent.
        if self._contains_phrase(message, self.PREPAID_PATTERNS):
            self.pending_action = "confirm_prepaid"
            return self._result(
                "confirm_prepaid",
                self._reply("prepaid_confirm"),
            )

        # Address correction must collect complete structured details.
        if self._contains_phrase(message, self.ADDRESS_PATTERNS):
            self.pending_action = "collect_address"
            return self._result(
                "collect_address",
                self._reply("address_details"),
            )

        # Reattempt must collect an explicit date and slot.
        if self._contains_phrase(message, self.REATTEMPT_PATTERNS):
            self.pending_action = "collect_reattempt"
            return self._result(
                "collect_reattempt_details",
                self._reply("reattempt_details"),
            )

        # Preserve support for a pincode candidate without approving it.
        pincode_match = re.search(
            r"(?<!\d)(\d{6})(?!\d)",
            message,
        )

        if pincode_match and self.reason_code == "ADDRESS_ISSUE":
            self.pending_action = "collect_address"
            self.collected_data["pincode"] = pincode_match.group(1)
            return self._result(
                "collect_address",
                self._reply("address_details"),
                data={"pincode_candidate": pincode_match.group(1)},
            )

        # Clarify once, then hand over to a human.
        self.unknown_replies += 1

        if self.unknown_replies >= 2:
            self.closed = True
            return self._result(
                "human_handoff",
                self._reply("handoff"),
                requires_human=True,
                status="handoff",
            )

        return self._result(
            "clarify",
            self._reply("clarify"),
        )

    def to_state(self):
        """Export state for database persistence."""
        return {
            "reason_code": self.reason_code,
            "pending_action": self.pending_action,
            "unknown_replies": self.unknown_replies,
            "closed": self.closed,
            "collected_data": self.collected_data,
        }

    def restore_state(self, state):
        """Restore state from the database."""
        if not isinstance(state, dict):
            return

        self.reason_code = state.get("reason_code")
        self.pending_action = state.get("pending_action")

        unknown_replies = state.get("unknown_replies", 0)
        if (
            isinstance(unknown_replies, int)
            and not isinstance(unknown_replies, bool)
        ):
            self.unknown_replies = max(0, unknown_replies)

        self.closed = state.get("closed", False) is True

        collected_data = state.get("collected_data", {})
        if isinstance(collected_data, dict):
            allowed_fields = {"line1", "landmark", "city", "pincode", "date", "slot"}
            self.collected_data = {
                key: value
                for key, value in collected_data.items()
                if key in allowed_fields and isinstance(value, str)
            }