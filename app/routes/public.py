import json
from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user
from app.db import get_db_connection

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def index():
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
                WHERE p.status = 'Active'
                GROUP BY p.property_id
                ORDER BY p.created_at DESC
                LIMIT 6
                """
            )
            featured_properties = cursor.fetchall()
            for prop in featured_properties:
                prop["amenities_list"] = json.loads(prop["amenities"]) if prop["amenities"] else []
    finally:
        conn.close()

    return render_template("public/index.html", featured_properties=featured_properties)


@public_bp.route("/browse")
def browse():
    city = request.args.get("city", "").strip()
    property_type = request.args.get("property_type", "").strip()
    max_budget = request.args.get("max_budget", "").strip()

    query = """
        SELECT p.*,
               COUNT(r.room_id) AS total_rooms,
               SUM(CASE WHEN r.is_available = 1 THEN 1 ELSE 0 END) AS available_rooms
        FROM properties p
        LEFT JOIN rooms r ON p.property_id = r.property_id
        WHERE p.status = 'Active'
    """
    params = []

    if city:
        query += " AND p.city LIKE %s"
        params.append(f"%{city}%")
    if property_type:
        query += " AND p.property_type = %s"
        params.append(property_type)
    if max_budget:
        query += " AND (p.min_price IS NULL OR p.min_price <= %s)"
        params.append(float(max_budget))

    query += " GROUP BY p.property_id ORDER BY p.created_at DESC"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(query, tuple(params))
            properties = cursor.fetchall()
            for prop in properties:
                prop["amenities_list"] = json.loads(prop["amenities"]) if prop["amenities"] else []
    finally:
        conn.close()

    return render_template(
        "public/browse.html",
        properties=properties,
        city=city,
        property_type=property_type,
        max_budget=max_budget,
    )


@public_bp.route("/property/<int:property_id>", methods=["GET", "POST"])
def property_detail(property_id):
    if request.method == "POST":
        return submit_enquiry(property_id)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM properties WHERE property_id = %s", (property_id,))
            prop = cursor.fetchone()
            if not prop:
                abort(404)

            prop["amenities_list"] = json.loads(prop["amenities"]) if prop["amenities"] else []

            cursor.execute(
                "SELECT * FROM rooms WHERE property_id = %s ORDER BY room_label ASC",
                (property_id,),
            )
            rooms = cursor.fetchall()
            total_bed_spaces = sum(int(r.get("capacity") or 1) for r in rooms)
            available_bed_spaces = sum(int(r.get("capacity") or 1) for r in rooms if r.get("is_available"))
            cursor.execute(
                "SELECT * FROM property_media WHERE property_id = %s ORDER BY created_at DESC",
                (property_id,),
            )
            media_items = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "public/property_detail.html",
        prop=prop,
        rooms=rooms,
        media_items=media_items,
    )


@public_bp.route("/property/<int:property_id>/enquire", methods=["POST"])
@login_required
def submit_enquiry(property_id):
    if not current_user.is_authenticated:
        flash("Please log in or register as a student to submit an enquiry.", "info")
        return redirect(url_for("auth.login"))

    if current_user.is_admin:
        flash("Admin accounts cannot submit student enquiries.", "error")
        return redirect(url_for("public.property_detail", property_id=property_id))

    move_in_date = request.form.get("move_in_date") or None
    funding_type = request.form.get("funding_type", "NSFAS").strip()
    preferred_room_id = request.form.get("room_id") or None
    message = request.form.get("message", "").strip()

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO enquiries (student_id, property_id, room_id, move_in_date, funding_type, message, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'Pending')
                """,
                (current_user.id, property_id, preferred_room_id, move_in_date, funding_type, message),
            )
        flash("Your accommodation enquiry has been submitted! We will review it shortly.", "success")
    finally:
        conn.close()

    return redirect(url_for("student.my_enquiries"))