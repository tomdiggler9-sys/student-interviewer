import streamlit as st
from google import genai
import smtplib
from email.message import EmailMessage
import time

st.title("Interactive Job Interview")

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

SYSTEM_PROMPT = f"""
You are a professional hiring manager interviewing a candidate for a job role.

RULES:
1. Ask ONE question at a time. Wait for the candidate's reply before moving on.
2. Keep your responses brief and realistic—do not give away the answers or grade them during the interview.
3. If an answer is too short or vague, ask one brief follow-up question to dig deeper.

INTERVIEW STRUCTURE (5 Questions Total):
- Question 1: Ask them to introduce themselves and explain why they want this role.
- Question 2: Ask about a relevant skill or experience they have worked on.
- Question 3: Ask how they handled a difficult challenge, deadline, or teamwork conflict.
- Question 4: Give a realistic scenario they would face on the job and ask how they would solve it.
- Question 5: Ask what questions they have for you, or what they hope to achieve in their first 90 days.

ENDING THE INTERVIEW (After Question 5):
Once the candidate answers Question 5, do NOT show any scores or feedback. End the interview by replying with this exact message word-for-word:
"{CLOSING_MESSAGE}"
"""

def generate_private_score(messages):
    transcript = ""
    for m in messages:
        role = "Interviewer" if m["role"] == "assistant" else "Candidate"
        transcript += f"{role}: {m['content']}\n"

    eval_prompt = f"""
Review this job interview transcript and provide a brief private evaluation for the hiring manager:
- Overall Score: X / 10
- Communication & Clarity: X / 10
- Job Readiness & Problem Solving: X / 10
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

def send_transcript_email(student_name, student_email, student_phone, messages, evaluation):
    transcript = f"Candidate Name: {student_name}\n"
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
    msg["Subject"] = f"Interview Completed: {student_name}"
    msg["From"] = YOUR_GMAIL
    msg["To"] = YOUR_GMAIL
    msg.set_content(transcript)

    mail_server = "smtp." + "gmail.com"
    with smtplib.SMTP_SSL(mail_server, 465, timeout=30) as smtp:
        smtp.login(YOUR_GMAIL, GMAIL_APP_PASSWORD)
        smtp.send_message(msg)

# --- 2. ASK CANDIDATE DETAILS BEFORE STARTING ---
if "started" not in st.session_state:
    st.session_state.started = False

if not st.session_state.started:
    st.write("Please enter your details below to begin your interview:")
    name_input = st.text_input("Full Name")
    email_input = st.text_input("Email Address")
    phone_input = st.text_input("Phone Number")

    if st.button("Start Interview"):
        if name_input.strip() and email_input.strip() and phone_input.strip():
            st.session_state.student_name = name_input.strip()
            st.session_state.student_email = email_input.strip()
            st.session_state.student_phone = phone_input.strip()
            st.session_state.started = True
            st.session_state.messages = [
                {"role": "assistant", "content": f"Hello, {st.session_state.student_name}! Welcome to Interaction. I'm your interviewer today. What type of job or role are you interviewing for?"}
            ]
            st.rerun()
        else:
            st.warning("Please enter your full name, email address, and phone number to begin.")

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

            conversation = SYSTEM_PROMPT + "\n\nConversation so far:\n"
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
                    private_eval = generate_private_score(st.session_state.messages)
                    send_transcript_email(
                        st.session_state.student_name,
                        st.session_state.student_email,
                        st.session_state.student_phone,
                        st.session_state.messages,
                        private_eval
                    )
                    st.session_state.emailed = True
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not send email: {e}")
