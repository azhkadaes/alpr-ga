"""Manage accounts, device keys, the camera source and the approach line; never embeds default credentials."""
import argparse
import getpass
import secrets
from sqlalchemy import select
from app.core.auth import passwords, digest
from app.db.models import User, Camera, Device
from app.db.session import SessionLocal


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["bootstrap", "reset-password", "device", "set-role", "camera-config",
                                            "camera-source"])
    parser.add_argument("--username", default="operator")
    parser.add_argument("--role", choices=["admin", "security_officer"])
    parser.add_argument("--device-id", default="worker-01")
    parser.add_argument("--kind", choices=["inference_worker", "gate_controller"], default="inference_worker")
    parser.add_argument("--camera-id", default="CAM-01")
    parser.add_argument("--line", type=float, nargs=4)
    parser.add_argument("--direction", choices=["positive_to_negative", "negative_to_positive"])
    parser.add_argument("--camera-source", choices=["clip", "nvr", "webcam"], default="clip",
                        help="camera-config: the camera source whose view the approach line is drawn on; "
                             "camera-source: the camera source the worker reads")
    args = parser.parse_args()
    if args.command == "set-role" and args.role is None:
        parser.error("set-role requires --role")
    if args.command == "camera-config" and (args.line is None or args.direction is None):
        parser.error("camera-config requires --line X1 Y1 X2 Y2 and --direction")
    with SessionLocal() as db:
        if args.command not in ("set-role", "reset-password") and not db.get(Camera, "CAM-01"):
            db.add(Camera(id="CAM-01", name="Gerbang Utama"))
            db.flush()
        if args.command == "camera-config":
            from app.schemas.requests import CrossingConfig
            crossing = CrossingConfig(line=(tuple(args.line[:2]), tuple(args.line[2:])), direction=args.direction)
            camera = db.get(Camera, args.camera_id)
            if camera is None:
                raise SystemExit("Camera not found")
            key = "crossing" if args.camera_source == "clip" else f"{args.camera_source}_crossing"
            camera.config = {**camera.config, key: crossing.model_dump(mode="json")}
        elif args.command == "camera-source":
            camera = db.get(Camera, args.camera_id)
            if camera is None:
                raise SystemExit("Camera not found")
            # The running worker reads this within 2 s and switches without reloading its models.
            camera.config = {**camera.config, "camera_source": args.camera_source}
        elif args.command == "bootstrap":
            if db.scalar(select(User).where(User.username == args.username)):
                raise SystemExit("Account already exists; use set-role to change its role")
            password = getpass.getpass("Account password (minimum 12 characters): ")
            if len(password) < 12:
                raise SystemExit("Password too short")
            db.add(User(username=args.username, password_hash=passwords.hash(password), role=args.role or "admin"))
        elif args.command == "reset-password":
            account = db.scalar(select(User).where(User.username == args.username))
            if account is None:
                raise SystemExit("Account not found")
            password = getpass.getpass("New password (minimum 12 characters): ")
            if len(password) < 12:
                raise SystemExit("Password too short")
            account.password_hash = passwords.hash(password)
            from app.db.models import Session, utcnow
            from sqlalchemy import update
            db.execute(update(Session).where(Session.user_id == account.id).values(revoked_at=utcnow()))
        elif args.command == "set-role":
            account = db.scalar(select(User).where(User.username == args.username).with_for_update())
            if account is None:
                raise SystemExit("Account not found")
            if account.role == "admin" and args.role != "admin" and account.active:
                another = db.scalar(select(User.id).where(User.role == "admin", User.active.is_(True), User.id != account.id))
                if another is None:
                    raise SystemExit("Cannot demote the last active administrator")
            account.role = args.role
            from app.db.models import Session, utcnow
            from sqlalchemy import update
            db.execute(update(Session).where(Session.user_id == account.id).values(revoked_at=utcnow()))
        else:
            key = secrets.token_urlsafe(48)
            device = db.get(Device, args.device_id)
            if device is None:
                db.add(Device(id=args.device_id, camera_id="CAM-01", kind=args.kind, key_hash=digest(key)))
            elif device.kind != args.kind:
                raise SystemExit(f"Device {args.device_id} is registered as {device.kind}, not {args.kind}")
            else:
                # Re-issuing replaces a lost key; the previous key stops working.
                device.key_hash = digest(key)
        db.commit()
        if args.command == "device":
            print("Save this provisioning key securely; it will not be shown again:")
            print(key)


if __name__ == "__main__":
    main()
