from pathlib import Path
import datetime, time, smtplib
from email.message import EmailMessage
import streamlit as st
from PIL import Image, ImageChops
from google import genai
from google.genai import types

st.set_page_config(page_title="Interaction | Candidate Interview Portal", page_icon="💼", layout="centered", initial_sidebar_state="collapsed")
st.markdown("""<style>
#MainMenu, footer {visibility: hidden;}
.block-container {padding-top: 1.5rem; padding-bottom: 3rem; max-width: 760px;}
div[data-testid="stImage"] {margin-bottom: 0 !important; padding-bottom: 0 !important; line-height: 0 !important;}
div[data-testid="stImage"] img {display: block; margin: 0 auto; border-radius: 10px;}
</style>""", unsafe_allow_html=True)

def load_trimmed_header(image_path):
    img = Image.open(image_path).convert("RGBA")
    bbox = ImageChops.difference(img, Image.new("RGBA", img.size, (255, 255, 255, 255))).getbbox()
    return img.crop((0, 0, img.width, bbox[3])) if bbox else img

BASE_DIR = Path(__file__).parent
header_image = next((f for d in [BASE_DIR, BASE_DIR / "assets", BASE_DIR / "images"] if d.exists() for f in sorted(d.iterdir()) if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"} and any(k in f.stem.lower() for k in ("header", "banner", "logo"))), None)
if header_image:
    cleaned_img = load_trimmed_header(header_image)
    try: st.image(cleaned_img, width="stretch")
    except TypeError: st.image(cleaned_img, use_container_width=True)

st.title("Interaction Job Interview")
st.caption("Official Student & Graduate Recruitment Portal")
st.divider()

GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"].strip()
YOUR_GMAIL = st.secrets["YOUR_GMAIL"].strip()
GMAIL_APP_PASSWORD = st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()
client = genai.Client(api_key=GEMINI_API_KEY)
MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-3-flash-preview"]

def ask_gemini(prompt_text, system_instruction=None):
    last_err = None
    config = types.GenerateContentConfig(system_instruction=system_instruction) if system_instruction else None
    for model_name in MODELS:
        for _ in range(2):
            try:
                return client.models.generate_content(model=model_name, contents=prompt_text, config=config).text.strip()
            except Exception as e:
                last_err = e
                time.sleep(1.5)
    raise last_err

CLOSING_MESSAGE = "Thank you for completing your interview with Interaction. Our recruitment team will carefully review your responses to evaluate your qualifications and suitability for the role, and we will reach out to you directly via the phone number or email address you provided. We appreciate your time and interest in joining our team."

def get_system_prompt(a):
    return (
        f"You are a professional hiring manager at Interaction interviewing a student applicant for: {a['position']}.\n"
        f"Applicant Info: Name={a['full_name']}, Major={a['major']}, Year={a['year_of_study']}, Location={a['address']}.\n"
        "Rules:\n1. Ask ONE question at a time and wait for the candidate's reply.\n"
        "2. Do NOT mention question numbers or how many questions remain.\n"
        "3. Keep responses concise, polite, and realistic—never give away answers or grade them during the interview.\n"
        "4. If an answer is too short or vague, ask one brief follow-up before moving on.\n"
        "5. Cover all 6 stages below before concluding:\n"
        f"- Stage 1 (Already asked): Introduction and why they want the {a['position']} role.\n"
        f"- Stage 2 (Personal Background & Lifestyle): Ask about their personal background, their current living situation/commute from {a['address']}, how they manage their daily routine alongside school, and a few personal interests or strengths outside academics.\n"
        f"- Stage 3 (Role Skills & Experience): Relevant skill, software/tool, or past experience for a {a['position']}.\n"
        "- Stage 4 (Problem-Solving & Teamwork): How they handled a difficult challenge, tight deadline, or teamwork conflict.\n"
        f"- Stage 5 (Practical Scenario): A realistic day-to-day scenario a {a['position']} faces and how they would solve it.\n"
        "- Stage 6 (Availability & 90-Day Goals): Weekly availability alongside studies, preferred work style, and goals for their first 90 days.\n"
        f'After Stage 6 is answered, do NOT show scores. End by replying with this exact message word-for-word:\n"{CLOSING_MESSAGE}"'
    )

def generate_private_score(a, messages):
    transcript = "\n".join(f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}" for m in messages)
    eval_prompt = f"Review this interview for {a['position']} and provide a structured private hiring evaluation:\n- Overall Score: X / 10\n- Communication & Clarity: X / 10\n- Personal Reliability & Background Fit: X / 10\n- Role Fit & Problem Solving ({a['position']}): X / 10\n- Top Strengths (2 bullets)\n- Areas of Concern / Improvement (2 bullets)\n- Hiring Recommendation: (Strong Hire / Consider / Do Not Proceed)\n\nTranscript:\n{transcript}"
    try: return ask_gemini(eval_prompt)
    except Exception: return "AI evaluation unavailable due to temporary server traffic—full transcript attached below."

def send_transcript_email(a, messages, evaluation):
    header = "\n".join(["APPLICANT APPLICATION DETAILS", "=" * 45, f"Full Name: {a['full_name']} | Gender: {a['gender']} | DOB: {a['dob']}", f"Position: {a['position']}", f"Major: {a['major']} | Year: {a['year_of_study']}", f"Address: {a['address']}", f"School Email: {a['school_email']} | Personal Email: {a['personal_email']}", f"Contact Number: {a['contact_number']}", "", "=" * 45, "PRIVATE AI EVALUATION", "=" * 45, evaluation, "", "=" * 45, "FULL INTERVIEW TRANSCRIPT", "=" * 45, ""])
    chat_body = "\n".join(f"{'Interviewer (AI)' if m['role'] == 'assistant' else a['full_name']}:\n{m['content']}\n" for m in messages)
    msg = EmailMessage()
    msg["Subject"] = f"Interview Completed ({a['position']}): {a['full_name']}"
    msg["From"] = YOUR_GMAIL
    msg["To"] = YOUR_GMAIL
    msg.set_content(f"{header}\n{chat_body}")
    with smtplib.SMTP_SSL(".".join(["smtp", "gmail", "com"]), 465, timeout=30) as smtp:
        smtp.login(YOUR_GMAIL, GMAIL_APP_PASSWORD)
        smtp.send_message(msg)

if "started" not in st.session_state:
    st.session_state.started = False

if not st.session_state.started:
    st.subheader("Applicant Registration")
    st.write("Please complete all required fields (*) below to begin your structured interview.")
    with st.container(border=True):
        full_name = st.text_input("Applicant Full Name *", placeholder="e.g., Chinedu Okafor")
        col1, col2 = st.columns(2)
        with col1: gender = st.radio("Applicant Gender *", ["Male", "Female"], index=None, horizontal=True)
        with col2: dob = st.date_input("Applicant Date of Birth *", value=None, min_value=datetime.date(1970, 1, 1), max_value=datetime.date.today())
        position = st.selectbox("Interested Position *", ["-- Select a position --", "Administrative and Operational Assistant", "Personal and Research Assistant", "Logistics and Procurement Officer"])
        col3, col4 = st.columns(2)
        with col3: major = st.text_input("Major / Course of Study *", placeholder="e.g., Business Administration")
        with col4: year_of_study = st.selectbox("Year of Study *", ["-- Select year of study --", "Year 1 (100 Level)", "Year 2 (200 Level)", "Year 3 (300 Level)", "Year 4 (400 Level)", "Year 5 (500 Level)", "Postgraduate / Masters", "Recent Graduate"])
        address = st.text_area("Applicant Current Address *", height=80, placeholder="Street, Area, City, State")
        col5, col6 = st.columns(2)
        with col5: school_email = st.text_input("Applicant School Email *", placeholder="name@university.edu.ng", help="Must end in .edu or .edu.ng")
        with col6: personal_email = st.text_input("Applicant Personal Email *", placeholder="name@gmail.com")
        contact_number = st.text_input("Applicant Contact Number *", placeholder="e.g., +234 800 000 0000")
        st.write("")
        submitted = st.button("Start Interview", type="primary", use_container_width=True)

    if submitted:
        s_mail, p_mail = school_email.strip().lower(), personal_email.strip().lower()
        valid_edu = "@" in s_mail and (s_mail.endswith(".edu") or ".edu." in s_mail.split("@")[-1])
        all_filled = all([full_name.strip(), gender, position != "-- Select a position --", major.strip(), year_of_study != "-- Select year of study --", dob, address.strip(), s_mail, p_mail, contact_number.strip()])
        if not all_filled:
            st.warning("Please fill in all required fields (*) before starting your interview.")
        elif not valid_edu:
            st.warning("Please enter a valid school email address ending in .edu or .edu.ng.")
        elif "@" not in p_mail or "." not in p_mail.split("@")[-1]:
            st.warning("Please enter a valid personal email address.")
        else:
            st.session_state.applicant = {"full_name": full_name.strip(), "gender": gender, "position": position, "major": major.strip(), "year_of_study": year_of_study, "dob": dob.strftime("%Y-%m-%d"), "address": address.strip(), "school_email": s_mail, "personal_email": p_mail, "contact_number": contact_number.strip()}
            st.session_state.started = True
            st.session_state.messages = [{"role": "assistant", "content": f"Hello {st.session_state.applicant['full_name']}, welcome to Interaction. I will be your interviewer today for the **{st.session_state.applicant['position']}** position.\n\nTo get started, please introduce yourself and tell me why you are interested in this role."}]
            st.rerun()
else:
    applicant = st.session_state.applicant
    st.info(f"**Candidate:** {applicant['full_name']}  |  **Role:** {applicant['position']}")
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    if st.session_state.get("emailed"):
        st.success("Your interview has been officially submitted and recorded. You may now close this browser window.")
    elif prompt := st.chat_input("Type your answer here..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)
        convo = "\n".join(f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}" for m in st.session_state.messages)
        with st.chat_message("assistant"):
            with st.spinner("Interviewer is reviewing your response..."):
                try:
                    reply = ask_gemini(convo, system_instruction=get_system_prompt(applicant))
                except Exception as e:
                    st.session_state.messages.pop()
                    st.warning(f"Connection hiccup—please send your answer again. ({e})")
                    st.stop()
            st.write(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
        if "Thank you for completing your interview with Interaction." in reply:
            with st.spinner("Submitting your interview transcript..."):
                try:
                    score = generate_private_score(applicant, st.session_state.messages)
                    send_transcript_email(applicant, st.session_state.messages, score)
                    st.session_state.emailed = True
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not submit interview email: {e}")
