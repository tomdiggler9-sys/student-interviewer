import io, csv
import streamlit as st
from engine import get_db, render_header, send_offer_email, process_due_offers

st.set_page_config(page_title="Employer Dashboard | InterAction", page_icon="🏢", layout="wide")
render_header("Employer Recruiting Dashboard", "InterAction WorkStudy Program — Candidate Pipeline & Role Management")
process_due_offers()
db = get_db()

if not st.session_state.get("emp_auth"):
    pwd = st.text_input("Enter Employer Passcode:", type="password")
    if st.button("Unlock Dashboard", type="primary"):
        if pwd == st.secrets["EMPLOYER_PASSCODE"].strip():
            st.session_state.emp_auth = True; st.rerun()
        st.error("Invalid passcode.")
    st.stop()

t_pipe, t_stu, t_post, t_clicks = st.tabs(["📊 Ranked Candidate Pipeline", "🎓 Registered Student Directory", "➕ Post & Manage Roles", "👀 Link Clicks"])

with t_pipe:
    rows = db.table("interviews").select("*, students(*), jobs(*)").order("overall_score", desc=True).execute().data or []
    f_status = st.selectbox("Filter by Status", ["All", "Under Review", "Pending Offer", "Offer Extended", "Hired (Offer Signed)"])
    filtered = [r for r in rows if f_status == "All" or r.get("employment_status") == f_status]
    if filtered:
        buf = io.StringIO(); w = csv.writer(buf)
        w.writerow(["Name", "University", "Edu Email", "Role", "Score", "Recommendation", "Status", "Signed Name", "Signed Date"])
        for r in filtered:
            s, j = r.get("students") or {}, r.get("jobs") or {}
            w.writerow([s.get("full_name"), s.get("university"), s.get("edu_email"), j.get("role_title"), r.get("overall_score"), r.get("recommendation"), r.get("employment_status"), r.get("signed_name", ""), (r.get("signed_at") or "")[:10]])
        st.download_button("⬇️ Export Pipeline CSV", buf.getvalue(), "InterAction_Candidates.csv", "text/csv")

    for r in filtered:
        s, j = r.get("students") or {}, r.get("jobs") or {}
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 2, 2])
            c1.markdown(f"**{s.get('full_name')}** ({s.get('university')}) • `{r.get('overall_score')}/10` (`{r.get('recommendation')}`)\n\nRole: **{j.get('role_title')}** • Email: {s.get('edu_email')} • Phone: {s.get('phone')}")
            statuses = ["Under Review", "Pending Offer", "Offer Extended", "Hired (Offer Signed)", "Rejected"]
            cur = r.get("employment_status") if r.get("employment_status") in statuses else "Under Review"
            new_st = c2.selectbox("Status", statuses, index=statuses.index(cur), key=f"st_{r['id']}")
            if c2.button("Update Status", key=f"upd_{r['id']}"):
                db.table("interviews").update({"employment_status": new_st}).eq("id", r["id"]).execute(); st.toast("Updated!"); st.rerun()
            if cur == "Under Review" and c3.button("✉️ Approve & Email Offer Now", key=f"ovr_{r['id']}", type="primary"):
                send_offer_email(s, j)
                db.table("interviews").update({"offer_sent": True, "employment_status": "Offer Extended"}).eq("id", r["id"]).execute()
                st.success(f"Offer emailed to {s.get('edu_email')}!"); st.rerun()
            if s.get("resume_url"): c3.link_button("📄 View Resume PDF", s["resume_url"])
            if c3.button("🗑️ Delete Test Entry", key=f"del_{r['id']}"):
                db.table("interviews").delete().eq("id", r["id"]).execute(); st.rerun()
            with st.expander("View AI Evaluation & Full Transcript"):
                st.text(r.get("ai_evaluation", ""))
                for m in (r.get("transcript") or []): st.markdown(f"**{m['role'].title()}:** {m['content']}")

with t_stu:
    students = db.table("students").select("*").order("created_at", desc=True).execute().data or []
    st.metric("Total Verified US Students", len(students))
    st.dataframe(students, use_container_width=True)

with t_post:
    existing_jobs = db.table("jobs").select("*").order("created_at", desc=True).execute().data or []
    known_cols = set(existing_jobs[0].keys()) if existing_jobs else None
    with st.form("new_job_form"):
        st.subheader("Post a New US Role")
        c1, c2 = st.columns(2)
        role_title, company_name = c1.text_input("Role Title *", placeholder="WorkStudy Research Assistant"), c2.text_input("Organization *", value="InterAction")
        c3, c4, c5 = st.columns(3)
        location, role_type, pay_rate = c3.text_input("Location *", value="Remote / Virtual (US)"), c4.text_input("Schedule *", value="Part-Time (2–3 hrs/day, 3 days/wk)"), c5.text_input("Pay Rate *", value="$22.00/hr")
        job_desc = st.text_area("Role Overview & Responsibilities *")
        if st.form_submit_button("Publish Role", type="primary"):
            if all([role_title.strip(), company_name.strip(), location.strip(), role_type.strip(), pay_rate.strip(), job_desc.strip()]):
                raw = {"role_title": role_title.strip(), "company_name": company_name.strip(), "location": location.strip(), "role_type": role_type.strip(), "pay_rate": pay_rate.strip(), "job_description": job_desc.strip(), "is_active": True}
                payload = {k: v for k, v in raw.items() if not known_cols or k in known_cols}
                try:
                    db.table("jobs").insert(payload).execute()
                    st.success("Role published!"); st.rerun()
                except Exception as e:
                    st.error(f"DB Error: {getattr(e, 'message', str(e))} | {getattr(e, 'details', '')}")
            else:
                st.warning("Please fill in all fields.")

    st.divider()
    st.subheader("Manage Existing Roles")
    for j in existing_jobs:
        with st.expander(f"{'🟢' if j.get('is_active') else '⚪'} {j['role_title']} — {j.get('pay_rate', '')}"):
            ed_title = st.text_input("Title", value=j["role_title"], key=f"jt_{j['id']}")
            ed_pay = st.text_input("Pay Rate", value=j.get("pay_rate") or "", key=f"jp_{j['id']}")
            ed_desc = st.text_area("Description", value=j.get("job_description") or "", key=f"jd_{j['id']}")
            ed_act = st.checkbox("Active (visible to students)", value=bool(j.get("is_active")), key=f"ja_{j['id']}")
            b1, b2 = st.columns(2)
            if b1.button("💾 Save Changes", key=f"js_{j['id']}", type="primary"):
                try:
                    payload = {k: v for k, v in {"role_title": ed_title.strip(), "pay_rate": ed_pay.strip(), "job_description": ed_desc.strip(), "is_active": ed_act}.items() if k in j}
                    db.table("jobs").update(payload).eq("id", j["id"]).execute()
                    st.toast("Role updated!"); st.rerun()
                except Exception as e:
                    st.error(f"Supabase error: {e}")
            if b2.button("🗑️ Delete Role", key=f"jx_{j['id']}"):
                try:
                    db.table("jobs").delete().eq("id", j["id"]).execute(); st.rerun()
                except Exception:
                    db.table("jobs").update({"is_active": False}).eq("id", j["id"]).execute()
                    st.warning("Role has linked interviews—archived instead."); st.rerun()
with t_clicks:
    try:
        clicks = db.table("link_clicks").select("*").order("clicked_at", desc=True).limit(200).execute().data or []
        src_filter = st.selectbox("Filter by Source / Tag", ["All", "handshake", "linkedin", "email", "qr_flyer", "view=status"])
        shown = [c for c in clicks if src_filter == "All" or src_filter in (c.get("query_params") or "").lower()]
        st.metric("Tracked Link Clicks", len(shown))
        if shown:
            st.dataframe(shown, use_container_width=True)
        else:
            st.info("No matching link clicks yet.")
    except Exception as e:
        st.error(f"Link clicks table error: {getattr(e, 'message', str(e))}")

