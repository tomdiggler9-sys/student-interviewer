import streamlit as st
from google import genai
import smtplib
from email.message import EmailMessage
import datetime
import time

st.image("header.png", use_container_width=True)
st.title("Interaction Job Interview")

# --- 1. SECURE CLOUD SECRETS ---
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"].strip()
YOUR_GMAIL = st.secrets["YOUR_GMAIL"].strip()
GMAIL_APP_PASSWORD = st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()

client = genai.Client(api_key=GEMINI_API_KEY)
MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-3-flash-preview"]

def ask_gemini(prompt_text):
    last_err = None
    for model_name in MODELS:
        for _ in range(2):
            try:
                res = client.models.generate_content(model=model_name, contents=prompt_text)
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
    return f"""You are a professional hiring manager at Interaction interviewing a student applicant for: {applicant['position']}.
Applicant Background: Name={applicant['full_name']}, Major={applicant['major']}, Year={applicant['year_of_study']}, Location={applicant['address']}.
Rules:
1. Ask ONE question at a time. Wait for the candidate's reply before moving on.
2. Keep responses brief and realistic—do not give away answers or grade them during the interview.
3. If an answer is too short or vague, ask one brief follow-up question.
4. Tailor every question to the duties and skills needed for a {applicant['position']}.
Interview Structure (5 Questions Total):
- Question 1 (Already asked): Introduction and why they want the {applicant['position']} role.
- Question 2: Relevant skill, tool, or past experience for {applicant['position']}.
- Question 3: How they handled a difficult challenge, tight deadline, or teamwork conflict.
- Question 4: A realistic day-to-day scenario a {applicant['position']} faces and how they would solve it.
- Question 5: Availability alongside studies, work style, or goals for their first 90 days.
After Question 5 is answered, do NOT show scores. End by replying with this exact message word-for-word:
"{CLOSING_MESSAGE}" """

def generate_private_score(applicant, messages):
    transcript = "\n".join(
        f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}"
        for m in messages
    )
    eval_prompt = f"""Review this interview for {applicant['position']} and provide a brief private evaluation:
- Overall Score: X / 10
- Communication & Clarity: X / 10
- Role Fit & Problem Solving ({applicant['position']}): X / 10
- Top Strengths (2 bullets)
- Areas of Concern / Improvement (2 bullets)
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
        "=" * 40,
        f"Applicant Full Name: {applicant['full_name']}",
        f"Applicant Gender: {applicant['gender']}",
        f"Interested Position: {applicant['position']}",
        f"Major: {applicant['major']}",
        f"Year of Study: {applicant['year_of_study']}",
        f"Applicant Date of Birth: {applicant['dob']}",
        f"Applicant Current Address: {applicant['address']}",
        f"Applicant School Email: {applicant['school_email']}",
        f"Applicant Personal Email: {applicant['personal_email']}",
        f"Applicant Contact Number: {applicant['contact_number']}",
        "",
        "=" * 40,
        "PRIVATE AI EVALUATION:",
        evaluation,
        "=" * 40,
        "",
        "FULL INTERVIEW TRANSCRIPT:",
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
    st.write("Please complete all required fields (*) below to begin your interview:")
    full_name = st.text_input("Applicant Full Name *")
    gender = st.radio("Applicant Gender *", ["Male", "Female"], index=None, horizontal=True)
    position = st.selectbox("Interested Position *", [
        "-- Select a position --",
        "Administrative and Operational Assistant",
        "Personal and Research Assistant",
        "Logistics and Procurement Officer",
    ])
    major = st.text_input("Major *")
    year_of_study = st.selectbox("Year of Study *", [
        "-- Select year of study --",
        "Year 1 (100 Level)", "Year 2 (200 Level)", "Year 3 (300 Level)",
        "Year 4 (400 Level)", "Year 5 (500 Level)", "Postgraduate / Masters", "Recent Graduate",
    ])
    dob = st.date_input("Applicant Date of Birth *", value=None, min_value=datetime.date(1970, 1, 1), max_value=datetime.date.today())
    address = st.text_area("Applicant Current Address *", height=80)
    school_email = st.text_input("Applicant School Email * (must end in .edu or .edu.ng)")
    personal_email = st.text_input("Applicant Personal Email *")
    contact_number = st.text_input("Applicant Contact Number *")

    if st.button("Start Interview"):
        s_mail = school_email.strip().lower()
        p_mail = personal_email.strip().lower()
        valid_edu = "@" in s_mail and (s_mail.endswith(".edu") or ".edu." in s_mail.split("@")[-1])

        if not (full_name.strip() and gender and position != "-- Select a position --" and major.strip()
                and year_of_study != "-- Select year of study --" and dob and address.strip()
                and s_mail and p_mail and contact_number.strip()):
            st.warning("Please fill in all required fields (*) before starting your interview.")
        elif not valid_edu:
            st.warning("Please enter a valid school email address ending in .edu or .edu.ng.")
        elif "@" not in p_mail or "." not in p_mail.split("@")[-1]:
            st.warning("Please enter a valid personal email address.")
        else:
            st.session_state.applicant = {
                "full_name": full_name.strip(), "gender": gender, "position": position,
                "major": major.strip(), "year_of_study": year_of_study, "dob": dob.strftime("%Y-%m-%d"),
                "address": address.strip(), "school_email": s_mail, "personal_email": p_mail,
                "contact_number": contact_number.strip(),
            }
            st.session_state.started = True
            st.session_state.messages = [{
                "role": "assistant",
                "content": f"Hello {st.session_state.applicant['full_name']}, welcome to Interaction. I will be your interviewer today for the **{st.session_state.applicant['position']}** position.\n\nTo get started, please introduce yourself and tell me why you are interested in this role.",
            }]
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

            convo = get_system_prompt(st.session_state.applicant) + "\n\nConversation so far:\n"
            convo += "\n".join(f"{m['role']}: {m['content']}" for m in st.session_state.messages)

            try:
                reply = ask_gemini(convo)
            except Exception as e:
                st.session_state.messages.pop()
                st.warning(f"Please wait a few seconds and send your answer again. ({e})")
                st.stop()

            st.session_state.messages.append({"role": "assistant", "content": reply})
            with st.chat_message("assistant"):
                st.write(reply)

            if "This concludes your interview." in reply:
                try:
                    score = generate_private_score(st.session_state.applicant, st.session_state.messages)
                    send_transcript_email(st.session_state.applicant, st.session_state.messages, score)
                    st.session_state.emailed = True
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not send email: {e}")
