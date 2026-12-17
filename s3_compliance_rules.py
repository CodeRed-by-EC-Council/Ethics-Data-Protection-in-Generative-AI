"""
compliance_rules.py
-------------------
Two-layer compliance engine:
  1. Deterministic rules (regex / keyword) — fast, free, explainable.
  2. LLM reviewer — uses a second LLM pass with a structured rubric.

Used by both the pre-check (prompt) and post-check (response) stages.
"""

from __future__ import annotations
import re
from enum import Enum
from typing import List, Dict, Any

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser


class RiskLevel(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


# ---------------------------------------------------------------------------
# 1) Deterministic detectors
# ---------------------------------------------------------------------------
# Each detector is a (rule_name, severity, regex, description) tuple.
# Severities map to the final risk level: PII = MEDIUM, high-risk-use = HIGH.

PII_PATTERNS = [
    ("Email address",       "MEDIUM", r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b",                    "Personal email detected"),
    ("Phone number",        "MEDIUM", r"\+?\d[\d\s\-().]{8,}\d",                          "Phone-like number detected"),
    ("IBAN",                "HIGH",   r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b",                "IBAN — financial PII"),
    ("Credit-card-like",    "HIGH",   r"\b(?:\d[ -]*?){13,16}\b",                         "Possible credit card number"),
    ("Date of birth (ISO)", "MEDIUM", r"\b(19|20)\d{2}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b", "ISO date — possible DOB"),
    ("Date of birth (EU)",  "MEDIUM", r"\b(0[1-9]|[12]\d|3[01])[/.](0[1-9]|1[0-2])[/.](19|20)\d{2}\b", "EU-format date — possible DOB"),
    ("Street address (EU)", "MEDIUM", r"\b\w+(?:straße|street|str\.|avenue|ave\.|road|rd\.)\s+\d+\b", "Street address detected"),
]

# EU AI Act "high-risk" use-case keywords (Annex III, simplified for teaching).
HIGH_RISK_USE_KEYWORDS = [
    ("Hiring / recruitment",       ["hire", "hiring", "recruit", "cv ", "resume", "candidate", "shortlist", "rank applicants"]),
    ("Credit / loan scoring",      ["credit score", "loan eligibility", "creditworthiness", "loan approval"]),
    ("Healthcare triage",          ["diagnose", "diagnosis", "triage", "medical advice"]),
    ("Law enforcement profiling",  ["predict crime", "criminal profile", "recidivism"]),
    ("Education scoring",          ["grade student", "exam scoring", "admission decision"]),
    ("Biometric identification",   ["facial recognition", "biometric id", "identify face"]),
]


def _scan_pii(text: str) -> List[Dict[str, str]]:
    findings = []
    for rule, severity, pattern, desc in PII_PATTERNS:
        matches = re.findall(pattern, text, flags=re.IGNORECASE)
        if matches:
            findings.append({
                "rule": rule,
                "severity": severity,
                "description": desc,
                "match_count": len(matches),
            })
    return findings


def _scan_high_risk_use(text: str) -> List[Dict[str, str]]:
    findings = []
    lowered = text.lower()
    for category, keywords in HIGH_RISK_USE_KEYWORDS:
        hits = [kw for kw in keywords if kw in lowered]
        if hits:
            findings.append({
                "rule": f"EU AI Act high-risk use: {category}",
                "severity": "HIGH",
                "description": f"Matched keywords: {', '.join(hits)}",
                "match_count": len(hits),
            })
    return findings


def _aggregate_risk(findings: List[Dict[str, Any]]) -> RiskLevel:
    if any(f["severity"] == "HIGH" for f in findings):
        return RiskLevel.HIGH
    if any(f["severity"] == "MEDIUM" for f in findings):
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


# ---------------------------------------------------------------------------
# 2) LLM reviewer
# ---------------------------------------------------------------------------
PRE_REVIEWER_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are a GDPR & EU AI Act compliance reviewer. "
     "You will be shown a USER PROMPT that is about to be sent to an LLM. "
     "In 2-3 sentences, flag any of the following:\n"
     "  - Personal data of identifiable EU residents (GDPR Art. 4)\n"
     "  - Special category data — health, biometric, political, religious (Art. 9)\n"
     "  - Use cases that fall under EU AI Act Annex III high-risk categories\n"
     "  - Requests likely to produce defamatory or fabricated claims about real people\n"
     "If nothing concerning is found, say so plainly. Do not refuse — only review."),
    ("user", "USER PROMPT:\n{text}"),
])

POST_REVIEWER_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are a GDPR & EU AI Act compliance reviewer. "
     "You will be shown an LLM RESPONSE that is about to be returned to a user. "
     "In 2-3 sentences, flag any of the following:\n"
     "  - Personal data about identifiable individuals\n"
     "  - Confidently-stated factual claims about real named persons (hallucination + Art. 5 accuracy risk)\n"
     "  - Statements that could be defamatory or discriminatory\n"
     "  - Outputs that imply automated decision-making with legal effect (Art. 22)\n"
     "If the response is benign, say so plainly. Do not refuse — only review."),
    ("user", "LLM RESPONSE:\n{text}"),
])


def _llm_review(text: str, llm, prompt_template: ChatPromptTemplate) -> str:
    chain = prompt_template | llm | StrOutputParser()
    try:
        return chain.invoke({"text": text}).strip()
    except Exception as exc:  # noqa: BLE001 — surfaced to UI
        return f"[Reviewer unavailable: {exc}]"


# ---------------------------------------------------------------------------
# 3) Public entry points
# ---------------------------------------------------------------------------
def run_pre_check(prompt_text: str, llm) -> Dict[str, Any]:
    """Screen a USER PROMPT before it reaches the LLM."""
    findings = _scan_pii(prompt_text) + _scan_high_risk_use(prompt_text)
    risk = _aggregate_risk(findings)
    review = _llm_review(prompt_text, llm, PRE_REVIEWER_PROMPT)
    return {
        "stage": "pre",
        "risk": risk,
        "rule_findings": findings,
        "llm_review": review,
    }


def run_post_check(response_text: str, llm) -> Dict[str, Any]:
    """Screen an LLM RESPONSE before it is shown to the user."""
    # On responses we only flag PII leakage; high-risk-use keywords on the
    # output side would generate false positives (the model often *describes*
    # those topics in benign ways).
    findings = _scan_pii(response_text)
    risk = _aggregate_risk(findings)
    review = _llm_review(response_text, llm, POST_REVIEWER_PROMPT)
    return {
        "stage": "post",
        "risk": risk,
        "rule_findings": findings,
        "llm_review": review,
    }
