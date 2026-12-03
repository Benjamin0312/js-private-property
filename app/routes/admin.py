import json
from datetime import datetime
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user
from app.db import get_db_connection
from app.services.storage_service import save_uploaded_file
from app.services.pdf_service import generate_lease_agreement_pdf, generate_house_rules_pdf

from app.services.pdf_service import (
    generate_lease_agreement_pdf,
    generate_house_rules_pdf,
    DEFAULT_TEMPLATES,
    ensure_document_templates_table,
)
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm", ".avi", ".mkv")


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


def _sync_property_stats(cursor, property_id):
    cursor.execute(
        """
        SELECT MIN(monthly_rent) AS min_p,
               MAX(monthly_rent) AS max_p,
               COALESCE(SUM(capacity), 0) AS total_beds
        FROM rooms
        WHERE property_id = %s
        """,
        (property_id,),
    )
    stats = cursor.fetchone()
    cursor.execute(
        """
        UPDATE properties
        SET min_price = %s,
            max_price = %s,
            max_occupancy = GREATEST(%s, 1)
        WHERE property_id = %s
        """,
        (stats["min_p"], stats["max_p"], stats["total_beds"], property_id),
    )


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
                       SUM(CASE WHEN r.is_available = 1 THEN 1 ELSE 0 END) AS available_rooms,
                       COALESCE(SUM(r.capacity), 0) AS configured_beds,
                       COALESCE(SUM(CASE WHEN r.is_available = 1 THEN r.capacity ELSE 0 END), 0) AS available_beds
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
        city = request.form.get("city", "").strip()
        property_type = request.form.get("property_type", "Apartment")
        status = request.form.get("status", "Active")
        min_price = request.form.get("min_price") or None
        max_price = request.form.get("max_price") or None
        max_occupancy = int(request.form.get("max_occupancy") or 1)
        description = request.form.get("description", "").strip()
        amenities_raw = request.form.get("amenities_json", "[]")

        uploaded_file = request.files.get("main_image_file")
        image_path = save_uploaded_file(uploaded_file, "properties")
        if not image_path:
            image_path = request.form.get("main_image_url", "").strip() or None

        if not name or not city:
            flash("Property Name and Suburb / City are required.", "error")
            return render_template("admin/add_property.html")

        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO properties
                        (admin_id, name, address, city, property_type, status, min_price, max_price, max_occupancy, main_image_path, description, amenities)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        current_user.id,
                        name,
                        "",
                        city,
                        property_type,
                        status,
                        min_price,
                        max_price,
                        max_occupancy,
                        image_path,
                        description,
                        amenities_raw,
                    ),
                )
                new_property_id = cursor.lastrowid

                for media_file in request.files.getlist("gallery_files"):
                    if media_file and media_file.filename:
                        saved_url = save_uploaded_file(media_file, "properties")
                        if saved_url:
                            m_type = "video" if media_file.filename.lower().endswith(VIDEO_EXTENSIONS) else "image"
                            cursor.execute(
                                """
                                INSERT INTO property_media (property_id, media_type, file_path, caption)
                                VALUES (%s, %s, %s, %s)
                                """,
                                (new_property_id, m_type, saved_url, "Property Tour"),
                            )
        finally:
            conn.close()

        flash(f"'{name}' created! Now add the individual rooms below.", "success")
        return redirect(url_for("admin.manage_rooms", property_id=new_property_id))

    return render_template("admin/add_property.html")


@admin_bp.route("/properties/<int:property_id>/edit", methods=["POST"])
@admin_required
def edit_property(property_id):
    name = request.form.get("name", "").strip()
    city = request.form.get("city", "").strip()
    property_type = request.form.get("property_type", "Apartment").strip()
    status = request.form.get("status", "Active").strip()
    description = request.form.get("description", "").strip()

    if not name or not city:
        flash("Property Name and Suburb / City are required.", "error")
        return redirect(url_for("admin.manage_rooms", property_id=property_id))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE properties
                SET name = %s,
                    city = %s,
                    property_type = %s,
                    status = %s,
                    description = %s
                WHERE property_id = %s
                """,
                (name, city, property_type, status, description, property_id),
            )
        flash(f"Property updated to '{name}'.", "success")
    finally:
        conn.close()

    return redirect(url_for("admin.manage_rooms", property_id=property_id))


@admin_bp.route("/properties/<int:property_id>/cover", methods=["POST"])
@admin_required
def update_cover_photo(property_id):
    cover_file = request.files.get("cover_photo")
    if not cover_file or not cover_file.filename:
        flash("Please select an image file for the cover photo.", "error")
        return redirect(url_for("admin.manage_rooms", property_id=property_id))

    new_cover_url = save_uploaded_file(cover_file, "properties")
    if not new_cover_url:
        flash("Could not upload the selected image. Please try again.", "error")
        return redirect(url_for("admin.manage_rooms", property_id=property_id))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE properties SET main_image_path = %s WHERE property_id = %s",
                (new_cover_url, property_id),
            )
        flash("Cover photo updated successfully.", "success")
    finally:
        conn.close()

    return redirect(url_for("admin.manage_rooms", property_id=property_id))


@admin_bp.route("/media/<int:media_id>/set-cover", methods=["POST"])
@admin_required
def set_media_as_cover(media_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT property_id, media_type, file_path FROM property_media WHERE media_id = %s",
                (media_id,),
            )
            item = cursor.fetchone()
            if not item:
                flash("Media item not found.", "error")
                return redirect(url_for("admin.my_properties"))

            if item["media_type"] != "image":
                flash("Only photos can be set as the property cover photo.", "error")
                return redirect(url_for("admin.manage_rooms", property_id=item["property_id"]))

            cursor.execute(
                "UPDATE properties SET main_image_path = %s WHERE property_id = %s",
                (item["file_path"], item["property_id"]),
            )
            flash("Cover photo updated from gallery.", "success")
            return redirect(url_for("admin.manage_rooms", property_id=item["property_id"]))
    finally:
        conn.close()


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
            cursor.execute("DELETE FROM property_media WHERE property_id = %s", (property_id,))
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
                room_type = request.form.get("room_type", "Single").strip()
                raw_capacity = int(request.form.get("capacity") or 1)
                capacity = max(2, raw_capacity) if room_type == "Sharing" else 1
                monthly_rent = request.form.get("monthly_rent", "").strip()
                deposit_amount = request.form.get("deposit_amount", "0").strip() or "0"

                if not room_label or not monthly_rent:
                    flash("Room label and monthly rent are required.", "error")
                else:
                    cursor.execute(
                        """
                        INSERT INTO rooms (property_id, room_label, room_type, capacity, monthly_rent, deposit_amount, is_available)
                        VALUES (%s, %s, %s, %s, %s, %s, 1)
                        """,
                        (property_id, room_label, room_type, capacity, float(monthly_rent), float(deposit_amount)),
                    )
                    _sync_property_stats(cursor, property_id)
                    flash(f"Added {room_label}.", "success")
                    return redirect(url_for("admin.manage_rooms", property_id=property_id))

            cursor.execute("SELECT * FROM rooms WHERE property_id = %s ORDER BY room_label ASC", (property_id,))
            rooms = cursor.fetchall()

            cursor.execute(
                "SELECT * FROM property_media WHERE property_id = %s ORDER BY created_at DESC",
                (property_id,),
            )
            media_items = cursor.fetchall()

            total_bed_spaces = sum(int(r.get("capacity") or 1) for r in rooms)
            available_bed_spaces = sum(int(r.get("capacity") or 1) for r in rooms if r.get("is_available"))
    finally:
        conn.close()

    return render_template(
        "admin/manage_rooms.html",
        prop=prop,
        rooms=rooms,
        media_items=media_items,
        total_bed_spaces=total_bed_spaces,
        available_bed_spaces=available_bed_spaces,
    )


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


@admin_bp.route("/rooms/<int:room_id>/edit", methods=["POST"])
@admin_required
def edit_room(room_id):
    room_label = request.form.get("room_label", "").strip()
    room_type = request.form.get("room_type", "Single").strip()
    raw_capacity = int(request.form.get("capacity") or 1)
    capacity = max(2, raw_capacity) if room_type == "Sharing" else 1
    monthly_rent = request.form.get("monthly_rent", "").strip()
    deposit_amount = request.form.get("deposit_amount", "0").strip() or "0"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT room_id, property_id FROM rooms WHERE room_id = %s", (room_id,))
            room = cursor.fetchone()
            if not room:
                flash("Room not found.", "error")
                return redirect(url_for("admin.my_properties"))

            if not room_label or not monthly_rent:
                flash("Room label and monthly rent are required.", "error")
                return redirect(url_for("admin.manage_rooms", property_id=room["property_id"]))

            cursor.execute(
                """
                UPDATE rooms
                SET room_label = %s,
                    room_type = %s,
                    capacity = %s,
                    monthly_rent = %s,
                    deposit_amount = %s
                WHERE room_id = %s
                """,
                (room_label, room_type, capacity, float(monthly_rent), float(deposit_amount), room_id),
            )
            _sync_property_stats(cursor, room["property_id"])

        flash(f"{room_label} updated successfully.", "success")
        return redirect(url_for("admin.manage_rooms", property_id=room["property_id"]))
    finally:
        conn.close()


@admin_bp.route("/rooms/<int:room_id>/delete", methods=["POST"])
@admin_required
def delete_room(room_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT room_id, room_label, property_id FROM rooms WHERE room_id = %s", (room_id,))
            room = cursor.fetchone()
            if not room:
                flash("Room not found.", "error")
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
            _sync_property_stats(cursor, room["property_id"])

        flash(f"{room['room_label']} deleted.", "success")
        return redirect(url_for("admin.manage_rooms", property_id=room["property_id"]))
    finally:
        conn.close()


@admin_bp.route("/properties/<int:property_id>/media", methods=["POST"])
@admin_required
def upload_property_media(property_id):
    caption = request.form.get("caption", "").strip() or "Property Media"
    files = request.files.getlist("media_files")

    if not files or all(not f.filename for f in files):
        flash("Please select at least one image or video clip.", "error")
        return redirect(url_for("admin.manage_rooms", property_id=property_id))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            uploaded_count = 0
            for f in files:
                if f and f.filename:
                    saved_url = save_uploaded_file(f, "properties")
                    if saved_url:
                        media_type = "video" if f.filename.lower().endswith(VIDEO_EXTENSIONS) else "image"
                        cursor.execute(
                            """
                            INSERT INTO property_media (property_id, media_type, file_path, caption)
                            VALUES (%s, %s, %s, %s)
                            """,
                            (property_id, media_type, saved_url, caption),
                        )
                        uploaded_count += 1
        flash(f"Uploaded {uploaded_count} media file(s) to property gallery.", "success")
    finally:
        conn.close()

    return redirect(url_for("admin.manage_rooms", property_id=property_id))


@admin_bp.route("/media/<int:media_id>/delete", methods=["POST"])
@admin_required
def delete_property_media(media_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT property_id FROM property_media WHERE media_id = %s", (media_id,))
            item = cursor.fetchone()
            if item:
                cursor.execute("DELETE FROM property_media WHERE media_id = %s", (media_id,))
                flash("Media item removed.", "success")
                return redirect(url_for("admin.manage_rooms", property_id=item["property_id"]))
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
                       p.name AS property_name, r.room_label, r.room_type, r.capacity AS room_capacity
                FROM enquiries e
                JOIN users u ON e.student_id = u.user_id
                JOIN properties p ON e.property_id = p.property_id
                LEFT JOIN rooms r ON e.room_id = r.room_id
                ORDER BY e.created_at DESC
                """
            )
            enquiries = cursor.fetchall()

            cursor.execute(
                """
                SELECT r.*, p.name AS property_name
                FROM rooms r
                JOIN properties p ON r.property_id = p.property_id
                WHERE r.is_available = 1
                ORDER BY p.name ASC, r.room_label ASC
                """
            )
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
        available_rooms=available_rooms,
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
                    flash("Please select a building and room before approving.", "error")
                    return redirect(url_for("admin.enquiries_inbox"))

                cursor.execute("SELECT property_id FROM rooms WHERE room_id = %s", (assigned_room_id,))
                chosen_room = cursor.fetchone()
                target_property_id = chosen_room["property_id"] if chosen_room else None

                cursor.execute(
                    """
                    UPDATE enquiries
                    SET status = 'Application Open',
                        room_id = %s,
                        property_id = COALESCE(%s, property_id)
                    WHERE enquiry_id = %s
                    """,
                    (assigned_room_id, target_property_id, enquiry_id),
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
                       p.name AS property_name, r.room_label, r.room_type, r.capacity, r.monthly_rent,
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
                       r.room_label, r.room_type, r.capacity, r.monthly_rent,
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

    DEFAULT_TEMPLATES = {
    "lease": {
        "title": "Student Accommodation Lease Agreement",
        "content_html": """
            <h2>STUDENT ACCOMMODATION LEASE AGREEMENT</h2>
            <p>Entered into between <strong>JS Private Property</strong> (Landlord: Juma Suddy) and <strong>{{ student_name }}</strong> (ID/Passport: {{ id_number }}).</p>
            <h3>1. Premises &amp; Room Allocation</h3>
            <p>The Landlord lets to the Tenant <strong>{{ room_label }}</strong> ({{ room_type }}) at <strong>{{ property_name }}</strong>, located in {{ city }}.</p>
            <h3>2. Lease Period &amp; Move-In</h3>
            <p>Commencement / Move-In Date: <strong>{{ move_in_date }}</strong>. Funding Method: <strong>{{ funding_type }}</strong>.</p>
            <h3>3. Rental &amp; Deposit</h3>
            <ul>
                <li>Monthly Rental: <strong>{{ monthly_rent }}</strong> payable in advance on or before the 1st of each month.</li>
                <li>Security Deposit: <strong>{{ deposit_amount }}</strong> payable prior to occupation.</li>
            </ul>
            <h3>4. General Terms</h3>
            <p>The Tenant agrees to abide by all JS Private Property House Rules, keep the room in clean condition, and report maintenance issues promptly via the student portal.</p>
        """,
    },
    "rules": {
        "title": "JS Private Property — Student House Rules",
        "content_html": """
            <h2>STUDENT RESIDENCE HOUSE RULES</h2>
            <p>Applicable to <strong>{{ student_name }}</strong> &bull; Building: <strong>{{ property_name }}</strong> ({{ room_label }}).</p>
            <h3>1. Quiet Hours &amp; Conduct</h3>
            <ul>
                <li>Quiet hours apply from <strong>22:00 to 07:00</strong> daily to respect studying residents.</li>
                <li>No loud music, parties, or disruptive behaviour on the premises.</li>
            </ul>
            <h3>2. Visitors &amp; Security</h3>
            <ul>
                <li>All visitors must sign in and vacate the premises by <strong>21:00</strong>.</li>
                <li>Overnight guests are strictly prohibited without prior written consent from management.</li>
                <li>External gates and doors must remain locked at all times.</li>
            </ul>
            <h3>3. Cleanliness &amp; Appliances</h3>
            <ul>
                <li>Students must clean kitchenware and shared spaces immediately after use.</li>
                <li>High-wattage personal heaters or unauthorized appliances are not permitted without approval.</li>
            </ul>
        """,
    },
}


def _ensure_document_templates_table(cursor):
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


@admin_bp.route("/document-templates", methods=["GET", "POST"])
@admin_required
def edit_document_templates():
    active_doc = request.args.get("doc", "lease")
    if active_doc not in DEFAULT_TEMPLATES:
        active_doc = "lease"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            _ensure_document_templates_table(cursor)

            if request.method == "POST":
                doc_key = request.form.get("doc_key", "lease")
                content_html = request.form.get("content_html", "").strip()
                if doc_key in DEFAULT_TEMPLATES and content_html:
                    cursor.execute(
                        "UPDATE document_templates SET content_html = %s WHERE template_key = %s",
                        (content_html, doc_key),
                    )
                    flash("Document template saved! Future PDFs will use your updated content.", "success")
                return redirect(url_for("admin.edit_document_templates", doc=doc_key))

            cursor.execute("SELECT * FROM document_templates WHERE template_key = %s", (active_doc,))
            template = cursor.fetchone()
    finally:
        conn.close()

    return render_template(
        "admin/edit_templates.html",
        template=template,
        active_doc=active_doc,
    )


@admin_bp.route("/document-templates/<doc_key>/reset", methods=["POST"])
@admin_required
def reset_document_template(doc_key):
    if doc_key not in DEFAULT_TEMPLATES:
        abort(404)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            _ensure_document_templates_table(cursor)
            default_item = DEFAULT_TEMPLATES[doc_key]
            cursor.execute(
                "UPDATE document_templates SET title = %s, content_html = %s WHERE template_key = %s",
                (default_item["title"], default_item["content_html"].strip(), doc_key),
            )
        flash("Template reset to default wording.", "info")
    finally:
        conn.close()

    return redirect(url_for("admin.edit_document_templates", doc=doc_key))

@admin_bp.route("/document-templates", methods=["GET", "POST"])
@admin_required
def edit_document_templates():
    active_doc = request.args.get("doc", "lease")
    if active_doc not in DEFAULT_TEMPLATES:
        active_doc = "lease"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            ensure_document_templates_table(cursor)

            if request.method == "POST":
                doc_key = request.form.get("doc_key", "lease")
                content_html = request.form.get("content_html", "").strip()
                if doc_key in DEFAULT_TEMPLATES and content_html:
                    cursor.execute(
                        "UPDATE document_templates SET content_html = %s WHERE template_key = %s",
                        (content_html, doc_key),
                    )
                    flash("Document template saved! Future PDFs will use your updated wording.", "success")
                return redirect(url_for("admin.edit_document_templates", doc=doc_key))

            cursor.execute("SELECT * FROM document_templates WHERE template_key = %s", (active_doc,))
            template = cursor.fetchone()
    finally:
        conn.close()

    return render_template(
        "admin/edit_templates.html",
        template=template,
        active_doc=active_doc,
    )


@admin_bp.route("/document-templates/<doc_key>/reset", methods=["POST"])
@admin_required
def reset_document_template(doc_key):
    if doc_key not in DEFAULT_TEMPLATES:
        abort(404)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            ensure_document_templates_table(cursor)
            default_item = DEFAULT_TEMPLATES[doc_key]
            cursor.execute(
                "UPDATE document_templates SET title = %s, content_html = %s WHERE template_key = %s",
                (default_item["title"], default_item["content_html"].strip(), doc_key),
            )
        flash("Template reset to default wording.", "info")
    finally:
        conn.close()

    return redirect(url_for("admin.edit_document_templates", doc=doc_key))