from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class EscalationReason(str, Enum):
    CONFIDENCE_LOW = "low_confidence"
    OUT_OF_SCOPE = "out_of_scope"
    ANGRY_SENTIMENT = "angry_sentiment"
    EXPLICIT_ESCALATION = "explicit_escalation"
    UNANSWERED_QUESTIONS = "unanswered_questions"
    MEDICAL_QUESTION = "medical_question"
    PRICING_NEGOTIATION = "pricing_negotiation"
    COMPLAINT = "complaint"


@dataclass
class QualificationData:
    business_type: Optional[str] = None
    team_size: Optional[str] = None
    current_tools: Optional[str] = None


@dataclass
class ConversationSummary:
    customer_intent: str
    key_details: Dict[str, str]
    sop_gaps_identified: List[str]
    recommended_next_action: str
    escalation_triggered: bool
    escalation_reason: Optional[str] = None


class SOPManager:
    def __init__(self, sop_file: str = "sop_data.json"):
        self.sop_file = Path(sop_file)
        self.sop_data = self._load_sop()

    def _load_sop(self) -> Dict[str, Any]:
        if self.sop_file.exists():
            with self.sop_file.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        return self._default_sop()

    def _default_sop(self) -> Dict[str, Any]:
        return {
            "business": "Bloom Aesthetics Clinic",
            "business_type": "Aesthetics/Medical Clinic",
            "location": "London, UK",
            "hours": "Mon-Sat, 9 am-7 pm",
            "timezone": "GMT",
            "website": "www.bloomaesthetics.com",
            "services": [
                {"name": "Botox", "price": "from £200", "duration": "30 minutes"},
                {"name": "Dermal Fillers", "price": "from £250", "duration": "45 minutes"},
                {"name": "Free Consultation", "price": "free", "duration": "30 minutes"},
            ],
            "booking": {
                "methods": ["WhatsApp", "Website", "Phone"],
                "cancellation_policy": "24 hours cancellation required",
                "rescheduling": "Rescheduling available with 24 hours notice",
            },
            "contact": {
                "phone": "+44 (0)20 7946 0958",
                "email": "info@bloomaesthetics.com",
                "whatsapp": "+44 7700 900123",
                "address": "123 Harley Street, London, W1G 9QJ",
            },
            "escalate_if": [
                "complaint",
                "medical question",
                "pricing negotiation",
                "> 2 unanswered questions",
            ],
            "faq": [
                {
                    "question": "How long do results last?",
                    "answer": "Botox typically lasts 3-4 months. Fillers last 6-18 months depending on type.",
                },
                {
                    "question": "Is there downtime?",
                    "answer": "Minimal. Most clients return to normal activities immediately. Slight redness or bruising is possible.",
                },
                {
                    "question": "When can I see results?",
                    "answer": "Fillers are immediate. Botox usually starts working in 3-7 days, with full results at 2 weeks.",
                },
                {
                    "question": "What's your cancellation policy?",
                    "answer": "24 hours cancellation required. Cancellations with less notice may incur a fee.",
                },
                {
                    "question": "Do you offer discounts?",
                    "answer": "We offer loyalty rewards for returning clients. First-time consultation is free. Ask about package deals when you book.",
                },
            ],
            "aftercare": {
                "botox": "Avoid touching the treated area for 4 hours and avoid exercise for 24 hours.",
                "fillers": "Avoid strenuous exercise for 24 hours. Mild swelling or bruising is normal.",
            },
        }

    def get_service(self, service_name: str) -> Optional[Dict[str, Any]]:
        target = service_name.strip().lower()
        for service in self.sop_data.get("services", []):
            if service.get("name", "").lower() == target:
                return service
        return None

    def get_service_names(self) -> List[str]:
        return [service.get("name", "") for service in self.sop_data.get("services", [])]

    def get_faq_answer(self, question: str) -> Optional[str]:
        normalized = question.lower()
        for item in self.sop_data.get("faq", []):
            faq_question = item.get("question", "").lower()
            faq_answer = item.get("answer", "")
            keywords = [word for word in re.findall(r"[a-zA-Z0-9']+", faq_question) if len(word) > 3]
            if keywords and sum(1 for word in keywords if word in normalized) >= max(1, len(keywords) // 2):
                return faq_answer
        return None

    def get_sop_text(self) -> str:
        services = []
        for service in self.sop_data.get("services", []):
            services.append(f"- {service['name']}: {service['price']} ({service['duration']})")

        booking = self.sop_data.get("booking", {})
        contact = self.sop_data.get("contact", {})
        faq = []
        for item in self.sop_data.get("faq", []):
            faq.append(f"- {item['question']}: {item['answer']}")

        parts = [
            f"Business: {self.sop_data.get('business', '')}",
            f"Business type: {self.sop_data.get('business_type', '')}",
            f"Location: {self.sop_data.get('location', '')}",
            f"Hours: {self.sop_data.get('hours', '')}",
            f"Website: {self.sop_data.get('website', '')}",
            "Services:",
            *services,
            "Booking:",
            f"- Methods: {', '.join(booking.get('methods', []))}",
            f"- Cancellation: {booking.get('cancellation_policy', '')}",
            f"- Rescheduling: {booking.get('rescheduling', '')}",
            "Contact:",
            f"- Phone: {contact.get('phone', '')}",
            f"- WhatsApp: {contact.get('whatsapp', '')}",
            f"- Email: {contact.get('email', '')}",
            f"- Address: {contact.get('address', '')}",
            "FAQ:",
            *faq,
            f"Escalate if: {', '.join(self.sop_data.get('escalate_if', []))}",
        ]
        return "\n".join(parts)


class ClosiraWorkflow:
    def __init__(self):
        self.sop_manager = SOPManager()
        self.conversation_history: List[Dict[str, str]] = []
        self.qualification_data = QualificationData()
        self.escalation_triggered = False
        self.escalation_reason: Optional[EscalationReason] = None
        self.unanswered_count = 0
        self.llm_mode = os.getenv("LLM_MODE", "rule-based").strip().lower()
        self.openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
        self.openai_api_key = (os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
        self.openai_base_url = os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1").strip()

    def _create_openai_client(self):
        if not self.openai_api_key:
            return None

        try:
            from openai import OpenAI
        except Exception as exc:
            logger.warning("OpenAI package is unavailable: %s", exc)
            return None

        client_kwargs = {"api_key": self.openai_api_key}
        if self.openai_base_url:
            client_kwargs["base_url"] = self.openai_base_url

        try:
            return OpenAI(**client_kwargs)
        except TypeError:
            client_kwargs.pop("base_url", None)
            return OpenAI(**client_kwargs)

    def build_system_prompt(self) -> str:
        return f"""You are the support assistant for {self.sop_manager.sop_data.get('business', 'the clinic')}.
    Use only the SOP facts below. Do not invent services, prices, hours, policies, or medical guidance.
    If the answer is missing from the SOP, say so plainly and escalate to a human agent.
    Keep replies short, clear, and professional.
    When qualifying a lead, ask one structured question at a time.

SOP FACTS:
{self.sop_manager.get_sop_text()}
"""

    def _normalize(self, text: str) -> str:
        return re.sub(r"\s+", " ", text.strip().lower())

    def _direct_escalation_reason(self, message: str) -> Optional[EscalationReason]:
        normalized = self._normalize(message)

        medical_keywords = [
            "medical",
            "health",
            "allergy",
            "allergies",
            "medication",
            "medications",
            "infection",
            "pregnancy",
            "diagnose",
            "diagnosis",
            "symptom",
            "symptoms",
            "side effect",
            "side effects",
            "pain",
            "condition",
        ]
        if any(keyword in normalized for keyword in medical_keywords):
            return EscalationReason.MEDICAL_QUESTION

        angry_keywords = [
            "furious",
            "angry",
            "frustrated",
            "unacceptable",
            "terrible",
            "horrible",
            "awful",
            "disappointed",
            "unhappy",
            "rude",
            "unprofessional",
            "worst",
            "complaint",
        ]
        if any(keyword in normalized for keyword in angry_keywords):
            return EscalationReason.ANGRY_SENTIMENT

        explicit_requests = [
            "speak to a human",
            "speak with a human",
            "talk to a human",
            "human agent",
            "talk to an agent",
            "speak to manager",
            "talk to manager",
            "speak with manager",
            "supervisor",
            "escalate",
        ]
        if any(keyword in normalized for keyword in explicit_requests):
            return EscalationReason.EXPLICIT_ESCALATION

        pricing_negotiation = ["too expensive", "cheaper", "discount", "negotiate", "lower the price", "price match", "less expensive"]
        if any(keyword in normalized for keyword in pricing_negotiation):
            return EscalationReason.PRICING_NEGOTIATION

        return None

    def _lead_qualification_prompt(self, customer_question: str) -> Optional[str]:
        normalized = self._normalize(customer_question)
        services = self.sop_manager.sop_data.get("services", [])
        interest_terms = [
            "interested in",
            "looking for",
            "want to offer",
            "want to add",
            "need help with",
            "tell me about",
            "more about",
        ]

        matched_service = None
        for service in services:
            service_name = service.get("name", "").lower()
            service_keywords = [word for word in re.findall(r"[a-zA-Z0-9']+", service_name) if len(word) > 3]
            if service_keywords and any(keyword in normalized for keyword in service_keywords):
                matched_service = service.get("name", "")
                break

        if not matched_service:
            return None

        if not any(term in normalized for term in interest_terms):
            return None

        return f"Great — I can help with {matched_service}. To make sure I point you to the right next step, what type of business are you in?"

    def _answer_from_sop(self, customer_question: str) -> Tuple[str, float, Optional[EscalationReason]]:
        normalized = self._normalize(customer_question)
        services = self.sop_manager.sop_data.get("services", [])
        booking = self.sop_manager.sop_data.get("booking", {})
        contact = self.sop_manager.sop_data.get("contact", {})
        hours = self.sop_manager.sop_data.get("hours", "")
        location = self.sop_manager.sop_data.get("location", "")
        website = self.sop_manager.sop_data.get("website", "")

        price_terms = ["price", "prices", "cost", "how much", "fee", "charge"]
        booking_terms = ["book", "booking", "appointment", "schedule", "reserve"]
        contact_terms = ["contact", "phone", "whatsapp", "email", "address", "location", "where are you"]
        hour_terms = ["hours", "open", "opening", "close", "closing", "when are you open"]
        faq_answer = self.sop_manager.get_faq_answer(customer_question)

        if "botox" in normalized and any(term in normalized for term in price_terms):
            service = self.sop_manager.get_service("Botox")
            return (
                f"Botox starts from {service['price']}. A free consultation is available if you'd like to discuss the right treatment for you.",
                0.98,
                None,
            )

        if ("filler" in normalized or "dermal filler" in normalized) and any(term in normalized for term in price_terms):
            service = self.sop_manager.get_service("Dermal Fillers")
            return (
                f"Dermal fillers start from {service['price']}. A free consultation is available before booking.",
                0.98,
                None,
            )

        if any(term in normalized for term in hour_terms):
            return (f"We are open {hours}.", 0.95, None)

        if any(term in normalized for term in booking_terms):
            methods = ", ".join(booking.get("methods", []))
            cancellation = booking.get("cancellation_policy", "")
            rescheduling = booking.get("rescheduling", "")
            answer = f"You can book via {methods}. {cancellation}. {rescheduling}."
            return (answer.strip(), 0.95, None)

        if any(term in normalized for term in contact_terms):
            answer = (
                f"You can reach us by phone at {contact.get('phone', '')}, WhatsApp at {contact.get('whatsapp', '')}, or email at {contact.get('email', '')}. "
                f"Our address is {contact.get('address', '')}."
            )
            return (answer.strip(), 0.95, None)

        if "website" in normalized or "site" in normalized:
            return (f"Our website is {website}.", 0.95, None)

        if any(service.get("name", "").lower() in normalized for service in services) and ("what" in normalized or "offer" in normalized or "services" in normalized):
            offered = "; ".join(f"{service['name']} from {service['price']}" for service in services)
            return (f"We offer {offered}.", 0.95, None)

        if "aftercare" in normalized or "care after" in normalized or "what should i do after" in normalized:
            for service_name, instructions in self.sop_manager.sop_data.get("aftercare", {}).items():
                if service_name in normalized:
                    return (instructions, 0.9, None)
            return ("Aftercare varies by treatment. If you tell me which service you are asking about, I can share the SOP guidance.", 0.7, None)

        if faq_answer:
            return (faq_answer, 0.9, None)

        if any(term in normalized for term in ["discount", "deal", "offer"]):
            discount_answer = self.sop_manager.get_faq_answer("Do you offer discounts?")
            if discount_answer:
                return (discount_answer, 0.9, None)

        if len(normalized.split()) <= 2:
            return (
                "I want to make sure I give you accurate information. That is not covered in the SOP, so I need to escalate this to a human team member.",
                0.4,
                EscalationReason.OUT_OF_SCOPE,
            )

        self.unanswered_count += 1
        if self.unanswered_count > 2:
            return (
                "I have reached the limit of what the SOP covers for this topic, so I need to escalate this to a human team member.",
                0.2,
                EscalationReason.UNANSWERED_QUESTIONS,
            )

        return (
            "I want to make sure I give you accurate information. That topic is not covered in the SOP, so I need to escalate this to a human team member.",
            0.3,
            EscalationReason.OUT_OF_SCOPE,
        )

    def _call_openai_for_faq(self, customer_question: str, fallback_answer: str) -> str:
        if self.llm_mode not in {"openai", "api", "llm"} or not self.openai_api_key:
            return fallback_answer

        try:
            client = self._create_openai_client()
            if client is None:
                return fallback_answer
            response = client.chat.completions.create(
                model=self.openai_model,
                temperature=0.2,
                messages=[
                    {"role": "system", "content": self.build_system_prompt()},
                    {
                        "role": "user",
                        "content": (
                            f"Customer question: {customer_question}\n\n"
                            "Respond using only the SOP facts. If the topic is not covered, say so and escalate."
                        ),
                    },
                ],
            )
            content = response.choices[0].message.content or ""
            return content.strip() or fallback_answer
        except Exception as exc:
            logger.warning("OpenAI FAQ call failed: %s", exc)
            return fallback_answer

    def _call_openai_for_summary(self, summary_prompt: str, fallback_summary: Dict[str, Any]) -> Dict[str, Any]:
        if self.llm_mode not in {"openai", "api", "llm"} or not self.openai_api_key:
            return fallback_summary

        try:
            client = self._create_openai_client()
            if client is None:
                return fallback_summary
            response = client.chat.completions.create(
                model=self.openai_model,
                temperature=0.2,
                messages=[
                    {"role": "system", "content": "Return valid JSON only."},
                    {"role": "user", "content": summary_prompt},
                ],
            )
            content = (response.choices[0].message.content or "").strip()
            if not content:
                return fallback_summary
            try:
                return json.loads(content)
            except json.JSONDecodeError:
                match = re.search(r"\{.*\}", content, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
        except Exception as exc:
            logger.warning("OpenAI summary call failed: %s", exc)
        return fallback_summary

    def faq_answering(self, customer_question: str) -> Dict[str, Any]:
        direct_reason = self._direct_escalation_reason(customer_question)
        if direct_reason:
            self.escalation_triggered = True
            self.escalation_reason = direct_reason
            self.unanswered_count = 0
            reason_label = direct_reason.value.replace("_", " ")
            return {
                "answer": f"I need to hand this over to a human because this looks like {reason_label}.",
                "confidence": 0.0,
                "should_escalate": True,
                "escalation_reason": direct_reason.value,
                "stage": "faq_answering",
            }

        qualification_prompt = self._lead_qualification_prompt(customer_question)
        if qualification_prompt:
            return {
                "answer": qualification_prompt,
                "confidence": 0.9,
                "should_escalate": False,
                "escalation_reason": None,
                "stage": "lead_qualification",
            }

        answer, confidence, fallback_reason = self._answer_from_sop(customer_question)
        answer = self._call_openai_for_faq(customer_question, answer)

        should_escalate = fallback_reason is not None or confidence < 0.8
        if should_escalate:
            self.unanswered_count += 1
            if fallback_reason is None:
                fallback_reason = EscalationReason.CONFIDENCE_LOW
            self.escalation_triggered = True
            self.escalation_reason = fallback_reason
            return {
                "answer": answer,
                "confidence": confidence,
                "should_escalate": True,
                "escalation_reason": fallback_reason.value,
                "stage": "faq_answering",
            }

        self.unanswered_count = 0
        return {
            "answer": answer,
            "confidence": confidence,
            "should_escalate": False,
            "escalation_reason": None,
            "stage": "faq_answering",
        }

    def lead_qualification(self) -> Dict[str, Any]:
        qualification_questions = [
            ("What type of business are you in?", "business_type"),
            ("How many people are on your team?", "team_size"),
            ("What tools or systems are you using today?", "current_tools"),
        ]

        for question, field in qualification_questions:
            if getattr(self.qualification_data, field) is None:
                return {
                    "question": question,
                    "field": field,
                    "qualification_data": asdict(self.qualification_data),
                    "stage": "lead_qualification",
                }

        return {
            "question": None,
            "qualification_complete": True,
            "qualification_data": asdict(self.qualification_data),
            "stage": "lead_qualification",
        }

    def store_qualification_response(self, field: str, response: str):
        if hasattr(self.qualification_data, field):
            setattr(self.qualification_data, field, response.strip())

    def detect_escalation(self, message: str, faq_response: Optional[Dict[str, Any]] = None) -> bool:
        if faq_response and faq_response.get("should_escalate"):
            reason = faq_response.get("escalation_reason", EscalationReason.OUT_OF_SCOPE.value)
            self.escalation_triggered = True
            try:
                self.escalation_reason = EscalationReason(reason)
            except ValueError:
                self.escalation_reason = EscalationReason.OUT_OF_SCOPE
            return True

        direct_reason = self._direct_escalation_reason(message)
        if direct_reason:
            self.escalation_triggered = True
            self.escalation_reason = direct_reason
            return True

        return False

    def generate_summary(self) -> ConversationSummary:
        user_messages = [item["content"] for item in self.conversation_history if item["role"] == "user"]
        first_message = user_messages[0] if user_messages else ""
        normalized_first = self._normalize(first_message)

        if self.escalation_reason:
            if self.escalation_reason == EscalationReason.MEDICAL_QUESTION:
                intent = "Customer asked a medical or health-related question."
            elif self.escalation_reason == EscalationReason.ANGRY_SENTIMENT:
                intent = "Customer was frustrated and needed human support."
            elif self.escalation_reason == EscalationReason.PRICING_NEGOTIATION:
                intent = "Customer asked to negotiate pricing."
            elif self.escalation_reason == EscalationReason.EXPLICIT_ESCALATION:
                intent = "Customer requested a human handoff."
            else:
                intent = "Customer asked something outside the SOP coverage."
        elif "botox" in normalized_first:
            intent = "Customer wanted information about Botox."
        elif "filler" in normalized_first:
            intent = "Customer wanted information about fillers."
        elif any(word in normalized_first for word in ["book", "appointment", "schedule"]):
            intent = "Customer wanted booking information."
        else:
            intent = "Customer contacted the clinic for support."

        key_details = {key: value for key, value in asdict(self.qualification_data).items() if value}
        if not key_details:
            key_details = {}

        sop_gaps_identified: List[str] = []
        if self.escalation_reason in {EscalationReason.OUT_OF_SCOPE, EscalationReason.UNANSWERED_QUESTIONS}:
            sop_gaps_identified.append("The SOP did not cover the customer topic.")
        if self.unanswered_count > 0 and not sop_gaps_identified:
            sop_gaps_identified.append("Some questions remained unanswered.")

        if self.escalation_triggered:
            recommended_next_action = "Hand off to a human agent and review the flagged reason before following up."
        elif len(key_details) == 3:
            recommended_next_action = "Book the customer for a consultation and continue the sales follow-up."
        else:
            recommended_next_action = "Continue lead qualification and collect the remaining details."

        fallback_summary = {
            "customer_intent": intent,
            "key_details": key_details,
            "sop_gaps_identified": sop_gaps_identified,
            "recommended_next_action": recommended_next_action,
        }

        summary_prompt = (
            "Summarize this conversation with the customer. Return JSON with keys customer_intent, key_details, "
            "sop_gaps_identified, and recommended_next_action.\n\n"
            f"Conversation history: {json.dumps(self.conversation_history, indent=2)}\n\n"
            f"Qualification data: {json.dumps(asdict(self.qualification_data), indent=2)}\n\n"
            f"Escalation status: {self.escalation_triggered}\n"
            f"Escalation reason: {self.escalation_reason.value if self.escalation_reason else 'None'}"
        )

        summary_json = self._call_openai_for_summary(summary_prompt, fallback_summary)
        summary_json.setdefault("customer_intent", intent)
        summary_json.setdefault("key_details", key_details)
        summary_json.setdefault("sop_gaps_identified", sop_gaps_identified)
        summary_json.setdefault("recommended_next_action", recommended_next_action)

        return ConversationSummary(
            customer_intent=summary_json.get("customer_intent", intent),
            key_details=summary_json.get("key_details", key_details),
            sop_gaps_identified=summary_json.get("sop_gaps_identified", sop_gaps_identified),
            recommended_next_action=summary_json.get("recommended_next_action", recommended_next_action),
            escalation_triggered=self.escalation_triggered,
            escalation_reason=self.escalation_reason.value if self.escalation_reason else None,
        )

    def add_to_history(self, role: str, content: str):
        self.conversation_history.append({"role": role, "content": content})

    def get_conversation_history(self) -> List[Dict[str, str]]:
        return self.conversation_history

    def reset(self):
        self.conversation_history = []
        self.qualification_data = QualificationData()
        self.escalation_triggered = False
        self.escalation_reason = None
        self.unanswered_count = 0


def create_workflow() -> ClosiraWorkflow:
    return ClosiraWorkflow()
