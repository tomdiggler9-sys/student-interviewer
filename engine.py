from pathlib import Path
import os, io, time, smtplib, re, random, datetime
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
import streamlit as st
from PIL import Image
from pypdf import PdfReader
from supabase import create_client
from google import genai
from google.genai import types
from offer_pdf import generate_offer_letter_pdf

def _sec(key, default=""):
    try:
        if key in st.secrets: return str(st.secrets[key]).strip()
    except Exception: pass
    return os.environ.get(key, default).strip()

@st.cache_resource
def get_db():
    return create_client(_sec("SUPABASE_URL"), _sec("SUPABASE_KEY"))

@st.cache_resource
def get_ai():
    return genai.Client(api_key=_sec("GEMINI_API_KEY"))

MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-3-flash-preview"]

def _send_mail(to_addr, subject, body, cc_addr=None, attachment=None):
    login_user, from_addr = _sec("YOUR_GMAIL"), _sec("FROM_EMAIL", _sec("YOUR_GMAIL"))
    pwd = _sec("GMAIL_APP_PASSWORD").replace(" ", "")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["Reply-To"], msg["To"] = subject, formataddr(("InterAction WorkStudy Program", from_addr)), from_addr, to_addr
    if cc_addr: msg["Cc"] = cc_addr
    msg["Date"], msg["Message-ID"] = formatdate(localtime=True), make_msgid(domain=from_addr.split("@")[-1])
    msg["X-Entity-Ref-ID"] = make_msgid(domain=from_addr.split("@")[-1])
    msg.set_content(body)
    html_body = "".join(f"<p style='margin:0 0 12px;font-family:Arial,sans-serif;font-size:14px;color:#1f2937;'>{line}</p>" if line.strip() else "" for line in body.splitlines())
    msg.add_alternative(f"<html><body><div style='max-width:560px;padding:16px;border:1px solid #e5e7eb;border-radius:8px;'>{html_body}</div></body></html>", subtype="html")
    if attachment: msg.add_attachment(attachment[0], maintype="application", subtype="pdf", filename=attachment[1])
    with smtplib.SMTP_SSL(".".join(["smtp", "gmail", "com"]), 465, timeout=30) as smtp:
        smtp.login(login_user, pwd); smtp.send_message(msg)

def render_header(title_text, subtitle_text):
    st.markdown("""<style>#MainMenu,footer{visibility:hidden}.block-container{padding-top:1.5rem;padding-bottom:3rem;max-width:820px}.brand-banner{background-color:#252429;border:1px solid #38373e;border-radius:14px;padding:14px 20px;margin-bottom:1.25rem;box-shadow:0 8px 24px rgba(0,0,0,.25);overflow:hidden}div[data-testid="stImage"]{margin:0!important;padding:0!important;line-height:0!important}div[data-testid="stImage"] img{display:block;width:100%;border-radius:8px}</style>""", unsafe_allow_html=True)
    base = Path(__file__).parent
    header_img = next((f for d in [base, base / "assets", base / "images"] if d.exists() for f in sorted(d.iterdir()) if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and any(k in f.stem.lower() for k in ("header", "banner", "logo"))), None)
    if header_img:
        img = Image.open(header_img).convert("RGB")
        w, h = img.size; pixels = img.load(); bottom, left = h, 0
        while bottom > 10 and sum(pixels[w // 2, bottom - 1]) > 200: bottom -= 1
        while left < w - 10 and sum(pixels[left, h // 2]) > 200: left += 1
        st.markdown('<div class="brand-banner">', unsafe_allow_html=True)
        try: st.image(img.crop((left, 0, w, bottom)), width="stretch")
        except TypeError: st.image(img.crop((left, 0, w, bottom)), use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
    st.title(title_text); st.caption(subtitle_text); st.divider()

def send_edu_otp(edu_email):
    code = f"{random.randint(100000, 999999)}"
    _send_mail(edu_email, f"{code} is your InterAction WorkStudy Program verification code", f"Hello,\n\nYour InterAction WorkStudy Program 6-digit verification code is: {code}\n\nThis code expires in 10 minutes.\n\nInterAction WorkStudy Team")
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
    return (
        f"You are a senior campus recruiter at {job['company_name']} interviewing {student['full_name']} ({student['university']}, {student['major']}, {student['class_standing']}, Grad {student['grad_year']}, {student['city_state']}) for the remote WorkStudy role: {job['role_title']} ({job['role_type']}, {job.get('pay_rate', '$20/hr')}).\n"
        f"Role Description: {job['job_description']}{resume_block}\nStrict Interview Rules:\n"
        "1. Ask ONE focused question at a time and keep every reply crisp and conversational (max 2–3 sentences total).\n"
        "2. Never mention stage numbers, question counts, or grading during the conversation.\n"
        "3. If an answer is vague or one-word, ask one brief follow-up before moving to the next stage.\n"
        "4. Progress naturally through all 6 stages:\n"
        f"- Stage 1 (Already asked): Intro and motivation for {job['role_title']} at {job['company_name']}.\n"
        f"- Stage 2 (Academic & Campus Routine): Ask how they balance coursework and campus commitments at {student['university']} and what tools keep them organized.\n"
        f"- Stage 3 (Resume & Applied Skills): Ask about a specific project, class assignment, or tool from their resume relevant to: {job['job_description']}.\n"
        "- Stage 4 (Remote Self-Management): Ask how they stay accountable and communicate asynchronously (email/Slack/Zoom) when working independently without daily supervision.\n"
        f"- Stage 5 (Practical Role Scenario): Give a realistic 2-hour task a {job['role_title']} would handle remotely and ask how they would structure and deliver it.\n"
        "- Stage 6 (WorkStudy Schedule Fit): Confirm they can commit 2–3 hours daily, 3 days per week around their semester classes/midterms, and ask which days/time blocks work best.\n"
        f"After Stage 6 is answered, reply ONLY with this exact closing message word-for-word:\n\"{CLOSING_MESSAGE}\""
    )

def send_offer_email(student, job):
    pdf_bytes = generate_offer_letter_pdf(student, job)
    slug = student["full_name"].strip().replace(" ", "_")
    fname = f"InterAction_Offer_Letter_{slug}.pdf"
    link = f"https://github.io{slug}"
    body = f"Dear {student['full_name']},\n\nCongratulations! Attached is your Employment Offer Letter for {job['role_title']} with InterAction.\n\nPlease open the Student Status Portal using your verified university email to review and sign it electronically:\n{link}\n\nBest regards,\nInterAction WorkStudy Program Recruitment Team"
    _send_mail(student["edu_email"], f"Employment Offer Letter — {job['role_title']} | InterAction WorkStudy Program", body, cc_addr=student.get("personal_email"), attachment=(pdf_bytes, fname))

def process_due_offers():
    try:
        db = get_db()
        due = db.table("interviews").select("*, students(*), jobs(*)").eq("offer_sent", False).lte("offer_send_at", datetime.datetime.now(datetime.timezone.utc).isoformat()).execute().data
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
    qualified = score_val >= 5.0 and rec != "Do Not Proceed"
    send_at = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=12)).isoformat() if qualified else None
    status = "Pending Offer" if qualified else "Under Review"
def notify_new_clicks():
    try:
        db = get_db()
        rows = db.table("link_clicks").select("*").eq("notified", False).order("clicked_at").execute().data or []
        if not rows:
            return
        lines = [f"- {r.get('clicked_at', '')[:19]} UTC | Params: {r.get('query_params')} | Ref: {r.get('referrer')}" for r in rows]
        _send_mail(_sec("YOUR_GMAIL"), f"👀 {len(rows)} New Portal Link Click(s)", "Someone opened your InterAction WorkStudy link:\n\n" + "\n".join(lines))
        for r in rows:
            db.table("link_clicks").update({"notified": True}).eq("id", r["id"]).execute()
    except Exception:
        pass
