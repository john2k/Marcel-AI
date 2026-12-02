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

build_script = """#!/usr/bin/env bash
set -e
cd /datastore/llama.cpp-olala
rm -rf build
echo "Configuring with Vulkan..."
cmake -B build -DGGML_VULKAN=ON -DCMAKE_BUILD_TYPE=Release -DLLAMA_USE_PREBUILT_UI=OFF

echo "Building binaries with 16 threads..."
cmake --build build -j16

echo "Testing compiled binaries..."
./build/bin/llama-cli --version || true
./build/bin/llama-server --version || true
"""

sftp = ssh.open_sftp()
with sftp.open("/tmp/build_olala.sh", "w") as f:
    f.write(build_script)
sftp.close()

ssh.exec_command("pct push 100 /tmp/build_olala.sh /tmp/build_olala.sh")
ssh.exec_command("pct exec 100 -- chmod +x /tmp/build_olala.sh")
stdin, stdout, stderr = ssh.exec_command("pct exec 100 -- /tmp/build_olala.sh")
print(stdout.read().decode())
print(stderr.read().decode())
ssh.close()
