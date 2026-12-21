import time, datetime
import streamlit as st
from engine import (get_db, render_header, send_edu_otp, upload_and_parse_resume, ask_gemini,
                    build_system_prompt, score_and_save_interview, process_due_offers, generate_offer_letter_pdf, _send_mail)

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
    sig = st.text_input("Type Full Legal Name as Electronic Signature *", placeholder=student["full_name"])
    if st.button("Accept & Sign Offer Letter", type="primary", use_container_width=True):
        if sig.strip().lower() == student["full_name"].strip().lower():
            now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
            db.table("interviews").update({"signed_name": sig.strip(), "signed_at": now_utc, "employment_status": "Hired (Offer Signed)"}).eq("id", app_row["id"]).execute()
            try: _send_mail(st.secrets["YOUR_GMAIL"].strip(), f"[OFFER SIGNED] {student['full_name']} — {job['role_title']}", f"{student['full_name']} ({student['edu_email']} | {student['university']}) signed on {now_utc[:10]}.")
            except Exception: pass
            st.success("Offer letter signed and recorded!"); st.rerun()
        else: st.warning(f"Please type your exact full name ({student['full_name']}) to sign.")

if st.session_state.get("interview_active"):
    student, job = st.session_state.student, st.session_state.job
    st.warning("⚠️ **Keep this tab open and your phone unlocked until you see the completion confirmation.** Refreshing will reset your session.")
    st.info(f"**Candidate:** {student['full_name']} ({student['university']})  |  **Role:** {job['role_title']} @ {job['company_name']}")
    for m in st.session_state.messages:
        with st.chat_message(m["role"]): st.write(m["content"])
    if st.session_state.get("submitted_done"):
        st.success("Interview complete! Qualified candidates receive their Offer Letter within 15 minutes via email and in **Student Status & Offer Signing**.")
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
                except Exception as e: st.session_state.messages.pop(); st.warning(f"Connection hiccup—please resend. ({e})"); st.stop()
            st.write(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
        if "Thank you for completing your interview with the InterAction WorkStudy Program." in reply:
            with st.spinner("Submitting interview..."): score_and_save_interview(student, job, st.session_state.messages); st.session_state.submitted_done = True; st.rerun()
    st.stop()

if st.query_params.get("view") == "status":
    st.info("📄 **Offer & Status Deep-Link:** Select **📋 Student Status & Offer Signing** below to verify your `.edu` email and sign your offer.")

tab_apply, tab_status = st.tabs(["🎓 Browse Roles & Apply", "📋 Student Status & Offer Signing"])

with tab_apply:
    m1, m2, m3 = st.columns(3)
    m1.metric("📅 Flexible Schedule", "2–3 Hrs / Day", "3 Days per Week"); m2.metric("💻 Work Format", "100% Remote", "Built Around Classes"); m3.metric("💵 Compensation", "Paid Hourly", "Bi-Weekly Payroll")
    jobs = db.table("jobs").select("*").eq("is_active", True).order("created_at", desc=True).execute().data
    if not jobs: st.info("No open roles are currently posted. Please check back soon!")
    else:
        job_map = {f"{j['role_title']} — {j['company_name']}": j for j in jobs}
        selected_job = job_map[st.selectbox("1. Select an Open WorkStudy Role", list(job_map.keys()))]
        with st.container(border=True):
            c1, c2, c3 = st.columns(3)
            c1.markdown(f"**📍 Location:** {selected_job['location']}"); c2.markdown(f"**🕒 Type:** {selected_job['role_type']}"); c3.markdown(f"**💰 Pay:** {selected_job.get('pay_rate') or '$20–$30/hr'}")
            st.write(selected_job["job_description"])
        verified_edu = st.session_state.get("verified_edu")
        if not verified_edu:
            with st.container(border=True):
                st.subheader("2. Verify Student Eligibility (.edu)")
                if not st.session_state.get("pending_otp"):
                    raw_edu = st.text_input("University Email Address *", placeholder="jtaylor@stanford.edu").strip().lower()
                    if st.button("Send 6-Digit Code", type="primary"):
                        if "@" in raw_edu and raw_edu.endswith(".edu"):
                            st.session_state.update(pending_otp=send_edu_otp(raw_edu), pending_edu=raw_edu, otp_ts=time.time(), otp_tries=0); st.rerun()
                        else: st.warning("Please enter a valid US university email ending in .edu.")
                else:
                    st.success(f"Code sent to **{st.session_state.pending_edu}** (expires in 10 mins).")
                    code_in = st.text_input("Enter 6-Digit Code *", max_chars=6)
                    b1, b2, b3 = st.columns(3)
                    if b1.button("Verify & Continue", type="primary"):
                        if time.time() - st.session_state.get("otp_ts", 0) > 600 or st.session_state.get("otp_tries", 0) >= 5: st.error("Code expired or max attempts reached. Click Resend code.")
                        elif code_in.strip() == st.session_state.pending_otp: st.session_state.verified_edu = st.session_state.pending_edu; st.rerun()
                        else: st.session_state.otp_tries = st.session_state.get("otp_tries", 0) + 1; st.error("Invalid code.")
                    if b2.button("Resend code"): st.session_state.update(pending_otp=send_edu_otp(st.session_state.pending_edu), otp_ts=time.time(), otp_tries=0); st.toast("New code sent!")
                    if b3.button("Change email"): st.session_state.pop("pending_otp", None); st.rerun()
        else:
            st.success(f"Verified University Email: **{verified_edu}**")
            with st.container(border=True):
                st.subheader("3. Complete Profile & Upload Resume")
                c1, c2 = st.columns(2); full_name, university = c1.text_input("Full Name *"), c2.text_input("University / College Name *")
                c3, c4, c5 = st.columns(3); major = c3.text_input("Major *"); class_standing = c4.selectbox("Class Standing *", ["-- Select --", "Freshman", "Sophomore", "Junior", "Senior", "Master's", "PhD", "Recent Grad"]); grad_year = c5.selectbox("Grad Year *", ["-- Select --", "2026", "2027", "2028", "2029", "2030"])
                c6, c7, c8 = st.columns(3); work_auth = c6.selectbox("Work Auth *", ["-- Select --", "US Citizen / Permanent Resident", "F-1 Visa (OPT / CPT)", "Requires Sponsorship"]); city_state = c7.text_input("City, State *"); phone = c8.text_input("US Phone *")
                personal_email, resume_pdf = st.text_input("Personal Email *"), st.file_uploader("Upload Resume (PDF) *", type=["pdf"])
                if st.button("Start Interview", type="primary", use_container_width=True):
                    if not all([full_name.strip(), university.strip(), major.strip(), class_standing != "-- Select --", grad_year != "-- Select --", work_auth != "-- Select --", city_state.strip(), personal_email.strip(), phone.strip(), resume_pdf]):
                        st.warning("Please complete all required fields (*) and upload your PDF resume.")
                    else:
                        resume_url, resume_text = upload_and_parse_resume(resume_pdf, verified_edu)
                        stu = db.table("students").upsert({"full_name": full_name.strip(), "edu_email": verified_edu, "personal_email": personal_email.strip().lower(), "phone": phone.strip(), "university": university.strip(), "major": major.strip(), "class_standing": class_standing, "grad_year": grad_year, "work_authorization": work_auth, "city_state": city_state.strip(), "resume_url": resume_url}, on_conflict="edu_email").execute().data[0]
                        if db.table("interviews").select("id").eq("student_id", stu["id"]).eq("job_id", selected_job["id"]).execute().data:
                            st.error("⚠️ You have already applied for this role. Please open **Student Status & Offer Signing** to check your application.")
                        else:
                            q1 = f"Hi {stu['full_name'].split()[0]}! Welcome to InterAction. To kick things off, what drew you to the {selected_job['role_title']} role at {selected_job['company_name']}?"
                                                      st.session_state.update(student=stu, job=selected_job, resume_text=resume_text, messages=[{"role": "assistant", "content": q1}], interview_active=True); st.rerun()
    with st.expander("🛡️ Program FAQ, Data Privacy & 3-Step Timeline"):
        st.markdown("**3-Step Timeline:** 1. Verify .edu → 2. 8-Min Structured Interview → 3. Receive & Sign Offer\n- **WorkStudy Hours:** Flexible 2–3 hrs/day, 3 days/week around classes.\n- **Data Privacy:** Resumes and .edu records are encrypted in Supabase and used strictly for InterAction placement.")

with tab_status:
    st.subheader("Check Application Status & Sign Offer")
    v_edu = st.session_state.get("verified_edu")
    if not v_edu:
        s_in = st.text_input("Enter your verified .edu email:", placeholder="jtaylor@stanford.edu").strip().lower()
        if st.button("Send Verification Code", type="primary", key="st_send"):
            if "@" in s_in and s_in.endswith(".edu"):
                st.session_state.update(st_otp=send_edu_otp(s_in), st_email=s_in, st_ts=time.time(), st_tries=0); st.rerun()
            else:
                st.warning("Please enter a valid .edu email address.")
        if st.session_state.get("st_otp"):
            st.success(f"Code sent to {st.session_state.st_email} (expires in 10 mins).")
            c_in = st.text_input("Enter 6-Digit Code *", max_chars=6, key="st_code")
            if st.button("Verify & View Status", type="primary", key="st_ver"):
                if time.time() - st.session_state.get("st_ts", 0) > 600 or st.session_state.get("st_tries", 0) >= 5:
                    st.error("Code expired. Click Send Verification Code again.")
                elif c_in.strip() == st.session_state.st_otp:
                    st.session_state.verified_edu = st.session_state.st_email; st.rerun()
                else:
                    st.session_state.st_tries = st.session_state.get("st_tries", 0) + 1; st.error("Invalid code.")
    else:
        st.caption(f"Verified as {v_edu}")
        stu_rows = db.table("students").select("*").eq("edu_email", v_edu).execute().data
        if not stu_rows:
            st.warning("No student record found for that .edu email.")
        else:
            stu = stu_rows[0]
            apps = db.table("interviews").select("*, jobs(*)").eq("student_id", stu["id"]).order("created_at", desc=True).execute().data
            if not apps:
                st.info("No interviews submitted yet.")
            for a in apps:
                job = a.get("jobs") or {"role_title": "WorkStudy Associate", "company_name": "InterAction"}
                with st.container(border=True):
                    st.markdown(f"**{job['role_title']} @ {job['company_name']}** — Status: `{a.get('employment_status', 'Under Review')}`")
                    if a.get("employment_status") == "Offer Extended":
                        if st.button("✍️ Review & Sign Offer Letter", key=f"sign_{a['id']}", type="primary"):
                            show_offer_popup(stu, job, a)
                    elif a.get("employment_status") == "Hired (Offer Signed)":
                        st.success(f"Signed by **{a.get('signed_name')}** on {(a.get('signed_at') or '')[:10]}")
                        pdf_signed = generate_offer_letter_pdf(stu, job, a.get("signed_name", ""), (a.get("signed_at') or '')[:10])
                        st.download_button("⬇️ Download Countersigned Offer PDF", pdf_signed, f"Signed_Offer_{stu['full_name'].replace(' ', '_')}.pdf", "application/pdf", key=f"dl_{a['id']}")
