import streamlit as st
from engine import get_db, render_header, ask_gemini, build_system_prompt, score_and_save_interview

st.set_page_config(page_title="Interaction Campus | US Student Recruiting", page_icon="🎓", layout="centered")
render_header("Interaction Campus", "Connecting US University & College Talent with Top Employers")

db = get_db()

if "interview_active" not in st.session_state:
    st.session_state.interview_active = False

if not st.session_state.interview_active:
    jobs = db.table("jobs").select("*").eq("is_active", True).order("created_at", desc=True).execute().data
    if not jobs:
        st.info("No open roles are currently posted. Please check back soon!")
        st.stop()

    st.subheader("1. Select an Open Role")
    job_map = {f"{j['role_title']} — {j['company_name']} ({j['location']} • {j['role_type']})": j for j in jobs}
    selected_label = st.selectbox("Available Internships & Entry-Level Roles", list(job_map.keys()))
    selected_job = job_map[selected_label]
    with st.expander("View Role Description", expanded=True):
        st.write(selected_job["job_description"])

    st.subheader("2. Student Profile & .edu Verification")
    st.write("Please complete all required fields (*) below to begin your structured interview.")
    with st.container(border=True):
        c1, c2 = st.columns(2)
        full_name = c1.text_input("Full Name *", placeholder="e.g., Jordan Taylor")
        edu_email = c2.text_input("US University Email (.edu) *", placeholder="jtaylor@stanford.edu")
        c3, c4 = st.columns(2)
        university = c3.text_input("University / College Name *", placeholder="e.g., University of Michigan")
        major = c4.text_input("Major / Field of Study *", placeholder="e.g., Computer Science")
        c5, c6, c7 = st.columns(3)
        class_standing = c5.selectbox("Class Standing *", ["-- Select --", "Freshman", "Sophomore", "Junior", "Senior", "Master's", "PhD", "Recent Grad"])
        grad_year = c6.selectbox("Graduation Year *", ["-- Select --", "2026", "2027", "2028", "2029", "2030"])
        work_auth = c7.selectbox("Work Authorization *", ["-- Select --", "US Citizen / Permanent Resident", "F-1 Visa (OPT / CPT)", "Requires Sponsorship"])
        c8, c9, c10 = st.columns(3)
        city_state = c8.text_input("Current City, State *", placeholder="e.g., Austin, TX")
        personal_email = c9.text_input("Personal Email *", placeholder="jordan@gmail.com")
        phone = c10.text_input("US Phone Number *", placeholder="e.g., (512) 555-0199")

        start_btn = st.button("Start AI Interview", type="primary", use_container_width=True)

    if start_btn:
        e_mail, p_mail = edu_email.strip().lower(), personal_email.strip().lower()
        valid_edu = "@" in e_mail and e_mail.endswith(".edu")
        ready = all([full_name.strip(), e_mail, university.strip(), major.strip(), class_standing != "-- Select --", grad_year != "-- Select --", work_auth != "-- Select --", city_state.strip(), p_mail, phone.strip()])
        if not ready:
            st.warning("Please fill in all required fields (*) before starting.")
        elif not valid_edu:
            st.warning("Please enter a valid US college or university email ending in .edu.")
        else:
            res = db.table("students").upsert({
                "full_name": full_name.strip(), "edu_email": e_mail, "personal_email": p_mail,
                "phone": phone.strip(), "university": university.strip(), "major": major.strip(),
                "class_standing": class_standing, "grad_year": grad_year,
                "work_authorization": work_auth, "city_state": city_state.strip(),
            }, on_conflict="edu_email").execute()
            st.session_state.student = res.data[0]
            st.session_state.job = selected_job
            st.session_state.interview_active = True
            st.session_state.messages = [{
                "role": "assistant",
                "content": f"Hello {full_name.strip()}, welcome to Interaction. I will be conducting your interview today for the **{selected_job['role_title']}** position at **{selected_job['company_name']}**.\n\nTo get started, please introduce yourself and share what drew you to this opportunity."
            }]
            st.rerun()

else:
    student, job = st.session_state.student, st.session_state.job
    st.info(f"**Candidate:** {student['full_name']} ({student['university']})  |  **Role:** {job['role_title']} @ {job['company_name']}")
    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.write(m["content"])

    if st.session_state.get("submitted_done"):
        st.success("Your interview has been submitted to the hiring team. You may now close this window.")
        if st.button("Browse Other Open Roles"):
            for k in ["interview_active", "messages", "submitted_done"]:
                st.session_state.pop(k, None)
            st.rerun()
    elif prompt := st.chat_input("Type your response here..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)
        convo = "\n".join(f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}" for m in st.session_state.messages)
        with st.chat_message("assistant"):
            with st.spinner("Interviewer is reviewing your response..."):
                try:
                    reply = ask_gemini(convo, system_instruction=build_system_prompt(student, job))
                except Exception as e:
                    st.session_state.messages.pop()
                    st.warning(f"Connection hiccup—please send your answer again. ({e})")
                    st.stop()
            st.write(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
        if "Thank you for completing your interview with Interaction." in reply:
            with st.spinner("Submitting your interview and scorecard..."):
                score_and_save_interview(student, job, st.session_state.messages)
                st.session_state.submitted_done = True
                st.rerun()
