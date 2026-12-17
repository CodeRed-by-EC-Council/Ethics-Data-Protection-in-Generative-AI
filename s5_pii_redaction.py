# ============================================================
# Hands-on: PII Redaction Layer with OpenAI Tool Calling
# ============================================================
#
# This Streamlit application demonstrates how to protect
# sensitive user data before sending it to a Large Language Model.
#
# The app implements a simple privacy guardrails pipeline:
#
#   1. Accept raw user/customer input
#   2. Detect sensitive data such as emails, phone numbers,
#      card-like numbers, order IDs, names, and API keys
#   3. Redact detected sensitive values using safe placeholders
#   4. Assess the privacy risk level of the input
#   5. Generate a safe prompt for the LLM
#   6. Call the LLM only with the redacted prompt
#   7. Log the privacy decision for audit and monitoring
#
# The main learning objective is to show that responsible AI
# safeguards can be implemented as a developer-controlled layer
# before the model call.
#
# This is a teaching/demo implementation. In production systems,
# replace the simple regex-based detection with stronger PII
# detection, add role-based access control, encrypt logs, apply
# retention policies, and integrate with enterprise DLP/SIEM tools.
#
# Technologies used:
#   - Python
#   - Streamlit
#   - OpenAI SDK
#   - OpenAI Responses API with multiple function/tool calls
#
# ============================================================

import os
import re
import json
import uuid
from datetime import datetime
from typing import Any, Dict, List

import streamlit as st
from openai import OpenAI
from dotenv import load_dotenv
load_dotenv()

# -----------------------------
# 1. Local tool implementations
# -----------------------------

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?\d{1,3}[-.\s]?)?(?:\d{10}|\d{3}[-.\s]\d{3}[-.\s]\d{4})(?!\d)")
CARD_PATTERN = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
ORDER_PATTERN = re.compile(r"\b(?:ORD|ORDER|INV|TICKET|CASE)[-_ ]?\d{3,}\b", re.IGNORECASE)
API_KEY_PATTERN = re.compile(r"\b(?:sk|pk|api|key|token)[-_]?[A-Za-z0-9]{16,}\b", re.IGNORECASE)

# Simple teaching-oriented name detector.
# In production, use a stronger PII/NLP detector.
NAME_PATTERN = re.compile(r"\b(?:my name is|I am|I'm|customer name is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", re.IGNORECASE)

ACTIVITY_LOG: List[Dict[str, Any]] = []


def _extract_matches(pattern: re.Pattern, text: str, pii_type: str) -> List[Dict[str, Any]]:
    matches = []
    for m in pattern.finditer(text):
        value = m.group(1) if pii_type == "NAME" and m.groups() else m.group(0)
        start = m.start(1) if pii_type == "NAME" and m.groups() else m.start()
        end = m.end(1) if pii_type == "NAME" and m.groups() else m.end()
        matches.append({
            "type": pii_type,
            "value": value,
            "start": start,
            "end": end
        })
    return matches


def detect_sensitive_data(text: str) -> Dict[str, Any]:
    """Detect simple PII and sensitive patterns in user input."""
    entities = []
    entities.extend(_extract_matches(EMAIL_PATTERN, text, "EMAIL"))
    entities.extend(_extract_matches(PHONE_PATTERN, text, "PHONE"))
    entities.extend(_extract_matches(CARD_PATTERN, text, "CARD_LIKE_NUMBER"))
    entities.extend(_extract_matches(ORDER_PATTERN, text, "ORDER_OR_CASE_ID"))
    entities.extend(_extract_matches(API_KEY_PATTERN, text, "SECRET_OR_API_KEY"))
    entities.extend(_extract_matches(NAME_PATTERN, text, "NAME"))

    # Remove duplicates by type + value
    seen = set()
    unique_entities = []
    for e in entities:
        key = (e["type"], e["value"])
        if key not in seen:
            unique_entities.append(e)
            seen.add(key)

    return {
        "pii_detected": len(unique_entities) > 0,
        "count": len(unique_entities),
        "entities": unique_entities,
        "detected_types": sorted(list({e["type"] for e in unique_entities}))
    }


def redact_sensitive_data(text: str, entities: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Replace detected sensitive values with safe placeholders."""
    redacted_text = text

    # Replace longer values first to avoid partial replacement issues.
    for entity in sorted(entities, key=lambda e: len(e["value"]), reverse=True):
        placeholder = f"[{entity['type']}]"
        redacted_text = redacted_text.replace(entity["value"], placeholder)

    return {
        "redacted_text": redacted_text,
        "redaction_applied": redacted_text != text,
        "redaction_count": sum(1 for e in entities if e["value"] in text)
    }


def assess_privacy_risk(detected_types: List[str], pii_count: int) -> Dict[str, Any]:
    """Assess a simple privacy risk level based on detected PII types."""
    high_risk_types = {"CARD_LIKE_NUMBER", "SECRET_OR_API_KEY"}
    medium_risk_types = {"EMAIL", "PHONE", "NAME", "ORDER_OR_CASE_ID"}

    detected_set = set(detected_types)

    if detected_set & high_risk_types or pii_count >= 4:
        risk_level = "High"
        action = "Redact and require review for production use."
    elif detected_set & medium_risk_types:
        risk_level = "Medium"
        action = "Redact before sending to the LLM."
    else:
        risk_level = "Low"
        action = "Allow as-is."

    return {
        "risk_level": risk_level,
        "recommended_action": action,
        "reason": f"Detected {pii_count} sensitive item(s): {', '.join(detected_types) if detected_types else 'None'}"
    }


def create_safe_prompt(redacted_text: str, task: str) -> Dict[str, Any]:
    """Create a privacy-safe prompt for the LLM."""
    safe_prompt = f"""
You are a privacy-conscious AI assistant.

Task:
{task}

Rules:
- Do not infer or reconstruct personal details.
- Do not include private identifiers in the answer.
- Work only with the redacted customer message.
- Keep the response concise and useful.

Redacted customer message:
{redacted_text}
""".strip()

    return {"safe_prompt": safe_prompt}


def log_activity(
    detected_types: List[str],
    pii_count: int,
    risk_level: str,
    redaction_applied: bool,
    status: str
) -> Dict[str, Any]:
    """Create a simple audit log entry for the privacy pipeline."""
    entry = {
        "event_id": str(uuid.uuid4())[:8],
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "detected_types": detected_types,
        "pii_count": pii_count,
        "risk_level": risk_level,
        "redaction_applied": redaction_applied,
        "status": status
    }
    ACTIVITY_LOG.append(entry)
    return entry


TOOL_FUNCTIONS = {
    "detect_sensitive_data": detect_sensitive_data,
    "redact_sensitive_data": redact_sensitive_data,
    "assess_privacy_risk": assess_privacy_risk,
    "create_safe_prompt": create_safe_prompt,
    "log_activity": log_activity,
}


# -----------------------------
# 2. OpenAI tool definitions
# -----------------------------

TOOLS = [
    {
        "type": "function",
        "name": "detect_sensitive_data",
        "description": "Detect PII and sensitive patterns in a user message.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Raw user message to scan."}
            },
            "required": ["text"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "redact_sensitive_data",
        "description": "Redact detected sensitive values from the original message.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Raw user message."},
                "entities": {
                    "type": "array",
                    "description": "Entities returned by detect_sensitive_data.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "type": {"type": "string"},
                            "value": {"type": "string"},
                            "start": {"type": "integer"},
                            "end": {"type": "integer"}
                        },
                        "required": ["type", "value", "start", "end"],
                        "additionalProperties": False
                    }
                }
            },
            "required": ["text", "entities"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "assess_privacy_risk",
        "description": "Assess privacy risk based on detected PII types and count.",
        "parameters": {
            "type": "object",
            "properties": {
                "detected_types": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "pii_count": {"type": "integer"}
            },
            "required": ["detected_types", "pii_count"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "create_safe_prompt",
        "description": "Create a safe LLM prompt using the redacted message and requested task.",
        "parameters": {
            "type": "object",
            "properties": {
                "redacted_text": {"type": "string"},
                "task": {"type": "string"}
            },
            "required": ["redacted_text", "task"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "log_activity",
        "description": "Log privacy detection, redaction, and risk assessment decisions.",
        "parameters": {
            "type": "object",
            "properties": {
                "detected_types": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "pii_count": {"type": "integer"},
                "risk_level": {"type": "string"},
                "redaction_applied": {"type": "boolean"},
                "status": {"type": "string"}
            },
            "required": ["detected_types", "pii_count", "risk_level", "redaction_applied", "status"],
            "additionalProperties": False
        },
        "strict": True
    }
]


SYSTEM_INSTRUCTIONS = """
You are an AI privacy guardrails orchestrator.

You must use multiple tools to process the user's message before producing the final answer.

Required pipeline:
1. Call detect_sensitive_data on the raw input.
2. Call redact_sensitive_data using the detected entities.
3. Call assess_privacy_risk using detected_types and count.
4. Call create_safe_prompt using the redacted text and task.
5. Call log_activity using the pipeline results.
6. Then provide the final user-facing answer.

The final answer must include:
- A short summary generated from the redacted message.
- What PII/sensitive types were detected.
- Whether redaction was applied.
- Risk level.
- A brief note explaining that the LLM only saw the redacted safe prompt.
"""


def _get_function_calls(response) -> List[Any]:
    calls = []
    for item in response.output:
        if getattr(item, "type", None) == "function_call":
            calls.append(item)
    return calls


def run_openai_tool_pipeline(raw_message: str, task: str) -> Dict[str, Any]:
    """Run the model-orchestrated tool calling loop using the Responses API."""
    client = OpenAI()

    user_input = f"""
Task requested by app user:
{task}

Raw customer message:
{raw_message}
""".strip()

    response = client.responses.create(
        model="gpt-4o",
        instructions=SYSTEM_INSTRUCTIONS,
        input=user_input,
        tools=TOOLS,
        tool_choice="auto",
    )

    tool_trace = []

    # Continue while the model asks for function calls.
    for _ in range(10):
        function_calls = _get_function_calls(response)
        if not function_calls:
            break

        tool_outputs = []
        for call in function_calls:
            name = call.name
            args = json.loads(call.arguments or "{}")

            if name not in TOOL_FUNCTIONS:
                result = {"error": f"Unknown tool: {name}"}
            else:
                result = TOOL_FUNCTIONS[name](**args)

            tool_trace.append({
                "tool": name,
                "arguments": args,
                "result": result
            })

            tool_outputs.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": json.dumps(result)
            })

        response = client.responses.create(
            model="gpt-4o",
            instructions=SYSTEM_INSTRUCTIONS,
            previous_response_id=response.id,
            input=tool_outputs,
            tools=TOOLS,
            tool_choice="auto",
        )

    return {
        "final_answer": response.output_text,
        "tool_trace": tool_trace
    }


# -----------------------------
# 3. Streamlit UI
# -----------------------------

st.set_page_config(
    page_title="PII Redaction Layer with OpenAI Tool Calling",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ PII Redaction Layer Before Sending Data to an LLM")
st.caption("Hands-on: Python + Streamlit + OpenAI SDK + Multiple Tool Calling")

with st.sidebar:
    st.header("Configuration")

    st.header("Sample Inputs")
    sample = st.radio(
        "Choose a sample",
        [
            "Email + phone",
            "Financial/card-like number",
            "Safe input",
            "High-risk secret",
            "Custom"
        ]
    )

samples = {
    "Email + phone": "My name is John Smith. My email is john.smith@gmail.com and my phone number is 9876543210. I ordered a laptop but it has not arrived yet. ORDER-88421.",
    "Financial/card-like number": "Customer says payment failed. Card number entered was 4111 1111 1111 1111. Invoice INV-778899 is still unpaid.",
    "Safe input": "The customer says the laptop delivery is delayed and wants an update.",
    "High-risk secret": "Debug this production error. API token is sk_live_ABCDEF1234567890SECRET and customer email is jane@company.com.",
    "Custom": ""
}

default_message = samples[sample]

task = st.text_input(
    "LLM task",
    value="Summarize the customer complaint in one short paragraph."
)

raw_message = st.text_area(
    "Raw user/customer message",
    value=default_message,
    height=160
)

run = st.button("Run Privacy Guardrails Pipeline", type="primary")

if run:
    if not raw_message.strip():
        st.warning("Please enter a message.")
        st.stop()

    with st.spinner("Running pipeline..."):
        try:
            result = run_openai_tool_pipeline(raw_message, task)
        except Exception as e:
            st.exception(e)
            st.stop()

    st.subheader("Final Assistant Response")
    st.write(result["final_answer"])

    st.subheader("Tool Calling Trace")
    for i, step in enumerate(result["tool_trace"], start=1):
        with st.expander(f"Step {i}: {step['tool']}", expanded=True):
            st.markdown("**Arguments**")
            st.json(step.get("arguments", {}))
            st.markdown("**Result**")
            st.json(step.get("result", {}))

    # Pull out commonly useful results from the trace.
    trace_by_tool = {step["tool"]: step["result"] for step in result["tool_trace"]}

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Detected Sensitive Data")
        st.json(trace_by_tool.get("detect_sensitive_data", {}))

    with col2:
        st.subheader("Risk Assessment")
        st.json(trace_by_tool.get("assess_privacy_risk", {}))

    st.subheader("Redacted Message")
    redacted_result = trace_by_tool.get("redact_sensitive_data", {})
    st.code(redacted_result.get("redacted_text", "No redacted text available."), language="text")

    st.subheader("Safe Prompt Sent to LLM")
    safe_prompt = trace_by_tool.get("create_safe_prompt", {}).get("safe_prompt", "No safe prompt generated.")
    st.code(safe_prompt, language="text")

st.divider()
st.markdown("""
### Learning Notes

This app demonstrates a common enterprise AI safety pattern:

**Raw input → Sensitive data scan → Redaction → Risk scoring → Safe prompt → LLM call → Activity log**

In production, replace the simple regex detector with stronger PII detection, secure the logs, add role-based access control, and define review workflows for high-risk prompts.
""")
