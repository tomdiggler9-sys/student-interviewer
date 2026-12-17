import streamlit as st
from google import genai
import smtplib
from email.message import EmailMessage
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

def get_system_prompt(position):
    return f"""
You are a professional hiring manager at Interaction interviewing a candidate for the position of: {position}.

RULES:
1. Ask ONE question at a time. Wait for the candidate's reply before moving on.
2. Keep your responses brief and realistic—do not give away the answers or grade them during the interview.
3. If an answer is too short or vague, ask one brief follow-up question to dig deeper.
4. Tailor every question specifically to the duties and skills needed for a {position}.

INTERVIEW STRUCTURE (5 Questions Total):
- Question 1 (Already asked in the opening message): Introduction and why they want the {position} role.
- Question 2: Ask about a relevant skill, tool, or past experience directly related to {position}.
- Question 3: Ask how they handled a difficult challenge, tight deadline, or workplace conflict.
- Question 4: Give a realistic day-to-day scenario a {position} would face and ask how they would handle it.
- Question 5: Ask about their availability, work style, or what they hope to achieve in their first 90 days.

ENDING THE INTERVIEW (After Question 5):
Once the candidate answers Question 5, do NOT show any scores or feedback. End the interview by replying with this exact message word-for-word:
"{CLOSING_MESSAGE}"
"""

def generate_private_score(position, messages):
    transcript = ""
    for m in messages:
        role = "Interviewer" if m["role"] == "assistant" else "Candidate"
        transcript += f"{role}: {m['content']}\n"

    eval_prompt = f"""
Review this job interview transcript for the {position} position and provide a brief private evaluation for the hiring manager:
- Overall Score: X / 10
- Communication & Clarity: X / 10
- Role Fit & Problem Solving ({position}): X / 10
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

def send_transcript_email(student_name, student_email, student_phone, position, messages, evaluation):
    transcript = f"Candidate Name: {student_name}\n"
    transcript += f"Position Applied For: {position}\n"
    transcript += f"Candidate Email: {student_email}\n"
    transcript += f"Candidate Phone: {student_phone}\n\n"
    transcript += "=" * 40 + "\n"
    transcript += "PRIVATE AI EVALUATION:\n"
    transcript += evaluation + "\n"
    transcript += "=" * 40 + "\n\n"
    transcript += "FULL INTERVIEW TRANSCRIPT:\n\n"

    for m in messages:
        role = "Interviewer (AI)" if m["role"] == "assistant" else student_name
        transcript += f"{role}:\n{m['content']}\n\n"

    msg = EmailMessage()
    msg["Subject"] = f"Interview Completed ({position}): {student_name}"
    msg["From"] = YOUR_GMAIL
    msg["To"] = YOUR_GMAIL
    msg.set_content(transcript)

    mail_server = "smtp." + "gmail.com"
    with smtplib.SMTP_SSL(mail_server, 465, timeout=30) as smtp:
        smtp.login(YOUR_GMAIL, GMAIL_APP_PASSWORD)
        smtp.send_message(msg)

# --- 2. ASK CANDIDATE DETAILS & POSITION BEFORE STARTING ---
if "started" not in st.session_state:
    st.session_state.started = False

if not st.session_state.started:
    st.write("Please enter your details and select the position you are applying for:")
    name_input = st.text_input("Full Name")
    email_input = st.text_input("Email Address")
    phone_input = st.text_input("Phone Number")
    position_input = st.selectbox(
        "Which position would you like to apply for?",
        [
            "-- Select a position --",
            "Administrative and Operational Assistant",
            "Personal and Research Assistant",
            "Logistics and Procurement Officer",
        ],
    )

    if st.button("Start Interview"):
        if (
            name_input.strip()
            and email_input.strip()
            and phone_input.strip()
            and position_input != "-- Select a position --"
        ):
            st.session_state.student_name = name_input.strip()
            st.session_state.student_email = email_input.strip()
            st.session_state.student_phone = phone_input.strip()
            st.session_state.position = position_input
            st.session_state.started = True
            st.session_state.messages = [
                {
                    "role": "assistant",
                    "content": (
                        f"Hello {st.session_state.student_name}, welcome to Interaction. "
                        f"I will be your interviewer today for the **{st.session_state.position}** position.\n\n"
                        f"To get started, please introduce yourself and tell me why you are interested in this role."
                    ),
                }
            ]
            st.rerun()
        else:
            st.warning("Please fill in your full name, email, phone number, and select a position to begin.")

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

            conversation = get_system_prompt(st.session_state.position) + "\n\nConversation so far:\n"
            for m in st.session_state.messages:
                conversation += f"{m['role']}: {m['content']}\n"

            try:
                reply = ask_gemini(conversation)
            except Exception as e:
                st.session_state.messages.pop()
                st.warning(f"Please wait a few seconds and send your answer again. (Details: {e})")
                st.stop()

            st.session_state.messages.append({"role": "assistant", "content": reply})
            with st.chat_message("assistant"):
                st.write(reply)

            # Detect closing message, generate private evaluation, and email you
            if "This concludes your interview." in reply:
                try:
                    private_eval = generate_private_score(
                        st.session_state.position,
                        st.session_state.messages
                    )
                    send_transcript_email(
                        st.session_state.student_name,
                        st.session_state.student_email,
                        st.session_state.student_phone,
                        st.session_state.position,
                        st.session_state.messages,
                        private_eval
                    )
                    st.session_state.emailed = True
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not send email: {e}")
