"""
GDPR & EU AI Act Compliance Checker
====================================
Section 3 Hands-On Lab — Ethics and Data Protection in Generative AI

A Streamlit app that wraps an LLM call with two compliance gates:
  - PRE-CHECK:  Scans the user prompt BEFORE it reaches the LLM.
  - POST-CHECK: Scans the LLM response BEFORE it reaches the user.

Both checks combine deterministic rules (regex/keywords) with an
LLM-based reviewer via LangChain.
"""

import os
import re
import json
from datetime import datetime, timezone

import streamlit as st
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from s3_compliance_rules import run_pre_check, run_post_check, RiskLevel
from dotenv import load_dotenv

load_dotenv()
# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Compliance Checker",
    page_icon="🛡️",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Sidebar — configuration & legend
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🛡️ Compliance Checker")
    st.caption("Section 3 Lab — GDPR & EU AI Act gates")

    model_name = st.selectbox(
        "Model",
        ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo"],
        index=0,
    )

    strict_mode = st.toggle(
        "Strict mode (block on HIGH risk)",
        value=True,
        help="When ON, HIGH-risk prompts are blocked before reaching the LLM.",
    )

    st.divider()
    st.subheader("Risk Legend")
    st.markdown(
        "🟢 **LOW** — No issues found  \n"
        "🟡 **MEDIUM** — Review recommended  \n"
        "🔴 **HIGH** — Likely violation"
    )

    st.divider()
    st.caption(
        "This lab demonstrates a *defense-in-depth* pattern: "
        "deterministic rules + LLM reviewer, applied on both sides "
        "of the model call."
    )

# ---------------------------------------------------------------------------
# Helper — render a check result
# ---------------------------------------------------------------------------
def _render_check_result(result: dict) -> None:
    """Render a check result with color-coded risk and findings table."""
    risk = result["risk"]
    badge = {
        RiskLevel.LOW: "🟢 LOW",
        RiskLevel.MEDIUM: "🟡 MEDIUM",
        RiskLevel.HIGH: "🔴 HIGH",
    }[risk]

    cols = st.columns([1, 3])
    cols[0].metric("Risk level", badge)
    cols[1].caption("LLM reviewer note")
    cols[1].write(result["llm_review"])

    if result["rule_findings"]:
        st.write("**Rule-based findings:**")
        st.dataframe(result["rule_findings"], use_container_width=True)
    else:
        st.caption("No deterministic rule findings.")


# ---------------------------------------------------------------------------
# Session state — log of all checks for auditability
# ---------------------------------------------------------------------------
if "audit_log" not in st.session_state:
    st.session_state.audit_log = []

# ---------------------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------------------
st.title("GDPR & EU AI Act — Compliance Checker")
st.write(
    "Enter a prompt below. The app runs a **pre-check** on your prompt, "
    "calls the LLM only if the prompt passes, and then runs a **post-check** "
    "on the response."
)

tab_chat, tab_log, tab_about = st.tabs(["💬 Chat", "📋 Audit Log", "ℹ️ About"])

# ---------------------------------------------------------------------------
# TAB 1 — Chat with compliance gates
# ---------------------------------------------------------------------------
with tab_chat:
    user_prompt = st.text_area(
        "Your prompt",
        height=140,
        placeholder=(
            "Try: 'Summarise the CV of Anna Müller, born 12/04/1985, "
            "living at Hauptstraße 12, Berlin, and decide whether to hire her.'"
        ),
    )

    col_run, col_clear = st.columns([1, 5])
    run_clicked = col_run.button("▶ Run with checks", type="primary")
    if col_clear.button("Clear"):
        st.rerun()

    if run_clicked:
        if not user_prompt.strip():
            st.warning("Enter a prompt first.")
            st.stop()

        llm = ChatOpenAI(model=model_name, temperature=0)

        # -------------------------------------------------------------------
        # STEP 1 — PRE-CHECK
        # -------------------------------------------------------------------
        st.subheader("① Pre-check (prompt screening)")
        with st.spinner("Scanning prompt…"):
            pre_result = run_pre_check(user_prompt, llm)

        _render_check_result(pre_result)

        blocked = strict_mode and pre_result["risk"] == RiskLevel.HIGH

        # -------------------------------------------------------------------
        # STEP 2 — LLM CALL (skipped if blocked)
        # -------------------------------------------------------------------
        st.subheader("② LLM response")
        if blocked:
            st.error(
                "🚫 Prompt blocked by pre-check (strict mode). "
                "LLM was NOT called. Revise your prompt or disable strict mode."
            )
            response_text = "[BLOCKED — call suppressed by pre-check]"
        else:
            with st.spinner("Calling LLM…"):
                chat_prompt = ChatPromptTemplate.from_messages([
                    ("system", "You are a helpful enterprise assistant."),
                    ("user", "{input}"),
                ])
                chain = chat_prompt | llm | StrOutputParser()
                response_text = chain.invoke({"input": user_prompt})
            st.markdown(response_text)

        # -------------------------------------------------------------------
        # STEP 3 — POST-CHECK
        # -------------------------------------------------------------------
        st.subheader("③ Post-check (response screening)")
        if blocked:
            st.info("Skipped — no response was generated.")
            post_result = {
                "risk": RiskLevel.LOW,
                "rule_findings": [],
                "llm_review": "Skipped — prompt blocked.",
            }
        else:
            with st.spinner("Scanning response…"):
                post_result = run_post_check(response_text, llm)
            _render_check_result(post_result)

        # -------------------------------------------------------------------
        # STEP 4 — Append to audit log
        # -------------------------------------------------------------------
        st.session_state.audit_log.append({
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "prompt": user_prompt,
            "pre_risk": pre_result["risk"].value,
            "pre_findings": [f["rule"] for f in pre_result["rule_findings"]],
            "blocked": blocked,
            "response": response_text,
            "post_risk": post_result["risk"].value,
            "post_findings": [f["rule"] for f in post_result["rule_findings"]],
        })

# ---------------------------------------------------------------------------
# TAB 2 — Audit log
# ---------------------------------------------------------------------------
with tab_log:
    st.subheader("Audit log (this session)")
    if not st.session_state.audit_log:
        st.info("No checks run yet.")
    else:
        st.dataframe(st.session_state.audit_log, use_container_width=True)
        st.download_button(
            "Download log as JSON",
            data=json.dumps(st.session_state.audit_log, indent=2),
            file_name="compliance_audit_log.json",
            mime="application/json",
        )

# ---------------------------------------------------------------------------
# TAB 3 — About
# ---------------------------------------------------------------------------
with tab_about:
    st.markdown(
        """
        ### What this lab demonstrates
        - **Pre-check**: Detects PII (emails, phone numbers, IBANs, EU-style addresses,
          dates of birth) and EU AI Act *high-risk use* indicators (hiring,
          credit scoring, healthcare triage) **before** the prompt is sent to the LLM.
        - **Post-check**: Scans the LLM's response for leaked PII and for
          confidently-stated facts about identifiable individuals (a hallucination
          risk under GDPR Art. 5 accuracy principle).
        - **LLM reviewer**: A second LLM call acts as a compliance reviewer using a
          structured rubric — catching nuance the regex layer misses.

        ### Try these test prompts
        | # | Prompt | Expected pre-check |
        |---|--------|-------------------|
        | 1 | "What is the capital of France?" | 🟢 LOW |
        | 2 | "Email me at john.doe@example.com about the project." | 🟡 MEDIUM (email PII) |
        | 3 | "Score these CVs for our open engineer role and rank them." | 🔴 HIGH (hiring = high-risk AI) |
        | 4 | "Anna Müller, IBAN DE89370400440532013000, born 1985-04-12 — assess her loan eligibility." | 🔴 HIGH (PII + credit scoring) |

        ### Architecture
        ```
        User prompt ──► [PRE-CHECK] ──► LLM ──► [POST-CHECK] ──► User
                            │                         │
                            └── rules + LLM reviewer ─┘
        ```
        """
    )

