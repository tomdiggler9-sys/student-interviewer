from pathlib import Path
import datetime
import time
import smtplib
from email.message import EmailMessage

import streamlit as st
from google import genai
from google.genai import types

# --- 0. PAGE CONFIG & PROFESSIONAL STYLING ---
st.set_page_config(
    page_title="Interaction | Candidate Interview Portal",
    page_icon="💼",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 760px;
        }
        div[data-testid="stImage"] img {
            border-radius: 10px;
            object-fit: cover;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- HEADER IMAGE LOADER ---
BASE_DIR = Path(__file__).parent
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
search_dirs = [BASE_DIR, BASE_DIR / "assets", BASE_DIR / "images"]
header_image = None

for folder in search_dirs:
    if folder.exists():
        for file in sorted(folder.iterdir()):
            if file.suffix.lower() in IMAGE_EXTENSIONS and any(
                key in file.stem.lower() for key in ("header", "banner", "logo")
            ):
                header_image = file
                break
    if header_image:
        break

if header_image:
    try:
        st.image(str(header_image), width="stretch")
    except TypeError:
        st.image(str(header_image), use_container_width=True)

st.title("Interaction Job Interview")
st.caption("Official Student & Graduate Recruitment Portal")
st.divider()

# --- 1. SECURE CLOUD SECRETS ---
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"].strip()
YOUR_GMAIL = st.secrets["YOUR_GMAIL"].strip()
GMAIL_APP_PASSWORD = st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()

client = genai.Client(api_key=GEMINI_API_KEY)
MODELS = ["gemini-2.5-flash", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]

def ask_gemini(prompt_text, system_instruction=None):
    last_err = None
    config = (
        types.GenerateContentConfig(system_instruction=system_instruction)
        if system_instruction
        else None
    )
    for model_name in MODELS:
        for _ in range(2):
            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt_text,
                    config=config,
                )
                return res.text.strip()
            except Exception as e:
                last_err = e
                time.sleep(1.5)
    raise last_err

CLOSING_MESSAGE = (
    "This concludes your interview. Your responses will be reviewed to assess "
    "your suitability and qualifications for the position. You will be contacted "
    "via the phone number or email address you provided. Thank you."
)

def get_system_prompt(applicant):
    return f"""You are a professional hiring manager at Interaction interviewing a student applicant for: {applicant['position']}.
Applicant Registration Info: Name={applicant['full_name']}, Major={applicant['major']}, Year={applicant['year_of_study']}, Location={applicant['address']}.

Rules:
1. Ask ONE question at a time. Wait for the candidate's reply before moving on.
2. Keep responses concise, polite, and realistic—do not give away answers or grade them during the interview.
3. If an answer is too short or vague, ask one brief follow-up question before proceeding.
4. Tailor questions to the day-to-day duties and skills needed for a {applicant['position']}.
5. Ensure you ask at least 6 main questions in total before concluding.

Interview Structure (6 Questions Total):
- Question 1 (Already asked): Introduction and why they want the {applicant['position']} role.
- Question 2 (Personal Background & Lifestyle): Ask about their personal background, their current living situation/commute from {applicant['address']}, how they structure their daily routine alongside school, and a few personal interests or strengths outside academics.
- Question 3 (Role Skills & Experience): Relevant skill, software/tool, or past experience for a {applicant['position']}.
- Question 4 (Problem-Solving & Teamwork): How they handled a difficult challenge, tight deadline, or teamwork conflict.
- Question 5 (Practical Role Scenario): A realistic day-to-day scenario a {applicant['position']} faces and how they would handle it.
- Question 6 (Availability & 90-Day Goals): Weekly availability alongside their studies, preferred work style, and what they hope to achieve in their first 90 days.

After Question 6 is answered, do NOT show scores or feedback. End by replying with this exact message word-for-word:
"{CLOSING_MESSAGE}" """

def generate_private_score(applicant, messages):
    transcript = "\n".join(
        f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}"
        for m in messages
    )
    eval_prompt = f"""Review this 6-question interview for {applicant['position']} and provide a structured private hiring evaluation:
- Overall Score: X / 10
- Communication & Clarity: X / 10
- Personal Reliability & Background Fit: X / 10
- Role Fit & Problem Solving ({applicant['position']}): X / 10
- Top Strengths (2 concise bullets)
- Areas of Concern / Improvement (2 concise bullets)
- Hiring Recommendation: (Strong Hire / Consider / Do Not Proceed)

Transcript:
{transcript}"""
    try:
        return ask_gemini(eval_prompt)
    except Exception:
        return "AI evaluation unavailable due to temporary server traffic—full transcript attached below."

def send_transcript_email(applicant, messages, evaluation):
    lines = [
        "APPLICANT APPLICATION DETAILS",
        "=" * 45,
        f"Applicant Full Name:      {applicant['full_name']}",
        f"Applicant Gender:         {applicant['gender']}",
        f"Interested Position:      {applicant['position']}",
        f"Major:                    {applicant['major']}",
        f"Year of Study:            {applicant['year_of_study']}",
        f"Applicant Date of Birth:  {applicant['dob']}",
        f"Applicant Current Address:{applicant['address']}",
        f"Applicant School Email:   {applicant['school_email']}",
        f"Applicant Personal Email: {applicant['personal_email']}",
        f"Applicant Contact Number: {applicant['contact_number']}",
        "",
        "=" * 45,
        "PRIVATE AI EVALUATION",
        "=" * 45,
        evaluation,
        "",
        "=" * 45,
        "FULL INTERVIEW TRANSCRIPT",
        "=" * 45,
        "",
    ]
    for m in messages:
        role = "Interviewer (AI)" if m["role"] == "assistant" else applicant["full_name"]
        lines.append(f"{role}:\n{m['content']}\n")

    msg = EmailMessage()
    msg["Subject"] = f"Interview Completed ({applicant['position']}): {applicant['full_name']}"
    msg["From"] = YOUR_GMAIL
    msg["To"] = YOUR_GMAIL
    msg.set_content("\n".join(lines))

    mail_server = "smtp." + "gmail.com"
    with smtplib.SMTP_SSL(mail_server, 465, timeout=30) as smtp:
        smtp.login(YOUR_GMAIL, GMAIL_APP_PASSWORD)
        smtp.send_message(msg)

# --- 2. APPLICATION FORM ---
if "started" not in st.session_state:
    st.session_state.started = False

if not st.session_state.started:
    st.subheader("Applicant Registration")
    st.write("Please complete all required fields (`*`) below to begin your 6-question structured interview.")

    with st.container(border=True):
        full_name = st.text_input("Applicant Full Name *", placeholder="e.g., Chinedu Okafor")
        col1, col2 = st.columns(2)
        with col1:
            gender = st.radio("Applicant Gender *", ["Male", "Female"], index=None, horizontal=True)
        with col2:
            dob = st.date_input(
                "Applicant Date of Birth *",
                value=None,
                min_value=datetime.date(1970, 1, 1),
                max_value=datetime.date.today(),
            )

        position = st.selectbox(
            "Interested Position *",
            [
                "-- Select a position --",
                "Administrative and Operational Assistant",
                "Personal and Research Assistant",
                "Logistics and Procurement Officer",
            ],
        )

        col3, col4 = st.columns(2)
        with col3:
            major = st.text_input("Major / Course of Study *", placeholder="e.g., Business Administration")
        with col4:
            year_of_study = st.selectbox(
                "Year of Study *",
                [
                    "-- Select year of study --",
                    "Year 1 (100 Level)",
                    "Year 2 (200 Level)",
                    "Year 3 (300 Level)",
                    "Year 4 (400 Level)",
                    "Year 5 (500 Level)",
                    "Postgraduate / Masters",
                    "Recent Graduate",
                ],
            )

        address = st.text_area("Applicant Current Address *", height=80, placeholder="Street, Area, City, State")

        col5, col6 = st.columns(2)
        with col5:
            school_email = st.text_input(
                "Applicant School Email *",
                placeholder="name@university.edu.ng",
                help="Must end in .edu or .edu.ng",
            )
        with col6:
            personal_email = st.text_input("Applicant Personal Email *", placeholder="name@gmail.com")

        contact_number = st.text_input("Applicant Contact Number *", placeholder="e.g., +234 800 000 0000")

        st.write("")
        submitted = st.button("Start Interview", type="primary", use_container_width=True)

    if submitted:
        s_mail = school_email.strip().lower()
        p_mail = personal_email.strip().lower()
        valid_edu = "@" in s_mail and (
            s_mail.endswith(".edu") or ".edu." in s_mail.split("@")[-1]
        )

        if not (
            full_name.strip()
            and gender
