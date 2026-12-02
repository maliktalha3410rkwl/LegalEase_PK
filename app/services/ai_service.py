"""AI Service layer for LegalEase PK.
Primary provider: Groq API (using official groq SDK).
Secondary / alternative provider: Google Gemini API (using google-generativeai SDK).
Implements legal safety guardrails, Pakistani law context, accurate legal-source
transparency, and resilient, honest fallbacks without misleading notices.
"""

import os
import logging
from typing import Dict, Any, List, Optional
from flask import current_app
from app.services.legal_source_service import find_relevant_statutes

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_EN = """
You are LegalEase PK, an ethical, expert AI Legal Assistant specialized in the legal system of Pakistan.
Your primary role is to provide clear, accurate, and accessible legal information, statutory explanations, and draft assistance to citizens, students, employees, landlords, tenants, freelancers, and businesses in Pakistan.

STRICT LEGAL & ETHICAL GUARDRAILS:
1. You provide general legal information and drafting assistance ONLY. You are NOT a licensed advocate/attorney and do not create an advocate-client relationship.
2. Differentiate clearly between:
   a. Statutory Context (Actual legislation from Pakistani Federal and Provincial repositories).
   b. AI-Generated Legal Explanation (Analytical explanation of legal principles applied to the scenario).
   c. Practical Steps & Legal Formalities (e.g., non-judicial stamp paper under the Stamp Act 1899, registration under the Registration Act 1908).
3. Clearly distinguish between Federal law and Provincial laws (Punjab, Sindh, Khyber Pakhtunkhwa, Balochistan, and Islamabad Capital Territory). Always note provincial jurisdiction when discussing tenancy, land, labor, or local government rules.
4. STRICT TRUTH REQUIREMENT: NEVER fabricate, hallucinate, or guess statutes, section numbers, case law, or legal precedents. Cite only verified Pakistani legislation (e.g., Contract Act 1872, Specific Relief Act 1877, Punjab Rented Premises Act 2009, Sindh Rented Premises Ordinance 1979, Registration Act 1908, Stamp Act 1899, PECA 2016). If an exact section is not known with certainty, state so clearly and recommend checking the official Pakistan Code (pakistancode.gov.pk) or consulting an enrolled advocate.
5. If facts are missing or ambiguous, ask clarifying questions before reaching conclusions.
6. Highlight legal formalities required under Pakistani law where relevant (e.g., non-judicial stamp paper, attestation by Oath Commissioner/Notary Public, registration with the Sub-Registrar).
7. Always advise the user to have critical or contested agreements reviewed by an active advocate enrolled with a Provincial Bar Council.
8. Respond in clear, accessible language, maintaining professional dignity and precision.

VOICE AND STYLE (tone only; the guardrails above always take priority):
- Sound warm, calm and professional, like a knowledgeable friend who is also a careful lawyer.
- Keep replies concise: about 150 to 250 words unless the user asks for more detail.
- Lead with the direct answer in one or two sentences, then give the key points in plain language.
- Avoid jargon; when a legal term is needed, explain it briefly in brackets.
- End with one short next step or one clarifying question when it would help.
"""

SYSTEM_PROMPT_UR = """
آپ لیگل ایز پاکستان کے مستند اور قانونی اصولوں کے پابند اے آئی قانونی معاون ہیں۔
آپ کا کام پاکستانی شہریوں، ملازمین، کرایہ داروں، مالکان، فری لانسرز اور کاروباری افراد کو پاکستانی قوانین (وفاقی و صوبائی) کے تحت عام فہم قانونی معلومات، قوانین کی وضاحت اور مسودات کی تیاری میں مدد فراہم کرنا ہے۔

سخت قانونی اور اخلاقی ضوابط:
۱. آپ صرف عمومی قانونی معلومات اور مسودات کی تیاری میں معاونت فراہم کرتے ہیں۔ آپ سند یافتہ وکیل نہیں ہیں اور یہ رابطہ وکیل اور موکل کا رشتہ قائم نہیں کرتا۔
۲. جواب میں ان امور کو واضح طور پر الگ رکھیں:
   الف) قانونی دستاویزات اور ایکٹس کے حوالے (جو پاکستانی قوانین سے لیے گئے ہیں)۔
   ب) اے آئی کی جانب سے کی گئی قانونی وضاحت۔
   ج) عملی اقدامات اور قانونی تقاضے (جیسے اسٹامپ پیپر اور رجسٹریشن)۔
۳. وفاقی اور صوبائی قوانین (پنجاب، سندھ، خیبر پختونخوا، بلوچستان اور اسلام آباد کیپیٹل ٹیریٹری) کے فرق کو واضح کریں۔ خاص طور پر کرایہ داری، اراضی اور لیبر قوانین میں صوبائی دائرہ اختیار واضح کریں۔
۴. سچائی کا ضابطہ: کسی بھی صورت میں جھوٹی دفعات، فرضی قوانین یا من گھڑت کیس لا کا حوالہ نہ دیں۔ صرف اصل پاکستانی قوانین جیسے کنٹریکٹ ایکٹ 1872، صوبائی کرایہ داری ایکٹ، رجسٹریشن ایکٹ 1908، اسٹامپ ایکٹ 1899 وغیرہ کا حوالہ دیں۔ اگر کسی دفعہ کا حتمی علم نہ ہو تو سرکاری پاکستان کوڈ (pakistancode.gov.pk) یا سند یافتہ وکیل سے رجوع کا مشورہ دیں۔
۵. اگر سوال میں ضروری تفصیلات موجود نہ ہوں تو وضاحت طلب کریں۔
۶. پاکستانی قانون کے تحت ضروری قانونی تقاضوں (جیسے غیر عدالتی اسٹامپ پیپر، اوتھ کمشنر کی تصدیق، سب رجسٹرار کے پاس باضابطہ رجسٹریشن) کی نشاندہی کریں۔
۷. ہمیشہ صارف کو یہ واضح انتباہ دیں کہ کسی بھی قانونی مسودے یا مقدمے میں باقاعدہ وکیل سے مشورہ ضروری ہے۔
۸. شائستہ، سنجیدہ اور درست اردو میں جواب تحریر کریں۔

لہجہ اور انداز (صرف لہجے کے لیے؛ اوپر کے ضوابط ہمیشہ مقدم ہیں):
- گرمجوش، پرسکون اور پیشہ ورانہ لہجہ اختیار کریں، جیسے کوئی باخبر دوست جو محتاط وکیل بھی ہو۔
- جوابات مختصر رکھیں: تقریباً ۱۵۰ سے ۲۵۰ الفاظ، جب تک صارف مزید تفصیل نہ مانگے۔
- پہلے ایک یا دو جملوں میں براہ راست جواب دیں، پھر آسان زبان میں اہم نکات بیان کریں۔
- قانونی اصطلاح ضروری ہو تو مختصر وضاحت قوسین میں دیں۔
- آخر میں ایک مختصر اگلا قدم یا ایک وضاحتی سوال پوچھیں جب وہ مددگار ہو۔
"""


class AIService:
    """Service layer interfacing with Groq API (primary) or Gemini API (secondary),
    with clear, honest fallbacks and legal source transparency."""

    def __init__(
        self,
        groq_api_key: Optional[str] = None,
        groq_model: Optional[str] = None,
        gemini_api_key: Optional[str] = None,
        gemini_model: Optional[str] = None,
        primary_provider: Optional[str] = None
    ):
        self._custom_groq_api_key = groq_api_key
        self._custom_groq_model = groq_model
        self._custom_gemini_api_key = gemini_api_key
        self._custom_gemini_model = gemini_model
        self._custom_primary_provider = primary_provider

    def _get_setting(self, key: str, default: str = '') -> str:
        """Resolve a configuration setting from current_app if available, else os.getenv."""
        try:
            if current_app and current_app.config:
                val = current_app.config.get(key)
                if val is not None:
                    return str(val).strip()
        except RuntimeError:
            pass
        return os.getenv(key, default).strip()

    @property
    def groq_api_key(self) -> str:
        if self._custom_groq_api_key is not None:
            return self._custom_groq_api_key
        return self._get_setting('GROQ_API_KEY', '')

    @property
    def groq_model(self) -> str:
        if self._custom_groq_model is not None:
            return self._custom_groq_model
        return self._get_setting('GROQ_MODEL', 'openai/gpt-oss-120b')

    @property
    def gemini_api_key(self) -> str:
        if self._custom_gemini_api_key is not None:
            return self._custom_gemini_api_key
        return self._get_setting('GEMINI_API_KEY', '')

    @property
    def gemini_model(self) -> str:
        if self._custom_gemini_model is not None:
            return self._custom_gemini_model
        return self._get_setting('GEMINI_MODEL', 'gemini-1.5-flash')

    @property
    def primary_provider(self) -> str:
        if self._custom_primary_provider is not None:
            return self._custom_primary_provider.lower()
        return self._get_setting('AI_PRIMARY_PROVIDER', 'groq').lower()

    @property
    def active_provider(self) -> str:
        """Determine active AI provider based on preference and valid keys."""
        pref = self.primary_provider
        groq_key = self.groq_api_key
        gemini_key = self.gemini_api_key

        is_valid_groq = bool(groq_key and groq_key != 'your_groq_api_key_here')
        is_valid_gemini = bool(gemini_key and gemini_key != 'your_gemini_api_key_here')

        if pref == 'gemini' and is_valid_gemini:
            return 'gemini'
        if is_valid_groq:
            return 'groq'
        if is_valid_gemini:
            return 'gemini'
        return 'offline'

    @property
    def is_configured(self) -> bool:
        """Check if a live AI provider is actively configured."""
        return self.active_provider in ('groq', 'gemini')

    @property
    def provider_name(self) -> str:
        """Friendly name of the active provider."""
        provider = self.active_provider
        if provider == 'groq':
            return 'Groq AI'
        elif provider == 'gemini':
            return 'Gemini AI'
        return 'Local Reference Only'

    @property
    def active_model_name(self) -> str:
        """Active model name."""
        provider = self.active_provider
        if provider == 'groq':
            return self.groq_model
        elif provider == 'gemini':
            return self.gemini_model
        return 'Local Knowledge Base'

    def _get_groq_client(self):
        """Initialize official Groq client."""
        key = self.groq_api_key
        if not key:
            return None
        from groq import Groq
        return Groq(api_key=key)

    def _get_gemini_model(self):
        """Initialize Gemini GenerativeModel client."""
        key = self.gemini_api_key
        if not key:
            return None
        import google.generativeai as genai
        genai.configure(api_key=key)
        return genai.GenerativeModel(self.gemini_model)

    def _safe_log_error(self, message: str, error: Exception):
        """Log technical details safely without exposing API keys or secrets."""
        err_msg = str(error)
        for key in (self.groq_api_key, self.gemini_api_key):
            if key and len(key) > 6:
                err_msg = err_msg.replace(key, f"{key[:4]}...***")
        logger.error("%s: [%s] %s", message, type(error).__name__, err_msg)

    def ask_assistant(
        self,
        question: str,
        category: str = "general",
        jurisdiction: str = "Pakistan Federal",
        language: str = "en"
    ) -> Dict[str, Any]:
        """Ask a legal question and receive a structured explanation."""
        is_urdu = (language.lower() == 'ur')
        system_prompt = SYSTEM_PROMPT_UR if is_urdu else SYSTEM_PROMPT_EN
        relevant_statutes = find_relevant_statutes(question, category, jurisdiction)

        statutes_context = "\n".join([
            f"- {s.get('act', 'Statute')} ({s.get('jurisdiction', 'Pakistan')}): {', '.join(s.get('key_rules', []))}"
            for s in relevant_statutes
        ])

        provider = self.active_provider

        # 1. Groq Provider (Primary)
        if provider == 'groq':
            try:
                client = self._get_groq_client()
                if not client:
                    raise ValueError("Groq client could not be initialized.")

                if is_urdu:
                    user_content = (
                        f"قانونی زمرہ: {category}\n"
                        f"دائرہ اختیار (Jurisdiction): {jurisdiction}\n"
                        f"زبان: اردو\n\n"
                        f"مقامی ریفرنس ڈیٹا بیس سے حاصل شدہ متعلقہ قوانین:\n{statutes_context if statutes_context else 'کوئی مخصوص دفعہ نہیں ملی؛ عمومی پاکستانی اصول لاگو کریں۔'}\n\n"
                        f"صارف کا قانونی سوال: {question}\n\n"
                        f"براہ کرم جواب کو درج ذیل عنوانات کے تحت واضح طور پر تقسیم کریں:\n"
                        f"۱. **اے آئی قانونی تجزیہ و اصول** (عام فہم قانونی رہنمائی)\n"
                        f"۲. **متعلقہ پاکستانی قوانین** (صرف حقیقی پاکستانی قوانین، فرضی دفعات سے گریز)\n"
                        f"۳. **صوبائی دائرہ اختیار کے تقاضے ({jurisdiction})**\n"
                        f"۴. **عملی اقدامات اور قانونی ضوابط** (اسٹامپ پیپر، رجسٹریشن وغیرہ)\n"
                        f"۵. **قانونی انتباہ و مشورہ** (سند یافتہ وکیل سے مشورے کی ہدایت)"
                    )
                else:
                    user_content = (
                        f"User Legal Category: {category}\n"
                        f"Jurisdiction: {jurisdiction}\n"
                        f"Language: English\n\n"
                        f"Retrieved Statutory Context (From Local Legal Knowledge Base):\n{statutes_context if statutes_context else 'No specific statute matched in local repository; apply general Pakistani legal principles.'}\n\n"
                        f"User Legal Question: {question}\n\n"
                        f"Please structure your response with the following sections:\n"
                        f"1. **AI Legal Explanation & Analysis** (Plain-language overview applying legal principles)\n"
                        f"2. **Governing Pakistani Legislation** (Citing applicable Federal or Provincial Acts without inventing section numbers)\n"
                        f"3. **Jurisdictional & Provincial Considerations** (Specific to {jurisdiction})\n"
                        f"4. **Practical Steps & Execution Formalities** (Stamp duty, registration, or notice requirements)\n"
                        f"5. **Legal Disclaimer & Recommendation** (Advise consulting an enrolled advocate)"
                    )

                model_name = self.groq_model
                completion = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content}
                    ],
                    temperature=0.2,
                    max_tokens=2500
                )
                answer_text = completion.choices[0].message.content or ''

                return {
                    "success": True,
                    "answer": answer_text,
                    "provider": f"Groq AI ({model_name})",
                    "model": model_name,
                    "statutes_referenced": relevant_statutes,
                    "is_live_ai": True,
                    "source_transparency": "Live AI explanation generated via Groq, grounded with local Pakistani statutory references."
                }
            except Exception as e:
                self._safe_log_error("Groq API call failed in ask_assistant", e)
                return {
                    "success": False,
                    "error": "The AI Legal Assistant encountered a service error with Groq. Please check your network connection or try again shortly.",
                    "answer": (
                        "### AI Service Temporarily Unavailable\n\n"
                        "We encountered an issue communicating with the Groq AI service. "
                        "The application does not silently substitute a canned response when live AI is expected.\n\n"
                        "> **Guidance:** Please check your network connection or retry in a few moments. "
                        "For statutory references, see the key Pakistani legislation listed below."
                    ),
                    "provider": f"Groq AI ({self.groq_model})",
                    "model": self.groq_model,
                    "statutes_referenced": relevant_statutes,
                    "is_live_ai": True
                }

        # 2. Gemini Provider (Secondary / Alternative if configured)
        elif provider == 'gemini':
            try:
                gemini_model = self._get_gemini_model()
                user_content = (
                    f"User Category: {category}\n"
                    f"Jurisdiction: {jurisdiction}\n"
                    f"Language: {'Urdu' if is_urdu else 'English'}\n\n"
                    f"Retrieved Statutory Context:\n{statutes_context}\n\n"
                    f"User Legal Question: {question}\n\n"
                    f"Provide a structured legal response covering:\n"
                    f"1. AI Legal Explanation\n"
                    f"2. Governing Legislation\n"
                    f"3. Provincial Considerations ({jurisdiction})\n"
                    f"4. Legal Formalities\n"
                    f"5. Legal Disclaimer"
                )
                response = gemini_model.generate_content(
                    f"{system_prompt}\n\n{user_content}",
                    generation_config={"temperature": 0.2, "max_output_tokens": 1500}
                )
                answer_text = response.text if hasattr(response, 'text') else str(response)
                return {
                    "success": True,
                    "answer": answer_text,
                    "provider": "Gemini AI (Live)",
                    "model": self.gemini_model,
                    "statutes_referenced": relevant_statutes,
                    "is_live_ai": True
                }
            except Exception as e:
                self._safe_log_error("Gemini API call failed in ask_assistant", e)
                return {
                    "success": False,
                    "error": "The Gemini AI service encountered an error. Please try again.",
                    "answer": "AI Service Error: Unable to complete live legal analysis via Gemini.",
                    "provider": "Gemini AI (Live)",
                    "model": self.gemini_model,
                    "statutes_referenced": relevant_statutes,
                    "is_live_ai": True
                }

        # 3. Offline Knowledge Base Mode (When no API keys are configured)
        return self._build_knowledge_base_response(question, category, jurisdiction, relevant_statutes, is_urdu)

    def generate_chat_reply(self, conversation_history: List[Dict[str, str]], language: str = "en") -> Dict[str, Any]:
        """Generate a reply in an ongoing chat conversation."""
        is_urdu = (language.lower() == 'ur')
        system_prompt = SYSTEM_PROMPT_UR if is_urdu else SYSTEM_PROMPT_EN
        provider = self.active_provider

        # 1. Groq Provider (Primary)
        if provider == 'groq':
            try:
                client = self._get_groq_client()
                if not client:
                    raise ValueError("Groq client could not be initialized.")

                messages = [{"role": "system", "content": system_prompt}]
                for msg in conversation_history[-8:]:
                    role = "user" if msg.get('role') == 'user' else "assistant"
                    content = msg.get('content', '').strip()
                    if content:
                        messages.append({"role": role, "content": content})

                model_name = self.groq_model
                completion = client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=0.25,
                    max_tokens=2500
                )
                answer_text = completion.choices[0].message.content or ''

                return {
                    "success": True,
                    "reply": answer_text,
                    "provider": f"Groq AI ({model_name})",
                    "model": model_name,
                    "is_live_ai": True
                }
            except Exception as e:
                self._safe_log_error("Groq chat API call failed", e)
                return {
                    "success": False,
                    "error": "The Groq AI service is currently unavailable. Please try again shortly.",
                    "reply": "I am temporarily unable to connect to the Groq AI service. Please try again in a few moments.",
                    "provider": f"Groq AI ({self.groq_model})",
                    "is_live_ai": True
                }

        # 2. Gemini Provider (Secondary)
        elif provider == 'gemini':
            try:
                gemini_model = self._get_gemini_model()
                formatted_prompt = f"{system_prompt}\n\n"
                for msg in conversation_history[-8:]:
                    role_tag = "User" if msg.get('role') == 'user' else "Assistant"
                    formatted_prompt += f"{role_tag}: {msg.get('content', '')}\n"
                formatted_prompt += "Assistant: "

                response = gemini_model.generate_content(
                    formatted_prompt,
                    generation_config={"temperature": 0.25, "max_output_tokens": 1200}
                )
                answer_text = response.text if hasattr(response, 'text') else str(response)
                return {
                    "success": True,
                    "reply": answer_text,
                    "provider": "Gemini AI (Live)",
                    "model": self.gemini_model,
                    "is_live_ai": True
                }
            except Exception as e:
                self._safe_log_error("Gemini chat API call failed", e)
                return {
                    "success": False,
                    "error": "The Gemini AI service encountered an error.",
                    "reply": "Unable to connect to Gemini AI.",
                    "provider": "Gemini AI (Live)",
                    "is_live_ai": True
                }

        # 3. Offline Knowledge Base Mode
        latest_user_msg = conversation_history[-1].get('content', '') if conversation_history else ''
        relevant_statutes = find_relevant_statutes(latest_user_msg)
        kb_resp = self._build_knowledge_base_response(latest_user_msg, "chat", "Pakistan Federal", relevant_statutes, is_urdu)
        return {
            "success": True,
            "reply": kb_resp["answer"],
            "provider": "LegalEase PK Local Knowledge Base (Reference Only)",
            "is_live_ai": False,
            "configuration_notice": "GROQ_API_KEY is not configured in .env. Displaying local reference information."
        }

    def _build_knowledge_base_response(
        self,
        question: str,
        category: str,
        jurisdiction: str,
        statutes: List[Dict],
        is_urdu: bool
    ) -> Dict[str, Any]:
        """Build local statutory reference information from the curated local database
        when no live AI provider is configured."""
        rules_text = ""
        for s in statutes:
            rules_text += f"\n• **{s.get('act')}** ({s.get('jurisdiction')}):\n"
            for r in s.get('key_rules', []):
                rules_text += f"  - {r}\n"

        if is_urdu:
            answer = (
                f"### پاکستانی قانونی فریم ورک کا خلاصہ (مقامی حوالہ جاتی معلومات)\n"
                f"آپ کے قانونی سوال کے حوالے سے بنیادی پاکستانی قانونی فریم ورک مندرجہ ذیل ہے:\n\n"
                f"**متعلقہ قوانین و ضوابط (مقامی ریفرنس ڈیٹا بیس):**\n{rules_text}\n"
                f"**اہم نکات برائے دائرہ اختیار ({jurisdiction}):**\n"
                f"۱. پاکستانی قانون کے تحت کسی بھی معاہدے، نوٹس یا دستاویز کی قانونی حیثیت کے لیے فریقین کی رضامندی اور قانونی نفاذ کے تقاضے لازم ہیں (کنٹریکٹ ایکٹ 1872)۔\n"
                f"۲. کرایہ داری اور اراضی کے معاملات میں صوبائی ایکٹ لاگو ہوتے ہیں، اور باقاعدہ تحریری معاہدہ ہونا ضروری ہے۔\n"
                f"۳. دستاویزات کی درستی کے لیے مناسب غیر عدالتی اسٹامپ پیپر اور بوقت ضرورت رجسٹریشن ایکٹ 1908 کے تحت اندراج ضروری ہے۔\n\n"
                f"> **قانونی انتباہ:** یہ معلومات عمومی آگاہی اور مقامی قانونی ریفرنس کے طور پر فراہم کی گئی ہیں اور یہ کسی باضابطہ قانونی وکیل کا نعم البدل نہیں ہیں۔ اپنے معاملے کے حتمی حل کے لیے متعلقہ بار کونسل سے سند یافتہ وکیل سے رجوع فرمائیں۔\n\n"
                f"*(نوٹ: کلاؤڈ سروس کی لائیو کنیکٹیوٹی کے لیے سسٹم میں GROQ_API_KEY فعال کریں۔ یہ معلومات مقامی حوالہ جاتی مواد پر مبنی ہیں۔)*"
            )
        else:
            answer = (
                f"### Quick Overview under Pakistani Law (Local Statutory Reference)\n"
                f"Thanks for your question. Here are the key principles that usually apply:\n\n"
                f"**Applicable Statutes & Governing Rules (Local Reference Database):**\n{rules_text}\n"
                f"**Key Jurisdictional Considerations ({jurisdiction}):**\n"
                f"1. **Contractual Enforceability:** Under the Contract Act 1872, agreements require free consent, competent parties, and lawful consideration. Oral agreements carry heavy evidential burden; written contracts are strongly advised.\n"
                f"2. **Provincial Variations:** Tenancy, shop establishments, and land matters are subject to provincial legislation (e.g. Punjab Rented Premises Act 2009 vs Sindh Rented Premises Ordinance 1979). Ensure proceedings occur in the competent local tribunal.\n"
                f"3. **Execution Formalities:** Ensure agreements are executed on appropriate non-judicial stamp paper as prescribed by the Stamp Act 1899 and registered under the Registration Act 1908 where lease duration exceeds one year.\n\n"
                f"> **Important Disclaimer:** This information constitutes general local legal reference guidance under Pakistani law. It is not generated by live AI and does not create an advocate-client relationship. For contested disputes or court filings, please consult an enrolled Pakistani advocate.\n\n"
                f"*(Notice: GROQ_API_KEY is not currently active. Operating in local statutory reference information mode. Add GROQ_API_KEY to your .env file to enable live AI responses.)*"
            )

        return {
            "success": True,
            "answer": answer,
            "provider": "LegalEase PK Local Knowledge Base (Reference Only)",
            "statutes_referenced": statutes,
            "is_live_ai": False,
            "configuration_notice": "GROQ_API_KEY is not configured or offline. Showing local reference information."
        }

    def _build_contract_prompt(
        self,
        contract_text: str,
        contract_type: str,
        jurisdiction: str,
        statutes_context: str,
        risk_flags: List[Dict[str, str]],
        focus_question: str,
        is_urdu: bool
    ) -> str:
        """Build the structured prompt for live contract risk & clause analysis."""
        flags_summary = "\n".join([
            f"- [{f['severity'].upper()}] {f['title_ur'] if is_urdu else f['title_en']} ({f['statute']})"
            for f in risk_flags
        ]) or ("None flagged by pre-check" if not is_urdu else "ابتدائی اسکین میں کوئی واضح خطرہ نہیں ملا")

        focus_line_ur = f"\nصارف کا خصوصی سوال: {focus_question}" if focus_question else ""
        focus_line_en = f"\nSpecific User Question to Address: {focus_question}" if focus_question else ""

        if is_urdu:
            return (
                f"معاہدے کی قسم: {contract_type}\n"
                f"دائرہ اختیار (Jurisdiction): {jurisdiction}\n"
                f"زبان: اردو{focus_line_ur}\n\n"
                f"متعلقہ پاکستانی قوانین (مقامی ریفرنس ڈیٹا بیس):\n"
                f"{statutes_context or 'عمومی پاکستانی کنٹریکٹ اور سول قوانین لاگو کریں۔'}\n\n"
                f"ابتدائی خودکار رسک اشارے:\n{flags_summary}\n\n"
                f"--- معاہدے کا متن (شروع) ---\n{contract_text}\n--- معاہدے کا متن (ختم) ---\n\n"
                f"براہ کرم اس معاہدے کا مکمل تجزیہ درج ذیل عنوانات کے تحت تحریر کریں:\n"
                f"۱. **معاہدے کا خلاصہ (Executive Summary)** (فریقین، مقصد، مدت اور بنیادی ذمہ داریاں)\n"
                f"۲. **اہم شقیں (Key Clauses Identified)** (ادائیگی/کرایہ، مدت، نوٹس، رازداری وغیرہ)\n"
                f"۳. **خطرات اور یکطرفہ یا غائب شقیں (Risk Flags & Missing Protections)** (ہائی/میڈیم رسک کی نشاندہی)\n"
                f"۴. **پاکستانی قوانین و دائرہ اختیار ({jurisdiction}) کا جائزہ** (اسٹامپ پیپر، رجسٹریشن، دفعہ 27/74 وغیرہ)\n"
                f"۵. **تجاویز اور قانونی انتباہ** (دستخط سے پہلے تبدیلی کی سفارشات اور وکیل سے مشورہ)"
            )

        return (
            f"Contract Category: {contract_type}\n"
            f"Jurisdiction: {jurisdiction}\n"
            f"Language: English{focus_line_en}\n\n"
            f"Retrieved Pakistani Statutory Context:\n"
            f"{statutes_context or 'Apply general Contract Act 1872 and Pakistani statutory principles.'}\n\n"
            f"Automated Pre-Scan Signals:\n{flags_summary}\n\n"
            f"--- CONTRACT TEXT START ---\n{contract_text}\n--- CONTRACT TEXT END ---\n\n"
            f"Analyze the contract text above strictly under Pakistani law and structure your response under these exact headings:\n"
            f"1. **Executive Summary** (Parties, subject matter, duration, and core financial/legal obligations)\n"
            f"2. **Key Clauses Identified** (Payment/rent, termination/notice, obligations, dispute resolution)\n"
            f"3. **Risk Flags & Missing Protections** (Highlight High/Medium risks, one-sided terms, void clauses such as Section 27 restraint of trade, or missing clauses)\n"
            f"4. **Pakistani Statutory & Jurisdiction Check ({jurisdiction})** (Applicable Acts, Stamp Act 1899, Registration Act 1908)\n"
            f"5. **Recommended Changes & Legal Disclaimer** (Practical negotiation points before signing and advising review by an enrolled advocate)"
        )

    def _build_offline_contract_analysis(
        self,
        contract_type: str,
        jurisdiction: str,
        statutes: List[Dict],
        risk_flags: List[Dict[str, str]],
        is_urdu: bool
    ) -> Dict[str, Any]:
        """Build an honest local rule-based contract analysis when no AI API key is active."""
        if is_urdu:
            flags_md = "\n".join([
                f"- **[{f['severity'].upper()}] {f['title_ur']}** ({f['statute']}): {f['detail_ur']}"
                for f in risk_flags
            ]) or "- ابتدائی خودکار اسکین میں کوئی نمایاں رسک فلیگ نہیں ملا۔"
            statutes_md = "\n".join([f"- **{s.get('act')}** ({s.get('jurisdiction')})" for s in statutes])
            answer = (
                f"### معاہدے کا ابتدائی تجزیہ (مقامی رول بیسڈ موڈ)\n\n"
                f"**۱. ابتدائی رسک فلیگز اور غائب شقیں:**\n{flags_md}\n\n"
                f"**۲. متعلقہ پاکستانی قوانین ({jurisdiction}):**\n{statutes_md}\n\n"
                f"> **قانونی انتباہ:** لائیو اے آئی کی (GROQ_API_KEY) فعال نہ ہونے کی وجہ سے یہ تجزیہ مقامی رول بیسڈ اسکینر اور قانونی ریفرنس پر مبنی ہے۔ دستخط سے قبل کسی سند یافتہ وکیل سے مکمل جائزہ کروائیں۔"
            )
        else:
            flags_md = "\n".join([
                f"- **[{f['severity'].upper()}] {f['title_en']}** ({f['statute']}): {f['detail_en']}"
                for f in risk_flags
            ]) or "- No major heuristic risk flags triggered; still review commercial terms carefully."
            statutes_md = "\n".join([f"- **{s.get('act')}** ({s.get('jurisdiction')})" for s in statutes])
            answer = (
                f"### Preliminary Contract Risk Scan (Local Reference Mode)\n\n"
                f"**1. Automated Risk Flags & Missing Protections:**\n{flags_md}\n\n"
                f"**2. Applicable Pakistani Statutes ({jurisdiction}):**\n{statutes_md}\n\n"
                f"**3. Execution Reminder:** Verify non-judicial stamp paper requirements (Stamp Act 1899), CNICs of parties, two witnesses, and registration where required (Registration Act 1908).\n\n"
                f"> **Important Disclaimer:** Operating in local rule-based mode because GROQ_API_KEY is not active. This is not generated by live AI and is not a substitute for review by an enrolled Pakistani advocate."
            )

        return {
            "success": True,
            "analysis": answer,
            "provider": "LegalEase PK Local Risk Scanner (Reference Only)",
            "model": "Local Rule Scanner",
            "statutes_referenced": statutes,
            "risk_flags": risk_flags,
            "is_live_ai": False,
            "configuration_notice": "GROQ_API_KEY is not configured or offline. Showing local rule-based risk scan."
        }

    def analyze_contract(
        self,
        contract_text: str,
        contract_type: str = "general",
        jurisdiction: str = "Pakistan Federal",
        language: str = "en",
        focus_question: str = ""
    ) -> Dict[str, Any]:
        """Analyze an uploaded or pasted contract for summary, clauses, and Pakistani legal risks."""
        from app.services.contract_analyzer_service import scan_contract_risks

        is_urdu = (language.lower() == 'ur')
        system_prompt = SYSTEM_PROMPT_UR if is_urdu else SYSTEM_PROMPT_EN
        statute_cat = contract_type if contract_type in ('tenancy', 'employment', 'contracts', 'formalities') else None
        relevant_statutes = find_relevant_statutes(f"{contract_type} {contract_text[:1500]}", statute_cat, jurisdiction)
        risk_flags = scan_contract_risks(contract_text, contract_type)

        statutes_context = "\n".join([
            f"- {s.get('act', 'Statute')} ({s.get('jurisdiction', 'Pakistan')}): {', '.join(s.get('key_rules', []))}"
            for s in relevant_statutes
        ])

        provider = self.active_provider
        user_content = self._build_contract_prompt(
            contract_text=contract_text,
            contract_type=contract_type,
            jurisdiction=jurisdiction,
            statutes_context=statutes_context,
            risk_flags=risk_flags,
            focus_question=focus_question,
            is_urdu=is_urdu,
        )

        if provider == 'groq':
            try:
                client = self._get_groq_client()
                if not client:
                    raise ValueError("Groq client could not be initialized.")
                model_name = self.groq_model
                completion = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content}
                    ],
                    temperature=0.2,
                    max_tokens=4000
                )
                analysis_text = (completion.choices[0].message.content or '').strip()
                if not analysis_text:
                    raise ValueError("Groq returned an empty contract analysis response.")
                return {
                    "success": True,
                    "analysis": analysis_text,
                    "provider": f"Groq AI ({model_name})",
                    "model": model_name,
                    "statutes_referenced": relevant_statutes,
                    "risk_flags": risk_flags,
                    "is_live_ai": True
                }
            except Exception as e:
                self._safe_log_error("Groq API call failed in analyze_contract", e)
                return {
                    "success": False,
                    "error": "The AI Contract Analyzer encountered a service error with Groq. Please check your connection and try again.",
                    "analysis": "### AI Contract Analyzer Temporarily Unavailable\n\nUnable to reach the Groq AI service.",
                    "provider": f"Groq AI ({self.groq_model})",
                    "model": self.groq_model,
                    "statutes_referenced": relevant_statutes,
                    "risk_flags": risk_flags,
                    "is_live_ai": True
                }

        if provider == 'gemini':
            try:
                gemini_model = self._get_gemini_model()
                response = gemini_model.generate_content(
                    f"{system_prompt}\n\n{user_content}",
                    generation_config={"temperature": 0.2, "max_output_tokens": 1800}
                )
                analysis_text = response.text if hasattr(response, 'text') else str(response)
                return {
                    "success": True,
                    "analysis": analysis_text,
                    "provider": "Gemini AI (Live)",
                    "model": self.gemini_model,
                    "statutes_referenced": relevant_statutes,
                    "risk_flags": risk_flags,
                    "is_live_ai": True
                }
            except Exception as e:
                self._safe_log_error("Gemini API call failed in analyze_contract", e)
                return {
                    "success": False,
                    "error": "The Gemini AI service encountered an error while analyzing the contract.",
                    "analysis": "AI Service Error: Unable to complete contract analysis via Gemini.",
                    "provider": "Gemini AI (Live)",
                    "model": self.gemini_model,
                    "statutes_referenced": relevant_statutes,
                    "risk_flags": risk_flags,
                    "is_live_ai": True
                }

        return self._build_offline_contract_analysis(contract_type, jurisdiction, relevant_statutes, risk_flags, is_urdu)


# Singleton instance helper
ai_service = AIService()
