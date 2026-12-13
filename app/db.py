import os
import ssl
import pymysql
from pymysql.cursors import DictCursor
from flask_login import UserMixin
from werkzeug.security import generate_password_hash


def get_db_connection():
    use_ssl = os.environ.get("DB_SSL", "false").lower() == "true"
    ssl_args = {}

    if use_ssl:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        ssl_args["ssl"] = ctx

    return pymysql.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=int(os.environ.get("DB_PORT", 3306)),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "js_residence_db"),
        cursorclass=DictCursor,
        autocommit=True,
        **ssl_args,
    )

class User(UserMixin):
    def __init__(self, user_data=None, full_name=None, email=None, phone=None, password_hash=None, is_admin=0, user_id=None):
        if isinstance(user_data, dict):
            self.id = user_data.get("user_id") or user_data.get("id")
            self.user_id = self.id
            self.full_name = user_data.get("full_name", "")
            self.email = user_data.get("email", "")
            self.phone = user_data.get("phone")
            self.password_hash = user_data.get("password_hash", "")
            if "role" in user_data and user_data["role"] is not None:
                self.role = user_data["role"]
                self.is_admin = (self.role == "admin")
            else:
                self.is_admin = bool(user_data.get("is_admin", 0))
                self.role = "admin" if self.is_admin else "student"
        else:
            self.id = user_id if user_id is not None else user_data
            self.user_id = self.id
            self.full_name = full_name or ""
            self.email = email or ""
            self.password_hash = password_hash or ""
            if isinstance(phone, (bool, int)) and is_admin == 0:
                self.is_admin = bool(phone)
                self.phone = None
            else:
                self.phone = phone
                self.is_admin = bool(is_admin)
            self.role = "admin" if self.is_admin else "student"

    @staticmethod
    def get_by_id(user_id):
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
                row = cursor.fetchone()
                return User(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def get_by_email(email):
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
                row = cursor.fetchone()
                return User(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def create(full_name, email, phone, password_hash, is_admin=0):
        role = "admin" if is_admin else "student"
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (full_name, email, phone, password_hash, role)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (full_name, email, phone, password_hash, role),
                )
                return cursor.lastrowid
        finally:
            conn.close()


def get_user_by_id(user_id):
    return User.get_by_id(user_id)


def init_db_schema():
    """Creates all required tables and seeds the default admin user if the database is empty."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INT AUTO_INCREMENT PRIMARY KEY,
                    full_name VARCHAR(120) NOT NULL,
                    email VARCHAR(150) NOT NULL UNIQUE,
                    phone VARCHAR(20),
                    password_hash VARCHAR(255) NOT NULL,
                    role ENUM('admin', 'student') DEFAULT 'student',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS properties (
                    property_id INT AUTO_INCREMENT PRIMARY KEY,
                    admin_id INT NOT NULL,
                    name VARCHAR(150) NOT NULL,
                    address VARCHAR(255) DEFAULT '',
                    city VARCHAR(100) NOT NULL,
                    property_type VARCHAR(50) DEFAULT 'Apartment',
                    status VARCHAR(30) DEFAULT 'Active',
                    min_price DECIMAL(10, 2) NULL,
                    max_price DECIMAL(10, 2) NULL,
                    max_occupancy INT DEFAULT 1,
                    main_image_path VARCHAR(500) NULL,
                    description TEXT,
                    amenities TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (admin_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS property_media (
                    media_id INT AUTO_INCREMENT PRIMARY KEY,
                    property_id INT NOT NULL,
                    media_type VARCHAR(20) DEFAULT 'image',
                    file_path VARCHAR(500) NOT NULL,
                    caption VARCHAR(150) DEFAULT 'Property Media',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS rooms (
                    room_id INT AUTO_INCREMENT PRIMARY KEY,
                    property_id INT NOT NULL,
                    room_label VARCHAR(100) NOT NULL,
                    room_type VARCHAR(50) DEFAULT 'Single',
                    capacity INT DEFAULT 1,
                    monthly_rent DECIMAL(10, 2) NOT NULL,
                    deposit_amount DECIMAL(10, 2) DEFAULT 0.00,
                    is_available TINYINT(1) DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS enquiries (
                    enquiry_id INT AUTO_INCREMENT PRIMARY KEY,
                    student_id INT NOT NULL,
                    property_id INT NOT NULL,
                    room_id INT NULL,
                    move_in_date DATE NULL,
                    funding_type VARCHAR(80) DEFAULT 'Self-Funded',
                    message TEXT,
                    status VARCHAR(50) DEFAULT 'Pending',
                    signed_lease_path VARCHAR(500) NULL,
                    signed_house_rules_path VARCHAR(500) NULL,
                    signed_lease_path VARCHAR(500) NULL,
                    signed_house_rules_path VARCHAR(500) NULL,
                    signed_terms_path VARCHAR(500) NULL,
                    combined_documents_path VARCHAR(500) NULL,
                    combined_documents_path VARCHAR(500) NULL,
                    signatures_json LONGTEXT NULL,
                    landlord_signed TINYINT(1) DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (student_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE,
                    FOREIGN KEY (room_id) REFERENCES rooms(room_id) ON DELETE SET NULL
                )
                """
            )

            cursor.execute(
                """
               CREATE TABLE IF NOT EXISTS student_applications (
                    application_id INT AUTO_INCREMENT PRIMARY KEY,
                    enquiry_id INT NOT NULL UNIQUE,
                    student_id INT NOT NULL,
                    popia_consent TINYINT(1) DEFAULT 1,
                    form_data LONGTEXT NOT NULL,
                    id_document_path VARCHAR(500) NULL,
                    proof_of_address_path VARCHAR(500) NULL,
                    recent_photo_path VARCHAR(500) NULL,
                    proof_of_reg_path VARCHAR(500) NULL,
                    academic_results_path VARCHAR(500) NULL,
                    student_card_path VARCHAR(500) NULL,
                    bursary_letter_path VARCHAR(500) NULL,
                    nsfas_screenshot_path VARCHAR(500) NULL,
                    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (enquiry_id) REFERENCES enquiries(enquiry_id) ON DELETE CASCADE,
                    FOREIGN KEY (student_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    ticket_id INT AUTO_INCREMENT PRIMARY KEY,
                    student_id INT NOT NULL,
                    property_id INT NOT NULL,
                    room_id INT NOT NULL,
                    category VARCHAR(80) DEFAULT 'General',
                    subject VARCHAR(200) NOT NULL DEFAULT '',
                    description TEXT NOT NULL,
                    photo_path VARCHAR(500) NULL,
                    status VARCHAR(40) DEFAULT 'Open',
                    admin_notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    resolved_at TIMESTAMP NULL,
                    FOREIGN KEY (student_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE,
                    FOREIGN KEY (room_id) REFERENCES rooms(room_id) ON DELETE CASCADE
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS favorites (
                    favorite_id INT AUTO_INCREMENT PRIMARY KEY,
                    student_id INT NOT NULL,
                    property_id INT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY unique_fav (student_id, property_id),
                    FOREIGN KEY (student_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE
                )
                """
            )

            from app.services.pdf_service import ensure_document_templates_table
            ensure_document_templates_table(cursor)

            # Seed default landlord admin account if no admin exists yet
            cursor.execute("SELECT user_id FROM users WHERE role = 'admin' LIMIT 1")
            if not cursor.fetchone():
                cursor.execute(
                    """
                    INSERT INTO users (full_name, email, phone, password_hash, role)
                    VALUES (%s, %s, %s, %s, 'admin')
                    """,
                    (
                        "Juma Suddy",
                        "admin@jsproperty.co.za",
                        "0000000000",
                        generate_password_hash("ChangeMe123!"),
                    ),
                )
    finally:
        conn.close()