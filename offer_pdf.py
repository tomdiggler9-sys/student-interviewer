from pathlib import Path
import io, time, smtplib, re, random, datetime
from email.message import EmailMessage
import streamlit as st
from PIL import Image
from pypdf import PdfReader
from supabase import create_client
from google import genai
from google.genai import types
from offer_pdf import generate_offer_letter_pdf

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

def send_offer_email(student, job):
    pdf_bytes = generate_offer_letter_pdf(student, job)
    sender, pwd = st.secrets["YOUR_GMAIL"].strip(), st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = f"Official Employment Offer Letter — {job['role_title']} | InterAction WorkStudy Program", sender, student["edu_email"]
    if student.get("personal_email"): msg["Cc"] = student["personal_email"]
    msg.set_content(f"Dear {student['full_name']},\n\nCongratulations! Attached is your official Employment Offer Letter for {job['role_title']}.\n\nPlease log into the Student Status Portal using your .edu email to sign it electronically.\n\nWarm regards,\nInterAction WorkStudy Program Recruitment Team")
    msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=f"InterAction_Offer_Letter_{student['full_name'].replace(' ', '_')}.pdf")
    with smtplib.SMTP_SSL(".".join(["smtp", "gmail", "com"]), 465, timeout=30) as smtp:
        smtp.login(sender, pwd); smtp.send_message(msg)

def process_due_offers():
    try:
        db = get_db()
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        due = db.table("interviews").select("*, students(*), jobs(*)").eq("offer_sent", False).lte("offer_send_at", now_iso).execute().data
        for row in due:
            if row.get("students") and row.get("jobs"):
                send_offer_email(row["students"], row["jobs"])
                db.table("interviews").update({"offer_sent": True, "employment_status": "Offer Extended"}).eq("id", row["id"]).execute()
    except Exception: pass

def score_and_save_interview(student, job, messages):
    transcript_txt = "\n".join(f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}" for m in messages)
    eval_prompt = f"Evaluate this US student candidate for {job['role_title']} at {job['company_name']}.\nFormat strictly as:\nOverall Score: X / 10\nHiring Recommendation: Strong Hire OR Consider OR Do Not Proceed\nCommunication & Clarity: X / 10\nRole & Technical Fit: X / 10\nTop Strengths:\n- bullet 1\n- bullet 2\nAreas of Concern:\n- bullet 1\n- bullet 2\n\nTranscript:\n{transcript_txt}"
    try: evaluation = ask_gemini(eval_prompt)
    except Exception: evaluation = "Overall Score: 0 / 10\nHiring Recommendation: Consider\nAI evaluation temporarily unavailable."
    score_match = re.search(r"Overall Score:\s*(\d+(?:\.\d+)?)", evaluation)
    score_val = float(score_match.group(1)) if score_match else 0.0
    rec = "Strong Hire" if "Strong Hire" in evaluation else ("Do Not Proceed" if "Do Not Proceed" in evaluation else "Consider")
    send_at = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=12)).isoformat()
    db = get_db()
    db.table("interviews").insert({"job_id": job["id"], "student_id": student["id"], "overall_score": score_val, "recommendation": rec, "ai_evaluation": evaluation, "transcript": messages, "offer_send_at": send_at, "offer_sent": False}).execute()
    try:
        sender, pwd = st.secrets["YOUR_GMAIL"].strip(), st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = f"[{rec} | {score_val}/10] {job['role_title']} - {student['full_name']} ({student['university']})", sender, sender
        msg.set_content(f"Candidate: {student['full_name']} ({student['edu_email']})\nUniversity: {student['university']} | {student['major']} ({student['class_standing']}, {student['grad_year']})\nWork Auth: {student['work_authorization']}\nResume PDF: {student.get('resume_url') or 'Not uploaded'}\nRole: {job['role_title']} @ {job['company_name']}\nOffer Letter Scheduled: +12 mins\n\n{evaluation}\n\nTRANSCRIPT:\n{transcript_txt}")
        with smtplib.SMTP_SSL(".".join(["smtp", "gmail", "com"]), 465, timeout=30) as smtp:
            smtp.login(sender, pwd); smtp.send_message(msg)
    except Exception: pass
