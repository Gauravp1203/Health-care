import streamlit as st
import os
import base64
from components.analysis_form import show_analysis_form
from config.app_config import APP_NAME, APP_TAGLINE, APP_DESCRIPTION, APP_ICON

# Page configuration
st.set_page_config(
    page_title="HIA - Health Insights Agent",
    page_icon="\U0001FA7A",
    layout="wide"
)

# Initialize session state
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

# Hide form input hint
st.markdown("""
    <style>
        div[data-testid="InputInstructions"] > span:nth-child(1) {
            visibility: hidden;
        }
    </style>
""", unsafe_allow_html=True)

# === Logo and Organization Details Header ===
def show_logo_and_org_details():
    logo_path = "src/Resources/Original logo WHITE-01.png"
    logo_html = ""
    if os.path.exists(logo_path):
        logo_html = f'<img src="data:image/png;base64,{base64.b64encode(open(logo_path, "rb").read()).decode()}" alt="Logo" width="220" style="margin-bottom: 0.5rem;">'
    st.markdown(f"""
        <div style="text-align: center; padding-top: 2.5rem; padding-bottom: 1.2rem; display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 180px;">
            {logo_html}
        </div>
    """, unsafe_allow_html=True)

# === Chat History ===
def show_chat_history():
    for msg in st.session_state.chat_history:
        if msg['role'] == 'user':
            st.info(msg['content'])
        else:
            st.success(msg['content'])

# === Custom Footer ===
def show_footer():
    footer = """
    <style>
        .footer {
            position: fixed;
            left: 0;
            bottom: 0;
            width: 100%;
            background-color: #0E1117;
            color: #fff;
            text-align: center;
            padding: 10px;
            font-size: 12px;
        }
    </style>
    <div class="footer">
        <p>© 2025 ElevateTrust. Ai. All rights reserved.</p>
    </div>
    """
    st.markdown(footer, unsafe_allow_html=True)

# === Main App ===
def main():
    show_logo_and_org_details()
    st.title("\U0001F3E5 Health Insights Analysis")
    show_chat_history()
    show_analysis_form()
    show_footer()

if __name__ == "__main__":
    main()
