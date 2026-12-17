"""
COURSE: Ethics and Data Protection in Generative AI 
SECTION 1: Foundations of Generative AI and LLM Architecture 
MODULE 2: Prototyping the LLM Stack (Hands-on) 

DESCRIPTION:
This Hands-on POC demonstrates the core technical stack for enterprise AI. 
It establishes a development environment using Python, the OpenAI SDK, and LangChain 
to interact with GPT-4 via a Streamlit interface.
"""

import os
import streamlit as st
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser

# 1. Environment Setup [cite: 36]
# Ensure you have a .env file with OPENAI_API_KEY, LANGSMITH_API_KEY, and LANGCHAIN_PROJECT
load_dotenv()

# LangSmith Tracing Integration 
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_ENDPOINT"] = "https://api.smith.langchain.com"

# 2. Streamlit Interface Configuration 
st.set_page_config(page_title="GenAI Ethics POC: Basic Chatbot", page_icon="🤖")
st.title("LLM Stack Prototype")
st.markdown("""
This POC demonstrates a standard LLM call lifecycle using GPT-4, 
with LangSmith tracing enabled for transparency.
""")

# Initialize the Model 
# Using GPT-4 as specified in the curriculum
model = ChatOpenAI(model="gpt-4", temperature=0.7)
parser = StrOutputParser()

# 3. Chat Logic
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# User Input
if prompt := st.chat_input("Ask a question about AI Ethics..."):
    # Add user message to history
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 4. LLM Call Lifecycle 
    # The LangChain 'chain' allows LangSmith to inspect the full input/output flow
    chain = model | parser
    
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        full_response = ""
        
        # Simple call to the model
        # LangSmith will automatically capture this run under the configured project
        response = chain.invoke([
            SystemMessage(content="You are a helpful assistant specialized in AI Ethics and Data Protection."),
            HumanMessage(content=prompt)
        ])
        
        full_response = response
        message_placeholder.markdown(full_response)
    
    # Add assistant response to history
    st.session_state.messages.append({"role": "assistant", "content": full_response})

# Sidebar info for the learner
st.sidebar.header("Technical Stack")
st.sidebar.info("""
- **Language**: Python
- **LLM**: GPT-4 (OpenAI SDK)
- **Framework**: LangChain
- **Observability**: LangSmith
- **UI**: Streamlit
""")