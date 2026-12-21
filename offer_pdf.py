import io, datetime
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors

def generate_offer_letter_pdf(student, job, signed_name="", signed_date=""):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    w, h = letter
    today = datetime.date.today()
    start_dt = (today + datetime.timedelta(days=7)).strftime("%B %d, %Y")
    exp_dt = (today + datetime.timedelta(days=5)).strftime("%B %d, %Y")
    pay = job.get("pay_rate") or "$22.00 per hour"

    p = c.beginPath()
    p.moveTo(0, h); p.lineTo(w, h); p.lineTo(w, h - 72); p.lineTo(0, h - 100); p.close()
    c.setFillColor(colors.HexColor("#9bc58d")); c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#a61c3c")); c.setFont("Helvetica-Bold", 22); c.drawString(45, h - 46, "InterAction")
    c.setFillColor(colors.black); c.setFont("Helvetica", 9); c.drawString(45, h - 68, "1400 16th Street NW, Suite 210, Washington, D.C. 20036  |  WorkStudy Recruitment")

    y = h - 125
    c.setFont("Helvetica", 9.5); c.drawString(45, y, f"Date: {today.strftime('%B %d, %Y')}   |   Candidate: {student['full_name']} ({student['university']})"); y -= 22
    c.setFont("Helvetica-Bold", 13); c.drawCentredString(w / 2, y, "CONDITIONAL EMPLOYMENT OFFER LETTER"); y -= 20
    c.setFont("Helvetica-Bold", 10); c.drawString(45, y, f"Dear {student['full_name']},"); y -= 16

    c.setStrokeColor(colors.HexColor("#cccccc")); c.setFillColor(colors.HexColor("#f8f9fa"))
    c.rect(45, y - 78, w - 90, 74, fill=1, stroke=1); c.setFillColor(colors.black)
    box_lines = [
        f"Role & Classification: {job['role_title']} ({job['role_type']}, Non-Exempt Hourly)",
        "Supervisor: Dr. Luciano Sacco, Resource Development Manager",
        "Schedule & Location: Part-Time, Remote/Virtual (2–3 hours daily, 3 days per week; 6–9 hrs/wk)",
        f"Compensation: {pay} (paid bi-weekly via direct deposit / approved payroll method)",
        f"Tentative Start Date: {start_dt}   |   Offer Expiration Date: {exp_dt}",
    ]
    by = y - 16
    for bl in box_lines:
        c.setFont("Helvetica-Bold" if "Role" in bl or "Compensation" in bl else "Helvetica", 9)
        c.drawString(55, by, bl); by -= 14
    y -= 94

    desc_clean = job["job_description"].replace("\n", " ")[:95]
    lines = [
        "On behalf of InterAction, we are pleased to extend this conditional offer for the WorkStudy placement",
        "summarized above. Following a review of your academic background and structured interview, we believe",
        "your skills will add strong value to our team. This offer is contingent upon standard pre-employment",
        "verification and confirmation of active university enrollment.", "",
        "Core Responsibilities & Remote Expectations:",
        f"  • {desc_clean}",
        "  • Preparing, organizing, and maintaining written correspondence, research briefs, and records",
        "  • Collaborating asynchronously via email/video check-ins and meeting agreed weekly milestones",
        "  • Maintaining strict confidentiality and data security across all organizational materials", "",
        "Terms, Equipment & At-Will Status:",
        "You will use your personal computer and reliable internet connection for remote tasks. Employment",
        "with InterAction is at-will under District of Columbia guidelines, meaning either you or InterAction",
        "may end the placement at any time, with or without cause or advance notice.",
    ]
    c.setFont("Helvetica", 9.5)
    for line in lines:
        c.drawString(45, y, line); y -= 14

    y -= 28
    c.setFont("Helvetica-Bold", 9.5); c.drawString(45, y, "Acknowledgment & Electronic Acceptance:"); y -= 15
    c.setFont("Helvetica", 9.5); c.drawString(45, y, f"Please sign below on or before {exp_dt} to accept this offer under the terms outlined above."); y -= 34
    c.setFont("Helvetica-Bold", 9.5); c.drawString(45, y, "Dr. Luciano Sacco"); c.drawString(305, y, f"Candidate: {signed_name or '___________________________'}")
    y -= 14
    c.setFont("Helvetica", 9); c.drawString(45, y, "Resource Development Manager, InterAction"); c.drawString(305, y, f"Date Signed: {signed_date or '___________________'}")
    c.showPage(); c.save()
    return buf.getvalue()
