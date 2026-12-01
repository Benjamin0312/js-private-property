import json
from flask import Blueprint, render_template, request, abort
from flask_login import current_user
from app.db import get_db_connection

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def index():
    return render_template("public/index.html")


@public_bp.route("/browse")
def browse():
    city_filter = request.args.get("city", "").strip()
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            query = """
                SELECT p.*,
                       COUNT(r.room_id) AS total_rooms,
                       SUM(CASE WHEN r.is_available = 1 THEN 1 ELSE 0 END) AS available_rooms
                FROM properties p
                LEFT JOIN rooms r ON p.property_id = r.property_id
                WHERE p.status = 'Active'
            """
            params = []
            if city_filter:
                query += " AND (p.city LIKE %s OR p.name LIKE %s OR p.address LIKE %s)"
                like_term = f"%{city_filter}%"
                params.extend([like_term, like_term, like_term])

            query += " GROUP BY p.property_id ORDER BY p.created_at DESC"
            cursor.execute(query, params)
            properties = cursor.fetchall()

            fav_ids = set()
            if current_user.is_authenticated and not current_user.is_admin:
                cursor.execute("SELECT property_id FROM favorites WHERE student_id = %s", (current_user.id,))
                fav_ids = {row["property_id"] for row in cursor.fetchall()}

            for prop in properties:
                prop["amenities_list"] = json.loads(prop["amenities"]) if prop["amenities"] else []
                prop["is_favorite"] = prop["property_id"] in fav_ids
    finally:
        conn.close()

    return render_template("public/browse.html", properties=properties, city_filter=city_filter)


@public_bp.route("/property/<int:property_id>")
def property_detail(property_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM properties WHERE property_id = %s", (property_id,))
            prop = cursor.fetchone()
            if not prop:
                abort(404)

            prop["amenities_list"] = json.loads(prop["amenities"]) if prop["amenities"] else []

            cursor.execute(
                "SELECT * FROM rooms WHERE property_id = %s ORDER BY is_available DESC, monthly_rent ASC",
                (property_id,),
            )
            rooms = cursor.fetchall()

            is_favorite = False
            if current_user.is_authenticated and not current_user.is_admin:
                cursor.execute(
                    "SELECT 1 FROM favorites WHERE student_id = %s AND property_id = %s",
                    (current_user.id, property_id),
                )
                is_favorite = cursor.fetchone() is not None
    finally:
        conn.close()

    return render_template("public/property_detail.html", prop=prop, rooms=rooms, is_favorite=is_favorite)