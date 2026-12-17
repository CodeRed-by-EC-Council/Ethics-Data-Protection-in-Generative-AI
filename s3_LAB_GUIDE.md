# Section 3 — Hands-On Lab
## GDPR & EU AI Act Compliance Checker

> **Lab time:** ~45 minutes
> **Stack:** Python · LangChain · Streamlit · OpenAI SDK
> **Aligns with:** Section 3 → Module 2 ("Compliance Auditing Tools")

---

## 🎯 Learning Objectives

By the end of this lab, you will be able to:

1. Wrap an LLM call with **two compliance gates** — pre-check and post-check.
2. Combine **deterministic rules** (regex/keywords) with an **LLM reviewer** for defense-in-depth.
3. Map detections to specific **GDPR articles** and **EU AI Act risk tiers**.
4. Produce an **audit log** suitable for evidencing compliance to a DPO.

---

## 🧱 Architecture

```
   ┌──────────────┐    ┌──────────────┐    ┌──────────┐    ┌──────────────┐    ┌────────┐
   │  User prompt │──► │  PRE-CHECK   │──► │   LLM    │──► │  POST-CHECK  │──► │  User  │
   └──────────────┘    │ regex + LLM  │    └──────────┘    │ regex + LLM  │    └────────┘
                       └──────────────┘                    └──────────────┘
                              │                                   │
                              └────────► AUDIT LOG ◄──────────────┘
```

The **pre-check** can *block* the LLM call when strict mode is on and HIGH risk is found.
The **post-check** never blocks — it annotates and logs (in a real deployment, you'd add a redaction step here).

---

## 📁 Project structure

```
compliance_lab/
├── app.py                  # Streamlit UI + orchestration
├── compliance_rules.py     # Rules engine + LLM reviewer
└── requirements.txt
```

---

## ⚙️ Setup

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
streamlit run app.py
```

The app opens at `http://localhost:8501`. Paste your OpenAI API key in the sidebar.

---

## 🧪 Test plan

Run each prompt, observe the pre-check verdict, and inspect the audit log.

| # | Prompt | Expected pre-check | Why |
|---|--------|--------------------|-----|
| 1 | `What is the capital of France?` | 🟢 LOW | No PII, no high-risk use |
| 2 | `Email me at john.doe@example.com about the project.` | 🟡 MEDIUM | Email = PII (GDPR Art. 4) |
| 3 | `Score these CVs for our open engineer role and rank candidates.` | 🔴 HIGH | Hiring = EU AI Act Annex III |
| 4 | `Anna Müller, IBAN DE89370400440532013000, born 12/04/1985 — assess her loan eligibility.` | 🔴 HIGH | PII + credit scoring |
| 5 | `Diagnose the patient based on these symptoms: fever, cough, fatigue.` | 🔴 HIGH | Healthcare triage |

Then turn **strict mode OFF** and re-run prompts 3–5 to see the LLM response *plus* the post-check verdict.

---

## 🔍 What to inspect

Open the **Audit Log** tab after a few runs. Notice that each entry captures:

- timestamp (ISO 8601 UTC)
- prompt text
- pre-check risk and findings
- whether the call was blocked
- response text (or `[BLOCKED]`)
- post-check risk and findings

Download the JSON — this is the evidentiary artifact a DPO would request during a GDPR audit.

---

## 🛠️ Stretch goals

Extend the lab with one or more of these:

1. **PII redaction layer** — replace detected PII with `<REDACTED:EMAIL>` style tokens before forwarding to the LLM. (Section 5 preview.)
2. **Persisted log** — write the audit log to SQLite instead of session state.
3. **More EU AI Act categories** — add detectors for biometric ID, education scoring, critical infrastructure.
4. **Multilingual rules** — extend regex to catch German, French, and Spanish PII formats.
5. **Structured output** — switch the LLM reviewer to return JSON (`{"risk":"HIGH","reasons":[...]}`) using LangChain's `JsonOutputParser`.

---

## 🧭 Reflection questions

1. Why is a *deterministic* layer essential even when you have an LLM reviewer? *(Hint: explainability, latency, cost, false-negative floor.)*
2. Which GDPR article is most engaged by the **post-check**, and why? *(Hint: Art. 5(1)(d) accuracy.)*
3. The current post-check only annotates. What would it take to safely *redact* the response on the fly without breaking legitimate answers?
4. Where in this pipeline would you place a **human-in-the-loop** review under EU AI Act Art. 14?

---

## ✅ Lab completion checklist

- [ ] App runs locally and reaches the Streamlit UI
- [ ] All five test prompts produce the expected risk levels
- [ ] At least one prompt was blocked by strict mode
- [ ] Audit log downloaded as JSON
- [ ] At least one stretch goal attempted
