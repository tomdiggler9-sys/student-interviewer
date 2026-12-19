import smtplib
from email.message import EmailMessage
import streamlit as st
import pandas as pd
from engine import get_db, render_header

st.set_page_config(page_title="Employer Dashboard | Interaction Campus", page_icon="🏢", layout="wide")
render_header("Employer Recruiter Portal", "Manage US Campus Roles, Candidate Statuses & Student Records")

if not st.session_state.get("employer_auth"):
    pwd = st.text_input("Enter Employer / Admin Passcode", type="password")
    if st.button("Unlock Dashboard", type="primary"):
        if pwd == st.secrets.get("EMPLOYER_PASSCODE", "Interaction2026"):
            st.session_state.employer_auth = True
            st.rerun()
        else:
            st.error("Incorrect passcode.")
    st.stop()

def notify_student_status(student, job, new_status):
    sender = st.secrets["YOUR_GMAIL"].strip()
    pwd = st.secrets["GMAIL_APP_PASSWORD"].replace(" ", "").strip()
    msg = EmailMessage()
    msg["Subject"] = f"Application Update: {job['role_title']} at {job['company_name']}"
    msg["From"] = sender
    msg["To"] = student["edu_email"]
    if student.get("personal_email"):
        msg["Cc"] = student["personal_email"]
    msg.set_content(
        f"Hello {student['full_name']},\n\n"
        f"Your application status for {job['role_title']} at {job['company_name']} has been updated to: {new_status}.\n\n"
        "Our recruitment team will reach out shortly with any next steps.\n\n"
        "Best regards,\nInteraction Campus Recruitment Team"
    )
    with smtplib.SMTP_SSL(".".join(["smtp", "gmail", "com"]), 465, timeout=30) as smtp:
        smtp.login(sender, pwd)
        smtp.send_message(msg)

db = get_db()
tab1, tab2, tab3 = st.tabs(["📊 Ranked Candidate Pipeline", "🎓 Registered Student Directory", "➕ Post a New US Role"])

with tab1:
    rows = db.table("interviews").select("*, students(*), jobs(*)").order("overall_score", desc=True).execute().data
    if not rows:
        st.info("No student interviews completed yet.")
    else:
        flat = []
        for r in rows:
            s, j = r.get("students") or {}, r.get("jobs") or {}
            flat.append({
                "Status": r.get("employment_status") or "Under Review",
                "Score": r["overall_score"],
                "AI Decision": r["recommendation"],
                "Student": s.get("full_name"),
                "University": s.get("university"),
                "Major": s.get("major"),
                "Standing": f"{s.get('class_standing')} ({s.get('grad_year')})",
                "Work Auth": s.get("work_authorization"),
                "Role": f"{j.get('role_title')} @ {j.get('company_name')}",
                "EDU Email": s.get("edu_email"),
                "Personal Email": s.get("personal_email"),
                "Phone": s.get("phone"),
                "City/State": s.get("city_state"),
                "_raw": r,
            })
        df = pd.DataFrame(flat)

        c1, c2, c3 = st.columns([2, 2, 1])
        status_opts = ["Under Review", "Shortlisted", "2nd Round Interview", "Offer Extended", "Hired", "Rejected"]
        status_filter = c1.multiselect("Filter by Employment Status", status_opts, default=status_opts)
        min_score = c2.slider("Minimum AI Score", 0.0, 10.0, 0.0, 0.5)
        export_df = df[df["Status"].isin(status_filter) & (df["Score"] >= min_score)].drop(columns=["_raw"])
        c3.write("")
        c3.download_button("⬇️ Export CSV", export_df.to_csv(index=False).encode("utf-8"), "student_applications.csv", "text/csv", use_container_width=True)

        filtered = df[df["Status"].isin(status_filter) & (df["Score"] >= min_score)]
        st.dataframe(export_df, use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("Update Employment Status & Inspect Transcript")
        names = [f"{row['Student']} ({row['University']}) — {row['Role']} [{row['Status']}]" for _, row in filtered.iterrows()]
        if names:
            pick = st.selectbox("Select Candidate", names)
            chosen = filtered.iloc[names.index(pick)]["_raw"]
            s_info, j_info = chosen["students"], chosen["jobs"]

            u1, u2, u3 = st.columns([2, 1, 1])
            curr_idx = status_opts.index(chosen.get("employment_status")) if chosen.get("employment_status") in status_opts else 0
            new_status = u1.selectbox("Employment Status", status_opts, index=curr_idx)
            send_alert = u2.checkbox("Email student update", value=False)
            u3.write("")
            if u3.button("Save Status", type="primary", use_container_width=True):
                db.table("interviews").update({"employment_status": new_status}).eq("id", chosen["id"]).execute()
                if send_alert:
                    try:
                        notify_student_status(s_info, j_info, new_status)
                    except Exception as e:
                        st.warning(f"Status saved, but email failed: {e}")
                st.success(f"Updated {s_info['full_name']} to **{new_status}**!")
                st.rerun()

            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown("### AI Hiring Scorecard")
                st.write(chosen["ai_evaluation"])
            with col_b:
                st.markdown("### Full Interview Transcript")
                for m in chosen["transcript"]:
                    st.markdown(f"**{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}:** {m['content']}")

with tab2:
    st.subheader("All Logged-In & Verified .edu Students")
    students = db.table("students").select("*").order("created_at", desc=True).execute().data
    if not students:
        st.info("No students have registered yet.")
    else:
        sdf = pd.DataFrame(students).drop(columns=["id"], errors="ignore")
        st.download_button("⬇️ Download All Student Logins (CSV)", sdf.to_csv(index=False).encode("utf-8"), "verified_edu_students.csv", "text/csv")
        st.dataframe(sdf, use_container_width=True, hide_index=True)

with tab3:
    st.subheader("Publish a New Internship or Entry-Level Role")
    with st.form("new_job_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        company = c1.text_input("Company Name *", placeholder="e.g., Acme Corp")
        role = c2.text_input("Role Title *", placeholder="e.g., Product Management Intern")
        c3, c4, c5 = st.columns(3)
        loc = c3.text_input("Location *", placeholder="e.g., San Francisco, CA or Remote (US)")
        rtype = c4.selectbox("Role Type *", ["Summer Internship", "Fall/Spring Co-op", "Part-Time Campus Role", "Full-Time Entry Level"])
        emp_email = c5.text_input("Recruiter Email *", placeholder="recruiting@company.com")
        desc = st.text_area("Job Description & Key Skills *", height=140, placeholder="Describe day-to-day responsibilities and tools/skills the AI should test for...")
        if st.form_submit_button("Publish Role to Student Job Board", type="primary"):
            if all([company.strip(), role.strip(), loc.strip(), emp_email.strip(), desc.strip()]):
                db.table("jobs").insert({
                    "company_name": company.strip(), "role_title": role.strip(),
                    "location": loc.strip(), "role_type": rtype,
                    "job_description": desc.strip(), "employer_email": emp_email.strip(),
                }).execute()
                st.success(f"Published **{role}** at **{company}**! It is now live on the student job board.")
            else:
                st.warning("Please complete all fields before publishing.")

