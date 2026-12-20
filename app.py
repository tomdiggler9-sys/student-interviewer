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
    pdf_data = generate_offer_letter_pdf(student, job)
    st.download_button("⬇️ Download Your Offer Letter (PDF)", data=pdf_data, file_name=f"InterAction_Offer_Letter_{student['full_name'].replace(' ', '_')}.pdf", mime="application/pdf", use_container_width=True)
    st.divider()
    st.write("By typing your full legal name below, you electronically sign and accept the terms of your InterAction Employment Offer Letter.")
    sig = st.text_input("Type Full Legal Name as Signature *", placeholder=student["full_name"])
    if st.button("Accept & Sign Offer Letter", type="primary", use_container_width=True):
        if sig.strip().lower() == student["full_name"].strip().lower():
            now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
            db.table("interviews").update({"signed_name": sig.strip(), "signed_at": now_utc, "employment_status": "Hired (Offer Signed)"}).eq("id", app_row["id"]).execute()
            try:
                _send_mail(st.secrets["YOUR_GMAIL"].strip(), f"[OFFER SIGNED] {student['full_name']} — {job['role_title']}", f"{student['full_name']} ({student['edu_email']} | {student['university']}) electronically signed the Offer Letter for {job['role_title']} on {now_utc[:10]}.")
            except Exception: pass
            st.success("Offer letter signed and recorded! Welcome to InterAction.")
            st.rerun()
        else:
            st.warning(f"Please type your exact full name ({student['full_name']}) to sign.")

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
                    st.session_state.messages.pop()
                    st.warning(f"Connection hiccup—please send your answer again. ({e})")
                    st.stop()
            st.write(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
        if "Thank you for completing your interview with the InterAction WorkStudy Program." in reply:
            with st.spinner("Submitting your interview and scheduling your offer package..."):
                score_and_save_interview(student, job, st.session_state.messages)
                st.session_state.submitted_done = True
                st.rerun()
    st.stop()

tab_apply, tab_status = st.tabs(["🎓 Browse Roles & Apply", "📋 Student Status & Offer Signing"])

with tab_apply:
    m1, m2, m3 = st.columns(3)
    m1.metric("📅 Flexible Schedule", "2–3 Hrs / Day", "3 Days per Week")
    m2.metric("💻 Work Format", "100% Remote", "Built Around Classes")
    m3.metric("💵 Compensation", "Paid Hourly", "Bi-Weekly Payroll")
    st.divider()

    jobs = db.table("jobs").select("*").eq("is_active", True).order("created_at", desc=True).execute().data
    if not jobs:
        st.info("No open roles are currently posted. Please check back soon!")
    else:
        st.subheader("1. Select an Open WorkStudy Role")
        job_map = {f"{j['role_title']} — {j['company_name']}": j for j in jobs}
        selected_job = job_map[st.selectbox("Available Positions", list(job_map.keys()))]
        with st.container(border=True):
            c_j1, c_j2, c_j3 = st.columns(3)
            c_j1.markdown(f"**📍 Location:**\n{selected_job['location']}")
            c_j2.markdown(f"**🕒 Type:**\n{selected_job['role_type']}")
            c_j3.markdown(f"**💰 Pay Rate:**\n{selected_job.get('pay_rate') or '$20–$30/hr'}")
            st.divider()
            st.markdown("**Role Overview & Responsibilities**")
            st.write(selected_job["job_description"])

        st.subheader("2. Verify Your .edu Email")
        verified_edu = st.session_state.get("verified_edu")
        if not verified_edu:
            c_e1, c_e2 = st.columns([3, 1])
            raw_edu = c_e1.text_input("US University Email (.edu) *", placeholder="jtaylor@stanford.edu").strip().lower()
            c_e2.write("")
            if c_e2.button("Send 6-Digit Code", use_container_width=True):
                if "@" in raw_edu and raw_edu.endswith(".edu"):
                    with st.spinner("Sending verification code to your .edu inbox..."):
                        try:
                            st.session_state.pending_otp = send_edu_otp(raw_edu)
                            st.session_state.pending_edu = raw_edu
                            st.success(f"Sent a 6-digit code to {raw_edu}!")
                            st.caption("Didn't see it within 60 seconds? Check your university Junk or Spam folder.")
                        except Exception as e: st.error(f"Could not send email: {e}")
                else: st.warning("Please enter a valid US university email ending in .edu.")

            if st.session_state.get("pending_otp"):
                c_v1, c_v2 = st.columns([3, 1])
                entered_code = c_v1.text_input("Enter 6-Digit Code from Email", max_chars=6)
                c_v2.write("")
                if c_v2.button("Verify Code", type="primary", use_container_width=True):
                    if entered_code.strip() == st.session_state.pending_otp:
                        st.session_state.verified_edu = st.session_state.pending_edu
                        st.rerun()
                    else: st.error("Invalid code. Please check your .edu inbox and try again.")
        else:
            st.success(f"Verified University Email: **{verified_edu}**")
            st.subheader("3. Complete Profile & Upload Resume")
            st.write("Please complete all required fields (*) below to begin your structured interview.")
            with st.container(border=True):
                c1, c2 = st.columns(2)
                full_name = c1.text_input("Full Name *", placeholder="e.g., Jordan Taylor")
                university = c2.text_input("University / College Name *", placeholder="e.g., University of Michigan")
                c3, c4, c5 = st.columns(3)
                major = c3.text_input("Major / Field of Study *", placeholder="e.g., Computer Science")
                class_standing = c4.selectbox("Class Standing *", ["-- Select --", "Freshman", "Sophomore", "Junior", "Senior", "Master's", "PhD", "Recent Grad"])
                grad_year = c5.selectbox("Graduation Year *", ["-- Select --", "2026", "2027", "2028", "2029", "2030"])
                c6, c7, c8 = st.columns(3)
                work_auth = c6.selectbox("Work Authorization *", ["-- Select --", "US Citizen / Permanent Resident", "F-1 Visa (OPT / CPT)", "Requires Sponsorship"])
                city_state = c7.text_input("Current City, State *", placeholder="e.g., Austin, TX")
                phone = c8.text_input("US Phone Number *", placeholder="e.g., (512) 555-0199")
                personal_email = st.text_input("Personal Email *", placeholder="jordan@gmail.com")
                resume_pdf = st.file_uploader("Upload Resume (PDF) *", type=["pdf"])
                start_btn = st.button("Start Interview", type="primary", use_container_width=True)

            if start_btn:
                p_mail = personal_email.strip().lower()
                ready = all([full_name.strip(), university.strip(), major.strip(), class_standing != "-- Select --", grad_year != "-- Select --", work_auth != "-- Select --", city_state.strip(), p_mail, phone.strip(), resume_pdf is not None])
                if not ready: st.warning("Please complete all required fields (*) and upload your PDF resume.")
                else:
                    with st.spinner("Uploading and analyzing your PDF resume..."):
                        resume_url, resume_text = upload_and_parse_resume(resume_pdf, verified_edu)
                    res = db.table("students").upsert({"full_name": full_name.strip(), "edu_email": verified_edu, "personal_email": p_mail, "phone": phone.strip(), "university": university.strip(), "major": major.strip(), "class_standing": class_standing, "grad_year": grad_year, "work_authorization": work_auth, "city_state": city_state.strip(), "resume_url": resume_url}, on_conflict="edu_email").execute()
                    st.session_state.student, st.session_state.resume_text, st.session_state.job, st.session_state.interview_active = res.data[0], resume_text, selected_job, True
                    st.session_state.messages = [{"role": "assistant", "content": f"Hello {full_name.strip()}, welcome to the InterAction WorkStudy Program. I have reviewed your profile and resume for the **{selected_job['role_title']}** position.\n\nTo get started, please introduce yourself and share what drew you to this opportunity."}]
                    st.rerun()

with tab_status:
    st.subheader("Application Status & Offer Letter Signing")
    st.write("Log in with your verified `.edu` email to view your status and sign your Employment Offer Letter.")
    logged_edu = st.session_state.get("status_verified_edu") or st.session_state.get("verified_edu")
    if not logged_edu:
        s1, s2 = st.columns([3, 1])
        login_edu = s1.text_input("Registered University Email (.edu)", key="st_edu").strip().lower()
        s2.write("")
        if s2.button("Send Login Code", use_container_width=True):
            if "@" in login_edu and login_edu.endswith(".edu"):
                try:
                    st.session_state.st_otp = send_edu_otp(login_edu)
                    st.session_state.st_pending = login_edu
                    st.success(f"Sent login code to {login_edu}!")
                except Exception as e: st.error(f"Error: {e}")
            else: st.warning("Please enter a valid .edu email.")
        if st.session_state.get("st_otp"):
            v1, v2 = st.columns([3, 1])
            code_in = v1.text_input("Enter 6-Digit Login Code", max_chars=6, key="st_code")
            v2.write("")
            if v2.button("Log In", type="primary", use_container_width=True):
                if code_in.strip() == st.session_state.st_otp:
                    st.session_state.status_verified_edu = st.session_state.st_pending
                    st.rerun()
                else: st.error("Invalid code.")
    else:
        st.success(f"Logged in as **{logged_edu}**")
        stu_rows = db.table("students").select("*").eq("edu_email", logged_edu).execute().data
        if not stu_rows:
            st.info("No application found for this email yet. Apply under Browse Roles & Apply first!")
        else:
            stu = stu_rows[0]
            apps = db.table("interviews").select("*").eq("student_id", stu["id"]).order("created_at", desc=True).execute().data
            if not apps:
                st.info("Your profile is saved, but no completed interview was found yet.")
            for a in apps:
                j_rows = db.table("jobs").select("*").eq("id", a["job_id"]).execute().data
                jb = j_rows[0] if j_rows else {"role_title": "WorkStudy Role", "company_name": "InterAction", "pay_rate": "$20/hr"}
                with st.container(border=True):
                    st.markdown(f"**{jb['role_title']}** — {jb['company_name']}  |  Status: **{a.get('employment_status', 'Under Review')}**")
                    if a.get("signed_name"):
                        st.success(f"Signed electronically by **{a['signed_name']}** on {a['signed_at'][:10]}")
                    elif a.get("offer_sent"):
                        if st.button("✍️ Review & Sign Official Offer Letter", key=f"sign_{a['id']}", type="primary"):
                            show_offer_popup(stu, jb, a)
                    else:
                        st.info("Your interview is complete! Your official Offer Letter will appear here (and in your inbox) within 10–15 minutes.")
