import re, datetime
import streamlit as st
from engine import (
    get_db, render_header, _send_mail, send_edu_otp, upload_and_parse_resume,
    ask_gemini, build_system_prompt, CLOSING_MESSAGE, score_and_save_interview, process_due_offers
)
from offer_pdf import generate_offer_letter_pdf

st.set_page_config(page_title="InterAction WorkStudy Portal", page_icon="🎓", layout="centered")
render_header("InterAction WorkStudy Portal", "Washington, D.C. • Paid Remote & Virtual Roles for U.S. University Students")
process_due_offers()
db = get_db()

if "view" not in st.session_state:
    st.session_state.view = "status" if st.query_params.get("view") == "status" else "apply"

c1, c2 = st.columns(2)
if c1.button("📋 Browse Roles & Apply", use_container_width=True, type="primary" if st.session_state.view == "apply" else "secondary"):
    st.session_state.view = "apply"; st.query_params.clear(); st.rerun()
if c2.button("✍️ Student Status & Offer Signing", use_container_width=True, type="primary" if st.session_state.view == "status" else "secondary"):
    st.session_state.view = "status"; st.query_params["view"] = "status"; st.rerun()

@st.dialog("✍️ Sign Conditional Employment Offer")
def sign_offer_dialog(row):
    s, j = row["students"], row["jobs"]
    st.write(f"**Role:** {j['role_title']} | **Pay:** {j.get('pay_rate', '$22.00/hr')}")
    sig = st.text_input("Type your full legal name to e-sign:")
    if st.button("Confirm & Sign Offer", type="primary", disabled=not sig.strip()):
        now = datetime.datetime.now(datetime.timezone.utc)
        today = now.strftime("%B %d, %Y")
        try: pdf_bytes = generate_offer_letter_pdf(s, j, signed_name=sig.strip(), signed_date=today)
        except TypeError: pdf_bytes = generate_offer_letter_pdf(s, j)
        db.table("interviews").update({"employment_status": "Hired (Offer Signed)", "signed_name": sig.strip(), "signed_at": now.isoformat()}).eq("id", row["id"]).execute()
        _send_mail(st.secrets["YOUR_GMAIL"], f"Offer Signed: {s['full_name']}", f"{s['full_name']} ({s['edu_email']}) signed the offer for {j['role_title']}.")
        st.session_state[f"pdf_{row['id']}"] = pdf_bytes; st.rerun()
    if f"pdf_{row['id']}" in st.session_state:
        st.success("Offer countersigned! Download your PDF below.")
        st.download_button("⬇️ Download Offer Letter PDF", st.session_state[f"pdf_{row['id']}"], f"InterAction_Offer_{s['full_name'].replace(' ', '_')}.pdf", "application/pdf")

if st.session_state.view == "apply":
    if not st.session_state.get("student"):
        st.info("**3-Step Timeline:** `1. Verify .edu Email` → `2. Upload Resume & 6-Stage AI Interview` → `3. Receive & Sign Offer`")
        if "otp_email" not in st.session_state:
            with st.form("reg_form"):
                a1, a2 = st.columns(2)
                full_name, university = a1.text_input("Full Name *"), a2.text_input("U.S. University *")
                a3, a4 = st.columns(2)
                major, class_standing = a3.text_input("Major *"), a4.selectbox("Class Standing *", ["Freshman", "Sophomore", "Junior", "Senior", "Graduate Student"])
                a5, a6 = st.columns(2)
                grad_year, city_state = a5.text_input("Graduation Year *", placeholder="2027"), a6.text_input("City, State *", placeholder="Washington, DC")
                a7, a8 = st.columns(2)
                edu_email, phone = a7.text_input("University Email (.edu) *"), a8.text_input("Phone Number *")
                personal_email = st.text_input("Personal Email (Optional, for offer CC)")
                if st.form_submit_button("Send 6-Digit Verification Code", type="primary"):
                    if not all([full_name.strip(), university.strip(), major.strip(), grad_year.strip(), city_state.strip(), phone.strip()]) or not re.match(r"^[^@\s]+@[^@\s]+\.edu$", edu_email.strip(), re.I):
                        st.error("Complete all required fields and enter a valid .edu email.")
                    else:
                        clean_edu = edu_email.strip().lower()
                        code = send_edu_otp(clean_edu)
                        st.session_state.update({"otp_code": code, "otp_email": clean_edu, "reg": {"full_name": full_name.strip(), "university": university.strip(), "major": major.strip(), "class_standing": class_standing, "grad_year": grad_year.strip(), "city_state": city_state.strip(), "edu_email": clean_edu, "phone": phone.strip(), "personal_email": personal_email.strip() or None}})
                        st.rerun()
        else:
            st.success(f"6-digit code sent to **{st.session_state['otp_email']}**")
            code_in = st.text_input("Enter 6-digit code", max_chars=6)
            b1, b2 = st.columns(2)
            if b1.button("Verify Code", type="primary", use_container_width=True):
                if code_in.strip() == st.session_state["otp_code"]:
                    ex = db.table("students").select("*").eq("edu_email", st.session_state["otp_email"]).execute().data
                    st.session_state["student"] = ex[0] if ex else db.table("students").insert(st.session_state["reg"]).execute().data[0]
                    st.rerun()
                st.error("Invalid code.")
            if b2.button("🔄 Change email / Resend code", use_container_width=True):
                for k in ("otp_code", "otp_email", "reg"): st.session_state.pop(k, None)
                st.rerun()
        with st.expander("❓ Student Trust & Program FAQ"):
            st.markdown("- **Official Program:** Remote WorkStudy positions hosted by **InterAction (Washington, D.C.)**.\n- **Flexible Schedule:** 2–3 hrs/day, 3 days/week designed around semester coursework.\n- **Fast Review:** 6-stage AI interview (~5 mins); qualified applicants receive an offer email within 15 minutes.")
    else:
        stu = st.session_state["student"]
        jobs = db.table("jobs").select("*").eq("is_active", True).execute().data or []
        job_map = {f"{j['role_title']} ({j.get('pay_rate', '$22.00/hr')})": j for j in jobs}
        job = job_map[st.selectbox("Select an Open US WorkStudy Role", list(job_map.keys()))]
        st.caption(job.get("job_description", ""))
        if db.table("interviews").select("id").eq("student_id", stu["id"]).eq("job_id", job["id"]).execute().data:
            st.warning("You have already applied for this role. Switch to **Student Status & Offer Signing** above to check your status.")
        elif "msgs" not in st.session_state:
            pdf = st.file_uploader("Upload Resume (PDF)", type=["pdf"])
            if st.button("Start 6-Stage AI Interview", type="primary", disabled=not pdf):
                res_url, res_txt = upload_and_parse_resume(pdf, stu["edu_email"])
                db.table("students").update({"resume_url": res_url}).eq("id", stu["id"]).execute()
                q1 = f"Welcome {stu['full_name']}! Thanks for applying for the {job['role_title']} role at {job['company_name']}. To kick things off, what drew you to this WorkStudy position?"
                st.session_state.update({"res_txt": res_txt, "active_job": job, "msgs": [{"role": "assistant", "content": q1}]})
                st.rerun()
        else:
            st.warning("⚠️ **Active Interview:** Do not refresh, close this browser tab, or switch apps on mobile until your interview finishes.")
            for m in st.session_state["msgs"]: st.chat_message(m["role"]).write(m["content"])
            if ans := st.chat_input("Type your response..."):
                st.session_state["msgs"].append({"role": "user", "content": ans})
                convo = "\n".join(f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}" for m in st.session_state["msgs"])
                reply = ask_gemini(f"{convo}\nInterviewer:", build_system_prompt(stu, st.session_state["active_job"], st.session_state["res_txt"]))
                st.session_state["msgs"].append({"role": "assistant", "content": reply})
                if CLOSING_MESSAGE[:40] in reply or len([m for m in st.session_state["msgs"] if m["role"] == "user"]) >= 6:
                    score_and_save_interview(stu, st.session_state["active_job"], st.session_state["msgs"])
                    for k in ("msgs", "res_txt", "active_job"): st.session_state.pop(k, None)
                    st.session_state.view = "status"; st.query_params["view"] = "status"
                st.rerun()
else:
    lookup = st.text_input("Enter your .edu email to view status & sign offer", value=(st.session_state.get("student") or {}).get("edu_email", ""))
    if lookup:
        stu_rows = db.table("students").select("id").eq("edu_email", lookup.strip().lower()).execute().data
        for a in (db.table("interviews").select("*, students(*), jobs(*)").eq("student_id", stu_rows[0]["id"]).order("created_at", desc=True).execute().data if stu_rows else []):
            with st.container(border=True):
                st.subheader(a["jobs"]["role_title"])
                st.write(f"**Status:** `{a['employment_status']}` | **Applied:** {(a.get('created_at') or '')[:10]}")
                if a["employment_status"] == "Offer Extended" and st.button("✍️ Review & Sign Offer Letter", key=f"s_{a['id']}", type="primary"):
                    sign_offer_dialog(a)
