import datetime
import streamlit as st
from engine import (
    get_db, render_header, send_edu_otp, upload_and_parse_resume,
    ask_gemini, build_system_prompt, score_and_save_interview,
    process_due_offers, generate_offer_letter_pdf, _send_mail
)

st.set_page_config(page_title="InterAction WorkStudy Program", page_icon="🎓", layout="centered")
render_header("InterAction WorkStudy Program", "Connecting US University & College Talent with Paid WorkStudy Opportunities")
process_due_offers()
db = get_db()

@st.dialog("🎉 Official Employment Offer Letter")
def show_offer_popup(student, job, app_row):
    st.markdown(f"**Congratulations, {student['full_name']}!** You have received an official offer for **{job['role_title']}**.")
    pdf_data = generate_offer_letter_pdf(student, job, app_row.get("signed_name", ""), (app_row.get("signed_at") or "")[:10])
    st.download_button("⬇️ Download Offer Letter (PDF)", data=pdf_data, file_name=f"InterAction_Offer_Letter_{student['full_name'].replace(' ', '_')}.pdf", mime="application/pdf", use_container_width=True)
    st.divider()
    st.write("By typing your full legal name below, you electronically sign and accept your InterAction Employment Offer Letter.")
    sig = st.text_input("Type Full Legal Name as Signature *", placeholder=student["full_name"])
    if st.button("Accept & Sign Offer Letter", type="primary", use_container_width=True):
        if sig.strip().lower() == student["full_name"].strip().lower():
            now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
            db.table("interviews").update({"signed_name": sig.strip(), "signed_at": now_utc, "employment_status": "Hired (Offer Signed)"}).eq("id", app_row["id"]).execute()
            try: _send_mail(st.secrets["YOUR_GMAIL"].strip(), f"[OFFER SIGNED] {student['full_name']} — {job['role_title']}", f"{student['full_name']} ({student['edu_email']} | {student['university']}) signed the Offer Letter for {job['role_title']} on {now_utc[:10]}.")
            except Exception: pass
            st.success("Offer letter signed and recorded! Welcome to InterAction."); st.rerun()
        else: st.warning(f"Please type your exact full name ({student['full_name']}) to sign.")

if st.session_state.get("interview_active"):
    student, job = st.session_state.student, st.session_state.job
    st.info(f"**Candidate:** {student['full_name']} ({student['university']})  |  **Role:** {job['role_title']} @ {job['company_name']}")
    for m in st.session_state.messages:
        with st.chat_message(m["role"]): st.write(m["content"])
    if st.session_state.get("submitted_done"):
        st.success("Your interview is complete! Your personalized Employment Offer Letter will arrive in your .edu inbox within 10–15 minutes, and you can sign it anytime in the Student Status Portal.")
        if st.button("Return to Portal"):
            for k in ["interview_active", "messages", "submitted_done", "resume_text"]: st.session_state.pop(k, None)
            st.rerun()
    elif prompt := st.chat_input("Type your response here..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"): st.write(prompt)
        convo = "\n".join(f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}" for m in st.session_state.messages)
        with st.chat_message("assistant"):
            with st.spinner("Interviewer is reviewing your response..."):
                try: reply = ask_gemini(convo, system_instruction=build_system_prompt(student, job, st.session_state.get("resume_text", "")))
                except Exception as e:
                    st.session_state.messages.pop(); st.warning(f"Connection hiccup—please send your answer again. ({e})"); st.stop()
            st.write(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
        if "Thank you for completing your interview with the InterAction WorkStudy Program." in reply:
            with st.spinner("Submitting your interview and scheduling your offer package..."):
                score_and_save_interview(student, job, st.session_state.messages); st.session_state.submitted_done = True; st.rerun()
    st.stop()

tab_apply, tab_status = st.tabs(["🎓 Browse Roles & Apply", "📋 Student Status & Offer Signing"])

with tab_apply:
    m1, m2, m3 = st.columns(3)
    m1.metric("📅 Flexible Schedule", "2–3 Hrs / Day", "3 Days per Week")
    m2.metric("💻 Work Format", "100% Remote", "Built Around Classes")
    m3.metric("💵 Compensation", "Paid Hourly", "Bi-Weekly Payroll")
    st.divider()
    jobs = db.table("jobs").select("*").eq("is_active", True).order("created_at", desc=True).execute().data
    if not jobs: st.info("No open roles are currently posted. Please check back soon!")
    else:
        st.subheader("1. Select an Open WorkStudy Role")
        job_map = {f"{j['role_title']} — {j['company_name']}": j for j in jobs}
        selected_job = job_map[st.selectbox("Available Positions", list(job_map.keys()))]
        with st.container(border=True):
            c_j1, c_j2, c_j3 = st.columns(3)
            c_j1.markdown(f"**📍 Location:**\n{selected_job['location']}")
            c_j2.markdown(f"**🕒 Type:**\n{selected_job['role_type']}")
            c_j3.markdown(f"**💰 Pay Rate:**\n{selected_job.get('pay_rate') or '$20–$30/hr'}")
            st.divider(); st.markdown("**Role Overview & Responsibilities**"); st.write(selected_job["job_description"])

        st.subheader("2. Verify Student Eligibility")
        verified_edu = st.session_state.get("verified_edu")
        if not verified_edu:
            with st.container(border=True):
                st.caption("We use a one-time 6-digit code to confirm active US college or university enrollment.")
                c_e1, c_e2 = st.columns([3, 1], vertical_alignment="bottom")
                raw_edu = c_e1.text_input("University Email Address *", placeholder="jtaylor@stanford.edu").strip().lower()
                if c_e2.button("Send Code", use_container_width=True):
                    if "@" in raw_edu and raw_edu.endswith(".edu"):
                        with st.spinner("Sending verification code..."):
                            try:
                                st.session_state.pending_otp = send_edu_otp(raw_edu); st.session_state.pending_edu = raw_edu
                                st.success(f"Sent a 6-digit code to {raw_edu}!")
                                st.caption("Didn't see it within 60 seconds? Check your university Junk or Spam folder.")
                            except Exception as e: st.error(f"Could not send email: {e}")
                    else: st.warning("Please enter a valid US university email ending in .edu.")
                if st.session_state.get("pending_otp"):
                    c_v1, c_v2 = st.columns([3, 1], vertical_alignment="bottom")
                    entered_code = c_v1.text_input("Enter 6-Digit Code *", max_chars=6, placeholder="123456")
                    if c_v2.button("Verify & Continue", type="primary", use_container_width=True):
                        if entered_code.strip() == st.session_state.pending_otp: st.session_state.verified_edu = st.session_state.pending_edu; st.rerun()
                        else: st.error("Invalid code. Please check your inbox and try again.")
        else:
            st.success(f"Verified University Email: **{verified_edu}**")
            st.subheader("3. Complete Profile & Upload Resume")
            with st.container(border=True):
                c1, c2 = st.columns(2)
                full_name, university = c1.text_input("Full Name *", placeholder="e.g., Jordan Taylor"), c2.text_input("University / College Name *", placeholder="e.g., University of Michigan")
                c3, c4, c5 = st.columns(3)
                major, class_standing, grad_year = c3.text_input("Major / Field of Study *", placeholder="e.g., Computer Science"), c4.selectbox("Class Standing *", ["-- Select --", "Freshman", "Sophomore", "Junior", "Senior", "Master's", "PhD", "Recent Grad"]), c5.selectbox("Graduation Year *", ["-- Select --", "2026", "2027", "2028", "2029", "2030"])
                c6, c7, c8 = st.columns(3)
                work_auth, city_state, phone = c6.selectbox("Work Authorization *", ["-- Select --", "US Citizen / Permanent Resident", "F-1 Visa (OPT / CPT)", "Requires Sponsorship"]), c7.text_input("Current City, State *", placeholder="e.g., Austin, TX"), c8.text_input("US Phone Number *", placeholder="e.g., (512) 555-0199")
                personal_email, resume_pdf = st.text_input("Personal Email *", placeholder="jordan@gmail.com"), st.file_uploader("Upload Resume (PDF) *", type=["pdf"])
                if st.button("Start Interview", type="primary", use_container_width=True):
                    p_mail = personal_email.strip().lower()
                    if not all([full_name.strip(), university.strip(), major.strip(), class_standing != "-- Select --", grad_year != "-- Select --", work_auth != "-- Select --", city_state.strip(), p_mail, phone.strip(), resume_pdf is not None]):
                        st.warning("Please complete all required fields (*) and upload your PDF resume.")
                    else:
                        with st.spinner("Uploading and analyzing your PDF resume..."): resume_url, resume_text = upload_and_parse_resume(resume_pdf, verified_edu)
                        res = db.table("students").upsert({"full_name": full_name.strip(), "edu_email": verified_edu, "personal_email": p_mail, "phone": phone.strip(), "university": university.strip(), "major": major.strip(), "class_standing": class_standing, "grad_year": grad_year, "work_authorization": work_auth, "city_state": city_state.strip(), "resume_url": resume_url}, on_conflict="edu_email").execute()
