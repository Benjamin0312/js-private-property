import json
from datetime import datetime
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user
from app.db import get_db_connection
from app.services.storage_service import save_uploaded_file
from app.services.pdf_service import generate_lease_agreement_pdf, generate_house_rules_pdf

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


@admin_bp.route("/properties")
@admin_required
def my_properties():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT p.*,
                       COUNT(r.room_id) AS total_rooms,
                       SUM(CASE WHEN r.is_available = 1 THEN 1 ELSE 0 END) AS available_rooms
                FROM properties p
                LEFT JOIN rooms r ON p.property_id = r.property_id
                GROUP BY p.property_id
                ORDER BY p.created_at DESC
                """
            )
            properties = cursor.fetchall()
            for prop in properties:
                prop["amenities_list"] = json.loads(prop["amenities"]) if prop["amenities"] else []
    finally:
        conn.close()

    return render_template("admin/my_properties.html", properties=properties)


@admin_bp.route("/properties/add", methods=["GET", "POST"])
@admin_required
def add_property():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        property_type = request.form.get("property_type", "Apartment")
        status = request.form.get("status", "Active")
        min_price = request.form.get("min_price") or None
        max_price = request.form.get("max_price") or None
        description = request.form.get("description", "").strip()
        amenities_raw = request.form.get("amenities_json", "[]")

        uploaded_file = request.files.get("main_image_file")
        image_path = save_uploaded_file(uploaded_file, "properties")
        if not image_path:
            image_path = request.form.get("main_image_url", "").strip() or None

        if not name or not address or not city:
            flash("Property Name, Address, and City are required.", "error")
            return render_template("admin/add_property.html")

        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO properties
                        (admin_id, name, address, city, property_type, status, min_price, max_price, main_image_path, description, amenities)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        current_user.id,
                        name,
                        address,
                        city,
                        property_type,
                        status,
                        min_price,
                        max_price,
                        image_path,
                        description,
                        amenities_raw,
                    ),
                )
                new_property_id = cursor.lastrowid
        finally:
            conn.close()

        flash(f"'{name}' created! Now add the individual rooms below.", "success")
        return redirect(url_for("admin.manage_rooms", property_id=new_property_id))

    return render_template("admin/add_property.html")


@admin_bp.route("/properties/<int:property_id>/delete", methods=["POST"])
@admin_required
def delete_property(property_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS occupied_count FROM rooms WHERE property_id = %s AND is_available = 0",
                (property_id,),
            )
            row = cursor.fetchone()
            if row and row["occupied_count"] > 0:
                flash("Cannot delete this property because it has occupied rooms.", "error")
                return redirect(url_for("admin.my_properties"))

            cursor.execute(
                """
                DELETE sa FROM student_applications sa
                JOIN enquiries e ON sa.enquiry_id = e.enquiry_id
                WHERE e.property_id = %s
                """,
                (property_id,),
            )
            cursor.execute("DELETE FROM tickets WHERE property_id = %s", (property_id,))
            cursor.execute("DELETE FROM enquiries WHERE property_id = %s", (property_id,))
            cursor.execute("DELETE FROM rooms WHERE property_id = %s", (property_id,))
            cursor.execute("DELETE FROM properties WHERE property_id = %s", (property_id,))

        flash("Property and its rooms have been deleted.", "success")
    finally:
        conn.close()

    return redirect(url_for("admin.my_properties"))


@admin_bp.route("/properties/<int:property_id>/rooms", methods=["GET", "POST"])
@admin_required
def manage_rooms(property_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM properties WHERE property_id = %s", (property_id,))
            prop = cursor.fetchone()
            if not prop:
                abort(404)

            if request.method == "POST":
                room_label = request.form.get("room_label", "").strip()
                room_type = request.form.get("room_type", "Single")
                monthly_rent = request.form.get("monthly_rent")
                deposit_amount = request.form.get("deposit_amount") or 0

                if not room_label or not monthly_rent:
                    flash("Room label and monthly rent are required.", "error")
                else:
                    cursor.execute(
                        """
                        INSERT INTO rooms (property_id, room_label, room_type, monthly_rent, deposit_amount, is_available)
                        VALUES (%s, %s, %s, %s, %s, 1)
                        """,
                        (property_id, room_label, room_type, monthly_rent, deposit_amount),
                    )
                    flash(f"Added {room_label}.", "success")
                    return redirect(url_for("admin.manage_rooms", property_id=property_id))

            cursor.execute("SELECT * FROM rooms WHERE property_id = %s ORDER BY room_label ASC", (property_id,))
            rooms = cursor.fetchall()
    finally:
        conn.close()

    return render_template("admin/manage_rooms.html", prop=prop, rooms=rooms)


@admin_bp.route("/rooms/<int:room_id>/toggle", methods=["POST"])
@admin_required
def toggle_room(room_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT property_id, is_available FROM rooms WHERE room_id = %s", (room_id,))
            room = cursor.fetchone()
            if room:
                new_status = 0 if room["is_available"] else 1
                cursor.execute("UPDATE rooms SET is_available = %s WHERE room_id = %s", (new_status, room_id))
                return redirect(url_for("admin.manage_rooms", property_id=room["property_id"]))
    finally:
        conn.close()
    return redirect(url_for("admin.my_properties"))


@admin_bp.route("/enquiries")
@admin_required
def enquiries_inbox():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.*, u.full_name AS student_name, u.email AS student_email, u.phone AS student_phone,
                       p.name AS property_name, r.room_label
                FROM enquiries e
                JOIN users u ON e.student_id = u.user_id
                JOIN properties p ON e.property_id = p.property_id
                LEFT JOIN rooms r ON e.room_id = r.room_id
                ORDER BY e.created_at DESC
                """
            )
            enquiries = cursor.fetchall()

            cursor.execute("SELECT * FROM rooms WHERE is_available = 1 ORDER BY room_label ASC")
            available_rooms = cursor.fetchall()
    finally:
        conn.close()

    rooms_by_prop = {}
    for rm in available_rooms:
        rooms_by_prop.setdefault(rm["property_id"], []).append(rm)

    grouped_enquiries = {}
    awaiting_landlord_count = 0

    for item in enquiries:
        if item.get("status") == "Student Signed" or (item.get("status") == "Signed" and not item.get("landlord_signed")):
            awaiting_landlord_count += 1

        dt = item.get("created_at") or item.get("move_in_date")
        if hasattr(dt, "strftime"):
            month_year = dt.strftime("%m/%Y")
        elif isinstance(dt, str) and len(dt) >= 7:
            parts = dt[:10].split("-")
            month_year = f"{parts[1]}/{parts[0]}" if len(parts) >= 2 else "Undated"
        else:
            month_year = "Undated"

        grouped_enquiries.setdefault(month_year, []).append(item)

    return render_template(
        "admin/enquiries_inbox.html",
        enquiries=enquiries,
        grouped_enquiries=grouped_enquiries,
        rooms_by_prop=rooms_by_prop,
        awaiting_landlord_count=awaiting_landlord_count,
    )


@admin_bp.route("/enquiries/<int:enquiry_id>/action", methods=["POST"])
@admin_required
def handle_enquiry(enquiry_id):
    action = request.form.get("action")
    assigned_room_id = request.form.get("room_id") or None

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            if action == "approve":
                if not assigned_room_id:
                    flash("Please select a specific room before approving.", "error")
                    return redirect(url_for("admin.enquiries_inbox"))

                cursor.execute(
                    """
                    UPDATE enquiries
                    SET status = 'Application Open', room_id = %s
                    WHERE enquiry_id = %s
                    """,
                    (assigned_room_id, enquiry_id),
                )
                flash("Enquiry accepted! The student can now complete the application form.", "success")
            elif action == "decline":
                cursor.execute("UPDATE enquiries SET status = 'Declined' WHERE enquiry_id = %s", (enquiry_id,))
                flash("Enquiry declined.", "info")
    finally:
        conn.close()

    return redirect(url_for("admin.enquiries_inbox"))


@admin_bp.route("/enquiries/<int:enquiry_id>/application")
@admin_required
def view_application(enquiry_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.*, u.full_name AS student_name, u.email AS student_email,
                       p.name AS property_name, r.room_label, r.room_type, r.monthly_rent,
                       sa.*
                FROM enquiries e
                JOIN users u ON e.student_id = u.user_id
                JOIN properties p ON e.property_id = p.property_id
                LEFT JOIN rooms r ON e.room_id = r.room_id
                LEFT JOIN student_applications sa ON e.enquiry_id = sa.enquiry_id
                WHERE e.enquiry_id = %s
                """,
                (enquiry_id,),
            )
            record = cursor.fetchone()
            if not record or not record.get("application_id"):
                flash("Application has not been submitted yet.", "info")
                return redirect(url_for("admin.enquiries_inbox"))

            record["parsed_form"] = json.loads(record["form_data"])
    finally:
        conn.close()

    return render_template("admin/view_application.html", record=record)


@admin_bp.route("/enquiries/<int:enquiry_id>/sign", methods=["GET", "POST"])
@admin_required
def landlord_sign(enquiry_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.*, u.full_name AS student_name, u.email AS student_email, u.phone AS student_phone,
                       p.name AS property_name, p.address, p.city,
                       r.room_label, r.room_type, r.monthly_rent,
                       sa.form_data
                FROM enquiries e
                JOIN users u ON e.student_id = u.user_id
                JOIN properties p ON e.property_id = p.property_id
                LEFT JOIN rooms r ON e.room_id = r.room_id
                LEFT JOIN student_applications sa ON e.enquiry_id = sa.enquiry_id
                WHERE e.enquiry_id = %s
                """,
                (enquiry_id,),
            )
            enquiry = cursor.fetchone()
            if not enquiry or enquiry["status"] not in ("Student Signed", "Signed"):
                flash("The student must sign the documents before the landlord can countersign.", "error")
                return redirect(url_for("admin.enquiries_inbox"))

            raw_form = enquiry.get("form_data")
            app_data = json.loads(raw_form) if isinstance(raw_form, str) else (raw_form or {})

            raw_sigs = enquiry.get("signatures_json")
            sig_bundle = json.loads(raw_sigs) if isinstance(raw_sigs, str) else (raw_sigs or {})

            if request.method == "POST":
                landlord_initials = request.form.get("landlord_initials", "JS").strip().upper() or "JS"
                landlord_sig = request.form.get("landlord_signature_data", "")

                if not landlord_sig:
                    flash("Please draw the Landlord signature before submitting.", "error")
                    return render_template("admin/landlord_sign.html", enquiry=enquiry, sig_bundle=sig_bundle)

                client_ip = request.headers.get("X-Forwarded-For", request.remote_addr)
                sig_bundle["landlord_name"] = "Juma Suddy"
                sig_bundle["landlord_initials"] = landlord_initials
                sig_bundle["landlord_signature"] = landlord_sig
                sig_bundle["landlord_signed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S SAST")
                sig_bundle["landlord_ip"] = client_ip

                lease_pdf = generate_lease_agreement_pdf(enquiry, app_data, sig_bundle)
                rules_pdf = generate_house_rules_pdf(enquiry, sig_bundle)

                cursor.execute(
                    """
                    UPDATE enquiries
                    SET status = 'Signed',
                        signed_lease_path = %s,
                        signed_house_rules_path = %s,
                        signatures_json = %s,
                        landlord_signed = 1
                    WHERE enquiry_id = %s
                    """,
                    (lease_pdf, rules_pdf, json.dumps(sig_bundle), enquiry_id),
                )

                flash("Landlord signature applied! Both Lease Agreement and House Rules PDFs are now fully signed.", "success")
                return redirect(url_for("admin.enquiries_inbox"))
    finally:
        conn.close()

    return render_template("admin/landlord_sign.html", enquiry=enquiry, sig_bundle=sig_bundle)


@admin_bp.route("/tickets")
@admin_required
def tickets_board():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT t.*, u.full_name AS student_name, u.phone AS student_phone,
                       p.name AS property_name, r.room_label
                FROM tickets t
                JOIN users u ON t.student_id = u.user_id
                JOIN properties p ON t.property_id = p.property_id
                JOIN rooms r ON t.room_id = r.room_id
                ORDER BY FIELD(t.status, 'Open', 'In Progress', 'Resolved'), t.created_at DESC
                """
            )
            tickets = cursor.fetchall()
    finally:
        conn.close()

    return render_template("admin/tickets_board.html", tickets=tickets)


@admin_bp.route("/tickets/<int:ticket_id>/update", methods=["POST"])
@admin_required
def update_ticket(ticket_id):
    status = request.form.get("status", "Open")
    admin_notes = request.form.get("admin_notes", "").strip()

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            if status == "Resolved":
                cursor.execute(
                    """
                    UPDATE tickets
                    SET status = %s, admin_notes = %s, resolved_at = NOW()
                    WHERE ticket_id = %s
                    """,
                    (status, admin_notes, ticket_id),
                )
            else:
                cursor.execute(
                    """
                    UPDATE tickets
                    SET status = %s, admin_notes = %s, resolved_at = NULL
                    WHERE ticket_id = %s
                    """,
                    (status, admin_notes, ticket_id),
                )
            flash("Ticket updated.", "success")
    finally:
        conn.close()

    return redirect(url_for("admin.tickets_board"))

    def _sync_property_price_range(cursor, property_id):
    cursor.execute(
        """
        SELECT MIN(monthly_rent) AS min_p, MAX(monthly_rent) AS max_p
        FROM rooms
        WHERE property_id = %s
        """,
        (property_id,),
    )
    stats = cursor.fetchone()
    cursor.execute(
        """
        UPDATE properties
        SET min_price = %s, max_price = %s
        WHERE property_id = %s
        """,
        (stats["min_p"], stats["max_p"], property_id),
    )


@admin_bp.route("/rooms/<int:room_id>/edit", methods=["POST"])
@login_required
def edit_room(room_id):
    if not current_user.is_admin:
        flash("Admin access required.", "error")
        return redirect(url_for("public.browse"))

    room_label = request.form.get("room_label", "").strip()
    room_type = request.form.get("room_type", "Single").strip()
    monthly_rent = request.form.get("monthly_rent", "").strip()
    deposit_amount = request.form.get("deposit_amount", "0").strip() or "0"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT r.room_id, r.property_id
                FROM rooms r
                JOIN properties p ON r.property_id = p.property_id
                WHERE r.room_id = %s AND p.admin_id = %s
                """,
                (room_id, current_user.id),
            )
            room = cursor.fetchone()
            if not room:
                flash("Room not found or permission denied.", "error")
                return redirect(url_for("admin.my_properties"))

            if not room_label or not monthly_rent:
                flash("Room label and monthly rent are required.", "error")
                return redirect(url_for("admin.manage_rooms", property_id=room["property_id"]))

            cursor.execute(
                """
                UPDATE rooms
                SET room_label = %s,
                    room_type = %s,
                    monthly_rent = %s,
                    deposit_amount = %s
                WHERE room_id = %s
                """,
                (room_label, room_type, float(monthly_rent), float(deposit_amount), room_id),
            )
            _sync_property_price_range(cursor, room["property_id"])

        flash(f"{room_label} updated successfully.", "success")
        return redirect(url_for("admin.manage_rooms", property_id=room["property_id"]))
    finally:
        conn.close()


@admin_bp.route("/rooms/<int:room_id>/delete", methods=["POST"])
@login_required
def delete_room(room_id):
    if not current_user.is_admin:
        flash("Admin access required.", "error")
        return redirect(url_for("public.browse"))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT r.room_id, r.room_label, r.property_id
                FROM rooms r
                JOIN properties p ON r.property_id = p.property_id
                WHERE r.room_id = %s AND p.admin_id = %s
                """,
                (room_id, current_user.id),
            )
            room = cursor.fetchone()
            if not room:
                flash("Room not found or permission denied.", "error")
                return redirect(url_for("admin.my_properties"))

            cursor.execute("SELECT COUNT(*) AS cnt FROM enquiries WHERE room_id = %s", (room_id,))
            enquiry_count = cursor.fetchone()["cnt"]

            cursor.execute("SELECT COUNT(*) AS cnt FROM tickets WHERE room_id = %s", (room_id,))
            ticket_count = cursor.fetchone()["cnt"]

            if enquiry_count > 0 or ticket_count > 0:
                flash(
                    f"Cannot delete {room['room_label']} because it is linked to existing student enquiries or maintenance tickets. Mark it as Occupied instead.",
                    "error",
                )
                return redirect(url_for("admin.manage_rooms", property_id=room["property_id"]))

            cursor.execute("DELETE FROM rooms WHERE room_id = %s", (room_id,))
            _sync_property_price_range(cursor, room["property_id"])

        flash(f"{room['room_label']} deleted.", "success")
        return redirect(url_for("admin.manage_rooms", property_id=room["property_id"]))
    finally:
        conn.close()