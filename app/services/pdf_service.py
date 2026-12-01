import os
import io
import uuid
import base64
from datetime import datetime
from flask import current_app
from werkzeug.utils import secure_filename
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
)
from app.services.storage_service import upload_local_file_to_cloudinary

def _sig_image_or_placeholder(data_url, placeholder_text, body_style, width=135, height=38):
    if data_url and "," in data_url:
        try:
            _, encoded = data_url.split(",", 1)
            sig_bytes = base64.b64decode(encoded)
            return Image(io.BytesIO(sig_bytes), width=width, height=height)
        except Exception:
            pass
    return Paragraph(f"<i>{placeholder_text}</i>", body_style)


def _draw_js_header_and_footer(canvas, doc, initials=""):
    """Draws the centered JS watermark, top JS Private Property header, and bottom page/initials footer."""
    canvas.saveState()
    width, height = A4

    logo_path = os.path.join(current_app.root_path, "static", "img", "js_logo.png")

    # 1. Centered Faint Watermark
    canvas.saveState()
    canvas.setFillAlpha(0.08)
    wm_width, wm_height = 280, 220
    wm_x = (width - wm_width) / 2
    wm_y = (height - wm_height) / 2
    if os.path.exists(logo_path):
        canvas.drawImage(logo_path, wm_x, wm_y, width=wm_width, height=wm_height, preserveAspectRatio=True, mask="auto")
    else:
        canvas.setFillColor(colors.HexColor("#334155"))
        canvas.setFont("Times-Bold", 140)
        canvas.drawCentredString(width / 2, height / 2 - 40, "JS")
    canvas.restoreState()

    # 2. Top-Left Header Logo
    if os.path.exists(logo_path):
        canvas.drawImage(logo_path, 45, height - 80, width=68, height=54, preserveAspectRatio=True, mask="auto")
    else:
        canvas.setFillColor(colors.HexColor("#334155"))
        canvas.roundRect(45, height - 68, 52, 38, 6, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Times-Bold", 18)
        canvas.drawCentredString(71, height - 56, "JS")

    # 3. Centered Underlined Header Text
    canvas.setFillColor(colors.HexColor("#1e293b"))
    canvas.setFont("Helvetica-Bold", 12)
    title_text = "JS PRIVATE PROPERTY"
    canvas.drawCentredString(width / 2 + 12, height - 48, title_text)
    text_w = canvas.stringWidth(title_text, "Helvetica-Bold", 12)
    canvas.setLineWidth(1)
    canvas.line((width / 2 + 12) - text_w / 2, height - 51, (width / 2 + 12) + text_w / 2, height - 51)

    # 4. Bottom Page Number & Initials Footer
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor("#334155"))
    canvas.drawString(45, 32, f"{doc.page} | P a g e")

    if initials:
        footer_label = f"Initials by all parties:  {initials}"
        canvas.drawRightString(width - 45, 32, footer_label)
        canvas.line(width - 135, 30, width - 45, 30)

    canvas.restoreState()


def generate_lease_agreement_pdf(enquiry_data, app_data, sig_bundle):
    leases_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "leases")
    os.makedirs(leases_dir, exist_ok=True)

    clean_tenant = secure_filename(enquiry_data["student_name"].strip().replace(" ", "_"))
    filename = f"{clean_tenant}_Lease_Agreement_{uuid.uuid4().hex[:6]}.pdf"
    file_path = os.path.join(leases_dir, filename)

    doc = SimpleDocTemplate(
        file_path,
        pagesize=A4,
        leftMargin=45,
        rightMargin=45,
        topMargin=92,
        bottomMargin=50,
    )

    styles = getSampleStyleSheet()
    title_center = ParagraphStyle(
        "LeaseTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    center_sub = ParagraphStyle(
        "LeaseCenterSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    sec_heading = ParagraphStyle(
        "LeaseSec",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=9.8,
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "LeaseBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.7,
        leading=12,
        spaceAfter=4,
    )

    sec1 = app_data.get("section_1_applicant", {})
    sec2 = app_data.get("section_2_academic", {})
    id_number = sec1.get("id_passport", "N/A")
    student_number = sec2.get("student_number", "N/A")
    domicile_address = sec1.get("home_address", "N/A")
    dynamic_property = f"{enquiry_data['property_name']} — {enquiry_data['address']}, {enquiry_data['city']}"
    monthly_rent = enquiry_data.get("monthly_rent", "4900.00")

    story = []
    story.append(Paragraph("LEASE AGREEMENT", title_center))
    story.append(Paragraph("Between", center_sub))
    story.append(Paragraph("<b><u>JUMA SUDDY</u></b><br/>(&ldquo;the Landlord / Lessor&rdquo;)", center_sub))
    story.append(Paragraph("Of", center_sub))
    story.append(Paragraph(f"<b><u>{dynamic_property}</u></b><br/>(&ldquo;Leased Property&rdquo;)", center_sub))
    story.append(Paragraph("And", center_sub))
    story.append(
        Paragraph(
            f"<b>Name:</b> <u>{enquiry_data['student_name']}</u> &nbsp;&nbsp; <b>ID Number:</b> <u>{id_number}</u><br/>"
            f"<b>Student Number:</b> <u>{student_number}</u> &nbsp;&nbsp; <b>Room:</b> <u>{enquiry_data['room_label']} ({enquiry_data['room_type']})</u><br/>"
            "(&ldquo;the Tenant / Lessee&rdquo;)",
            center_sub,
        )
    )
    story.append(Spacer(1, 6))

    clauses = [
        ("1. LEASE", "The Landlord hereby lets to the Tenant who hereby rents a room or room sharing, together with fixed improvements, on the terms and conditions set out hereinafter."),
        ("2. LEASE PERIOD", "The Lease is for a fixed term period. The lease shall commence on <b>01 February 2026</b> and terminate on <b>30 November 2026</b>, unless terminated earlier in accordance with the provisions of this Lease."),
        ("3. RENTAL", f"3.1 The rent shall be <b>R5200</b> per month for the 2026 academic year or for the period as stipulated in clause 2.<br/>"
         "3.2 All non-funded Tenants are eligible for a discount. Should the Tenant acquire funding via Bursary or Financial Aid scheme during the lease period, the aforementioned discount is forfeited and the Tenant shall be liable for the amount as stipulated in clause 3.1.<br/>"
         "3.3 Arrangements can be made to pay the amount in clause 3.1 in instalments. The instalments must be paid in advance on the 1st day of every month.<br/>"
         "3.4 A pro-rata payment of <b>R 350.00</b> per day will be due and payable by Tenants who take occupancy of the leased premises outside of the aforementioned lease period. The pro-rata payments are payable in advance.<br/>"
         "3.5 Tenants who applied for a Bursary or Financial Aid are required to present written confirmation of the approval of such applications to the Landlord. Tenants failing to present such confirmation are liable to pay monthly rental instalments due until said written confirmation of approval is provided. Any outstanding amounts not covered by the Bursary or Financial Aid will be due and payable by the Tenant.<br/>"
         "3.6 All refunds on credits will only be done at the end of the lease period once all outstanding accounts (including pro-rata payments, rental, printing and laundry) have been settled in full."),
        ("4. USE OF LEASED PREMISES", "The Leased Premises shall be used exclusively for residential accommodation purposes by the Tenant and is always subject to the House Rules. The Tenant shall have reasonable use of common areas having regard to other Tenants, and shall not use or permit the premises to be used for illegal or improper purposes or in a manner creating nuisance, disturbance, or inconvenience. The Tenant and any invitees/visitors undertake to comply with the House Rules and other measures imposed by the Landlord."),
        ("5. SUB-LETTING, CESSION AND ASSIGNMENT", "The Tenant shall not be entitled to sub-let or permit any third party to occupy the premises, nor cede and assign any of his/her rights and obligations in respect of this Lease."),
        ("6. VALUE-ADDED TAX (VAT)", "No VAT is charged by the Landlord to the Tenant in terms of this agreement and the rental payable is exclusive of VAT."),
        ("7. WATER, ELECTRICITY AND INTERNET SERVICES", "The Landlord will be responsible for payment of water, electricity supply, and internet services subject to service provider availability. The Landlord reserves the right to impose extra charges per month for abuse or excessive usage. During water restrictions, Tenants may be required to provide water for personal consumption if a grey water system is installed and must use any shower devices provided (penalties apply for non-compliance). All electronic devices must be registered at the office; non-registered devices will be blocked."),
        ("8. CONDITION OF LEASED PREMISES &amp; NOTIFICATION OF DEFECTS", "The Tenant shall within three (3) days of commencement notify the Landlord in writing of any defects of the Leased Premises and its contents, failing which the Tenant is deemed to have received them in good condition. Upon receipt of notice, the Landlord shall remedy notified defects as soon as reasonably possible."),
        ("9. GENERAL DUTIES OF THE TENANT", "The Tenant shall: (a) maintain the Leased Premises in substantially the same condition; (b) prevent blockage of sewerage, water pipes, or drains; (c) ensure vehicles do not obstruct traffic or driveways; (d) make no alterations or additions; (e) dispose of waste in designated refuse bins; (f) not interfere with or overload electrical installations; (g) permit Landlord access at all times for stored items, inspections, or viewings; (h) bring and safeguard own cooking utensils, crockery, cutlery, and bedding; (i) remove all personal items at lease end (unremoved items will be discarded); and (j) obtain Landlord permission to store items after the lease period at Tenant's own risk and cost."),
        ("10. LAUNDRY FACILITIES", "Laundry facilities are available at a fee determined by management and used at Tenant's own risk. Tenants must provide own appropriate washing powder and fabric softener (grating solid soap is prohibited). Washing may only be hung in designated areas, and machines/dryers may only be used between 07h00 and 19h00. Bursary/Financial Aid Tenants are allotted four (4) free loads per month (excluding tumble dry); unused loads forfeit monthly and are non-refundable and non-transferable."),
        ("11. HOUSE RULES SUMMARY", "All facilities are for exclusive Tenant use. No pets allowed. WhatsApp group participation is compulsory. No alcohol, non-prescription drugs, or smoking under roof-covered areas (including hookah pipes). Visitors must be pre-arranged with management, report to the office, and are prohibited between 23h00 and 08h00; no opposite-gender visitors in bedrooms, no unauthorised parties, and no unauthorised sleepovers. Kitchens, bathrooms, and rooms must be kept clean; no dirty dishes overnight (unwashed dishes will be disposed of); random inspections may result in a cleaning team at Tenant's cost. No furniture removal; cooking only in kitchens; no foreign objects or sanitary products flushed in toilets. Possession of firearms or weapons is strictly prohibited. No heating appliances allowed (will be confiscated). No unreasonably loud noise/music or unauthorised large movie/music downloads. Rooms, cupboards, and windows must be locked/closed when absent; keys may never be lent out; tampering with security or firefighting equipment is a criminal offence. The House Rules form an integral part of this Lease."),
        ("12. ABANDONED PERSONAL PROPERTY", "Personal property remaining more than six (6) months after lease expiration/termination without a storage agreement is deemed abandoned and may be sold or disposed of by the Landlord. Storage without prior agreement incurs a fee of <b>R 250.00 per month</b>."),
        ("13. GENERAL DUTIES AND RIGHTS OF THE LANDLORD", "The Landlord is responsible for maintaining interior, exterior, and common areas (fair wear and tear excepted), building insurance, access control, and security measures, and is entitled to reasonable access for inspections and repairs."),
        ("14. CANCELLATION", "The Landlord may cancel the Lease if the Tenant fails to pay rent within 7 days of due date, fails to remedy a breach within 7 days of written notice, or commits a third breach of the Lease or House Rules (entitling immediate termination and ejectment). This is a fixed-term agreement with no option to cancel prior to end date; early cancellation requires one month's notice, forfeits advance payments, holds Tenant liable until a replacement occupies the room, and incurs a cancellation fee equal to <b>10%</b> of the annual rental in clause 3.1."),
        ("15. INDEMNITY AND LIABILITY OF LANDLORD", "The Tenant may not hold the Landlord responsible for loss, injury, or damage caused by defects, fire, theft, disrepair, delayed repairs, force majeure, other tenants, or service interruptions, nor withhold or delay rent for any reason. Any court-granted claim is limited to direct damages only."),
        ("16. COMPLIANCE WITH LAWS &amp; KEYS", "The Tenant shall comply with all Government, Provincial, and Municipal laws and by-laws. Full sets of keys must be returned upon termination; misplaced keys are replaced at the Tenant's expense."),
        ("17. INDULGENCES, NO REPRESENTATION, JOINT LIABILITY &amp; JURISDICTION", "No relaxation or indulgence prejudices the Landlord's rights. No outside representations apply unless recorded herein. Multiple tenants in a room bear joint and several liability. The Landlord may institute proceedings in any Magistrate's Court having jurisdiction, and legal costs incidental to this Lease are borne by the Tenant. The Tenant is responsible for acts/omissions of their invitees, and payment obligations survive termination."),
        ("18. DOMICILE AND NOTICES", f"The Tenant selects the following physical address as their <i>domicilium citandi et executandi</i> for receiving legal notices:<br/><b><u>{domicile_address}</u></b>"),
    ]

    for heading, text in clauses:
        story.append(Paragraph(f"<b>{heading}</b>", sec_heading))
        story.append(Paragraph(text, body_style))

    story.append(Spacer(1, 14))
    today_day = datetime.now().strftime("%d")
    today_month = datetime.now().strftime("%B")
    story.append(
        Paragraph(
            f"Signed at <b><u>{enquiry_data['city']}</u></b> on this <b><u>{today_day}</u></b> day of <b><u>{today_month}</u></b> 2026",
            body_style,
        )
    )
    story.append(Spacer(1, 12))

    landlord_sig_flowable = _sig_image_or_placeholder(
        sig_bundle.get("landlord_signature"),
        "Awaiting Landlord Signature",
        body_style,
    )
    tenant_sig_flowable = _sig_image_or_placeholder(
        sig_bundle.get("tenant_signature"),
        "___________________________",
        body_style,
    )
    witness_sig_flowable = _sig_image_or_placeholder(
        sig_bundle.get("witness_signature"),
        "___________________________",
        body_style,
    )

    sig_rows = [
        [Paragraph("<b>LANDLORD (PRINT):</b>", body_style), Paragraph("<u>JUMA SUDDY</u>", body_style)],
        [Paragraph("<b>LANDLORD (SIGNATURE):</b>", body_style), landlord_sig_flowable],
        [Paragraph("<b>TENANT (PRINT):</b>", body_style), Paragraph(f"<u>{enquiry_data['student_name']}</u>", body_style)],
        [Paragraph("<b>TENANT (SIGNATURE):</b>", body_style), tenant_sig_flowable],
        [Paragraph("<b>WITNESS (PRINT):</b>", body_style), Paragraph(f"<u>{sig_bundle.get('witness_name') or 'N/A'}</u>", body_style)],
        [Paragraph("<b>WITNESS (SIGNATURE):</b>", body_style), witness_sig_flowable],
    ]

    sig_table = Table(sig_rows, colWidths=[155, 340])
    sig_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    story.append(sig_table)
    story.append(Spacer(1, 10))

    audit_parts = [
        f"Tenant ({enquiry_data['student_name']}) & Witness ({sig_bundle.get('witness_name', 'N/A')}) signed on {sig_bundle.get('tenant_signed_at', '')} (IP {sig_bundle.get('tenant_ip', '')})"
    ]
    if sig_bundle.get("landlord_signed_at"):
        audit_parts.append(f"Landlord (Juma Suddy) countersigned on {sig_bundle['landlord_signed_at']} (IP {sig_bundle.get('landlord_ip', '')})")

    story.append(
        Paragraph(
            f"<font size='7.5' color='#64748b'>Electronic Audit Trail: {' | '.join(audit_parts)}.</font>",
            body_style,
        )
    )

    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_js_header_and_footer(c, d),
        onLaterPages=lambda c, d: _draw_js_header_and_footer(c, d),
    )

    return upload_local_file_to_cloudinary(file_path, "leases", public_id=os.path.splitext(filename)[0])



def generate_terms_declaration_pdf(enquiry_data, sig_bundle):
    leases_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "leases")
    os.makedirs(leases_dir, exist_ok=True)

    clean_tenant = secure_filename(enquiry_data["student_name"].strip().replace(" ", "_"))
    filename = f"{clean_tenant}_Terms_Declaration_{uuid.uuid4().hex[:6]}.pdf"
    file_path = os.path.join(leases_dir, filename)

    doc = SimpleDocTemplate(
        file_path,
        pagesize=A4,
        leftMargin=45,
        rightMargin=45,
        topMargin=92,
        bottomMargin=50,
    )

    styles = getSampleStyleSheet()
    sec_heading = ParagraphStyle(
        "TermsHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        spaceBefore=6,
        spaceAfter=6,
    )
    sub_heading = ParagraphStyle(
        "TermsSub",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        spaceBefore=6,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "TermsBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12.5,
        spaceAfter=5,
    )

    story = []
    story.append(Paragraph("TERMS AND CONDITIONS / DECLARATION", sec_heading))
    story.append(Paragraph("<b>By signing below, you acknowledge your agreement to the following:</b>", body_style))

    story.append(Paragraph("Terms and Conditions", sub_heading))
    terms_clauses = [
        "1. I declare that the information I have given in this application form is true and correct to the best of my knowledge. I understand that JS PROPERTIES reserves the right to verify the correctness of the information provided. If such information is found to be false, inaccurate or misleading, acceptance of this application can be revoked and could lead to the cancellation of my lease agreement.",
        "2. I agree to pay a non-refundable admin fee of <b>100%</b> from the deposit in the event of this application being accepted by the Landlord.",
        "3. I understand that should my NSFAS/Bursary application be unsuccessful, my parent/guardian/sponsor (see Section 3 of application) will be liable for the full outstanding amount due for the year.",
    ]
    for clause in terms_clauses:
        story.append(Paragraph(clause, body_style))

    story.append(Spacer(1, 6))
    story.append(Paragraph("Consent to Process Personal Information", sub_heading))
    consent_clauses = [
        "1. I hereby consent to JS PRIVATE PROPERTY RESIDENCE, its duly authorized agent, Accountability and its data providers to process my personal information and conduct background verification checks including, but not limited to: credit, criminal, ID verification and consumer trace.",
        "2. I am aware that, for the purposes of criminal background checks, my fingerprints will be captured and stored for a reasonable period.",
        "3. I authorize the communication of the results of background checks to JS PRIVATE PROPERTY.",
        "4. I consent to the information and documents provided in this application being used for continued verification purposes for the duration of my engagement with JS PRIVATE PROPERTY.",
        "5. I understand that consideration of my application for accommodation is conditioned on the results of a reference check regarding my payment history.",
        "6. I am aware that in processing my information, JS PRIVATE PROPERTY may have access to personal information of mine that is sensitive, including information about criminal behavior and my credit history.",
        "7. I understand that consideration of my application for accommodation is conditioned on the results of a reference check regarding my payment history and conduct at previous place(s) of residence. I hereby authorize JS PRIVATE PROPERTY to investigate such payment history and conduct by contacting my former landlord(s) or the Student Landlord Forum. I further authorize JS PRIVATE PROPERTY to share results of such investigation with the Student Landlord Forum.",
        "8. I am aware that any information provided to JS PRIVATE PROPERTY will be disclosed to me upon request.",
    ]
    for clause in consent_clauses:
        story.append(Paragraph(clause, body_style))

    story.append(Spacer(1, 16))

    tenant_sig_flowable = _sig_image_or_placeholder(
        sig_bundle.get("tenant_signature"),
        "___________________________",
        body_style,
        width=140,
        height=40,
    )

    today_str = datetime.now().strftime("%d/%m/%Y")
    sig_rows = [
        [Paragraph("<b>Applicant Name &amp; Surname:</b>", body_style), Paragraph(f"<u>{enquiry_data['student_name']}</u>", body_style)],
        [Paragraph("<b>Applicant Signature:</b>", body_style), tenant_sig_flowable],
        [Paragraph("<b>Date Signed:</b>", body_style), Paragraph(f"<u>{today_str}</u>", body_style)],
    ]

    sig_table = Table(sig_rows, colWidths=[165, 330])
    sig_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(sig_table)
    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            f"<font size='7.5' color='#64748b'>Electronic Audit Trail: Signed by {enquiry_data['student_name']} on {sig_bundle.get('tenant_signed_at', '')} from IP {sig_bundle.get('tenant_ip', '')}.</font>",
            body_style,
        )
    )

    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_js_header_and_footer(c, d),
        onLaterPages=lambda c, d: _draw_js_header_and_footer(c, d),
    )

    return upload_local_file_to_cloudinary(file_path, "leases", public_id=os.path.splitext(filename)[0])



def generate_house_rules_pdf(enquiry_data, sig_bundle):
    leases_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "leases")
    os.makedirs(leases_dir, exist_ok=True)

    clean_tenant = secure_filename(enquiry_data["student_name"].strip().replace(" ", "_"))
    filename = f"{clean_tenant}_House_Rules_{uuid.uuid4().hex[:6]}.pdf"
    file_path = os.path.join(leases_dir, filename)

    doc = SimpleDocTemplate(
        file_path,
        pagesize=A4,
        leftMargin=45,
        rightMargin=45,
        topMargin=92,
        bottomMargin=55,
    )

    styles = getSampleStyleSheet()
    title_center = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    sec_heading = ParagraphStyle(
        "SecHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10,
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "RuleBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=12,
        spaceAfter=4,
    )
    cell_style = ParagraphStyle(
        "CellText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.2,
        leading=10.5,
    )
    cell_bold = ParagraphStyle(
        "CellBold",
        parent=cell_style,
        fontName="Helvetica-Bold",
    )

    tenant_initials = sig_bundle.get("tenant_initials", "")
    landlord_initials = sig_bundle.get("landlord_initials", "")
    footer_initials = f"{landlord_initials} / {tenant_initials}" if landlord_initials else tenant_initials

    story = []
    story.append(Paragraph("HOUSE RULES<br/>(JS PRIVATE PROPERTY)", title_center))
    story.append(
        Paragraph(
            f"<b>Property:</b> {enquiry_data['property_name']} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Room:</b> {enquiry_data['room_label']} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Tenant:</b> {enquiry_data['student_name']}",
            body_style,
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<u>1. Rent rules includes the following:</u>", sec_heading))

    table_rows = [
        [Paragraph("<b>No.</b>", cell_bold), Paragraph("<b>Facility provided</b>", cell_bold), Paragraph("<b>Comments / House Rules</b>", cell_bold)],
        ["1", "Electricity", "Switch off ALL appliances not in use."],
        ["1.1", "Stove", "Always switch off stove on the main switch. Gas must always be switched off."],
        ["1.2", "Microwave", "Keep microwave clean after use."],
        ["2", "Loadshedding lights", "Light is provided during 2-hour power cuts. Loadshedding bulbs must be kept charged so they light when there is no power."],
        ["3", "Water", "Use water sparingly. Close taps after use."],
        ["4", "Fridge", "Do NOT put metal (pots, bowls, mugs) or hot/boiling food in the fridge. Only room-temperature items may be placed inside."],
        ["5", "Deep Freezer", "Separate meat into small portions before placing in the freezer so you only defrost what you need."],
        ["6", "Microwave", "Do NOT boil eggs or cook raw food in the microwave. Only use to warm or defrost food."],
        ["7", "Bin Bags", "Bin bags are provided for indoor bins. Bins must not be used without a bin bag placed inside."],
        ["8", "Sanitary Bins in bathrooms", "Ensure all sanitary material is wrapped in plastic before disposing in the sanitary bin. Keep a bin bag inside at all times."],
        ["8.1", "Showers &amp; Basin", "No hair shall be left in the shower. Shower &amp; basin must always be clean after use."],
        ["9", "Garbage collection", "Place tied bin bags in the outside larger bin. Garbage collection is Monday/Tuesday; all indoor trash must be taken out Sunday night."],
        ["10", "Stove", "Ensure that you clean the stove every time after use."],
        ["11", "Cooking during Loadshedding", "Facilities allow cooking and making tea/coffee even during a power blackout."],
        ["12", "Pots", "Wash pots after every use; if soaking is needed, wash before bedtime."],
        ["13", "Plates, cups, cutlery", "Kitchen must be clean before going to bed. Wash, dry, and pack items away. Do NOT pour food down the sink."],
        ["14", "Liquid soap &amp; kitchen cleaner", "Tenants must purchase their own kitchen cleaning detergents."],
        ["15", "Bathroom cleaning gel", "Clean the bathroom and toilet after every use."],
        ["16", "Washing Machine &amp; Iron", "Use once a week with full loads. Only Auto washing powder may be used. No wet clothes on top of the machine."],
        ["17", "WiFi (Fibre connection)", "Fast Fibre internet is provided. No streaming movies/series during class hours so online classes are uninterrupted."],
        ["18", "WiFi Back-up power", "Internet remains uninterrupted during loadshedding."],
        ["19", "Bed &amp; mattress", "Bed &amp; mattress provided. Ensure bedding and mattress are protected and left clean."],
        ["20", "Iron", "Availed upon request for control purposes."],
        ["21", "Desk &amp; chair", "Dedicated study desk &amp; chair provided for your use."],
        ["24", "Transport to campus", "CPUT Shuttle services available at central pick-up point."],
    ]

    formatted_table_data = [table_rows[0]]
    for no, fac, rule in table_rows[1:]:
        formatted_table_data.append([Paragraph(no, cell_style), Paragraph(fac, cell_style), Paragraph(rule, cell_style)])

    rules_table = Table(formatted_table_data, colWidths=[35, 130, 340], repeatRows=1)
    rules_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
            ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#64748b")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ])
    )
    story.append(rules_table)
    story.append(Spacer(1, 10))

    sections = [
        ("2. Quiet Enjoyment", "The Tenant shall peacefully and quietly enjoy the premises. No loud music is permitted during the week. Weekend music must cease by 9:00 PM, and any request to lower volume must be adhered to immediately."),
        ("3. Conflict Resolution", "Housemates must resolve disagreements respectfully in good faith or escalate to the Landlord for a binding decision. Any tenant who damages a housemate's property must compensate or replace the damaged items."),
        ("4. Privacy", "As required by law, the Landlord may enter the tenant's room only: (a) in an emergency; (b) to perform necessary or agreed repairs/inspections; (c) if premises are abandoned; (d) pursuant to a court order; or (e) to inspect rule compliance."),
        ("5. Health", "No party shall be held liable for loss or damages resulting from bodily injury, illness, or death unless caused by gross negligence or contravention of law."),
        ("6. Cleaning", "Common areas, kitchen, and bathrooms must be cleaned after every use in accordance with the house cleaning roster. Personal rooms must be swept and vacuumed at least once a week. Food must be stored in airtight containers."),
        ("7. Guests", "No more than 2 guests at a time unless approved by the Landlord. No overnight stays without prior Landlord permission (an extra R400 per night applies if approved). No visitors of the opposite gender are permitted in private bedrooms at any time."),
        ("8. Smoking", "Strictly no smoking is allowed anywhere on the premises."),
        ("9. Pets", "No pets are allowed inside the house or in the backyard."),
        ("10. Alcohol Use", "No alcohol may be brought onto or consumed on the premises."),
        ("11. Drug Use", "The use or possession of any illegal drugs on the premises is strictly prohibited and will result in immediate eviction and reporting to the authorities."),
        ("12. Use of Electric Gadgets", "Cell phones, laptops, and hair dryers are permitted. Electric heaters are strictly prohibited; any other appliance requires prior Landlord permission."),
        ("13. Respect of Religious Backgrounds", "The Tenant agrees to act respectfully and refrain from behaviour regarding food or beverages that undermines or offends fellow occupants' religious beliefs."),
        ("14. Gender Based Violence (GBV) Awareness", "The Tenant undertakes to refrain from any direct or indirect physical, emotional, verbal, racial, or tribal actions categorized as GBV, and respects every person's right to converse without implying consent."),
    ]

    for heading, text in sections:
        story.append(Paragraph(f"<u><b>{heading}</b></u>", sec_heading))
        story.append(Paragraph(text, body_style))

    story.append(PageBreak())
    story.append(Paragraph("<u><b>15. Agreement</b></u>", sec_heading))
    story.append(Paragraph("By signing this agreement, I fully understand and take responsibility that:", body_style))
    story.append(Spacer(1, 6))

    clauses = [
        "I'm responsible for washing my dishes, pots and keeping the kitchen clean",
        "I'm responsible for always keeping the bathroom clean.",
        "I'm responsible for cleaning my room.",
        "Once a place is reserved, I'm liable for rent.",
        "No refunds can be claimed for time spent away from the house.",
        "No smoking in or around the house.",
        "I will respect my housemates and their property.",
    ]

    agreement_rows = [
        [Paragraph(c, body_style), Paragraph(f"<u>&nbsp;&nbsp;{tenant_initials}&nbsp;&nbsp;</u> (initial)", body_style)]
        for c in clauses
    ]

    agreement_table = Table(agreement_rows, colWidths=[395, 110])
    agreement_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    story.append(agreement_table)
    story.append(Spacer(1, 22))

    landlord_sig_flowable = _sig_image_or_placeholder(
        sig_bundle.get("landlord_signature"),
        "Awaiting Landlord Signature",
        body_style,
    )
    tenant_sig_flowable = _sig_image_or_placeholder(
        sig_bundle.get("tenant_signature"),
        "___________________________",
        body_style,
    )
    witness_sig_flowable = _sig_image_or_placeholder(
        sig_bundle.get("witness_signature"),
        "___________________________",
        body_style,
    )

    sig_rows = [
        [Paragraph("<b>Landlord name:</b>", body_style), Paragraph("<u>Juma Suddy</u>", body_style)],
        [Paragraph("<b>Landlord Signature:</b>", body_style), landlord_sig_flowable],
        [Paragraph("<b>Tenant name:</b>", body_style), Paragraph(f"<u>{enquiry_data['student_name']}</u>", body_style)],
        [Paragraph("<b>Tenant Signature:</b>", body_style), tenant_sig_flowable],
        [Paragraph("<b>Witness name:</b>", body_style), Paragraph(f"<u>{sig_bundle.get('witness_name') or 'N/A'}</u>", body_style)],
        [Paragraph("<b>Witness Signature:</b>", body_style), witness_sig_flowable],
    ]

    sig_table = Table(sig_rows, colWidths=[130, 360])
    sig_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story.append(sig_table)
    story.append(Spacer(1, 18))

    audit_parts = [
        f"Tenant ({enquiry_data['student_name']}, {tenant_initials}) & Witness ({sig_bundle.get('witness_name', 'N/A')}) signed on {sig_bundle.get('tenant_signed_at', '')} (IP {sig_bundle.get('tenant_ip', '')})"
    ]
    if sig_bundle.get("landlord_signed_at"):
        audit_parts.append(f"Landlord (Juma Suddy, {landlord_initials}) countersigned on {sig_bundle['landlord_signed_at']} (IP {sig_bundle.get('landlord_ip', '')})")

    story.append(Paragraph(f"<font size='7.5' color='#64748b'>Electronic Audit Trail: {' | '.join(audit_parts)}.</font>", body_style))

    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_js_header_and_footer(c, d, footer_initials),
        onLaterPages=lambda c, d: _draw_js_header_and_footer(c, d, footer_initials),
    )

    return upload_local_file_to_cloudinary(file_path, "leases", public_id=os.path.splitext(filename)[0])