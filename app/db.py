import pymysql
from pymysql.cursors import DictCursor
from flask import current_app
from flask_login import UserMixin


def get_db_connection():
    return pymysql.connect(
        host=current_app.config["DB_HOST"],
        port=current_app.config["DB_PORT"],
        user=current_app.config["DB_USER"],
        password=current_app.config["DB_PASSWORD"],
        database=current_app.config["DB_NAME"],
        cursorclass=DictCursor,
        autocommit=True,
    )


class User(UserMixin):
    def __init__(self, row):
        self.id = row["user_id"]
        self.full_name = row["full_name"]
        self.email = row["email"]
        self.phone = row.get("phone")
        self.password_hash = row["password_hash"]
        self.role = row["role"]

    @property
    def is_admin(self):
        return self.role == "admin"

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