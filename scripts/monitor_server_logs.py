"""
Live Server Training Log Monitor & Local Sync Tool.
Refreshes GPU status and training/build/download logs from the 96G server every 5 seconds,
and saves mirrored copies locally under logs/server/.
"""
import os
import sys
import time
from pathlib import Path
import paramiko

HOST = "connect.bjb3.seetacloud.com"
PORT = 25548
USER = "root"
PASSWORD = os.environ.get("LAW_SERVER_PWD", "d=hDAXxgt2Ps,q756vJ0u5frCeyC+2BF")

LOCAL_LOG_DIR = Path(__file__).resolve().parents[1] / "logs" / "server"
LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)

REMOTE_LOGS = [
    "/autodl-fs/data/LLM/train_lora.log",
    "/autodl-fs/data/LLM/result/7BLora/v2/train_lora_v2.log",
    "/autodl-fs/data/LLM/result/7BLora/v3/train_lora_v3.log",
    "/autodl-fs/data/LLM/result/7BLora/v4/train_lora_v4.log",
    "/autodl-fs/data/LLM/distill_32b_to_7b.log",
    "/autodl-fs/data/LLM/result/distill_32b_to_7b/v2/distill_v2.log",
    "/autodl-fs/data/LLM/llamacpp_build.log",
]


def fetch_and_render(once: bool = False):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, port=PORT, username=USER, password=PASSWORD, timeout=20)
    sftp = client.open_sftp()

    try:
        while True:
            _, out, _ = client.exec_command(
                "nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu --format=csv,noheader; "
                "echo '===MODELS==='; du -sh /autodl-fs/data/LLM/models/* 2>/dev/null || true; "
                "echo '===TRAIN_LORA_V4==='; (tr '\\r' '\\n' < /autodl-fs/data/LLM/result/7BLora/v4/train_lora_v4.log 2>/dev/null | grep -v 'Loading weights:' | tail -n 12) || echo '(not started)'; "
                "echo '===DISTILL_V2==='; (tr '\\r' '\\n' < /autodl-fs/data/LLM/result/distill_32b_to_7b/v2/distill_v2.log 2>/dev/null | grep -v 'Loading weights:' | tail -n 10) || echo '(starting)'; "
                "echo '===LLAMACPP==='; tail -n 5 /autodl-fs/data/LLM/llamacpp_build.log 2>/dev/null || echo '(not started)'"
            )
            report = out.read().decode("utf-8", errors="replace")

            # Mirror logs locally
            for rpath in REMOTE_LOGS:
                try:
                    sftp.stat(rpath)
                    sftp.get(rpath, str(LOCAL_LOG_DIR / Path(rpath).name))
                except Exception:
                    pass

            if not once:
                os.system("cls" if os.name == "nt" else "clear")
            print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 96G 服务器训练实时监控（日志已同步至 {LOCAL_LOG_DIR}）")
            print("=" * 78)
            print(report)
            if once:
                break
            time.sleep(5)
    except KeyboardInterrupt:
        print("\n已停止监控，本地镜像日志已保存。")
    finally:
        sftp.close()
        client.close()


if __name__ == "__main__":
    fetch_and_render(once="--once" in sys.argv)
