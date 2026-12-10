"""Chạy từng thí nghiệm bằng các tiến trình Python độc lập và RabbitMQ thật."""
import argparse
import os
import queue
import subprocess
import sys
import threading
import uuid
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("cau", type=int, choices=range(1, 6))
case = parser.parse_args().cau
os.chdir(Path(__file__).resolve().parent)
os.environ["DK_SCOPE"] = f"demo-{case}-{uuid.uuid4().hex[:8]}"
os.environ["PYTHONIOENCODING"] = "utf-8"
from app import SCOPE, connect

workers = []
queues = set()
lines = queue.Queue()
roles = {"email": "email_sv", "hoc-phi": "hoc_phi", "tkb": "thoi_khoa_bieu", "si-so": "thong_ke"}


def read_worker(process):
    for line in process.stdout:
        lines.put(line.rstrip())


def read():
    try:
        line = lines.get(timeout=15)
    except queue.Empty:
        raise RuntimeError("Quá thời gian chờ subscriber. Kiểm tra log và RabbitMQ.") from None
    print(line, flush=True)
    return line


def start(role, shared=False):
    name = "thu-chung" if shared else role
    queues.add(f"{SCOPE}.{name}")
    process = subprocess.Popen([sys.executable, roles[role] + ".py", "--queue", name],
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    workers.append(process)
    threading.Thread(target=read_worker, args=(process,), daemon=True).start()
    assert "Sẵn sàng" in read()
    return process


def send(*args):
    result = subprocess.run([sys.executable, "dang_ky.py", *args], capture_output=True,
                            text=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(result.stderr)
    print(result.stdout.strip(), flush=True)
    return result.stdout.split()[2]


def received(event_id):
    line = read()
    assert event_id in line, line
    return line


def stop(process):
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=10)


connection, channel = connect()
try:
    if case in (1, 2):
        for role in ["email", "hoc-phi", "tkb"]:
            start(role, shared=case == 2)
        if case == 1:
            eid = send("moi", "SV01", "CSDL", "3")
            assert {received(eid).split("]")[0] for _ in range(3)} == {"[email", "[hoc-phi", "[tkb"}
        else:
            for index in range(1, 7):
                received(send("moi", "SV02", f"MH{index:02}", "2"))
            state = channel.queue_declare(queue=f"{SCOPE}.thu-chung", passive=True).method
            print(f"Queue chung | Consumers={state.consumer_count} | Ready={state.message_count}")
            assert (state.consumer_count, state.message_count) == (3, 0)
    elif case == 3:
        stop(start("hoc-phi"))
        print("Đã tắt Học phí. Bắt đầu đăng ký 5 môn.")
        ids = {send("moi", "SV03", f"MH{i:02}", "1") for i in range(1, 6)}
        state = channel.queue_declare(queue=f"{SCOPE}.hoc-phi", passive=True).method
        print(f"Học phí đang tắt | Consumers={state.consumer_count} | Ready={state.message_count}")
        assert (state.consumer_count, state.message_count) == (0, 5)
        start("hoc-phi")
        delivered = [read() for _ in range(5)]
        assert {line.split()[1] for line in delivered} == ids
        assert "2.500.000" in delivered[-1]
    elif case == 4:
        start("email")
        received(send("moi", "SV01", "CSDL", "3"))
        start("si-so")
        for i in (2, 3):
            eid = send("moi", f"SV0{i}", "CSDL", "3")
            results = [received(eid), received(eid)]
            assert any(f"Sĩ số CSDL | {i-1} sinh viên" in line for line in results)
    else:
        start("hoc-phi")
        eid = send("moi", "SV05", "CSDL", "3")
        assert "Đã cộng" in received(eid)
        assert eid == send("gui-lai", eid)
        assert "Bỏ qua bản trùng | SV05 | Tổng học phí 1.500.000 đồng" in received(eid)
    print(f"Đã kiểm tra xong câu {case}.")
finally:
    for worker in workers:
        stop(worker)
    for name in queues:
        channel.queue_delete(queue=name)
    channel.exchange_delete(exchange=SCOPE)
    connection.close()
