"""建库、建业务账号、设置 root 密码，并做一次真实连接验证。"""
import os
import sys

import pymysql

ROOT = r"D:\DSHworkspace\AINews\env"
VPY = os.path.join(ROOT, "python-venv", "Scripts", "python.exe")

SQL = [
    "CREATE DATABASE IF NOT EXISTS newsdb DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci",
    "CREATE USER IF NOT EXISTS 'news'@'localhost' IDENTIFIED BY 'news123'",
    "CREATE USER IF NOT EXISTS 'news'@'127.0.0.1' IDENTIFIED BY 'news123'",
    "GRANT ALL PRIVILEGES ON newsdb.* TO 'news'@'localhost'",
    "GRANT ALL PRIVILEGES ON newsdb.* TO 'news'@'127.0.0.1'",
    "ALTER USER 'root'@'localhost' IDENTIFIED BY 'course123'",
    "FLUSH PRIVILEGES",
]


def main():
    conn = pymysql.connect(host="127.0.0.1", port=3306, user="root", password="",
                           connect_timeout=8, autocommit=True)
    cur = conn.cursor()
    cur.execute("SELECT VERSION(), @@character_set_server, @@named_pipe")
    print("server:", cur.fetchone(), flush=True)
    for stmt in SQL:
        cur.execute(stmt)
        print("ok:", stmt, flush=True)
    conn.close()

    conn = pymysql.connect(host="127.0.0.1", port=3306, user="news", password="news123",
                           database="newsdb", connect_timeout=8)
    cur = conn.cursor()
    cur.execute("SELECT DATABASE(), CURRENT_USER(), VERSION()")
    print("verify:", cur.fetchone(), flush=True)
    cur.execute("CREATE TABLE IF NOT EXISTS _smoke (id INT PRIMARY KEY, t VARCHAR(20))")
    cur.execute("INSERT INTO _smoke VALUES (1,'ok') ON DUPLICATE KEY UPDATE t='ok'")
    cur.execute("SELECT * FROM _smoke")
    print("table ok:", cur.fetchall(), flush=True)
    cur.execute("DROP TABLE _smoke")
    conn.close()
    print("DONE mysql bootstrap", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("FAIL", type(e).__name__, e, flush=True)
        sys.exit(1)
