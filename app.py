import random, re
from datetime import datetime
import streamlit as st
from pypdf import PdfReader
from engine import get_db, render_header, _send_mail, run_workstudy_interview
from offer_pdf import generate_offer_pdf

st.set_page_config(page_title="InterAction WorkStudy Portal", page_icon="🎓", layout="centered")
render_header("InterAction WorkStudy Portal", "Washington, D.C. • Paid Remote & Virtual Roles for U.S. University Students")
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
        now = datetime.utcnow()
        pdf_bytes = generate_offer_pdf(s["full_name"], j["role_title"], j.get("pay_rate", "$22.00/hr"), sig.strip(), now.strftime("%B %d, %Y"))
        db.table("interviews").update({"employment_status": "Hired (Offer Signed)", "signed_name": sig.strip(), "signed_at": now.isoformat()}).eq("id", row["id"]).execute()
        _send_mail(st.secrets["YOUR_GMAIL"], f"Offer Signed: {s['full_name']}", f"{s['full_name']} ({s['edu_email']}) signed for {j['role_title']}.")
        st.session_state[f"pdf_{row['id']}"] = pdf_bytes; st.rerun()
    if f"pdf_{row['id']}" in st.session_state:
        st.success("Offer countersigned! Download your PDF copy below.")
        st.download_button("⬇️ Download Countersigned Offer PDF", st.session_state[f"pdf_{row['id']}"], "InterAction_Offer_Letter.pdf", "application/pdf")

if st.session_state.view == "apply":
    if not st.session_state.get("student"):
        st.info("**3-Step Process:** `1. Verify .edu Email` → `2. Upload Resume & 6-Stage AI Interview` → `3. Receive & Sign Offer`")
        if "otp_email" not in st.session_state:
            f1, f2 = st.columns(2)
            name, uni = f1.text_input("Full Name *"), f2.text_input("U.S. University *")
            f3, f4 = st.columns(2)
            email, phone = f3.text_input("University Email (.edu) *"), f4.text_input("Phone Number *")
            if st.button("Send 6-Digit Verification Code", type="primary"):
                if not all([name.strip(), uni.strip(), phone.strip()]) or not re.match(r"^[^@\s]+@[^@\s]+\.edu$", email.strip(), re.I):
                    st.error("Complete all fields and enter a valid .edu email.")
                else:
                    code = f"{random.randint(100000, 999999)}"
                    st.session_state.update({"otp_code": code, "otp_email": email.strip().lower(), "reg": {"full_name": name.strip(), "university": uni.strip(), "edu_email": email.strip().lower(), "phone": phone.strip()}})
                    _send_mail(st.session_state["otp_email"], "InterAction Verification Code", f"Your 6-digit verification code is: {code}")
                    st.rerun()
        else:
            st.success(f"6-digit code sent to **{st.session_state['otp_email']}**")
            code_in = st.text_input("Enter 6-digit code", max_chars=6)
            b1, b2 = st.columns(2)
            if b1.button("Verify Code", type="primary", use_container_width=True):
                if code_in.strip() == st.session_state["otp_code"]:
                    existing = db.table("students").select("*").eq("edu_email", st.session_state["otp_email"]).execute().data
                    st.session_state["student"] = existing[0] if existing else db.table("students").insert(st.session_state["reg"]).execute().data[0]
                    st.rerun()
                st.error("Invalid verification code.")
            if b2.button("🔄 Change email / Resend code", use_container_width=True):
                for k in ("otp_code", "otp_email", "reg"): st.session_state.pop(k, None)
                st.rerun()
        with st.expander("❓ Student Trust & Program FAQ"):
            st.markdown("- **Official Program:** Paid remote WorkStudy positions hosted by **InterAction (Washington, D.C.)**.\n- **Flexible Hours:** 2–3 hrs/day, 3 days/week around your class schedule.\n- **Fast Turnaround:** Complete a 6-stage AI interview (~5 mins); qualified candidates receive an offer email within 15 minutes.")
    else:
        stu = st.session_state["student"]
        jobs = db.table("jobs").select("*").eq("is_active", True).execute().data or []
        job_map = {f"{j['role_title']} ({j.get('pay_rate', '$22.00/hr')})": j for j in jobs}
        job = job_map[st.selectbox("Select an Open US WorkStudy Role", list(job_map.keys()))]
        st.caption(job.get("job_description", ""))
        dup = db.table("interviews").select("id").eq("student_id", stu["id"]).eq("job_id", job["id"]).execute().data
        if dup:
            st.warning("You have already applied for this role. Click **Student Status & Offer Signing** above to track your status.")
        elif "msgs" not in st.session_state:
            pdf = st.file_uploader("Upload Resume (PDF)", type=["pdf"])
            if st.button("Start 6-Stage AI Interview", type="primary", disabled=not pdf):
                txt = "\n".join(p.extract_text() or "" for p in PdfReader(pdf).pages)
                path = f"{stu['id']}_{int(datetime.utcnow().timestamp())}.pdf"
                db.storage.from_("resumes").upload(path, pdf.getvalue(), {"content-type": "application/pdf"})
                url = db.storage.from_("resumes").get_public_url(path)
                db.table("students").update({"resume_url": url}).eq("id", stu["id"]).execute()
                q1 = run_workstudy_interview([], txt, job)
                st.session_state.update({"res_txt": txt, "active_job": job, "msgs": [{"role": "assistant", "content": q1}]})
                st.rerun()
        else:
            st.warning("⚠️ **Active Interview:** Do not refresh, close this browser tab, or switch apps on mobile until all 6 stages are finished.")
            for m in st.session_state["msgs"]: st.chat_message(m["role"]).write(m["content"])
            if ans := st.chat_input("Type your answer..."):
                st.session_state["msgs"].append({"role": "user", "content": ans})
                reply = run_workstudy_interview(st.session_state["msgs"], st.session_state["res_txt"], st.session_state["active_job"])
                st.session_state["msgs"].append({"role": "assistant", "content": reply})
                if len([m for m in st.session_state["msgs"] if m["role"] == "user"]) >= 6:
                    for k in ("msgs", "res_txt", "active_job"): st.session_state.pop(k, None)
                    st.session_state.view = "status"; st.query_params["view"] = "status"
                st.rerun()
else:
    lookup = st.text_input("Enter your .edu email to view status & sign offer", value=(st.session_state.get("student") or {}).get("edu_email", ""))
    if lookup:
        stu_rows = db.table("students").select("id").eq("edu_email", lookup.strip().lower()).execute().data
        if stu_rows:
            apps = db.table("interviews").select("*, students(*), jobs(*)").eq("student_id", stu_rows[0]["id"]).order("created_at", desc=True).execute().data or []
            for a in apps:
                with st.container(border=True):
                    st.subheader(a["jobs"]["role_title"])
                    st.write(f"**Status:** `{a['employment_status']}` | **Applied:** {(a.get('created_at') or '')[:10]}")
                    if a["employment_status"] == "Offer Extended" and st.button("✍️ Review & Sign Offer Letter", key=f"s_{a['id']}", type="primary"):
                        sign_offer_dialog(a)
