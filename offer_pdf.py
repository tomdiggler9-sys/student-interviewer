import io, datetime
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors

def generate_offer_letter_pdf(student, job, signed_name="", signed_date=""):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    w, h = letter
    p = c.beginPath()
    p.moveTo(0, h); p.lineTo(w, h); p.lineTo(w, h - 75); p.lineTo(0, h - 105); p.close()
    c.setFillColor(colors.HexColor("#9bc58d")); c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#a61c3c")); c.setFont("Helvetica-Bold", 22); c.drawString(45, h - 48, "InterAction")
    c.setFillColor(colors.black); c.setFont("Helvetica", 9); c.drawString(45, h - 72, "1400 16th Street NW, Suite 210, Washington, D.C. 20036 | www.interaction.org")
    y = h - 132
    c.setFont("Helvetica", 10); c.drawString(45, y, datetime.date.today().strftime("%B %d, %Y")); y -= 24
    c.setFont("Helvetica-Bold", 14); c.drawCentredString(w / 2, y, "Employment Offer Letter"); y -= 22
    c.setFont("Helvetica-Bold", 10); c.drawString(45, y, f"Dear {student['full_name']},"); y -= 18
    desc_clean = job["job_description"].replace("\n", " ")[:92]
    lines = [
        f"On behalf of InterAction, we are pleased to formally offer you the position of {job['role_title']},",
        "reporting directly to Dr. Luciano Sacco, Resource Development Manager, pursuant to our approved",
        "WorkStudy program agreement. We were impressed by your qualifications and interview performance,",
        "and we are confident your contributions will be a valuable addition to our organization.",
        "This offer is contingent upon satisfactory completion of standard pre-employment verification.", "",
        "Position Details:",
        f"  • Position Title: {job['role_title']} ({job['role_type']})",
        "  • Work Arrangement & Schedule: Part-Time, Remote/Virtual (2–3 hours daily, 3 days per week)",
        "  • Compensation: $20–$30 per hour (commensurate with task complexity and performance bonuses)", "",
        "Position Overview & Core Responsibilities:",
        f"  • {desc_clean}",
        "  • Drafting, organizing, and managing professional email and written correspondence",
        "  • Supporting financial documentation, research, and operational record-keeping under supervision",
        "  • Maintaining strict confidentiality and data security across all assigned tasks", "",
        "Equipment, Compensation Disbursement & Compliance:",
        "You are required to maintain reliable access to a laptop or desktop computer and a reachable phone.",
        "Compensation and approved task-related funds are disbursed via secure Electronic Check (E-Check)",
        "with mobile deposit instructions. Acceptance requires adherence to all confidentiality, information",
        "security, and workplace conduct standards.", "",
        "Acknowledgment & Acceptance:",
        "By signing below, I acknowledge and accept the terms and conditions of this offer and commit to",
        "performing the duties of this role with integrity and professionalism.", "",
        f"Employee Signature: {signed_name or '___________________________'}      Date: {signed_date or '___________________'}",
    ]
    c.setFont("Helvetica", 9.5)
    for line in lines:
        c.drawString(45, y, line)
        y -= 14.5
    c.showPage(); c.save()
    return buf.getvalue()
