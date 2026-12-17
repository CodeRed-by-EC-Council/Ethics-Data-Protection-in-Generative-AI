"""
Hands-on Demo:
Responsible AI Readiness Workflow using Python + LangChain

Goal:
This simple program helps learners understand how Responsible AI principles
can be converted into a practical implementation plan.
"""


import os
from dotenv import load_dotenv

import streamlit as st
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate


# ------------------------------------------------------
# 1. Load API Key
# ------------------------------------------------------

load_dotenv()


# ------------------------------------------------------
# 2. Page Configuration
# ------------------------------------------------------

st.set_page_config(
    page_title="Responsible AI Readiness Workflow",
    page_icon="✅",
    layout="wide"
)


# ------------------------------------------------------
# 3. Responsible AI Policy
# ------------------------------------------------------

responsible_ai_policy = """
Responsible AI Policy:

1. AI must not be used for final decisions in high-impact areas without human approval.
2. Employees must not enter confidential, personal, financial, or customer-sensitive data into public AI tools.
3. AI-generated outputs must be reviewed before being sent to customers or external stakeholders.
4. AI systems must be monitored for bias, hallucination, harmful content, and policy violations.
5. Users must be trained on safe and ethical AI usage.
6. AI use cases must be classified by risk before deployment.
7. Policies and guardrails must be updated regularly based on incidents, feedback, and regulations.
"""


# ------------------------------------------------------
# 4. Sample Use Cases
# ------------------------------------------------------

sample_use_cases = {
    "Summarize public blog articles": "Use Generative AI to summarize public blog articles.",
    "Draft customer complaint responses": "Use Generative AI to draft customer complaint responses.",
    "Recommend loan eligibility": "Use Generative AI to recommend loan eligibility for customers.",
    "Generate internal meeting notes": "Use Generative AI to generate internal meeting notes.",
    "Create social media captions": "Use Generative AI to create social media captions for a product launch.",
    "Answer employee HR policy questions": "Use Generative AI to answer employee HR policy questions.",
    "Review legal contract clauses": "Use Generative AI to review and summarize legal contract clauses."
}


# ------------------------------------------------------
# 5. LangChain Prompt
# ------------------------------------------------------

prompt = ChatPromptTemplate.from_messages([
    ("system", """
You are a Responsible AI governance assistant.

Your task is to review a proposed Generative AI use case and create a simple
Responsible AI implementation plan.

Use the organization's Responsible AI policy given below.

Policy:
{policy}

Keep the answer simple and suitable for beginners.
Use clear headings and bullet points.
Do not make the answer too long.
"""),
    ("human", """
AI Use Case:
{use_case}

Please generate the following:

1. Risk Level: Low, Medium, or High
2. Reason for Risk Level
3. Ethical Concerns
4. Required Human Review Workflow
5. Recommended Technical Guardrails
6. Employee Training Needs
7. Monitoring Metrics
8. Policy Update Recommendations
9. Final Responsible AI Readiness Summary
""")
])


# ------------------------------------------------------
# 6. Helper Function
# ------------------------------------------------------

def generate_readiness_plan(use_case: str) -> str:
    """
    Sends the selected or entered use case to the LLM
    and returns a Responsible AI Readiness Plan.
    """

    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0
    )

    chain = prompt | llm

    response = chain.invoke({
        "policy": responsible_ai_policy,
        "use_case": use_case
    })

    return response.content


# ------------------------------------------------------
# 7. Sidebar
# ------------------------------------------------------

st.sidebar.title("Sample AI Use Cases")

st.sidebar.markdown(
    "Choose a sample use case. It will appear in the main prompt box."
)

selected_sample = st.sidebar.radio(
    "Select a sample prompt:",
    list(sample_use_cases.keys())
)

sample_prompt = sample_use_cases[selected_sample]

st.sidebar.markdown("---")

st.sidebar.subheader("Responsible AI Steps")

st.sidebar.markdown("""
1. Define principles  
2. Classify use cases  
3. Design review workflow  
4. Plan training  
5. Add guardrails  
6. Monitor feedback  
7. Update policy  
""")


# ------------------------------------------------------
# 8. Main Viewport
# ------------------------------------------------------

st.title("Responsible AI Readiness Workflow")

st.markdown("""
This hands-on app helps you convert a Generative AI use case into a simple
Responsible AI implementation plan.
""")

st.markdown("### Enter or edit the AI use case")

use_case_input = st.text_area(
    "AI Use Case Prompt",
    value=sample_prompt,
    height=120,
    placeholder="Example: Use Generative AI to draft customer complaint responses."
)

generate_button = st.button("Generate Responsible AI Plan")


# ------------------------------------------------------
# 9. Output
# ------------------------------------------------------

if generate_button:

    if not use_case_input.strip():
        st.warning("Please enter an AI use case.")
    else:
        with st.spinner("Generating Responsible AI Readiness Plan..."):
            try:
                plan = generate_readiness_plan(use_case_input)

                st.markdown("## Responsible AI Implementation Plan")
                st.markdown(plan)

            except Exception as e:
                st.error("Something went wrong while generating the plan.")
                st.write(e)


# ------------------------------------------------------
# 10. Optional Policy Display
# ------------------------------------------------------

with st.expander("View Responsible AI Policy Used by This App"):
    st.markdown(responsible_ai_policy)