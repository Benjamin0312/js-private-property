import os
import ssl
import pymysql
from pymysql.cursors import DictCursor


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