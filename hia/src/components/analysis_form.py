import streamlit as st
from services.ai_service import generate_analysis
from config.prompts import SPECIALIST_PROMPTS
from utils.pdf_extractor import extract_text_from_pdf
from config.sample_data import SAMPLE_REPORT
from config.app_config import MAX_UPLOAD_SIZE_MB
import re
import io
from fpdf import FPDF
from datetime import datetime

def clean_diagnosis_content(content):
    """
    Clean and reformat AI diagnosis content by removing markdown symbols
    and ensuring consistent, professional formatting.
    """
    if not content:
        return content
    
    # Remove markdown symbols and clean up formatting
    cleaned = content
    
    # Remove markdown headers (###, ##, #)
    cleaned = re.sub(r'^#{1,3}\s*', '', cleaned, flags=re.MULTILINE)
    
    # Remove bold markers (**text**)
    cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', cleaned)
    
    # Remove blockquotes (>)
    cleaned = re.sub(r'^>\s*', '', cleaned, flags=re.MULTILINE)
    
    # Remove excessive colons and dashes
    cleaned = re.sub(r':{2,}', ':', cleaned)
    cleaned = re.sub(r'-{2,}', '-', cleaned)
    
    # Clean up bullet points - standardize to single dash
    cleaned = re.sub(r'^\s*[-•*]\s*', '- ', cleaned, flags=re.MULTILINE)
    
    # Remove AI model references
    cleaned = re.sub(r'\*Analysis generated using.*?\*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'generated using.*?model', '', cleaned, flags=re.IGNORECASE)
    # Remove bullet points that mention model usage
    cleaned = re.sub(r'^-\s*Analysis generated using.*$', '', cleaned, flags=re.IGNORECASE | re.MULTILINE)
    
    # Remove redundant copyright notices (keep only one at the end)
    copyright_patterns = [
        r'©\s*2025.*?Health.*?Insights.*?Agent.*?AI-generated.*?report.*?Not.*?substitute.*?medical.*?advice.*?',
        r'©\s*2025.*?ElevateTrust.*?Ai.*?All.*?rights.*?reserved.*?'
    ]
    for pattern in copyright_patterns:
        cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE | re.DOTALL)
    
    # Clean up excessive whitespace
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    cleaned = re.sub(r' +', ' ', cleaned)
    
    # Ensure proper section spacing
    sections = ['Patient Information', 'AI Diagnosis Summary', 'AI Generated Diagnosis', 'Potential Health Risks', 
                'Recommendations', 'Urgency of Medical Consultation', 'Supporting Evidence', 'Disclaimer']
    
    for section in sections:
        # Find section headers and ensure proper formatting
        pattern = rf'({section}[:\s]*)'
        replacement = f'\n{section}\n'
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
    
    # Remove any remaining markdown artifacts
    cleaned = re.sub(r'\[([^\]]+)\]', r'\1', cleaned)  # Remove square brackets but keep content
    
    # Format for better readability
    cleaned = format_diagnosis_for_display(cleaned)
    
    # Final cleanup of leading/trailing whitespace
    cleaned = cleaned.strip()
    
    return cleaned

def format_diagnosis_for_display(content):
    """
    Format the cleaned diagnosis content for better display readability.
    """
    if not content:
        return content
    
    # Split into lines and process each line
    lines = content.split('\n')
    formatted_lines = []
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # Check if this is a section header
        section_headers = ['Disclaimer', 'AI Generated Diagnosis', 'AI Diagnosis Summary', 'Potential Health Risks', 
                          'Recommendations', 'Urgency of Medical Consultation', 'Supporting Evidence', 'Patient Information']
        
        is_header = any(header.lower() in line.lower() for header in section_headers)
        
        if is_header:
            # Add extra spacing before headers
            if formatted_lines and formatted_lines[-1] != '':
                formatted_lines.append('')
            formatted_lines.append(line)
            formatted_lines.append('')
        elif line.startswith('- '):
            # Bullet points - ensure proper indentation
            formatted_lines.append('  ' + line)
        else:
            # Regular text
            formatted_lines.append(line)
    
    return '\n'.join(formatted_lines)

def parse_diagnosis_to_structure(text):
    """
    Parse the cleaned diagnosis text into a structured format:
    [
        {"section": str, "content": [str|{"bullets": [str]}]}
    ]
    """
    import re
    sections = [
        'Disclaimer', 'AI Diagnosis Summary', 'AI Generated Diagnosis', 'Potential Health Risks',
        'Recommendations', 'Urgency of Medical Consultation', 'Supporting Evidence', 'Patient Information'
    ]
    # Build regex for section headers
    section_regex = re.compile(rf"^({'|'.join([re.escape(s) for s in sections])})$", re.MULTILINE | re.IGNORECASE)
    # Split into sections
    parts = section_regex.split(text)
    structure = []
    i = 1
    while i < len(parts):
        section = parts[i].strip()
        content = parts[i+1].strip() if (i+1) < len(parts) else ''
        # Split content into lines and group bullets
        lines = content.split('\n')
        grouped = []
        bullets = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if line.startswith('- '):
                bullets.append(line[2:].strip())
            else:
                if bullets:
                    grouped.append({"bullets": bullets})
                    bullets = []
                grouped.append(line)
        if bullets:
            grouped.append({"bullets": bullets})
        structure.append({"section": section, "content": grouped})
        i += 2
    return structure

class ModernPDF(FPDF):
    def header(self):
        self.set_fill_color(30, 61, 89)  # Dark blue
        self.rect(0, 0, 210, 25, 'F')
        self.set_font("Arial", 'B', 18)
        self.set_text_color(255, 255, 255)
        self.cell(0, 15, "Health Insights Analysis Report", ln=1, align='C')
        self.ln(10)

    def section_header(self, title):
        self.set_fill_color(230, 240, 255)
        self.set_text_color(30, 61, 89)
        self.set_font("Arial", 'B', 14)
        self.cell(0, 10, title, ln=1, fill=True)
        self.ln(2)

    def add_patient_info(self, name, age, gender, report_date):
        self.set_font("Arial", '', 12)
        self.set_text_color(0, 0, 0)
        self.cell(0, 8, f"Name: {name}", ln=1)
        self.cell(0, 8, f"Age: {age}", ln=1)
        self.cell(0, 8, f"Gender: {gender}", ln=1)
        self.cell(0, 8, f"Report Date: {report_date}", ln=1)
        self.ln(5)

    def bullet_points(self, points):
        self.set_font("Arial", '', 12)
        left_margin = self.l_margin + 5  # small indent
        bullet_width = 5
        effective_width = self.w - self.r_margin - left_margin
        for point in points:
            self.set_x(left_margin)
            self.multi_cell(effective_width, 8, f"- {point}", align='L')
        self.ln(2)

    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", 'I', 9)
        self.set_text_color(120, 120, 120)
        self.cell(0, 10, "© 2025 ElevateTrust.Ai | AI-generated report. Not a substitute for medical advice.", 0, 0, 'C')

def extract_patient_details(text):
    """
    Extract patient details from medical report text with improved accuracy.
    """
    details = {}
    
    # Enhanced patterns for better extraction
    patterns = {
        'name': [
            r'(?:Name|Patient Name|Patient)\s*[:\-]?\s*([A-Za-z\s\.]+?)(?:\n|$|\s+Age|\s+Gender|\s+Sex)',
            r'(?:Patient|Name)\s*:\s*([A-Za-z\s\.]+?)(?:\n|$|\s+Age|\s+Gender|\s+Sex)',
            r'^([A-Za-z\s\.]+?)(?:\n|$|\s+Age|\s+Gender|\s+Sex)'
        ],
        'age': [
            r'(?:Age|Patient Age)\s*[:\-]?\s*(\d{1,3})\s*(?:years?|yrs?|Y)?',
            r'(\d{1,3})\s*(?:years?|yrs?|Y)\s*old',
            r'(?:Age|Patient Age)\s*[:\-]?\s*(\d{1,3})',
            r'(\d{1,3})\s*(?:years?|yrs?|Y)',
            r'(?:Age|Patient Age)\s*[:\-]?\s*(\d{1,3})'
        ],
        'gender': [
            r'(?:Gender|Sex|Patient Gender)\s*[:\-]?\s*(Male|Female|Other|M|F)',
            r'(Male|Female|Other|M|F)\s*(?:years?|yrs?|Y)?\s*old',
            r'(?:Gender|Sex)\s*[:\-]?\s*(Male|Female|Other|M|F)'
        ],
        'date': [
            r'(?:Date|Report Date|Test Date)\s*[:\-]?\s*([\d\-/]+)',
            r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
            r'(\d{4}[/-]\d{1,2}[/-]\d{1,2})'
        ]
    }
    
    # Try each pattern for each field
    for field, pattern_list in patterns.items():
        for pattern in pattern_list:
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
            if match:
                value = match.group(1).strip()
                if field == 'gender' and value in ['M', 'F']:
                    value = 'Male' if value == 'M' else 'Female'
                details[field] = value
                break  # Use first match found
    
    return details

def show_analysis_form():
    if 'report_source' not in st.session_state:
        st.session_state.report_source = "Upload PDF"
    if 'extracted_details' not in st.session_state:
        st.session_state.extracted_details = {}
    if 'ai_diagnosis' not in st.session_state:
        st.session_state.ai_diagnosis = None
    if 'last_patient_details' not in st.session_state:
        st.session_state.last_patient_details = {}

    report_source = st.radio(
        "Choose report source",
        ["Upload PDF"],
        index=0,
        horizontal=True,
        key='report_source'
    )

    pdf_contents = get_report_contents(report_source)

    if pdf_contents:
        # Extract patient details from PDF
        details = extract_patient_details(pdf_contents)
        st.session_state.extracted_details = details
        render_patient_form(pdf_contents, details)

def get_report_contents(report_source):
    if report_source == "Upload PDF":
        uploaded_file = st.file_uploader(
            f"Upload blood report PDF (Max {MAX_UPLOAD_SIZE_MB}MB)", 
            type=['pdf'],
            help=f"Maximum file size: {MAX_UPLOAD_SIZE_MB}MB. Only PDF files containing medical reports are supported"
        )
        if uploaded_file:
            file_size_mb = uploaded_file.size / (1024 * 1024)
            if file_size_mb > MAX_UPLOAD_SIZE_MB:
                st.error(f"File size ({file_size_mb:.1f}MB) exceeds the {MAX_UPLOAD_SIZE_MB}MB limit.")
                return None
            if uploaded_file.type != 'application/pdf':
                st.error("Please upload a valid PDF file.")
                return None
            pdf_contents = extract_text_from_pdf(uploaded_file)
            if isinstance(pdf_contents, str) and (
                pdf_contents.startswith(("File size exceeds", "Invalid file type", "Error validating")) or
                pdf_contents.startswith("The uploaded file") or
                "error" in pdf_contents.lower()
            ):
                st.error(pdf_contents)
                return None
            with st.expander("View Extracted Report"):
                st.text(pdf_contents)
            return pdf_contents
    return None

def render_patient_form(pdf_contents, extracted_details):
    with st.form("analysis_form"):
        patient_name = st.text_input("Patient Name", value=extracted_details.get('name', ''))
        col1, col2 = st.columns(2)
        with col1:
            # Ensure age is int or blank
            try:
                age_val = int(extracted_details.get('age', '')) if extracted_details.get('age') else ''
            except Exception:
                age_val = ''
            age = st.number_input("Age", min_value=0, max_value=120, value=age_val if age_val != '' else 0)
        with col2:
            gender = st.selectbox("Gender", ["Male", "Female", "Other"],
                index=["Male", "Female", "Other"].index(extracted_details.get('gender', 'Male')) if extracted_details.get('gender') in ["Male", "Female", "Other"] else 0)
        report_date = st.text_input("Report Date", value=extracted_details.get('date', datetime.today().strftime('%Y-%m-%d')))
        submitted = st.form_submit_button("Analyze Report")
        if submitted:
            handle_form_submission(patient_name, age, gender, report_date, pdf_contents)
    # Show AI diagnosis summary if available, after form and only after submission
    if st.session_state.get('ai_diagnosis'):
        st.markdown(
            f"""
            <div style='background: #e6f9ec; border-left: 6px solid #34a853; padding: 1.2em 1.5em; margin-top: 1.2em; border-radius: 8px; color: #185c37; font-size: 1.1em; font-family: \"Source Sans Pro\", sans-serif;'>
                <b>AI Diagnosis Summary:</b><br/>{st.session_state.ai_diagnosis}
            </div>
            """,
            unsafe_allow_html=True
        )
        # Download PDF button
        if st.button("Download Diagnosis Report as PDF", key="download_pdf_btn"):
            pdf_bytes = generate_diagnosis_pdf(
                st.session_state.last_patient_details,
                st.session_state.ai_diagnosis
            )
            st.download_button(
                label="Click here to download your Diagnosis Report",
                data=pdf_bytes,
                file_name="Diagnosis_Report.pdf",
                mime="application/pdf"
            )

def handle_form_submission(patient_name, age, gender, report_date, pdf_contents):
    if not all([patient_name, age, gender, report_date]):
        st.error("Please fill in all fields")
        return
    can_analyze, error_msg = generate_analysis(None, None, check_only=True)
    if not can_analyze:
        st.error(error_msg)
        st.stop()
        return
    with st.spinner("Analyzing report..."):
        result = generate_analysis({
            "patient_name": patient_name,
            "age": age,
            "gender": gender,
            "report_date": report_date,
            "report": pdf_contents
        }, SPECIALIST_PROMPTS["comprehensive_analyst"])
        if result["success"]:
            content = result["content"]
            if "model_used" in result:
                model_info = f"\n\n*Analysis generated using {result['model_used']}*"
                content += model_info
            # Clean the diagnosis content before storing
            cleaned_content = clean_diagnosis_content(content)
            st.session_state.ai_diagnosis = cleaned_content
            st.session_state.last_patient_details = {
                "name": patient_name,
                "age": age,
                "gender": gender,
                "report_date": report_date
            }
            st.rerun()
        else:
            st.error(result["error"])
            st.stop()

def generate_diagnosis_pdf(patient_details, ai_diagnosis):
    pdf = ModernPDF()
    pdf.add_page()

    # Patient Info Section: Only use actual extracted details, leave blank if missing
    pdf.section_header("Patient Information")
    pdf.add_patient_info(
        patient_details.get('name', '') or '',
        str(patient_details.get('age', '')) if patient_details.get('age', '') not in [None, ''] else '',
        patient_details.get('gender', '') or '',
        patient_details.get('report_date', '') or ''
    )

    # Parse the diagnosis into structured sections
    structure = parse_diagnosis_to_structure(ai_diagnosis)
    rendered_sections = set()
    for section in structure:
        section_name = section["section"]
        # Skip already rendered or duplicate sections
        if section_name in ["Patient Information", "AI Generated Diagnosis"] or section_name in rendered_sections:
            continue
        # Only allow Recommendations section once
        if section_name == "Recommendations" and "Recommendations" in rendered_sections:
            continue
        rendered_sections.add(section_name)
        pdf.section_header(section_name)
        if section_name == "Recommendations":
            # Deduplicate recommendations (bullets and lines)
            unique_recommendations = set()
            deduped_bullets = []
            deduped_lines = []
            for item in section["content"]:
                if isinstance(item, dict) and "bullets" in item:
                    for rec in item["bullets"]:
                        rec_clean = rec.strip()
                        if rec_clean and rec_clean not in unique_recommendations:
                            unique_recommendations.add(rec_clean)
                            deduped_bullets.append(rec_clean)
                elif isinstance(item, str):
                    rec_clean = item.strip()
                    if rec_clean and rec_clean not in unique_recommendations:
                        unique_recommendations.add(rec_clean)
                        deduped_lines.append(rec_clean)
            if deduped_bullets:
                pdf.bullet_points(deduped_bullets)
            for line in deduped_lines:
                pdf.set_font("Arial", '', 12)
                pdf.set_text_color(0, 0, 0)
                pdf.multi_cell(0, 8, line)
                pdf.ln(1)
        else:
            for item in section["content"]:
                if isinstance(item, dict) and "bullets" in item:
                    # Only show non-empty, clean bullets
                    clean_bullets = [b.strip() for b in item["bullets"] if b.strip()]
                    if clean_bullets:
                        pdf.bullet_points(clean_bullets)
                elif isinstance(item, str):
                    line = item.strip()
                    if line:
                        pdf.set_font("Arial", '', 12)
                        pdf.set_text_color(0, 0, 0)
                        pdf.multi_cell(0, 8, line)
                        pdf.ln(1)

    # Add some space before footer
    pdf.ln(10)

    pdf_output = pdf.output(dest='S')
    if isinstance(pdf_output, str):
        pdf_bytes = pdf_output.encode('latin1')
    else:
        pdf_bytes = pdf_output
    return io.BytesIO(pdf_bytes)
