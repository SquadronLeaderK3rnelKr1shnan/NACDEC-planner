import json
import math
import os

import redis
from flask import Flask, abort, jsonify, request, send_from_directory
from flask_sqlalchemy import SQLAlchemy

from seed import seed_database

app = Flask(__name__, static_folder="static")

db_url = os.getenv("DATABASE_URL", "sqlite:///sarm.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

CACHE_TTL = int(os.getenv("CACHE_TTL", 300))
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
rds = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=0.5)

CACHE_KEYS = (
    "sarm:bootstrap",
    "sarm:members",
    "sarm:fom",
    "sarm:wbs",
    "sarm:lookups",
    "sarm:checklist",
    "sarm:tasks",
    "sarm:milestones",
    "sarm:meetings",
)


# ---------- Redis Cache Helpers (non-fatal fallback) ----------
def cache_get(key):
    try:
        raw = rds.get(key)
        return json.loads(raw) if raw else None
    except redis.RedisError:
        return None


def cache_set(key, data):
    try:
        rds.setex(key, CACHE_TTL, json.dumps(data))
    except redis.RedisError:
        pass


def cache_bust(*keys):
    try:
        targets = list(set(keys) | {"sarm:bootstrap"})
        if targets:
            rds.delete(*targets)
    except redis.RedisError:
        pass


def redis_status():
    try:
        return bool(rds.ping())
    except redis.RedisError:
        return False


# ---------- SQLAlchemy Models ----------
class Member(db.Model):
    __tablename__ = "members"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    role_title = db.Column(db.String(120), default="Systems Engineer")
    subsystems = db.Column(db.String(250), default="")
    color = db.Column(db.String(16), default="#2563EB")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "role_title": self.role_title,
            "subsystems": self.subsystems,
            "color": self.color,
        }


class FomConfig(db.Model):
    __tablename__ = "fom_configs"
    id = db.Column(db.Integer, primary_key=True)
    t_ug = db.Column(db.Float, default=320.0)
    m_payload = db.Column(db.Float, default=25.0)
    a_residual = db.Column(db.Float, default=50.0)
    m_dry = db.Column(db.Float, default=140.0)
    stages = db.Column(db.Integer, default=1)
    has_rcs = db.Column(db.Boolean, default=False)
    launch_site = db.Column(db.String(80), default="SDSC SHAR")
    updated_by = db.Column(db.String(80), default="Pranav")

    def compute(self):
        c_complexity = (1.0 if self.stages == 1 else 1.3) + (0.2 if self.has_rcs else 0.0)
        denom_log = math.log10(max(self.a_residual, 1.01))
        denom = denom_log * max(self.m_dry, 1.0) * c_complexity
        fom = (self.t_ug * self.m_payload) / denom if denom > 0 else 0.0
        return round(c_complexity, 2), round(fom, 3)

    def to_dict(self):
        c_comp, fom = self.compute()
        return {
            "id": self.id,
            "t_ug": self.t_ug,
            "m_payload": self.m_payload,
            "a_residual": self.a_residual,
            "m_dry": self.m_dry,
            "stages": self.stages,
            "has_rcs": self.has_rcs,
            "launch_site": self.launch_site,
            "updated_by": self.updated_by,
            "c_complexity": c_comp,
            "fom_score": fom,
        }


class WbsItem(db.Model):
    __tablename__ = "wbs_items"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False)
    stage = db.Column(db.String(40), nullable=False, default="MTR")
    subsystem = db.Column(db.String(80), nullable=False, default="General")
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    deliverables = db.Column(db.Text, default="")
    owner_id = db.Column(db.Integer, db.ForeignKey("members.id"), nullable=True)
    status = db.Column(db.String(20), default="todo")
    progress = db.Column(db.Integer, default=0)
    due_date = db.Column(db.String(20), default="")
    depends_on = db.Column(db.String(120), default="")

    owner = db.relationship("Member", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "stage": self.stage,
            "subsystem": self.subsystem,
            "title": self.title,
            "description": self.description,
            "deliverables": self.deliverables,
            "owner_id": self.owner_id,
            "owner_name": self.owner.name if self.owner else "",
            "status": self.status,
            "progress": self.progress,
            "due_date": self.due_date,
            "depends_on": self.depends_on,
        }


class LookupItem(db.Model):
    __tablename__ = "lookup_items"
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(60), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    value = db.Column(db.String(160), default="")
    badge_type = db.Column(db.String(20), default="info")
    details = db.Column(db.Text, default="")
    is_pinned = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class ChecklistItem(db.Model):
    __tablename__ = "checklist_items"
    id = db.Column(db.Integer, primary_key=True)
    subsystem = db.Column(db.String(120), nullable=False)
    deliverable = db.Column(db.Text, nullable=False)
    verified = db.Column(db.Boolean, default=False)
    verified_by = db.Column(db.String(80), default="")
    notes = db.Column(db.Text, default="")

    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Task(db.Model):
    __tablename__ = "tasks"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    wbs_code = db.Column(db.String(20), default="")
    subsystem = db.Column(db.String(80), default="General")
    assignee_id = db.Column(db.Integer, db.ForeignKey("members.id"), nullable=True)
    priority = db.Column(db.String(20), default="medium")
    status = db.Column(db.String(20), default="todo")
    due_date = db.Column(db.String(20), default="")

    assignee = db.relationship("Member", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "wbs_code": self.wbs_code,
            "subsystem": self.subsystem,
            "assignee_id": self.assignee_id,
            "assignee_name": self.assignee.name if self.assignee else "",
            "priority": self.priority,
            "status": self.status,
            "due_date": self.due_date,
        }


class Milestone(db.Model):
    __tablename__ = "milestones"
    id = db.Column(db.Integer, primary_key=True)
    phase = db.Column(db.String(60), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    target_date = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default="upcoming")
    notes = db.Column(db.Text, default="")

    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Meeting(db.Model):
    __tablename__ = "meetings"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    meeting_date = db.Column(db.String(30), nullable=False)
    attendees = db.Column(db.String(250), default="Pranav, Ashish, Himaghna, Ravi, Shreeya")
    agenda = db.Column(db.Text, default="")
    notes = db.Column(db.Text, default="")
    meet_link = db.Column(db.String(250), default="")
    status = db.Column(db.String(20), default="scheduled")

    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


MODELS = {
    "Member": Member,
    "FomConfig": FomConfig,
    "WbsItem": WbsItem,
    "LookupItem": LookupItem,
    "ChecklistItem": ChecklistItem,
    "Task": Task,
    "Milestone": Milestone,
    "Meeting": Meeting,
}


# ---------- Helpers ----------
def get_or_404(model, id_):
    return db.session.get(model, id_) or abort(404, "Item not found")


def apply_fields(obj, body, allowed):
    for key in allowed:
        if key in body:
            setattr(obj, key, body[key])


def cached_list(cache_key, query):
    data = cache_get(cache_key)
    if data is None:
        data = [row.to_dict() for row in query.all()]
        cache_set(cache_key, data)
    return data


# ---------- Frontend & Health ----------
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "redis_connected": redis_status(),
        "database": "configured",
    })


# ---------- Passwordless Team Auth ----------
@app.post("/api/auth/enter")
def auth_enter():
    body = request.get_json(silent=True) or {}
    raw_name = str(body.get("name", "")).strip()
    if not raw_name:
        abort(400, "Name is required")
    member = Member.query.filter(db.func.lower(Member.name) == raw_name.lower()).first()
    if not member:
        allowed = ", ".join(m.name for m in Member.query.order_by(Member.id).all())
        abort(403, f"Access restricted to team members: {allowed}")
    return jsonify(member.to_dict())


# ---------- Bootstrap ----------
@app.get("/api/bootstrap")
def bootstrap():
    data = cache_get("sarm:bootstrap")
    if data is None:
        fom = FomConfig.query.first()
        data = {
            "members": [m.to_dict() for m in Member.query.order_by(Member.id).all()],
            "fom": fom.to_dict() if fom else {},
            "wbs": [w.to_dict() for w in WbsItem.query.order_by(WbsItem.id).all()],
            "lookups": [l.to_dict() for l in LookupItem.query.order_by(LookupItem.id).all()],
            "checklist": [c.to_dict() for c in ChecklistItem.query.order_by(ChecklistItem.id).all()],
            "tasks": [t.to_dict() for t in Task.query.order_by(Task.id.desc()).all()],
            "milestones": [m.to_dict() for m in Milestone.query.order_by(Milestone.target_date).all()],
            "meetings": [m.to_dict() for m in Meeting.query.order_by(Meeting.meeting_date).all()],
        }
        cache_set("sarm:bootstrap", data)
    return jsonify(data)


# ---------- Members ----------
@app.get("/api/members")
def list_members():
    return jsonify(cached_list("sarm:members", Member.query.order_by(Member.id)))


@app.patch("/api/members/<int:id_>")
def update_member(id_):
    member = get_or_404(Member, id_)
    body = request.get_json(silent=True) or {}
    apply_fields(member, body, ("role_title", "subsystems", "color"))
    db.session.commit()
    cache_bust("sarm:members")
    return jsonify(member.to_dict())


# ---------- FoM Config ----------
@app.get("/api/fom")
def get_fom():
    data = cache_get("sarm:fom")
    if data is None:
        fom = FomConfig.query.first()
        data = fom.to_dict() if fom else {}
        cache_set("sarm:fom", data)
    return jsonify(data)


@app.put("/api/fom")
def update_fom():
    fom = FomConfig.query.first()
    if not fom:
        fom = FomConfig()
        db.session.add(fom)
    body = request.get_json(silent=True) or {}
    for num_field in ("t_ug", "m_payload", "a_residual", "m_dry"):
        if num_field in body:
            fom.__setattr__(num_field, float(body[num_field]))
    if "stages" in body:
        fom.stages = 2 if int(body["stages"]) == 2 else 1
    if "has_rcs" in body:
        fom.has_rcs = bool(body["has_rcs"])
    if "launch_site" in body:
        fom.launch_site = str(body["launch_site"])[:80]
    if "updated_by" in body:
        fom.updated_by = str(body["updated_by"])[:80]
    db.session.commit()
    cache_bust("sarm:fom")
    return jsonify(fom.to_dict())


# ---------- WBS Items ----------
WBS_FIELDS = ("code", "stage", "subsystem", "title", "description", "deliverables",
              "owner_id", "status", "progress", "due_date", "depends_on")


@app.get("/api/wbs")
def list_wbs():
    return jsonify(cached_list("sarm:wbs", WbsItem.query.order_by(WbsItem.id)))


@app.post("/api/wbs")
def create_wbs():
    body = request.get_json(silent=True) or {}
    if not str(body.get("title", "")).strip():
        abort(400, "Title is required")
    item = WbsItem(
        code=str(body.get("code", "W-1"))[:20],
        title=str(body["title"]).strip()[:200],
    )
    apply_fields(item, body, WBS_FIELDS)
    db.session.add(item)
    db.session.commit()
    cache_bust("sarm:wbs")
    return jsonify(item.to_dict()), 201


@app.patch("/api/wbs/<int:id_>")
def update_wbs(id_):
    item = get_or_404(WbsItem, id_)
    body = request.get_json(silent=True) or {}
    apply_fields(item, body, WBS_FIELDS)
    db.session.commit()
    cache_bust("sarm:wbs")
    return jsonify(item.to_dict())


@app.delete("/api/wbs/<int:id_>")
def delete_wbs(id_):
    item = get_or_404(WbsItem, id_)
    db.session.delete(item)
    db.session.commit()
    cache_bust("sarm:wbs")
    return jsonify({"deleted": id_})


# ---------- Quick Lookups ----------
LOOKUP_FIELDS = ("category", "title", "value", "badge_type", "details", "is_pinned")


@app.get("/api/lookups")
def list_lookups():
    return jsonify(cached_list("sarm:lookups", LookupItem.query.order_by(LookupItem.id)))


@app.post("/api/lookups")
def create_lookup():
    body = request.get_json(silent=True) or {}
    if not str(body.get("title", "")).strip():
        abort(400, "Title is required")
    item = LookupItem(
        category=str(body.get("category", "Core Targets"))[:60],
        title=str(body["title"]).strip()[:160],
    )
    apply_fields(item, body, LOOKUP_FIELDS)
    db.session.add(item)
    db.session.commit()
    cache_bust("sarm:lookups")
    return jsonify(item.to_dict()), 201


@app.patch("/api/lookups/<int:id_>")
def update_lookup(id_):
    item = get_or_404(LookupItem, id_)
    body = request.get_json(silent=True) or {}
    apply_fields(item, body, LOOKUP_FIELDS)
    db.session.commit()
    cache_bust("sarm:lookups")
    return jsonify(item.to_dict())


@app.delete("/api/lookups/<int:id_>")
def delete_lookup(id_):
    item = get_or_404(LookupItem, id_)
    db.session.delete(item)
    db.session.commit()
    cache_bust("sarm:lookups")
    return jsonify({"deleted": id_})


# ---------- Compliance Checklist ----------
CHECKLIST_FIELDS = ("subsystem", "deliverable", "verified", "verified_by", "notes")


@app.get("/api/checklist")
def list_checklist():
    return jsonify(cached_list("sarm:checklist", ChecklistItem.query.order_by(ChecklistItem.id)))


@app.post("/api/checklist")
def create_checklist():
    body = request.get_json(silent=True) or {}
    if not str(body.get("deliverable", "")).strip():
        abort(400, "Deliverable is required")
    item = ChecklistItem(
        subsystem=str(body.get("subsystem", "General"))[:120],
        deliverable=str(body["deliverable"]).strip(),
    )
    apply_fields(item, body, CHECKLIST_FIELDS)
    db.session.add(item)
    db.session.commit()
    cache_bust("sarm:checklist")
    return jsonify(item.to_dict()), 201


@app.patch("/api/checklist/<int:id_>")
def update_checklist(id_):
    item = get_or_404(ChecklistItem, id_)
    body = request.get_json(silent=True) or {}
    apply_fields(item, body, CHECKLIST_FIELDS)
    db.session.commit()
    cache_bust("sarm:checklist")
    return jsonify(item.to_dict())


@app.delete("/api/checklist/<int:id_>")
def delete_checklist(id_):
    item = get_or_404(ChecklistItem, id_)
    db.session.delete(item)
    db.session.commit()
    cache_bust("sarm:checklist")
    return jsonify({"deleted": id_})


# ---------- Team Tasks ----------
TASK_FIELDS = ("title", "description", "wbs_code", "subsystem", "assignee_id", "priority", "status", "due_date")


@app.get("/api/tasks")
def list_tasks():
    return jsonify(cached_list("sarm:tasks", Task.query.order_by(Task.id.desc())))


@app.post("/api/tasks")
def create_task():
    body = request.get_json(silent=True) or {}
    if not str(body.get("title", "")).strip():
        abort(400, "Title is required")
    item = Task(title=str(body["title"]).strip()[:200])
    apply_fields(item, body, TASK_FIELDS)
    db.session.add(item)
    db.session.commit()
    cache_bust("sarm:tasks")
    return jsonify(item.to_dict()), 201


@app.patch("/api/tasks/<int:id_>")
def update_task(id_):
    item = get_or_404(Task, id_)
    body = request.get_json(silent=True) or {}
    apply_fields(item, body, TASK_FIELDS)
    db.session.commit()
    cache_bust("sarm:tasks")
    return jsonify(item.to_dict())


@app.delete("/api/tasks/<int:id_>")
def delete_task(id_):
    item = get_or_404(Task, id_)
    db.session.delete(item)
    db.session.commit()
    cache_bust("sarm:tasks")
    return jsonify({"deleted": id_})


# ---------- Milestones ----------
MILESTONE_FIELDS = ("phase", "title", "target_date", "status", "notes")


@app.get("/api/milestones")
def list_milestones():
    return jsonify(cached_list("sarm:milestones", Milestone.query.order_by(Milestone.target_date)))


@app.post("/api/milestones")
def create_milestone():
    body = request.get_json(silent=True) or {}
    if not str(body.get("title", "")).strip():
        abort(400, "Title is required")
    item = Milestone(
        phase=str(body.get("phase", "Team Internal"))[:60],
        title=str(body["title"]).strip()[:200],
        target_date=str(body.get("target_date", "2027-01-01"))[:20],
    )
    apply_fields(item, body, MILESTONE_FIELDS)
    db.session.add(item)
    db.session.commit()
    cache_bust("sarm:milestones")
    return jsonify(item.to_dict()), 201


@app.patch("/api/milestones/<int:id_>")
def update_milestone(id_):
    item = get_or_404(Milestone, id_)
    body = request.get_json(silent=True) or {}
    apply_fields(item, body, MILESTONE_FIELDS)
    db.session.commit()
    cache_bust("sarm:milestones")
    return jsonify(item.to_dict())


@app.delete("/api/milestones/<int:id_>")
def delete_milestone(id_):
    item = get_or_404(Milestone, id_)
    db.session.delete(item)
    db.session.commit()
    cache_bust("sarm:milestones")
    return jsonify({"deleted": id_})


# ---------- Meetings ----------
MEETING_FIELDS = ("title", "meeting_date", "attendees", "agenda", "notes", "meet_link", "status")


@app.get("/api/meetings")
def list_meetings():
    return jsonify(cached_list("sarm:meetings", Meeting.query.order_by(Meeting.meeting_date)))


@app.post("/api/meetings")
def create_meeting():
    body = request.get_json(silent=True) or {}
    if not str(body.get("title", "")).strip():
        abort(400, "Title is required")
    item = Meeting(
        title=str(body["title"]).strip()[:200],
        meeting_date=str(body.get("meeting_date", "2027-01-01 19:00"))[:30],
    )
    apply_fields(item, body, MEETING_FIELDS)
    db.session.add(item)
    db.session.commit()
    cache_bust("sarm:meetings")
    return jsonify(item.to_dict()), 201


@app.patch("/api/meetings/<int:id_>")
def update_meeting(id_):
    item = get_or_404(Meeting, id_)
    body = request.get_json(silent=True) or {}
    apply_fields(item, body, MEETING_FIELDS)
    db.session.commit()
    cache_bust("sarm:meetings")
    return jsonify(item.to_dict())


@app.delete("/api/meetings/<int:id_>")
def delete_meeting(id_):
    item = get_or_404(Meeting, id_)
    db.session.delete(item)
    db.session.commit()
    cache_bust("sarm:meetings")
    return jsonify({"deleted": id_})


with app.app_context():
    db.create_all()
    seed_database(db, MODELS)


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("FLASK_DEBUG", "0") == "1")
