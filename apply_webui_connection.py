import paramiko, os, json, time

if os.path.exists('.env'):
    with open('.env') as f:
        for l in f:
            if '=' in l and not l.startswith('#'):
                k, v = l.strip().split('=', 1)
                os.environ.setdefault(k, v)

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(os.environ.get('PROXMOX_HOST', '192.168.1.100'), username=os.environ.get('PROXMOX_USER', 'root'), password=os.environ.get('PROXMOX_PASSWORD', ''))

update_script = """import sqlite3, json, time

conn = sqlite3.connect('/datastore/open-webui/webui.db')
c = conn.cursor()

now = int(time.time())

c.execute("UPDATE config SET value = ?, updated_at = ? WHERE key = 'openai.enable';", (json.dumps(True), now))
c.execute("UPDATE config SET value = ?, updated_at = ? WHERE key = 'openai.api_base_urls';", (json.dumps(["http://host.docker.internal:8081/v1"]), now))
c.execute("UPDATE config SET value = ?, updated_at = ? WHERE key = 'openai.api_keys';", (json.dumps(["sk-olala"]), now))
conn.commit()

c.execute("SELECT key, value FROM config WHERE key LIKE 'openai.%';")
for r in c.fetchall():
    print(r[0], "->", r[1])

conn.close()
"""

sftp = ssh.open_sftp()
with sftp.file('/tmp/update_webui_db.py', 'w') as f:
    f.write(update_script)
sftp.close()

# Push into container 100
ssh.exec_command("pct push 100 /tmp/update_webui_db.py /tmp/update_webui_db.py")
time.sleep(1)

stdin, stdout, stderr = ssh.exec_command("pct exec 100 -- python3 /tmp/update_webui_db.py")
print("UPDATE RESULT:\n", stdout.read().decode())
print("STDERR:\n", stderr.read().decode())

# Restart open-webui container so it picks up the db change
stdin, stdout, stderr = ssh.exec_command("pct exec 100 -- docker restart open-webui")
print("RESTART CONTAINER:\n", stdout.read().decode())

ssh.close()
