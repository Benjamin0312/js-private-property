import os
import io
import uuid
import base64
import html
import urllib.request
from pypdf import PdfWriter
import re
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
    Image,
)
from app.db import get_db_connection
from app.services.storage_service import upload_local_file_to_cloudinary


DEFAULT_TEMPLATES = {
    "lease": {
        "title": "Lease Agreement",
        "content_html": """
            <h3>1. LEASE</h3>
            <p>The Landlord hereby lets to the Tenant who hereby rents a room or room sharing, together with fixed improvements, on the terms and conditions set out hereinafter.</p>
            <h3>2. LEASE PERIOD</h3>
            <p>The Lease is for a fixed term period. The lease shall commence on <strong>01 February 2026</strong> and terminate on <strong>30 November 2026</strong>, unless terminated earlier in accordance with the provisions of this Lease.</p>
            <h3>3. RENTAL</h3>
            <p>3.1 The rent shall be <strong>R0.01</strong> per month for the 2026 academic year or for the period as stipulated in clause 2.</p>
            <p>3.2 All non-funded Tenants are eligible for a discount. Should the Tenant acquire funding via Bursary or Financial Aid scheme during the lease period, the aforementioned discount is forfeited and the Tenant shall be liable for the amount as stipulated in clause 3.1.</p>
            <p>3.3 Arrangements can be made to pay the amount in clause 3.1 in instalments. The instalments must be paid in advance on the 1st day of every month.</p>
            <p>3.4 A pro-rata payment of <strong>R 350.00</strong> per day will be due and payable by Tenants who take occupancy of the leased premises outside of the aforementioned lease period. The pro-rata payments are payable in advance.</p>
            <p>3.5 Tenants who applied for a Bursary or Financial Aid are required to present written confirmation of the approval of such applications to the Landlord. Tenants failing to present such confirmation are liable to pay monthly rental instalments due until said written confirmation of approval is provided. Any outstanding amounts not covered by the Bursary or Financial Aid will be due and payable by the Tenant.</p>
            <p>3.6 All refunds on credits will only be done at the end of the lease period once all outstanding accounts (including pro-rata payments, rental, printing and laundry) have been settled in full.</p>
            <h3>4. USE OF LEASED PREMISES</h3>
            <p>The Leased Premises shall be used exclusively for residential accommodation purposes by the Tenant and is always subject to the House Rules. The Tenant shall have reasonable use of common areas having regard to other Tenants, and shall not use or permit the premises to be used for illegal or improper purposes or in a manner creating nuisance, disturbance, or inconvenience. The Tenant and any invitees/visitors undertake to comply with the House Rules and other measures imposed by the Landlord.</p>
            <h3>5. SUB-LETTING, CESSION AND ASSIGNMENT</h3>
            <p>The Tenant shall not be entitled to sub-let or permit any third party to occupy the premises, nor cede and assign any of his/her rights and obligations in respect of this Lease.</p>
            <h3>6. VALUE-ADDED TAX (VAT)</h3>
            <p>No VAT is charged by the Landlord to the Tenant in terms of this agreement and the rental payable is exclusive of VAT.</p>
            <h3>7. WATER, ELECTRICITY AND INTERNET SERVICES</h3>
            <p>The Landlord will be responsible for payment of water, electricity supply, and internet services subject to service provider availability. The Landlord reserves the right to impose extra charges per month for abuse or excessive usage. During water restrictions, Tenants may be required to provide water for personal consumption if a grey water system is installed and must use any shower devices provided (penalties apply for non-compliance). All electronic devices must be registered at the office; non-registered devices will be blocked.</p>
            <h3>8. CONDITION OF LEASED PREMISES &amp; NOTIFICATION OF DEFECTS</h3>
            <p>The Tenant shall within three (3) days of commencement notify the Landlord in writing of any defects of the Leased Premises and its contents, failing which the Tenant is deemed to have received them in good condition. Upon receipt of notice, the Landlord shall remedy notified defects as soon as reasonably possible.</p>
            <h3>9. GENERAL DUTIES OF THE TENANT</h3>
            <p>The Tenant shall: (a) maintain the Leased Premises in substantially the same condition; (b) prevent blockage of sewerage, water pipes, or drains; (c) ensure vehicles do not obstruct traffic or driveways; (d) make no alterations or additions; (e) dispose of waste in designated refuse bins; (f) not interfere with or overload electrical installations; (g) permit Landlord access at all times for stored items, inspections, or viewings; (h) bring and safeguard own cooking utensils, crockery, cutlery, and bedding; (i) remove all personal items at lease end (unremoved items will be discarded); and (j) obtain Landlord permission to store items after the lease period at Tenant's own risk and cost.</p>
            <h3>10. LAUNDRY FACILITIES</h3>
            <p>Laundry facilities are available at a fee determined by management and used at Tenant's own risk. Tenants must provide own appropriate washing powder and fabric softener (grating solid soap is prohibited). Washing may only be hung in designated areas, and machines/dryers may only be used between 07h00 and 19h00. Bursary/Financial Aid Tenants are allotted four (4) free loads per month (excluding tumble dry); unused loads forfeit monthly and are non-refundable and non-transferable.</p>
            <h3>11. HOUSE RULES SUMMARY</h3>
            <p>All facilities are for exclusive Tenant use. No pets allowed. WhatsApp group participation is compulsory. No alcohol, non-prescription drugs, or smoking under roof-covered areas (including hookah pipes). Visitors must be pre-arranged with management, report to the office, and are prohibited between 23h00 and 08h00; no opposite-gender visitors in bedrooms, no unauthorised parties, and no unauthorised sleepovers. Kitchens, bathrooms, and rooms must be kept clean; no dirty dishes overnight (unwashed dishes will be disposed of); random inspections may result in a cleaning team at Tenant's cost. No furniture removal; cooking only in kitchens; no foreign objects or sanitary products flushed in toilets. Possession of firearms or weapons is strictly prohibited. No heating appliances allowed (will be confiscated). No unreasonably loud noise/music or unauthorised large movie/music downloads. Rooms, cupboards, and windows must be locked/closed when absent; keys may never be lent out; tampering with security or firefighting equipment is a criminal offence. The House Rules form an integral part of this Lease.</p>
            <h3>12. ABANDONED PERSONAL PROPERTY</h3>
            <p>Personal property remaining more than six (6) months after lease expiration/termination without a storage agreement is deemed abandoned and may be sold or disposed of by the Landlord. Storage without prior agreement incurs a fee of <strong>R 250.00 per month</strong>.</p>
            <h3>13. GENERAL DUTIES AND RIGHTS OF THE LANDLORD</h3>
            <p>The Landlord is responsible for maintaining interior, exterior, and common areas (fair wear and tear excepted), building insurance, access control, and security measures, and is entitled to reasonable access for inspections and repairs.</p>
            <h3>14. CANCELLATION</h3>
            <p>The Landlord may cancel the Lease if the Tenant fails to pay rent within 7 days of due date, fails to remedy a breach within 7 days of written notice, or commits a third breach of the Lease or House Rules (entitling immediate termination and ejectment). This is a fixed-term agreement with no option to cancel prior to end date; early cancellation requires one month's notice, forfeits advance payments, holds Tenant liable until a replacement occupies the room, and incurs a cancellation fee equal to <strong>10%</strong> of the annual rental in clause 3.1.</p>
            <h3>15. INDEMNITY AND LIABILITY OF LANDLORD</h3>
            <p>The Tenant may not hold the Landlord responsible for loss, injury, or damage caused by defects, fire, theft, disrepair, delayed repairs, force majeure, other tenants, or service interruptions, nor withhold or delay rent for any reason. Any court-granted claim is limited to direct damages only.</p>
            <h3>16. COMPLIANCE WITH LAWS &amp; KEYS</h3>
            <p>The Tenant shall comply with all Government, Provincial, and Municipal laws and by-laws. Full sets of keys must be returned upon termination; misplaced keys are replaced at the Tenant's expense.</p>
            <h3>17. INDULGENCES, NO REPRESENTATION, JOINT LIABILITY &amp; JURISDICTION</h3>
            <p>No relaxation or indulgence prejudices the Landlord's rights. No outside representations apply unless recorded herein. Multiple tenants in a room bear joint and several liability. The Landlord may institute proceedings in any Magistrate's Court having jurisdiction, and legal costs incidental to this Lease are borne by the Tenant. The Tenant is responsible for acts/omissions of their invitees, and payment obligations survive termination.</p>
            <h3>18. DOMICILE AND NOTICES</h3>
            <p>The Tenant selects the following physical address as their <em>domicilium citandi et executandi</em> for receiving legal notices:<br><strong><u>{{ domicile_address }}</u></strong></p>
        """,
    },
    "terms": {
        "title": "Terms and Conditions / Declaration",
        "content_html": """
            <h2>TERMS AND CONDITIONS / DECLARATION</h2>
            <p><strong>By signing below, you acknowledge your agreement to the following:</strong></p>
            <h3>Terms and Conditions</h3>
            <ol>
                <li>I declare that the information I have given in this application form is true and correct to the best of my knowledge. I understand that JS PROPERTIES reserves the right to verify the correctness of the information provided. If such information is found to be false, inaccurate or misleading, acceptance of this application can be revoked and could lead to the cancellation of my lease agreement.</li>
                <li>I agree to pay a non-refundable admin fee of <strong>100%</strong> from the deposit in the event of this application being accepted by the Landlord.</li>
                <li>I understand that should my NSFAS/Bursary application be unsuccessful, my parent/guardian/sponsor (see Section 3 of application) will be liable for the full outstanding amount due for the year.</li>
            </ol>
            <h3>Consent to Process Personal Information</h3>
            <ol>
                <li>I hereby consent to JS PRIVATE PROPERTY, its duly authorized agent, Accountability and its data providers to process my personal information and conduct background verification checks including, but not limited to: credit, criminal, ID verification and consumer trace.</li>
                <li>I am aware that, for the purposes of criminal background checks, my fingerprints will be captured and stored for a reasonable period.</li>
                <li>I authorize the communication of the results of background checks to JS PRIVATE PROPERTY.</li>
                <li>I consent to the information and documents provided in this application being used for continued verification purposes for the duration of my engagement with JS PRIVATE PROPERTY.</li>
                <li>I understand that consideration of my application for accommodation is conditioned on the results of a reference check regarding my payment history.</li>
                <li>I am aware that in processing my information, JS PRIVATE PROPERTY may have access to personal information of mine that is sensitive, including information about criminal behavior and my credit history.</li>
                <li>I understand that consideration of my application for accommodation is conditioned on the results of a reference check regarding my payment history and conduct at previous place(s) of residence. I hereby authorize JS PRIVATE PROPERTY to investigate such payment history and conduct by contacting my former landlord(s) or the Student Landlord Forum. I further authorize JS PRIVATE PROPERTY to share results of such investigation with the Student Landlord Forum.</li>
                <li>I am aware that any information provided to JS PRIVATE PROPERTY will be disclosed to me upon request.</li>
            </ol>
        """,
    },
    "rules": {
        "title": "Student House Rules",
        "content_html": """
            <h3>1. Rent Rules &amp; Facilities</h3>
            <ul>
                <li><strong>1. Electricity:</strong> Switch off ALL appliances not in use.</li>
                <li><strong>1.1 Stove:</strong> Always switch off stove on the main switch. Gas must always be switched off.</li>
                <li><strong>1.2 Microwave:</strong> Keep microwave clean after use.</li>
                <li><strong>2. Loadshedding lights:</strong> Light is provided during 2-hour power cuts. Loadshedding bulbs must be kept charged so they light when there is no power.</li>
                <li><strong>3. Water:</strong> Use water sparingly. Close taps after use.</li>
                <li><strong>4. Fridge:</strong> Do NOT put metal (pots, bowls, mugs) or hot/boiling food in the fridge. Only room-temperature items may be placed inside.</li>
                <li><strong>5. Deep Freezer:</strong> Separate meat into small portions before placing in the freezer so you only defrost what you need.</li>
                <li><strong>6. Microwave Usage:</strong> Do NOT boil eggs or cook raw food in the microwave. Only use to warm or defrost food.</li>
                <li><strong>7. Bin Bags:</strong> Bin bags are provided for indoor bins. Bins must not be used without a bin bag placed inside.</li>
                <li><strong>8. Sanitary Bins in bathrooms:</strong> Ensure all sanitary material is wrapped in plastic before disposing in the sanitary bin. Keep a bin bag inside at all times.</li>
                <li><strong>8.1 Showers &amp; Basin:</strong> No hair shall be left in the shower. Shower &amp; basin must always be clean after use.</li>
                <li><strong>9. Garbage collection:</strong> Place tied bin bags in the outside larger bin. Garbage collection is Monday/Tuesday; all indoor trash must be taken out Sunday night.</li>
                <li><strong>10. Stove Cleaning:</strong> Ensure that you clean the stove every time after use.</li>
                <li><strong>11. Cooking during Loadshedding:</strong> Facilities allow cooking and making tea/coffee even during a power blackout.</li>
                <li><strong>12. Pots:</strong> Wash pots after every use; if soaking is needed, wash before bedtime.</li>
                <li><strong>13. Plates, cups, cutlery:</strong> Kitchen must be clean before going to bed. Wash, dry, and pack items away. Do NOT pour food down the sink.</li>
                <li><strong>14. Liquid soap &amp; kitchen cleaner:</strong> Tenants must purchase their own kitchen cleaning detergents.</li>
                <li><strong>15. Bathroom cleaning gel:</strong> Clean the bathroom and toilet after every use.</li>
                <li><strong>16. Washing Machine &amp; Iron:</strong> Use once a week with full loads. Only Auto washing powder may be used. No wet clothes on top of the machine.</li>
                <li><strong>17. WiFi (Fibre connection):</strong> Fast Fibre internet is provided. No streaming movies/series during class hours so online classes are uninterrupted.</li>
                <li><strong>18. WiFi Back-up power:</strong> Internet remains uninterrupted during loadshedding.</li>
                <li><strong>19. Bed &amp; mattress:</strong> Bed &amp; mattress provided. Ensure bedding and mattress are protected and left clean.</li>
                <li><strong>20. Iron:</strong> Availed upon request for control purposes.</li>
                <li><strong>21. Desk &amp; chair:</strong> Dedicated study desk &amp; chair provided for your use.</li>
                <li><strong>24. Transport to campus:</strong> CPUT Shuttle services available at central pick-up point.</li>
            </ul>
            <h3>2. Quiet Enjoyment</h3>
            <p>The Tenant shall peacefully and quietly enjoy the premises. No loud music is permitted during the week. Weekend music must cease by 9:00 PM, and any request to lower volume must be adhered to immediately.</p>
            <h3>3. Conflict Resolution</h3>
            <p>Housemates must resolve disagreements respectfully in good faith or escalate to the Landlord for a binding decision. Any tenant who damages a housemate's property must compensate or replace the damaged items.</p>
            <h3>4. Privacy</h3>
            <p>As required by law, the Landlord may enter the tenant's room only: (a) in an emergency; (b) to perform necessary or agreed repairs/inspections; (c) if premises are abandoned; (d) pursuant to a court order; or (e) to inspect rule compliance.</p>
            <h3>5. Health</h3>
            <p>No party shall be held liable for loss or damages resulting from bodily injury, illness, or death unless caused by gross negligence or contravention of law.</p>
            <h3>6. Cleaning</h3>
            <p>Common areas, kitchen, and bathrooms must be cleaned after every use in accordance with the house cleaning roster. Personal rooms must be swept and vacuumed at least once a week. Food must be stored in airtight containers.</p>
            <h3>7. Guests</h3>
            <p>No more than 2 guests at a time unless approved by the Landlord. No overnight stays without prior Landlord permission (an extra R400 per night applies if approved). No visitors of the opposite gender are permitted in private bedrooms at any time.</p>
            <h3>8. Smoking</h3>
            <p>Strictly no smoking is allowed anywhere on the premises.</p>
            <h3>9. Pets</h3>
            <p>No pets are allowed inside the house or in the backyard.</p>
            <h3>10. Alcohol Use</h3>
            <p>No alcohol may be brought onto or consumed on the premises.</p>
            <h3>11. Drug Use</h3>
            <p>The use or possession of any illegal drugs on the premises is strictly prohibited and will result in immediate eviction and reporting to the authorities.</p>
            <h3>12. Use of Electric Gadgets</h3>
            <p>Cell phones, laptops, and hair dryers are permitted. Electric heaters are strictly prohibited; any other appliance requires prior Landlord permission.</p>
            <h3>13. Respect of Religious Backgrounds</h3>
            <p>The Tenant agrees to act respectfully and refrain from behaviour regarding food or beverages that undermines or offends fellow occupants' religious beliefs.</p>
            <h3>14. Gender Based Violence (GBV) Awareness</h3>
            <p>The Tenant undertakes to refrain from any direct or indirect physical, emotional, verbal, racial, or tribal actions categorized as GBV, and respects every person's right to converse without implying consent.</p>
        """,
    },
}


def ensure_document_templates_table(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS document_templates (
            template_key VARCHAR(50) PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            content_html LONGTEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
        """
    )
    for key, data in DEFAULT_TEMPLATES.items():
        cursor.execute(
            """
            INSERT IGNORE INTO document_templates (template_key, title, content_html)
            VALUES (%s, %s, %s)
            """,
            (key, data["title"], data["content_html"].strip()),
        )


def _format_property_location(enquiry_data):
    prop_name = (enquiry_data.get("property_name") or "").strip()
    address = (enquiry_data.get("address") or "").strip()
    city = (enquiry_data.get("city") or "").strip()
    loc_parts = [p for p in (address, city) if p]
    if loc_parts:
        return f"{prop_name} — {', '.join(loc_parts)}"
    return prop_name


def _sanitize_for_reportlab(fragment):
    fragment = re.sub(r"<br\s*/?>", "<br/>", fragment, flags=re.IGNORECASE)
    fragment = fragment.replace("&nbsp;", "&#160;")
    fragment = re.sub(r"<(?!/?(b|i|u|br)\b)[^>]+>", "", fragment, flags=re.IGNORECASE)
    return fragment.strip()


def render_template_to_flowables(template_key, enquiry, app_data=None):
    app_data = app_data or {}

    raw_html = ""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            ensure_document_templates_table(cursor)
            cursor.execute(
                "SELECT content_html FROM document_templates WHERE template_key = %s",
                (template_key,),
            )
            row = cursor.fetchone()
            raw_html = row["content_html"] if row else ""
    except Exception:
        raw_html = DEFAULT_TEMPLATES.get(template_key, {}).get("content_html", "")
    finally:
        conn.close()

    if not raw_html:
        raw_html = DEFAULT_TEMPLATES.get(template_key, {}).get("content_html", "")

    sec1 = app_data.get("section_1_applicant", {}) if isinstance(app_data, dict) else {}
    sec2 = app_data.get("section_2_academic", {}) if isinstance(app_data, dict) else {}

    rent_val = float(enquiry.get("monthly_rent") or 0)
    dep_val = float(enquiry.get("deposit_amount") or 0)

    context = {
        "student_name": html.escape(str(enquiry.get("student_name") or "")),
        "id_number": html.escape(str(sec1.get("id_passport") or app_data.get("id_number") or "N/A")),
        "student_email": html.escape(str(enquiry.get("student_email") or "")),
        "student_phone": html.escape(str(enquiry.get("student_phone") or "")),
        "institution": html.escape(str(sec2.get("institution") or app_data.get("institution") or "N/A")),
        "student_number": html.escape(str(sec2.get("student_number") or app_data.get("student_number") or "N/A")),
        "domicile_address": html.escape(str(sec1.get("home_address") or app_data.get("home_address") or "N/A")),
        "property_name": html.escape(str(enquiry.get("property_name") or "")),
        "city": html.escape(str(enquiry.get("city") or "")),
        "room_label": html.escape(str(enquiry.get("room_label") or "")),
        "room_type": html.escape(str(enquiry.get("room_type") or "")),
        "monthly_rent": f"R{rent_val:,.2f}",
        "deposit_amount": f"R{dep_val:,.2f}",
        "move_in_date": html.escape(str(enquiry.get("move_in_date") or "")),
        "funding_type": html.escape(str(enquiry.get("funding_type") or "")),
        "current_date": datetime.now().strftime("%d %B %Y"),
    }

    for key, val in context.items():
        raw_html = re.sub(r"\{\{\s*" + re.escape(key) + r"\s*\}\}", val, raw_html)

    clean_html = raw_html.replace("<strong>", "<b>").replace("</strong>", "</b>")
    clean_html = clean_html.replace("<em>", "<i>").replace("</em>", "</i>")

    styles = getSampleStyleSheet()
    h1_style = ParagraphStyle("DocH1", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=12, spaceBefore=10, spaceAfter=5)
    h2_style = ParagraphStyle("DocH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, spaceBefore=8, spaceAfter=4)
    h3_style = ParagraphStyle("DocH3", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=9.8, spaceBefore=8, spaceAfter=3)
    body_style = ParagraphStyle("DocBody", parent=styles["Normal"], fontName="Helvetica", fontSize=8.8, leading=12.2, spaceAfter=4)
    bullet_style = ParagraphStyle("DocBullet", parent=body_style, leftIndent=16, bulletIndent=6, spaceAfter=3.5)

    flowables = []
    # Split top-level lists (<ol>/<ul>) and block tags (<h1-3>, <p>) in document order
    tokens = re.findall(r"<(ol|ul|h1|h2|h3|p)[^>]*>(.*?)</\1>", clean_html, flags=re.DOTALL | re.IGNORECASE)

    for tag, inner in tokens:
        tag = tag.lower()
        if tag in ("ol", "ul"):
            items = re.findall(r"<li[^>]*>(.*?)</li>", inner, flags=re.DOTALL | re.IGNORECASE)
            for idx, li_inner in enumerate(items, start=1):
                text = _sanitize_for_reportlab(li_inner)
                if not text:
                    continue
                prefix = f"{idx}." if tag == "ol" else "&#8226;"
                flowables.append(Paragraph(f"{prefix} {text}", bullet_style))
        else:
            text = _sanitize_for_reportlab(inner)
            if not text:
                continue
            if tag == "h1":
                flowables.append(Paragraph(text, h1_style))
            elif tag == "h2":
                flowables.append(Paragraph(text, h2_style))
            elif tag == "h3":
                flowables.append(Paragraph(text, h3_style))
            else:
                flowables.append(Paragraph(text, body_style))

    flowables.append(Spacer(1, 8))
    return flowables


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
    body_style = ParagraphStyle(
        "LeaseBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.7,
        leading=12,
        spaceAfter=4,
    )

    sec1 = app_data.get("section_1_applicant", {}) if isinstance(app_data, dict) else {}
    sec2 = app_data.get("section_2_academic", {}) if isinstance(app_data, dict) else {}
    id_number = sec1.get("id_passport", "N/A")
    student_number = sec2.get("student_number", "N/A")
    dynamic_property = _format_property_location(enquiry_data)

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

    # Render editable clauses from the admin Document Templates editor
    story.extend(render_template_to_flowables("lease", enquiry_data, app_data))

    story.append(Spacer(1, 10))
    today_day = datetime.now().strftime("%d")
    today_month = datetime.now().strftime("%B")
    story.append(
        Paragraph(
            f"Signed at <b><u>{enquiry_data['city']}</u></b> on this <b><u>{today_day}</u></b> day of <b><u>{today_month}</u></b> {datetime.now().year}",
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
    body_style = ParagraphStyle(
        "TermsBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12.5,
        spaceAfter=5,
    )

    story = []
    # Render editable Terms & Conditions / Declaration from Document Templates editor
    story.extend(render_template_to_flowables("terms", enquiry_data))
    story.append(Spacer(1, 10))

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

    # Render editable House Rules sections from Document Templates editor
    story.extend(render_template_to_flowables("rules", enquiry_data))

    story.append(Spacer(1, 8))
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
    story.append(Spacer(1, 18))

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
    story.append(Spacer(1, 14))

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

def generate_combined_documents_pdf(enquiry_data, app_data, sig_bundle, lease_url=None, terms_url=None, rules_url=None):
    """Merges Lease Agreement, Terms & Declaration, and House Rules into one single PDF for the landlord."""
    leases_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "leases")
    os.makedirs(leases_dir, exist_ok=True)

    clean_tenant = secure_filename(enquiry_data["student_name"].strip().replace(" ", "_"))
    combined_filename = f"{clean_tenant}_Complete_Lease_Pack_{uuid.uuid4().hex[:6]}.pdf"
    combined_path = os.path.join(leases_dir, combined_filename)

    # Ensure we have all 3 up-to-date individual PDFs (regenerating with both signatures)
    if not lease_url:
        lease_url = generate_lease_agreement_pdf(enquiry_data, app_data, sig_bundle)
    if not terms_url:
        terms_url = generate_terms_declaration_pdf(enquiry_data, sig_bundle)
    if not rules_url:
        rules_url = generate_house_rules_pdf(enquiry_data, sig_bundle)

    writer = PdfWriter()
    temp_files = []

    try:
        for idx, doc_url in enumerate([lease_url, terms_url, rules_url]):
            if not doc_url:
                continue
            temp_pdf = os.path.join(leases_dir, f"tmp_merge_{uuid.uuid4().hex[:6]}_{idx}.pdf")
            if doc_url.startswith("http://") or doc_url.startswith("https://"):
                urllib.request.urlretrieve(doc_url, temp_pdf)
                temp_files.append(temp_pdf)
                writer.append(temp_pdf)
            else:
                local_path = os.path.join(current_app.root_path, "static", doc_url)
                if os.path.exists(local_path):
                    writer.append(local_path)

        with open(combined_path, "wb") as out_f:
            writer.write(out_f)
    finally:
        writer.close()
        for tf in temp_files:
            if os.path.exists(tf):
                os.remove(tf)

    return upload_local_file_to_cloudinary(
        combined_path,
        "leases",
        public_id=os.path.splitext(combined_filename)[0],
    )