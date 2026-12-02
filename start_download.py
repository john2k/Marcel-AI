import paramiko, os
if os.path.exists('.env'):
    with open('.env') as f:
        for l in f:
            if '=' in l and not l.startswith('#'):
                k, v = l.strip().split('=', 1)
                os.environ.setdefault(k, v)

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(os.environ.get('PROXMOX_HOST', '192.168.1.100'), username=os.environ.get('PROXMOX_USER', 'root'), password=os.environ.get('PROXMOX_PASSWORD', ''))

download_script = """#!/usr/bin/env bash
set -e
mkdir -p /datastore/models/olala
cd /datastore/models/olala

TARGET="Olala-v1.0-mini-7A1B-q5_k_m.gguf"
URL="https://huggingface.co/OVHaiLLM/Olala-v1.0-mini-7A1B-GGUF/resolve/main/${TARGET}"

if [ -f "$TARGET" ]; then
    echo "Model $TARGET already exists! Size: $(du -h $TARGET)"
else
    echo "Starting download of $TARGET..."
    curl -L --progress-bar -C - "$URL" -o "$TARGET"
    echo "Download completed: $(ls -lh $TARGET)"
fi
"""

sftp = ssh.open_sftp()
with sftp.open("/tmp/download_olala.sh", "w") as f:
    f.write(download_script)
sftp.close()

ssh.exec_command("pct push 100 /tmp/download_olala.sh /tmp/download_olala.sh")
ssh.exec_command("pct exec 100 -- chmod +x /tmp/download_olala.sh")
ssh.close()
print("Download script prepared!")
