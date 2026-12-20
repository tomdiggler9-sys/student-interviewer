from pathlib import Path
import io, time, smtplib, re, random, datetime
from email.message import EmailMessage
import streamlit as st
from PIL import Image
from pypdf import PdfReader
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from supabase import create_client
from google import genai
from google.genai import types

@st.cache_resource
def get_db():
    return create_client(st.secrets["SUPABASE_URL"].strip(), st.secrets["SUPABASE_KEY"].strip())

@st.cache_resource
def get_ai():
    return genai.Client(api_key=st.secrets["GEMINI_API_KEY"].strip())

MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-3-flash-preview"]

def render_header(title_text, subtitle_text):
    st.markdown("""<style>#MainMenu,footer{visibility:hidden}.block-container{padding-top:1.5rem;padding-bottom:3rem;max-width:820px}.brand-banner{background-color:#252429;border:1px solid #38373e;border-radius:14px;padding:14px 20px;margin-bottom:1.25rem;box-shadow:0 8px 24px rgba(0,0,0,.25);overflow:hidden}div[data-testid="stImage"]{margin:0!important;padding:0!important;line-height:0!important}div[data-testid="stImage"] img{display:block;width:100%;border-radius:8px}</style>""", unsafe_allow_html=True)
    base = Path(__file__).parent
    header_img = next((f for d in [base, base / "assets", base / "images"] if d.exists() for f in sorted(d.iterdir()) if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and any(k in f.stem.lower() for k in ("header", "banner", "logo"))), None)
    if header_img:
        img = Image.open(header_img).convert("RGB")
        w, h = img.size; pixels = img.load(); bottom, left = h, 0
        while bottom > 10 and sum(pixels[w // 2, bottom - 1]) > 200: bottom -= 1
        while left < w - 10 and sum(pixels[left, h // 2]) > 200: left += 1
        img = img.crop((left, 0, w, bottom))
        st.markdown('<div class="brand-banner">', unsafe_allow_html=True)
        try: st.image(img, width="stretch")
        except TypeError: st.image(img, use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
    st.title(title_text); st.caption(subtitle_text); st.divider()

def send_edu_otp(edu_email):
    code = f"{random.randint(100000, 999999)}"
    sender, pwd = st.secrets["YOUR_GMAIL"].strip(), st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = f"{code} is your InterAction WorkStudy Program verification code", sender, edu_email
    msg.set_content(f"Your InterAction WorkStudy Program 6-digit verification code is: {code}\n\nEnter this code on the portal to verify your .edu email address.")
    with smtplib.SMTP_SSL(".".join(["smtp", "gmail", "com"]), 465, timeout=30) as smtp:
        smtp.login(sender, pwd); smtp.send_message(msg)
    return code

def upload_and_parse_resume(uploaded_file, edu_email):
    file_bytes = uploaded_file.getvalue()
    resume_text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(file_bytes)).pages).strip()[:4000]
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", edu_email.lower()) + ".pdf"
    db = get_db()
    db.storage.from_("resumes").upload(safe_name, file_bytes, {"content-type": "application/pdf", "upsert": "true"})
    return db.storage.from_("resumes").get_public_url(safe_name), resume_text

def ask_gemini(prompt_text, system_instruction=None):
    client = get_ai()
    config = types.GenerateContentConfig(system_instruction=system_instruction) if system_instruction else None
    last_err = None
    for model_name in MODELS:
        for _ in range(2):
            try: return client.models.generate_content(model=model_name, contents=prompt_text, config=config).text.strip()
            except Exception as e: last_err = e; time.sleep(1.5)
    raise last_err

CLOSING_MESSAGE = "Thank you for completing your interview with the InterAction WorkStudy Program. Our recruitment team will carefully review your responses to evaluate your qualifications and suitability for the role, and we will reach out to you directly via the phone number or email address you provided. We appreciate your time and interest in joining our team."

def build_system_prompt(student, job, resume_text=""):
    resume_block = f"\nCandidate Resume Excerpt:\n{resume_text}\n" if resume_text else ""
    return f"You are a senior campus recruiter interviewing a US college student for {job['role_title']} at {job['company_name']} ({job['location']}, {job['role_type']}).\nRole Description: {job['job_description']}\nCandidate: {student['full_name']} | {student['university']} | Major: {student['major']} | Standing: {student['class_standing']} (Grad: {student['grad_year']}) | Location: {student['city_state']}.{resume_block}\nRules:\n1. Ask ONE question at a time and wait for the candidate's reply.\n2. Do NOT mention question numbers or how many questions remain.\n3. Keep responses concise, warm, and professional—never grade or give away answers during the interview.\n4. If an answer is vague, ask one brief follow-up before moving on.\n5. Cover all 6 stages below before concluding:\n- Stage 1 (Already asked): Introduction and why they want {job['role_title']} at {job['company_name']}.\n- Stage 2 (Background & Campus Life): Ask about their personal background, campus involvement/routines at {student['university']}, and strengths outside coursework.\n- Stage 3 (Relevant Skills & Resume): Ask about specific projects, tools, or internships from their resume/background relevant to: {job['job_description']}.\n- Stage 4 (Behavioral/Teamwork): Handling a tight deadline, competing priorities, or team conflict.\n- Stage 5 (Role Scenario): A realistic day-to-day problem a {job['role_title']} faces and how they would solve it.\n- Stage 6 (Availability & Goals): Weekly hours/start-date availability and goals for the role.\nAfter Stage 6 is answered, end by replying with this exact message word-for-word:\n\"{CLOSING_MESSAGE}\""

def generate_offer_letter_pdf(student, job, signed_name="", signed_date=""):
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=letter); w, h = letter
    p = c.beginPath(); p.moveTo(0, h); p.lineTo(w, h); p.lineTo(w, h - 75); p.lineTo(0, h - 105); p.close()
    c.setFillColor(colors.HexColor("#9bc58d")); c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#a61c3c")); c.setFont("Helvetica-Bold", 22); c.drawString(45, h - 48, "InterAction")
    c.setFillColor(colors.black); c.setFont("Helvetica", 9); c.drawString(45, h - 72, "1400 16th Street NW, Suite 210, Washington, D.C. 20036 | www.interaction.org")
    y = h - 132; c.setFont("Helvetica", 10); c.drawString(45, y, datetime.date.today().strftime("%B %d, %Y")); y -= 24
    c.setFont("Helvetica-Bold", 14); c.drawCentredString(w / 2, y, "Employment Offer Letter"); y -= 22
    c.setFont("Helvetica-Bold", 10); c.drawString(45, y, f"Dear {student['full_name']},"); y -= 18
    desc_clean = job["job_description"].replace("\n", " ")[:92]
    lines = [
        f"On behalf of InterAction, we are pleased to formally offer you the position of {job['role_title']},",
        "reporting directly to Dr. Luciano Sacco, Resource Development Manager, pursuant to our approved",
        "WorkStudy program agreement. We were impressed by your qualifications and interview performance,",
        "and we are confident your contributions will be a valuable addition to our organization.",
        "This offer is contingent upon satisfactory completion of standard pre-employment verification.", "",
        "Position Details:", f"  • Position Title: {job['role_title']} ({job['role_type']})",
        "  • Work Arrangement & Schedule: Part-Time, Remote/Virtual (2–3 hours daily, 3 days per week)",
        "  • Compensation: $20–$30 per hour (commensurate with task complexity and performance bonuses)", "",
        "Position Overview & Core Responsibilities:", f"  • {desc_clean}",
        "  • Drafting, organizing, and managing professional email and written correspondence",
        "  • Supporting financial documentation, research, and operational record-keeping under supervision",
        "  • Maintaining strict confidentiality and data security across all assigned tasks", "",
        "Equipment, Compensation Disbursement & Compliance:",
        "You are required to maintain reliable access to a laptop or desktop computer and a reachable phone.",
        "Compensation and approved task-related funds are disbursed via secure Electronic Check (E-Check)",
        "with mobile deposit instructions. Acceptance requires adherence to all confidentiality, information",
        "security, and workplace conduct standards.", "",
        "Acknowledgment & Acceptance:",
        "By signing below, I acknowledge and accept the terms and conditions of this offer and commit to",
        "performing the duties of this role with integrity and professionalism.", "",
        f"Employee Signature: {signed_name or '___________________________'}      Date: {signed_date or '___________________'}",
    ]
    c.setFont("Helvetica", 9.5)
    for line in lines: c.drawString(45, y, line); y -= 14.5
    c.showPage(); c.save()
    return buf.getvalue()

def send_offer_email(student, job):
    pdf_bytes = generate_offer_letter_pdf(student, job)
    sender, pwd = st.secrets["YOUR_GMAIL"].strip(), st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = f"Official Employment Offer Letter — {job['role_title']} | InterAction WorkStudy Program", sender, student["edu_email"]
    if student.get("personal_email"): msg["Cc"] = student["personal_email"]
    msg.set_content(f"Dear {student['full_name']},\n\nCongratulations! Attached is your official Employment Offer Letter for {job['role_title']}.\n\nPlease log into the Student Status Portal using your .edu email to sign it electronically.\n\nWarm regards,\nInterAction WorkStudy Program Recruitment Team")
