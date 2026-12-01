import os
import ssl
import pymysql
from pymysql.cursors import DictCursor
from flask_login import UserMixin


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
            self.is_admin = bool(user_data.get("is_admin", 0))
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
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (full_name, email, phone, password_hash, is_admin)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (full_name, email, phone, password_hash, is_admin),
                )
                return cursor.lastrowid
        finally:
            conn.close()


def get_user_by_id(user_id):
    return User.get_by_id(user_id)