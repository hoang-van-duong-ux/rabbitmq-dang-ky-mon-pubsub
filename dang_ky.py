import argparse
import json
import uuid

from app import database, publish


def main():
    parser = argparse.ArgumentParser(description="Phát thông báo đăng ký môn")
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("moi")
    new.add_argument("student")
    new.add_argument("course")
    new.add_argument("credits", type=int)
    commands.add_parser("gui-lai").add_argument("event_id")
    args = parser.parse_args()
    db = database()
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS sent (id TEXT PRIMARY KEY, payload TEXT)")
        if args.command == "moi":
            if args.credits <= 0:
                parser.error("Số tín chỉ phải lớn hơn 0")
            event = dict(event_id=str(uuid.uuid4()), student_id=args.student,
                         course_id=args.course, credits=args.credits)
            db.execute("INSERT INTO sent VALUES (?, ?)", (event["event_id"], json.dumps(event)))
        else:
            row = db.execute("SELECT payload FROM sent WHERE id=?", (args.event_id,)).fetchone()
            if row is None:
                parser.error("Không tìm thấy mã thông báo trong lịch sử")
            event = json.loads(row[0])
    db.close()
    publish(event)
    print(f"[Đăng ký] {event['event_id']} | {event['student_id']} | "
          f"{event['course_id']} | {event['credits']} tín chỉ")


if __name__ == "__main__":
    main()
