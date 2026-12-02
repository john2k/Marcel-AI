import paramiko, os, time

if os.path.exists('.env'):
    with open('.env') as f:
        for l in f:
            if '=' in l and not l.startswith('#'):
                k, v = l.strip().split('=', 1)
                os.environ.setdefault(k, v)

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(os.environ.get('PROXMOX_HOST', '192.168.1.100'), username=os.environ.get('PROXMOX_USER', 'root'), password=os.environ.get('PROXMOX_PASSWORD', ''))

sftp = ssh.open_sftp()
# Push updated nginx config
sftp.put('configs/nginx-marcel.conf', '/tmp/nginx-marcel.conf')
# Push updated marcel_core_api.py
sftp.put('marcel_core_api.py', '/tmp/marcel_core_api.py')
sftp.close()

# Copy into container 100
ssh.exec_command("pct push 100 /tmp/nginx-marcel.conf /etc/nginx/sites-available/default")
ssh.exec_command("pct push 100 /tmp/marcel_core_api.py /opt/marcel_core_api.py")
ssh.exec_command("pct push 100 /tmp/marcel_core_api.py /datastore/marcel_core_api.py")
time.sleep(1)

# Test and reload nginx, and restart marcel-core service
cmd = """pct exec 100 -- bash -c "
nginx -t && systemctl reload nginx
systemctl restart marcel-core
systemctl status marcel-core --no-pager
systemctl status olala --no-pager
"
"""
stdin, stdout, stderr = ssh.exec_command(cmd)
print("DEPLOY OUTPUT:\n", stdout.read().decode())
print("STDERR:\n", stderr.read().decode())

ssh.close()
