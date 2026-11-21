r"""初始化并启动 MySQL 8.0（绿色版，免安装、不改系统服务）。

- 数据目录：env\mysql-data
- 端口：3306
- root 密码：course123（仅本地开发用）
- 业务库：newsdb，业务账号：news / news123

注意：my.ini 中必须使用正斜杠，否则 Windows 路径里的 \t \n 会被 MySQL 当转义符解析。
"""
import os
import subprocess
import sys
import time

ROOT = r"D:\DSHworkspace\AINews\env"
BASE = os.path.join(ROOT, "mysql")
DATA = os.path.join(ROOT, "mysql-data")
LOGS = os.path.join(ROOT, "logs")
MYSQLD = os.path.join(BASE, "bin", "mysqld.exe")
MYSQL = os.path.join(BASE, "bin", "mysql.exe")
CNF = os.path.join(ROOT, "my.ini")

MY_CNF = f"""[mysqld]
basedir={BASE}
datadir={DATA}
port=3306
bind-address=127.0.0.1
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci
default-time-zone=+08:00
max_connections=100
tmpdir={os.path.join(ROOT, 'tmp-mysql')}
log-error={os.path.join(LOGS, 'mysql-error.log')}
slow_query_log=0
named_pipe=1

[client]
port=3306
default-character-set=utf8mb4
""".replace("\\", "/")


def main():
    os.makedirs(LOGS, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "tmp-mysql"), exist_ok=True)
    with open(CNF, "w", encoding="utf-8") as f:
        f.write(MY_CNF)
    print("wrote", CNF, flush=True)

    if not os.path.isdir(os.path.join(DATA, "mysql")):
        print("initializing datadir ...", flush=True)
        p = subprocess.run([MYSQLD, f"--defaults-file={CNF}", "--initialize-insecure",
                            "--console"], capture_output=True, text=True, timeout=300)
        print("init rc=", p.returncode, flush=True)
        print((p.stderr or "")[-1500:], flush=True)
        if p.returncode != 0:
            sys.exit(1)
    else:
        print("datadir exists, skip init", flush=True)

    print("starting mysqld ...", flush=True)
    log = open(os.path.join(LOGS, "mysqld-stdout.log"), "ab")
    proc = subprocess.Popen([MYSQLD, f"--defaults-file={CNF}", "--console"],
                            stdout=log, stderr=log,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    print("mysqld pid", proc.pid, flush=True)

    # 等待端口就绪
    ready = False
    for i in range(60):
        time.sleep(2)
        r = subprocess.run([MYSQL, "-u", "root", "--skip-password", "-e", "SELECT 1"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            ready = True
            print(f"mysqld ready after {2*(i+1)}s", flush=True)
            break
        if proc.poll() is not None:
            print("mysqld exited early, see logs", flush=True)
            break
    if not ready:
        print("NOT READY", flush=True)
        tail = os.path.join(LOGS, "mysql-error.log")
        if os.path.exists(tail):
            with open(tail, encoding="utf-8", errors="ignore") as f:
                print(f.read()[-2000:], flush=True)
        sys.exit(1)

    sql = (
        "CREATE DATABASE IF NOT EXISTS newsdb DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
        "CREATE USER IF NOT EXISTS 'news'@'127.0.0.1' IDENTIFIED BY 'news123';"
        "CREATE USER IF NOT EXISTS 'news'@'localhost' IDENTIFIED BY 'news123';"
        "GRANT ALL PRIVILEGES ON newsdb.* TO 'news'@'127.0.0.1';"
        "GRANT ALL PRIVILEGES ON newsdb.* TO 'news'@'localhost';"
        "ALTER USER 'root'@'localhost' IDENTIFIED BY 'course123';"
        "FLUSH PRIVILEGES;"
    )
    r = subprocess.run([MYSQL, "-u", "root", "--skip-password", "-e", sql],
                       capture_output=True, text=True)
    print("bootstrap rc=", r.returncode, r.stderr[-500:] if r.stderr else "", flush=True)

    r = subprocess.run([MYSQL, "-u", "news", "-pnews123", "-h", "127.0.0.1",
                        "-e", "SELECT VERSION() AS v; SHOW DATABASES;"],
                       capture_output=True, text=True)
    print("verify rc=", r.returncode, flush=True)
    print(r.stdout, r.stderr, flush=True)
    print("DONE mysql", flush=True)


if __name__ == "__main__":
    main()
