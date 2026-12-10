"""Thành phần dùng chung cho các chương trình đăng ký môn."""
import argparse
import json
import os
import sqlite3
from pathlib import Path

import pika

SCOPE = os.getenv("DK_SCOPE", "dang-ky")
PRICE = 500_000


def database():
    folder = Path(".data") / SCOPE
    folder.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(folder / "events.sqlite", timeout=15)


def connect():
    connection = pika.BlockingConnection(pika.ConnectionParameters("127.0.0.1"))
    channel = connection.channel()
    channel.exchange_declare(exchange=SCOPE, exchange_type="fanout", durable=True)
    return connection, channel


def publish(event):
    connection, channel = connect()
    try:
        channel.confirm_delivery()
        channel.basic_publish(
            exchange=SCOPE, routing_key="", body=json.dumps(event).encode(),
            properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
        )
    finally:
        connection.close()


def handle(role, event, db):
    sid, course = event["student_id"], event["course_id"]
    if role == "email":
        return f"Đã gửi email cho SV {sid} về môn {course}."
    if role == "hoc-phi":
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS fees (id TEXT PRIMARY KEY, student TEXT, amount INTEGER)")
            row = db.execute("INSERT OR IGNORE INTO fees VALUES (?, ?, ?)",
                             (event["event_id"], sid, PRICE * event["credits"]))
            total, = db.execute("SELECT SUM(amount) FROM fees WHERE student=?", (sid,)).fetchone()
        action = "Đã cộng" if row.rowcount else "Bỏ qua bản trùng"
        return f"{action} | {sid} | Tổng học phí {total:,} đồng".replace(",", ".")
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS courses (
            role TEXT, student TEXT, course TEXT, PRIMARY KEY(role, student, course))""")
        db.execute("INSERT OR IGNORE INTO courses VALUES (?, ?, ?)", (role, sid, course))
        if role == "tkb":
            courses = db.execute("SELECT course FROM courses WHERE role=? AND student=? ORDER BY course",
                                 (role, sid))
            return f"TKB {sid} | " + ", ".join(row[0] for row in courses)
        count, = db.execute("SELECT COUNT(*) FROM courses WHERE role=? AND course=?",
                            (role, course)).fetchone()
        return f"Sĩ số {course} | {count} sinh viên"


def consume(role):
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", default=role, help="Dùng thu-chung để thử câu 2")
    args = parser.parse_args()
    connection, channel = connect()
    queue = f"{SCOPE}.{args.queue}"
    db = database()

    def receive(ch, method, properties, body):
        event = json.loads(body)
        result = handle(role, event, db)
        ch.basic_ack(method.delivery_tag)
        print(f"[{role}] {event['event_id']} | {result}", flush=True)

    try:
        channel.queue_declare(queue=queue, durable=True)
        channel.queue_bind(exchange=SCOPE, queue=queue)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue=queue, on_message_callback=receive, auto_ack=False)
        print(f"[{role}] Sẵn sàng | queue={queue}", flush=True)
        channel.start_consuming()
    except KeyboardInterrupt:
        pass
    finally:
        db.close()
        if connection.is_open:
            connection.close()
