import streamlit as st
from google import genai
import smtplib
from email.message import EmailMessage
import datetime
import time

st.title("Interaction Job Interview")

# --- 1. SECURE CLOUD SECRETS ---
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"].strip()
YOUR_GMAIL = st.secrets["YOUR_GMAIL"].strip()
GMAIL_APP_PASSWORD = st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()
# -------------------------------

client = genai.Client(api_key=GEMINI_API_KEY)

MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-3-flash-preview"]

def ask_gemini(prompt_text):
    last_err = None
    for model_name in MODELS:
        for attempt in range(2):
            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt_text
                )
                return res.text
            except Exception as e:
                last_err = e
                time.sleep(2)
    raise last_err

CLOSING_MESSAGE = (
    "This concludes your interview. Your responses will be reviewed to assess "
    "your suitability and qualifications for the position. You will be contacted "
    "via the phone number or email address you provided. Thank you."
)

def get_system_prompt(applicant):
    return f"""
You are a professional hiring manager at Interaction interviewing a student applicant for the position of: {applicant['position']}.

APPLICANT BACKGROUND:
- Name: {applicant['full_name']}
- Major: {applicant['major']}
- Year of Study: {applicant['year_of_study']}
- Location: {applicant['address']}

RULES:
1. Ask ONE question at a time. Wait for the candidate's reply before moving on.
2. Keep your responses brief and realistic—do not give away the answers or grade them during the interview.
3. If an answer is too short or vague, ask one brief follow-up question to dig deeper.
4. Tailor every question specifically to the duties and skills needed for a {applicant['position']}, keeping their academic background in mind.

INTERVIEW STRUCTURE (5 Questions Total):
- Question 1 (Already asked in the opening message): Introduction and why they want the {applicant['position']} role.
- Question 2: Ask about a relevant skill, tool, or past experience directly related to {applicant['position']}.
- Question 3: Ask how they handled a difficult challenge, tight deadline, or workplace conflict.
- Question 4: Give a realistic day-to-day scenario a {applicant['position']} would face and ask how they would handle it.
- Question 5: Ask about their availability alongside their studies, work style, or what they hope to achieve in their first 90 days.

ENDING THE INTERVIEW (After Question 5):
Once the candidate answers Question 5, do NOT show any scores or feedback. End the interview by replying with this exact message word-for-word:
"{CLOSING_MESSAGE}"
"""

def generate_private_score(applicant, messages):
    transcript = ""
    for m in messages:
        role = "Interviewer" if m["role"] == "assistant" else "Candidate"
        transcript += f"{role}: {m['content']}\n"

    eval_prompt = f"""
Review this job interview transcript for the {applicant['position']} position and provide a brief private evaluation for the hiring manager:
- Overall Score: X / 10
- Communication & Clarity: X / 10
- Role Fit & Problem Solving ({applicant['position']}): X / 10
- Top Strengths (2 bullets)
- Areas of Concern / Improvement (2 bullets)
- Hiring Recommendation: (Strong Hire / Consider / Do Not Proceed)

Transcript:
{transcript}
"""
    try:
        return ask_gemini(eval_prompt)
    except Exception:
        return "AI evaluation unavailable due to temporary server traffic—full transcript attached below."

def send_transcript_email(applicant, messages, evaluation):
    transcript = "APPLICANT APPLICATION DETAILS\n"
    transcript += "=" * 40 + "\n"
    transcript += f"Applicant Full Name: {applicant['full_name']}\n"
    transcript += f"Applicant Gender: {applicant['gender']}\n"
    transcript += f"Interested Position: {applicant['position']}\n"
    transcript += f"Major: {applicant['major']}\n"
    transcript += f"Year of Study: {applicant['year_of_study']}\n"
    transcript += f"Applicant Date of Birth: {applicant['dob']}\n"
    transcript += f"Applicant Current Address: {applicant['address']}\n"
    transcript += f"Applicant School Email: {applicant['school_email']}\n"
    transcript += f"Applicant Personal Email: {applicant['personal_email']}\n"
    transcript += f"Applicant Contact Number: {applicant['contact_number']}\n\n"
    transcript += "=" * 40 + "\n"
    transcript += "PRIVATE AI EVALUATION:\n"
    transcript += evaluation + "\n"
    transcript += "=" * 40 + "\n\n"
    transcript += "FULL INTERVIEW TRANSCRIPT:\n\n"

    for m in messages:
        role = "Interviewer (AI)" if m["role"] == "assistant" else applicant["full_name"]
        transcript += f"{role}:\n{m['content']}\n\n"

    msg = EmailMessage()
    msg["Subject"] = f"Interview Completed ({applicant['position']}): {applicant['full_name']}"
    msg["From"] = YOUR_GMAIL
    msg["To"] = YOUR_GMAIL
    msg.set_content(transcript)

    mail_server = "smtp." + "gmail.com"
    with smtplib.SMTP_SSL(mail_server, 465, timeout=30) as smtp:
        smtp.login(YOUR_GMAIL, GMAIL_APP_PASSWORD)
        smtp.send_message(msg)

# --- 2. ASK APPLICANT DETAILS BEFORE STARTING ---
if "started" not in st.session_state:
    st.session_state.started = False

if not st.session_state.started:
    st.write("Please complete all required fields (*) below to begin your interview:")

    full_name = st.text_input("Applicant Full Name *")
    gender = st.radio("Applicant Gender *", ["Male", "Female"], index=None, horizontal=True)
    position = st.selectbox(
        "Interested Position *",
        [
            "-- Select a position --",
            "Administrative and Operational Assistant",
            "Personal and Research Assistant",
            "Logistics and Procurement Officer",
        ],
    )
    major = st.text_input("Major *")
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
    dob = st.date_input(
        "Applicant Date of Birth *",
        value=None,
        min_value=datetime.date(1970, 1, 1),
        max_value=datetime.date.today(),
    )
    address = st.text_area("Applicant Current Address *", height=80)
    school_email = st.text_input("Applicant School Email * (must end in .edu or .edu.ng)")
    personal_email = st.text_input("Applicant Personal Email *")
    contact_number = st.text_input("Applicant Contact Number *")

    if st.button("Start Interview"):
        school_clean = school_email.strip().lower()
        personal_clean = personal_email.strip().lower()
        is_valid_school_email = (
            "@" in school_clean
            and (school_clean.endswith(".edu") or ".edu." in school_clean.split("@")[-1])
        )

        if not (
            full_name.strip()
            and gender is not None
            and position != "-- Select a position --"
            and major.strip()
            and year_of_study != "-- Select year of study --"
            and dob is not None
            and address.strip()
            and school_clean
            and personal_clean
            and contact_number.strip()
        ):
            st.warning("Please fill in all required fields (*) before starting your interview.")
        elif not is_valid_school_email:
            st.warning("Please enter a valid school email address ending in .edu (for example, name@university.edu or name@university.edu.ng).")
        elif "@" not in personal_clean or "." not in personal_clean.split("@")[-1]:
            st.warning("Please enter a valid personal email address.")
        else:
            st.session_state.applicant = {
                "full_name": full_name.strip(),
                "gender": gender,
                "position": position,
                "major": major.strip(),
                "year_of_study": year_of_study,
                "dob": dob.strftime("%Y-%m-%d"),
                "address": address.strip(),
                "school_email": school_clean,
                "personal_email": personal_clean,
                "contact_number": contact_number.strip(),
            }
            st.session_state.started = True
            st.session_state.messages = [
                {
                    "role": "assistant",
                    "content": (
                        f"Hello {st.session_state.applicant['full_name']}, welcome to Interaction. "
                        f"I will be your interviewer today for the **{st.session_state.applicant['position']}** position.\n\n"
                        f"To get started, please introduce yourself and tell me why you are interested in this role."
                    ),
                }
            ]
            st.rerun()

# --- 3. RUN THE INTERVIEW CHAT ---
else:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    if not st.session_state.get("emailed"):
        if prompt := st.chat_input("Type your answer here..."):
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.write(prompt)

            conversation = get_system_prompt(st.session_state.applicant) + "\n\nConversation so far:\n"
            for m in st.session_state.messages:
                conversation += f"{m['role']}: {m['content']}\n"

            try:
                reply = ask_gemini(conversation)
            except Exception as e:
                st.session_state.messages.pop()
