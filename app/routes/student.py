import json
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user
from app.db import get_db_connection
from app.services.pdf_service import (
    generate_lease_agreement_pdf,
    generate_terms_declaration_pdf,
    generate_house_rules_pdf,
)
from app.services.storage_service import save_uploaded_file

student_bp = Blueprint("student", __name__)


@student_bp.route("/favorites")
@login_required
def favorites():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT p.*,
                       SUM(CASE WHEN r.is_available = 1 THEN 1 ELSE 0 END) AS available_rooms
                FROM favorites f
                JOIN properties p ON f.property_id = p.property_id
                LEFT JOIN rooms r ON p.property_id = r.property_id
                WHERE f.student_id = %s
                GROUP BY p.property_id
                ORDER BY f.created_at DESC
                """,
                (current_user.id,),
            )
            properties = cursor.fetchall()
            for prop in properties:
                prop["amenities_list"] = json.loads(prop["amenities"]) if prop["amenities"] else []
    finally:
        conn.close()

    return render_template("student/favorites.html", properties=properties)


@student_bp.route("/favorites/toggle/<int:property_id>", methods=["POST"])
@login_required
def toggle_favorite(property_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM favorites WHERE student_id = %s AND property_id = %s",
                (current_user.id, property_id),
            )
            if cursor.fetchone():
                cursor.execute(
                    "DELETE FROM favorites WHERE student_id = %s AND property_id = %s",
                    (current_user.id, property_id),
                )
            else:
                cursor.execute(
                    "INSERT INTO favorites (student_id, property_id) VALUES (%s, %s)",
                    (current_user.id, property_id),
                )
    finally:
        conn.close()

    return redirect(request.referrer or url_for("public.browse"))


@student_bp.route("/enquire/<int:property_id>", methods=["POST"])
@login_required
def create_enquiry(property_id):
    room_id = request.form.get("room_id") or None
    funding_type = request.form.get("funding_type", "Private")
    move_in_date = request.form.get("move_in_date") or None
    message = request.form.get("message", "").strip()

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) AS active_count
                FROM enquiries
                WHERE student_id = %s
                  AND property_id = %s
                  AND status NOT IN ('Cancelled', 'Declined')
                """,
                (current_user.id, property_id),
            )
            existing = cursor.fetchone()
            if existing and existing["active_count"] >= 4:
                flash("You already have 2 active enquiries for this property. Cancel an existing one before submitting another.", "error")
                return redirect(url_for("student.my_enquiries"))

            cursor.execute(
                """
                INSERT INTO enquiries (student_id, property_id, room_id, funding_type, move_in_date, message, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'Pending')
                """,
                (current_user.id, property_id, room_id, funding_type, move_in_date, message),
            )
    finally:
        conn.close()

    flash("Your accommodation enquiry has been submitted!", "success")
    return redirect(url_for("student.my_enquiries"))


@student_bp.route("/my-enquiries")
@login_required
def my_enquiries():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.*, p.name AS property_name, p.address, p.city,
                       r.room_label, r.room_type, r.monthly_rent
                FROM enquiries e
                JOIN properties p ON e.property_id = p.property_id
                LEFT JOIN rooms r ON e.room_id = r.room_id
                WHERE e.student_id = %s
                ORDER BY e.created_at DESC
                """,
                (current_user.id,),
            )
            enquiries = cursor.fetchall()
    finally:
        conn.close()

    return render_template("student/my_enquiries.html", enquiries=enquiries)


@student_bp.route("/enquiries/<int:enquiry_id>/cancel", methods=["POST"])
@login_required
def cancel_enquiry(enquiry_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT enquiry_id, status FROM enquiries WHERE enquiry_id = %s AND student_id = %s",
                (enquiry_id, current_user.id),
            )
            enquiry = cursor.fetchone()
            if not enquiry:
                abort(404)

            if enquiry["status"] == "Signed":
                flash("Signed leases cannot be cancelled online. Please contact JS Private Property management.", "error")
                return redirect(url_for("student.my_enquiries"))

            if enquiry["status"] in ("Cancelled", "Declined"):
                flash("This enquiry is already closed.", "info")
                return redirect(url_for("student.my_enquiries"))

            cursor.execute(
                "UPDATE enquiries SET status = 'Cancelled' WHERE enquiry_id = %s AND student_id = %s",
                (enquiry_id, current_user.id),
            )
            flash("Your enquiry has been cancelled.", "success")
    finally:
        conn.close()

    return redirect(url_for("student.my_enquiries"))


@student_bp.route("/my-tickets", methods=["GET", "POST"])
@login_required
def my_tickets():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.property_id, e.room_id, p.name AS property_name, r.room_label
                FROM enquiries e
                JOIN properties p ON e.property_id = p.property_id
                JOIN rooms r ON e.room_id = r.room_id
                WHERE e.student_id = %s AND e.status IN ('Student Signed', 'Signed')
                ORDER BY e.created_at DESC
                """,
                (current_user.id,),
            )
            active_leases = cursor.fetchall()

            if request.method == "POST":
                if not active_leases:
                    flash("You need an active signed lease before logging a complaint or maintenance ticket.", "error")
                    return redirect(url_for("student.my_tickets"))

                lease = active_leases[0]
                category = request.form.get("category", "Maintenance")
                subject = request.form.get("subject", "").strip()
                description = request.form.get("description", "").strip()
                photo_file = request.files.get("photo_file")
                photo_path = save_uploaded_file(photo_file, "documents")

                if not subject or not description:
                    flash("Please provide both a subject and description.", "error")
                else:
                    cursor.execute(
                        """
                        INSERT INTO tickets (student_id, property_id, room_id, category, subject, description, photo_path, status)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, 'Open')
                        """,
                        (
                            current_user.id,
                            lease["property_id"],
                            lease["room_id"],
                            category,
                            subject,
                            description,
                            photo_path,
                        ),
                    )
                    flash("Your ticket has been logged! Management will review it shortly.", "success")
                    return redirect(url_for("student.my_tickets"))

            cursor.execute(
                """
                SELECT t.*, p.name AS property_name, r.room_label
                FROM tickets t
                JOIN properties p ON t.property_id = p.property_id
                JOIN rooms r ON t.room_id = r.room_id
                WHERE t.student_id = %s
                ORDER BY t.created_at DESC
                """,
                (current_user.id,),
            )
            tickets = cursor.fetchall()
    finally:
        conn.close()

    return render_template("student/my_tickets.html", tickets=tickets, active_leases=active_leases)

@student_bp.route("/sign-lease/<int:enquiry_id>", methods=["GET", "POST"])
@login_required
def sign_lease(enquiry_id):
    from datetime import datetime
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.*, u.full_name AS student_name, u.email AS student_email, u.phone AS student_phone,
                       p.name AS property_name, p.address, p.city,
                       r.room_label, r.room_type, r.monthly_rent, r.deposit_amount,
                       sa.form_data
                FROM enquiries e
                JOIN users u ON e.student_id = u.user_id
                JOIN properties p ON e.property_id = p.property_id
                JOIN rooms r ON e.room_id = r.room_id
                LEFT JOIN student_applications sa ON e.enquiry_id = sa.enquiry_id
                WHERE e.enquiry_id = %s AND e.student_id = %s
                """,
                (enquiry_id, current_user.id),
            )
            enquiry = cursor.fetchone()
            if not enquiry:
                abort(404)

            raw_form = enquiry.get("form_data")
            app_data = json.loads(raw_form) if isinstance(raw_form, str) else (raw_form or {})

            name_parts = [p[0].upper() for p in enquiry["student_name"].split() if p]
            default_initials = ".".join(name_parts[:2])

            if request.method == "POST":
                initials = request.form.get("initials", "").strip().upper()
                witness_name = request.form.get("witness_name", "").strip()
                signature_data = request.form.get("signature_data", "")
                witness_signature_data = request.form.get("witness_signature_data", "")
                checked_clauses = request.form.getlist("clause_initial")

                if len(checked_clauses) < 7:
                    flash("Please tick all 7 initial boxes in Section 15 before signing.", "error")
                    return render_template("student/sign_lease.html", enquiry=enquiry, app_data=app_data, default_initials=default_initials)

                if not initials or not signature_data or not witness_name or not witness_signature_data:
                    flash("Please enter your initials, witness full name, and draw both the Tenant and Witness signatures.", "error")
                    return render_template("student/sign_lease.html", enquiry=enquiry, app_data=app_data, default_initials=default_initials)

                client_ip = request.headers.get("X-Forwarded-For", request.remote_addr)
                signed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S SAST")

                sig_bundle = {
                    "tenant_initials": initials,
                    "tenant_signature": signature_data,
                    "tenant_signed_at": signed_at,
                    "tenant_ip": client_ip,
                    "witness_name": witness_name,
                    "witness_signature": witness_signature_data,
                }

                lease_pdf = generate_lease_agreement_pdf(enquiry, app_data, sig_bundle)
                terms_pdf = generate_terms_declaration_pdf(enquiry, sig_bundle)
                rules_pdf = generate_house_rules_pdf(enquiry, sig_bundle)

                cursor.execute(
                    """
                    UPDATE enquiries
                    SET status = 'Student Signed',
                        signed_lease_path = %s,
                        signed_terms_path = %s,
                        signed_house_rules_path = %s,
                        signatures_json = %s,
                        landlord_signed = 0
                    WHERE enquiry_id = %s
                    """,
                    (lease_pdf, terms_pdf, rules_pdf, json.dumps(sig_bundle), enquiry_id),
                )
                cursor.execute("UPDATE rooms SET is_available = 0 WHERE room_id = %s", (enquiry["room_id"],))

                flash("Documents signed by Tenant & Witness! Sent to the Landlord for final signature.", "success")
                return redirect(url_for("student.my_enquiries"))
    finally:
        conn.close()

    return render_template("student/sign_lease.html", enquiry=enquiry, app_data=app_data, default_initials=default_initials)

@student_bp.route("/apply/<int:enquiry_id>", methods=["GET", "POST"])
@login_required
def complete_application(enquiry_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.*, p.name AS property_name, p.address, p.city,
                       r.room_label, r.room_type, r.monthly_rent
                FROM enquiries e
                JOIN properties p ON e.property_id = p.property_id
                JOIN rooms r ON e.room_id = r.room_id
                WHERE e.enquiry_id = %s AND e.student_id = %s
                """,
                (enquiry_id, current_user.id),
            )
            enquiry = cursor.fetchone()
            if not enquiry:
                abort(404)

            if request.method == "POST":
                if not request.form.get("popia_consent"):
                    flash("You must accept the POPI Act consent notice to submit your application.", "error")
                    return render_template("student/application_form.html", enquiry=enquiry)

                form_payload = {
                    "section_1_applicant": {
                        "title": request.form.get("title"),
                        "full_name": request.form.get("full_name"),
                        "nationality": request.form.get("nationality"),
                        "id_passport": request.form.get("id_passport"),
                        "gender": request.form.get("gender"),
                        "home_address": request.form.get("home_address"),
                        "postal_address": request.form.get("postal_address"),
                        "mobile_number": request.form.get("mobile_number"),
                        "whatsapp_number": request.form.get("whatsapp_number"),
                        "email": request.form.get("email"),
                    },
                    "section_2_academic": {
                        "institution": request.form.get("institution"),
                        "institution_other": request.form.get("institution_other"),
                        "student_number": request.form.get("student_number"),
                        "course_of_study": request.form.get("course_of_study"),
                        "year_of_study": request.form.get("year_of_study"),
                        "year_other": request.form.get("year_other"),
                        "applied_uni_res": request.form.get("applied_uni_res"),
                    },
                    "section_3_sponsor": {
                        "title": request.form.get("sponsor_title"),
                        "full_name": request.form.get("sponsor_name"),
                        "relation": request.form.get("sponsor_relation"),
                        "id_passport": request.form.get("sponsor_id"),
                        "home_address": request.form.get("sponsor_address"),
                        "mobile_number": request.form.get("sponsor_mobile"),
                        "telephone_number": request.form.get("sponsor_tel"),
                        "email": request.form.get("sponsor_email"),
                        "employer_name": request.form.get("employer_name"),
                        "employer_contact_person": request.form.get("employer_contact_person"),
                        "employer_contact_number": request.form.get("employer_contact_number"),
                        "employer_address": request.form.get("employer_address"),
                        "payment_method": request.form.get("payment_method"),
                        "payment_method_other": request.form.get("payment_method_other"),
                        "payment_date": request.form.get("payment_date"),
                        "payment_date_other": request.form.get("payment_date_other"),
                    },
                    "section_4_5_bursary": {
                        "has_bursary": request.form.get("has_bursary"),
                        "bursar_name": request.form.get("bursar_name"),
                        "tracking_number": request.form.get("tracking_number"),
                        "application_status": request.form.get("bursary_status"),
                        "status_other": request.form.get("bursary_status_other"),
                        "contact_name": request.form.get("bursar_contact_name"),
                        "contact_mobile": request.form.get("bursar_contact_mobile"),
                        "contact_tel": request.form.get("bursar_contact_tel"),
                        "contact_email": request.form.get("bursar_contact_email"),
                    },
                    "section_6_previous_landlord": {
                        "full_name": request.form.get("prev_landlord_name"),
                        "mobile_number": request.form.get("prev_landlord_mobile"),
                        "telephone_number": request.form.get("prev_landlord_tel"),
                        "email": request.form.get("prev_landlord_email"),
                    },
                    "section_7_medical": {
                        "has_medical_aid": request.form.get("has_medical_aid"),
                        "medical_aid_name": request.form.get("medical_aid_name"),
                        "main_member_name": request.form.get("main_member_name"),
                        "membership_number": request.form.get("membership_number"),
                        "illnesses_allergies": request.form.get("illnesses_allergies"),
                    },
                    "section_8_criminal": {
                        "criminally_charged": request.form.get("criminally_charged"),
                        "charge_details": request.form.get("charge_details"),
                    },
                    "section_9_contacts": {
                        "contact_1": {
                            "full_name": request.form.get("contact1_name"),
                            "relation": request.form.get("contact1_relation"),
                            "mobile_number": request.form.get("contact1_mobile"),
                            "email": request.form.get("contact1_email"),
                        },
                        "contact_2": {
                            "full_name": request.form.get("contact2_name"),
                            "relation": request.form.get("contact2_relation"),
                            "mobile_number": request.form.get("contact2_mobile"),
                            "email": request.form.get("contact2_email"),
                        },
                    },
                    "section_10_general": {
                        "drivers_license": request.form.get("drivers_license"),
                        "drinks_alcohol": request.form.get("drinks_alcohol"),
                        "smokes": request.form.get("smokes"),
                    },
                }

                applicant_full_name = request.form.get(
                    "full_name", current_user.full_name
                ).strip()

                id_doc = save_uploaded_file(
                    request.files.get("id_document"),
                    "documents",
                    prefix=f"{applicant_full_name}_ID_Passport",
                )
                poa_doc = save_uploaded_file(
                    request.files.get("proof_of_address"),
                    "documents",
                    prefix=f"{applicant_full_name}_Proof_of_Address",
                )
                photo_doc = save_uploaded_file(
                    request.files.get("recent_photo"),
                    "documents",
                    prefix=f"{applicant_full_name}_Recent_Photo",
                )

                if not id_doc or not poa_doc or not photo_doc:
                    flash("Please upload all 3 required documents (ID/Passport, Proof of Address, and Recent Photo).", "error")
                    return render_template("student/application_form.html", enquiry=enquiry)

                proof_reg = save_uploaded_file(
                    request.files.get("proof_of_reg"),
                    "documents",
                    prefix=f"{applicant_full_name}_Proof_of_Registration",
                )
                acad_results = save_uploaded_file(
                    request.files.get("academic_results"),
                    "documents",
                    prefix=f"{applicant_full_name}_Academic_Results",
                )
                student_card = save_uploaded_file(
                    request.files.get("student_card"),
                    "documents",
                    prefix=f"{applicant_full_name}_Student_Card",
                )
                bursary_letter = save_uploaded_file(
                    request.files.get("bursary_letter"),
                    "documents",
                    prefix=f"{applicant_full_name}_Bursary_Letter",
                )
                nsfas_shot = save_uploaded_file(
                    request.files.get("nsfas_screenshot"),
                    "documents",
                    prefix=f"{applicant_full_name}_NSFAS_Status",
                )

                cursor.execute(
                    """
                    INSERT INTO student_applications (
                        enquiry_id, student_id, popia_consent, form_data,
                        id_document_path, proof_of_address_path, recent_photo_path,
                        proof_of_reg_path, academic_results_path, student_card_path,
                        bursary_letter_path, nsfas_screenshot_path
                    ) VALUES (%s, %s, 1, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        enquiry_id,
                        current_user.id,
                        json.dumps(form_payload),
                        id_doc,
                        poa_doc,
                        photo_doc,
                        proof_reg,
                        acad_results,
                        student_card,
                        bursary_letter,
                        nsfas_shot,
                    ),
                )

                cursor.execute(
                    "UPDATE enquiries SET status = 'Application Submitted' WHERE enquiry_id = %s",
                    (enquiry_id,),
                )

                flash("Application submitted! Next, review and sign your lease agreement.", "success")
                return redirect(url_for("student.sign_lease", enquiry_id=enquiry_id))
    finally:
        conn.close()

    return render_template("student/application_form.html", enquiry=enquiry)