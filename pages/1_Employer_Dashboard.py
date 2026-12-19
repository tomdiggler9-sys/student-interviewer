import streamlit as st
import pandas as pd
from engine import get_db, render_header

st.set_page_config(page_title="Employer Dashboard | Interaction Campus", page_icon="🏢", layout="wide")
render_header("Employer Recruiter Portal", "Post US Campus Roles & Review Ranked .edu Candidates")

if not st.session_state.get("employer_auth"):
    pwd = st.text_input("Enter Employer / Admin Passcode", type="password")
    if st.button("Unlock Dashboard", type="primary"):
        if pwd == st.secrets.get("EMPLOYER_PASSCODE", "Interaction2026"):
            st.session_state.employer_auth = True
            st.rerun()
        else:
            st.error("Incorrect passcode.")
    st.stop()

db = get_db()
tab1, tab2 = st.tabs(["📊 Ranked Candidate Pipeline", "➕ Post a New US Role"])

with tab1:
    rows = db.table("interviews").select("*, students(*), jobs(*)").order("overall_score", desc=True).execute().data
    if not rows:
        st.info("No student interviews completed yet.")
    else:
        flat = []
        for r in rows:
            s, j = r.get("students") or {}, r.get("jobs") or {}
            flat.append({
                "Score": r["overall_score"],
                "Decision": r["recommendation"],
                "Student": s.get("full_name"),
                "University": s.get("university"),
                "Major": s.get("major"),
                "Standing": f"{s.get('class_standing')} ({s.get('grad_year')})",
                "Work Auth": s.get("work_authorization"),
                "Role": f"{j.get('role_title')} @ {j.get('company_name')}",
                "Email": s.get("edu_email"),
                "Phone": s.get("phone"),
                "_raw": r,
            })
        df = pd.DataFrame(flat)
        c1, c2 = st.columns(2)
        rec_filter = c1.multiselect("Filter by Recommendation", ["Strong Hire", "Consider", "Do Not Proceed"], default=["Strong Hire", "Consider", "Do Not Proceed"])
        min_score = c2.slider("Minimum AI Score", 0.0, 10.0, 0.0, 0.5)
        filtered = df[df["Decision"].isin(rec_filter) & (df["Score"] >= min_score)]

        st.dataframe(filtered.drop(columns=["_raw"]), use_container_width=True, hide_index=True)

        st.subheader("Inspect Candidate Scorecard & Transcript")
        names = [f"{row['Student']} ({row['University']}) — {row['Role']} [{row['Score']}/10]" for _, row in filtered.iterrows()]
        if names:
            pick = st.selectbox("Select Candidate", names)
            chosen = filtered.iloc[names.index(pick)]["_raw"]
            col_a, col_b = st.columns([1, 1])
            with col_a:
                st.markdown("### AI Hiring Scorecard")
                st.write(chosen["ai_evaluation"])
            with col_b:
                st.markdown("### Full Interview Transcript")
                for m in chosen["transcript"]:
                    st.markdown(f"**{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}:** {m['content']}")

with tab2:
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
