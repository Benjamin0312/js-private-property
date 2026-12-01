import os
import json
import urllib.request
import urllib.error
from flask import render_template, redirect, url_for, request, flash, current_app
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from werkzeug.security import generate_password_hash
from app.db import User, get_db_connection
from flask import Blueprint, render_template, redirect, url_for, request, flash
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_user, logout_user, login_required, current_user
from app.db import get_db_connection, User

auth_bp = Blueprint("auth", __name__)

def _get_reset_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


def _send_password_reset_email(to_email, full_name, reset_url):
    html_body = f"""
        <p>Hi {full_name},</p>
        <p>We received a request to reset your <strong>JS Private Property</strong> password.</p>
        <p><a href="{reset_url}" style="display:inline-block;padding:10px 18px;background:#1d4ed8;color:#ffffff;text-decoration:none;border-radius:8px;font-weight:bold;">Reset Password</a></p>
        <p>This link expires in 30 minutes. If you did not request a reset, you can safely ignore this email.</p>
    """

    brevo_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender_email = os.environ.get("MAIL_FROM_EMAIL", "").strip()
    resend_key = os.environ.get("RESEND_API_KEY", "").strip()

    try:
        if brevo_key and sender_email:
            payload = json.dumps({
                "sender": {"name": "JS Private Property", "email": sender_email},
                "to": [{"email": to_email, "name": full_name}],
                "subject": "Reset Your JS Private Property Password",
                "htmlContent": html_body,
            }).encode("utf-8")

            req = urllib.request.Request(
                "https://api.brevo.com/v3/smtp/email",
                data=payload,
                headers={
                    "api-key": brevo_key,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "JSPrivateProperty/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status in (200, 201, 202)

        if resend_key:
            sender = os.environ.get("MAIL_FROM", "JS Private Property <onboarding@resend.dev>").strip()
            payload = json.dumps({
                "from": sender,
                "to": [to_email],
                "subject": "Reset Your JS Private Property Password",
                "html": html_body,
            }).encode("utf-8")

            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=payload,
                headers={
                    "Authorization": f"Bearer {resend_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "JSPrivateProperty/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status in (200, 201)

        print(f"[PASSWORD RESET LINK for {to_email}]: {reset_url}")
        return False

    except urllib.error.HTTPError as e:
        error_details = e.read().decode("utf-8", errors="ignore")
        current_app.logger.error(f"Email API HTTP {e.code}: {error_details}")
        return False

@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.get_by_email(email)

        if user:
            serializer = _get_reset_serializer()
            token = serializer.dumps(
                {"user_id": user.id, "hp": (user.password_hash or "")[:15]},
                salt="password-reset-salt",
            )
            reset_url = url_for("auth.reset_password", token=token, _external=True)
            try:
                _send_password_reset_email(user.email, user.full_name, reset_url)
            except Exception as e:
                current_app.logger.error(f"Password reset email failed: {e}")

        # Always show the same message so attackers cannot check which emails exist
        flash("If an account exists for that email, a password reset link has been sent.", "info")
        return redirect(url_for("auth.login"))

    return render_template("auth/forgot_password.html")


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    serializer = _get_reset_serializer()
    try:
        data = serializer.loads(token, salt="password-reset-salt", max_age=1800)  # 30 mins
    except SignatureExpired:
        flash("This password reset link has expired. Please request a new one.", "error")
        return redirect(url_for("auth.forgot_password"))
    except BadSignature:
        flash("Invalid password reset link.", "error")
        return redirect(url_for("auth.forgot_password"))

    user = User.get_by_id(data.get("user_id"))
    if not user or (user.password_hash or "")[:15] != data.get("hp"):
        flash("This reset link has already been used or is no longer valid.", "error")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        new_password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(new_password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("auth/reset_password.html", token=token)

        if new_password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("auth/reset_password.html", token=token)

        new_hash = generate_password_hash(new_password)
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "UPDATE users SET password_hash = %s WHERE user_id = %s",
                    (new_hash, user.id),
                )
        finally:
            conn.close()

        flash("Your password has been updated. Please log in with your new password.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", token=token)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("public.index"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        if not full_name or not email or not password:
            flash("Please fill in all required fields.", "error")
            return render_template("auth/register.html")

        if User.get_by_email(email):
            flash("An account with that email already exists.", "error")
            return render_template("auth/register.html")

        password_hash = generate_password_hash(password)
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (full_name, email, phone, password_hash, role)
                    VALUES (%s, %s, %s, %s, 'student')
                    """,
                    (full_name, email, phone, password_hash),
                )
        finally:
            conn.close()

        flash("Account created! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("public.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.get_by_email(email)
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            next_page = request.args.get("next")
            if next_page:
                return redirect(next_page)
            if user.is_admin:
                return redirect(url_for("admin.my_properties"))
            return redirect(url_for("public.browse"))

        flash("Invalid email or password.", "error")

    return render_template("auth/login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("public.index"))