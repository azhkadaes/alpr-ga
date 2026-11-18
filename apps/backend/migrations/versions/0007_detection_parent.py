"""Make detection the parent record for inference outcomes and snapshots."""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"


def _drop_fk(table, columns):
    inspector = sa.inspect(op.get_bind())
    for fk in inspector.get_foreign_keys(table):
        if set(fk.get("constrained_columns") or ()) & set(columns):
            op.drop_constraint(fk["name"], table, type_="foreignkey")


def _drop_indexes(table, columns):
    inspector = sa.inspect(op.get_bind())
    for index in inspector.get_indexes(table):
        if set(index.get("column_names") or ()) & set(columns):
            op.drop_index(index["name"], table_name=table)
    inspector = sa.inspect(op.get_bind())
    for constraint in inspector.get_unique_constraints(table):
        if set(constraint.get("column_names") or ()) & set(columns):
            op.drop_constraint(constraint["name"], table, type_="unique")


def _make_missing_detections(connection):
    events = connection.execute(sa.text(
        "SELECT device_id, client_event_id, camera_id, timestamp, snapshot_url, 'completed' AS status "
        "FROM inference_events UNION ALL "
        "SELECT device_id, client_event_id, camera_id, timestamp, snapshot_url, 'failed' AS status "
        "FROM inference_failures"
    )).mappings().all()
    for row in events:
        exists = connection.execute(sa.text(
            "SELECT id FROM detections WHERE device_id=:device AND client_event_id=:event LIMIT 1"
        ), {"device": row["device_id"], "event": row["client_event_id"]}).first()
        if exists:
            continue
        camera = row["camera_id"]
        if not camera:
            camera = connection.execute(sa.text(
                "SELECT camera_id FROM devices WHERE id=:device"
            ), {"device": row["device_id"]}).scalar()
        if not camera:
            raise RuntimeError(f"Cannot recover camera for device {row['device_id']!r}")
        connection.execute(sa.text(
            "INSERT INTO detections (device_id, client_event_id, started_at, status) "
            "VALUES (:device, :event, :started, :status)"
        ), {"device": row["device_id"], "event": row["client_event_id"],
            "started": row["timestamp"], "status": row["status"]})


def upgrade():
    connection = op.get_bind()
    conflict = connection.execute(sa.text(
        "SELECT e.device_id, e.client_event_id FROM inference_events e "
        "JOIN inference_failures f ON f.device_id=e.device_id "
        "AND f.client_event_id=e.client_event_id LIMIT 1"
    )).first()
    if conflict:
        raise RuntimeError(
            "An existing detection has both an inference and a failure outcome; "
            f"resolve it before migration 0007: {conflict}"
        )
    op.add_column("detections", sa.Column("camera_id", sa.String(80), nullable=True))
    op.add_column("detections", sa.Column("snapshot_id", sa.String(36), nullable=True))
    op.add_column("inference_events", sa.Column("detection_id", sa.Integer(), nullable=True))
    op.add_column("inference_failures", sa.Column("detection_id", sa.Integer(), nullable=True))

    _make_missing_detections(connection)
    connection.execute(sa.text(
        "UPDATE detections d JOIN devices dv ON dv.id=d.device_id "
        "SET d.camera_id=dv.camera_id WHERE d.camera_id IS NULL"
    ))
    connection.execute(sa.text(
        "UPDATE detections d JOIN inference_events e "
        "ON e.device_id=d.device_id AND e.client_event_id=d.client_event_id "
        "SET d.camera_id=e.camera_id WHERE e.camera_id IS NOT NULL"
    ))
    connection.execute(sa.text(
        "UPDATE detections d JOIN inference_failures f "
        "ON f.device_id=d.device_id AND f.client_event_id=d.client_event_id "
        "JOIN cameras c ON c.id=f.camera_id "
        "SET d.camera_id=f.camera_id WHERE f.camera_id IS NOT NULL"
    ))
    connection.execute(sa.text(
        "UPDATE detections d JOIN inference_events e "
        "ON e.device_id=d.device_id AND e.client_event_id=d.client_event_id "
        "JOIN snapshots s ON s.id=SUBSTRING_INDEX(e.snapshot_url, '/', -1) "
        "SET d.snapshot_id=SUBSTRING_INDEX(e.snapshot_url, '/', -1) "
        "WHERE e.snapshot_url LIKE '/api/v1/snapshots/%'"
    ))
    connection.execute(sa.text(
        "UPDATE detections d JOIN inference_failures f "
        "ON f.device_id=d.device_id AND f.client_event_id=d.client_event_id "
        "JOIN snapshots s ON s.id=SUBSTRING_INDEX(f.snapshot_url, '/', -1) "
        "SET d.snapshot_id=SUBSTRING_INDEX(f.snapshot_url, '/', -1) "
        "WHERE d.snapshot_id IS NULL AND f.snapshot_url LIKE '/api/v1/snapshots/%'"
    ))
    connection.execute(sa.text(
        "UPDATE inference_events e JOIN detections d "
        "ON d.device_id=e.device_id AND d.client_event_id=e.client_event_id "
        "SET e.detection_id=d.id"
    ))
    connection.execute(sa.text(
        "UPDATE inference_failures f JOIN detections d "
        "ON d.device_id=f.device_id AND d.client_event_id=f.client_event_id "
        "SET f.detection_id=d.id"
    ))

    missing = connection.execute(sa.text(
        "SELECT 'inference_events' AS table_name, id FROM inference_events WHERE detection_id IS NULL "
        "UNION ALL SELECT 'inference_failures', id FROM inference_failures WHERE detection_id IS NULL"
    )).first()
    if missing:
        raise RuntimeError(f"Could not associate legacy outcome with a detection: {missing}")

    for table, columns in (
        ("inference_events", ["device_id", "camera_id"]),
        ("inference_failures", ["device_id"]),
        ("snapshots", ["device_id"]),
    ):
        _drop_fk(table, columns)
    _drop_indexes("inference_events", ["device_id", "camera_id", "client_event_id", "idempotency_key"])
    _drop_indexes("inference_failures", ["device_id", "client_event_id"])
    _drop_indexes("snapshots", ["device_id"])

    for table, columns in (
        ("inference_events", ["device_id", "camera_id", "client_event_id", "idempotency_key", "snapshot_url"]),
        ("inference_failures", ["device_id", "camera_id", "client_event_id", "snapshot_url"]),
        ("snapshots", ["device_id"]),
    ):
        for column in columns:
            op.drop_column(table, column)

    op.alter_column("detections", "camera_id", existing_type=sa.String(80), nullable=False)
    op.alter_column("inference_events", "detection_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("inference_failures", "detection_id", existing_type=sa.Integer(), nullable=False)
    op.create_index("ix_detections_camera_id", "detections", ["camera_id"])
    op.create_unique_constraint("uq_inference_events_detection_id", "inference_events", ["detection_id"])
    op.create_unique_constraint("uq_inference_failures_detection_id", "inference_failures", ["detection_id"])
    op.create_unique_constraint("uq_detections_snapshot_id", "detections", ["snapshot_id"])
    op.create_foreign_key("fk_detections_camera_id_cameras", "detections", "cameras", ["camera_id"], ["id"])
    op.create_foreign_key("fk_detections_snapshot_id_snapshots", "detections", "snapshots", ["snapshot_id"], ["id"])
    op.create_foreign_key("fk_inference_events_detection_id_detections", "inference_events", "detections", ["detection_id"], ["id"])
    op.create_foreign_key("fk_inference_failures_detection_id_detections", "inference_failures", "detections", ["detection_id"], ["id"])


def downgrade():
    connection = op.get_bind()
    orphan = connection.execute(sa.text(
        "SELECT s.id FROM snapshots s LEFT JOIN detections d ON d.snapshot_id=s.id "
        "WHERE d.id IS NULL LIMIT 1"
    )).first()
    if orphan:
        raise RuntimeError(
            "Cannot restore snapshots.device_id while an unlinked snapshot exists; "
            f"snapshot attribution was removed by migration 0007: {orphan[0]}"
        )
    op.add_column("snapshots", sa.Column("device_id", sa.String(80), nullable=True))
    op.add_column("inference_events", sa.Column("device_id", sa.String(80), nullable=True))
    op.add_column("inference_events", sa.Column("camera_id", sa.String(80), nullable=True))
    op.add_column("inference_events", sa.Column("client_event_id", sa.String(80), nullable=True))
    op.add_column("inference_events", sa.Column("idempotency_key", sa.String(80), nullable=True))
    op.add_column("inference_events", sa.Column("snapshot_url", sa.String(512), nullable=True))
    op.add_column("inference_failures", sa.Column("device_id", sa.String(80), nullable=True))
    op.add_column("inference_failures", sa.Column("camera_id", sa.String(80), nullable=True))
    op.add_column("inference_failures", sa.Column("client_event_id", sa.String(80), nullable=True))
    op.add_column("inference_failures", sa.Column("snapshot_url", sa.String(512), nullable=True))
    connection.execute(sa.text(
        "UPDATE inference_events e JOIN detections d ON d.id=e.detection_id "
        "SET e.device_id=d.device_id, e.camera_id=d.camera_id, e.client_event_id=d.client_event_id, "
        "e.idempotency_key=d.client_event_id, e.snapshot_url=CASE WHEN d.snapshot_id IS NULL THEN '' "
        "ELSE CONCAT('/api/v1/snapshots/', d.snapshot_id) END"
    ))
    connection.execute(sa.text(
        "UPDATE inference_failures f JOIN detections d ON d.id=f.detection_id "
        "SET f.device_id=d.device_id, f.camera_id=d.camera_id, f.client_event_id=d.client_event_id, "
        "f.snapshot_url=CASE WHEN d.snapshot_id IS NULL THEN NULL "
        "ELSE CONCAT('/api/v1/snapshots/', d.snapshot_id) END"
    ))
    connection.execute(sa.text(
        "UPDATE snapshots s JOIN detections d ON d.snapshot_id=s.id SET s.device_id=d.device_id"
    ))
    op.alter_column("snapshots", "device_id", existing_type=sa.String(80), nullable=False)
    for table in ("inference_events", "inference_failures"):
        op.alter_column(table, "device_id", existing_type=sa.String(80), nullable=False)
        op.alter_column(table, "camera_id", existing_type=sa.String(80), nullable=False)
        op.alter_column(table, "client_event_id", existing_type=sa.String(80), nullable=False)
    op.alter_column("inference_events", "idempotency_key", existing_type=sa.String(80), nullable=False)
    op.alter_column("inference_events", "snapshot_url", existing_type=sa.String(512), nullable=False)

    for table, columns in (("inference_events", ["detection_id"]),
                           ("inference_failures", ["detection_id"]),
                           ("detections", ["camera_id", "snapshot_id"])):
        _drop_fk(table, columns)
    _drop_indexes("inference_events", ["detection_id"])
    _drop_indexes("inference_failures", ["detection_id"])
    _drop_indexes("detections", ["snapshot_id", "camera_id"])
    for table, column in (("inference_events", "detection_id"),
                          ("inference_failures", "detection_id"),
                          ("detections", "snapshot_id"), ("detections", "camera_id")):
        op.drop_column(table, column)
    op.create_index("uq_inference_events_device_client", "inference_events", ["device_id", "client_event_id"], unique=True)
    op.create_index("uq_inference_events_device_idempotency", "inference_events", ["device_id", "idempotency_key"], unique=True)
    op.create_index("uq_inference_failures_device_client", "inference_failures", ["device_id", "client_event_id"], unique=True)
    op.create_index("ix_inference_events_device_id", "inference_events", ["device_id"])
    op.create_index("ix_inference_events_camera_id", "inference_events", ["camera_id"])
    op.create_index("ix_inference_failures_device_id", "inference_failures", ["device_id"])
    op.create_index("ix_snapshots_device_id", "snapshots", ["device_id"])
    op.create_foreign_key("inference_events_device_id_fkey", "inference_events", "devices", ["device_id"], ["id"])
    op.create_foreign_key("inference_events_camera_id_fkey", "inference_events", "cameras", ["camera_id"], ["id"])
    op.create_foreign_key("inference_failures_device_id_fkey", "inference_failures", "devices", ["device_id"], ["id"])
    op.create_foreign_key("snapshots_device_id_fkey", "snapshots", "devices", ["device_id"], ["id"])
