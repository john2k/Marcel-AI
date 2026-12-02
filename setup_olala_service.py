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

# 1. Kill manual processes
print("Stopping any manual llama processes...")
ssh.exec_command("pct exec 100 -- pkill -9 -f llama || true")
time.sleep(2)

# 2. Write systemd service file
service_content = """[Unit]
Description=Olala v1.0 Mini LLM Server (Vulkan GPU Acceleration)
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/datastore/llama.cpp-olala
ExecStart=/datastore/llama.cpp-olala/build/bin/llama-server -m /datastore/models/olala/Olala-v1.0-mini-7A1B-q5_k_m.gguf -ngl 99 -t 8 -c 4096 --host 0.0.0.0 --port 8081 --alias olala-v1.0-mini
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
"""

sftp = ssh.open_sftp()
with sftp.file('/tmp/olala.service', 'w') as f:
    f.write(service_content)
sftp.close()

# Copy service file into container
ssh.exec_command("pct push 100 /tmp/olala.service /etc/systemd/system/olala.service")
time.sleep(1)

# Enable and start olala.service
cmd_enable = """pct exec 100 -- bash -c "
systemctl daemon-reload
systemctl enable --now olala
systemctl status olala --no-pager
"
"""
stdin, stdout, stderr = ssh.exec_command(cmd_enable)
print("SYSTEMCTL STATUS:\n", stdout.read().decode())

time.sleep(4)

# 3. Recreate open-webui container with OpenAI API enabled
docker_cmd = """pct exec 100 -- bash -c "
docker stop open-webui && docker rm open-webui
docker run -d -p 3000:8080 \
  --add-host=host.docker.internal:host-gateway \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e OPENAI_API_BASE_URL=http://host.docker.internal:8081/v1 \
  -e OPENAI_API_KEY=sk-olala \
  -e WEBUI_AUTH=True \
  -v /datastore/open-webui:/app/backend/data \
  --name open-webui \
  --restart always \
  ghcr.io/open-webui/open-webui:main
"
"""
stdin, stdout, stderr = ssh.exec_command(docker_cmd)
print("DOCKER RUN:\n", stdout.read().decode())
print("DOCKER ERR:\n", stderr.read().decode())

time.sleep(5)

# Verify olala health
stdin, stdout, stderr = ssh.exec_command("pct exec 100 -- curl -s http://127.0.0.1:8081/health")
print("OLALA HEALTH:\n", stdout.read().decode())

ssh.close()
