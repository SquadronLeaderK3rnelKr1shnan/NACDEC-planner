import json
import os

import redis
from flask import Flask, abort, jsonify, request, send_from_directory
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__, static_folder="static")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///mindmap.db")
db = SQLAlchemy(app)

TABS = ("sections", "lookups", "assignments")
STATUSES = ("todo", "doing", "done")
TTL = int(os.getenv("CACHE_TTL", 300))
rds = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                           decode_responses=True, socket_connect_timeout=0.5)

# ---------- cache (never fatal) ----------
def cache_get(tab):
    try:
        raw = rds.get(f"mm:{tab}")
        return json.loads(raw) if raw else None
    except redis.RedisError:
        return None

def cache_set(tab, data):
    try:
        rds.setex(f"mm:{tab}", TTL, json.dumps(data))
    except redis.RedisError:
        pass

def cache_bust():
    try:
        rds.delete(*[f"mm:{t}" for t in TABS])
    except redis.RedisError:
        pass

# ---------- models ----------
member_dept = db.Table(
    "member_dept",
    db.Column("member_id", db.ForeignKey("member.id"), primary_key=True),
    db.Column("department_id", db.ForeignKey("department.id"), primary_key=True),
)

class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    color = db.Column(db.String(9), default="#6c757d")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "color": self.color}

class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    departments = db.relationship("Department", secondary=member_dept, backref="members")

    def to_dict(self):
        return {"id": self.id, "name": self.name,
                "department_ids": [d.id for d in self.departments]}

class Node(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tab = db.Column(db.String(20), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False, default="New node")
    description = db.Column(db.Text, default="")
    x = db.Column(db.Float, default=60)
    y = db.Column(db.Float, default=60)
    color = db.Column(db.String(9), default="#e7f1ff")
    parent_id = db.Column(db.ForeignKey("node.id"), nullable=True)
    department_id = db.Column(db.ForeignKey("department.id"), nullable=True)
    assignee = db.Column(db.String(80), default="")
    status = db.Column(db.String(10), default="todo")

    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

class Link(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    source_id = db.Column(db.ForeignKey("node.id"), nullable=False)
    target_id = db.Column(db.ForeignKey("node.id"), nullable=False)

    def to_dict(self):
        return {"id": self.id, "source_id": self.source_id, "target_id": self.target_id}

NODE_FIELDS = ("title", "description", "x", "y", "color", "parent_id",
               "department_id", "assignee", "status")

def get_or_404(model, id_):
    return db.session.get(model, id_) or abort(404)

def clean_name(value):
    name = (value or "").strip()
    return name[:80] if name else abort(400, "name is required")

# ---------- nodes ----------
@app.get("/api/nodes")
def list_nodes():
    tab = request.args.get("tab")
    if tab not in TABS:
        abort(400, "bad tab")
    data = cache_get(tab)
    if data is None:
        nodes = Node.query.filter_by(tab=tab).all()
        ids = {n.id for n in nodes}
        links = [l for l in Link.query.all() if l.source_id in ids]
        data = {"nodes": [n.to_dict() for n in nodes], "links": [l.to_dict() for l in links]}
        cache_set(tab, data)
    return jsonify(data)

def apply_node_fields(node, body):
    for key in NODE_FIELDS:
        if key in body:
            if key == "status" and body[key] not in STATUSES:
                abort(400, "bad status")
            if key == "title" and not str(body[key]).strip():
                abort(400, "title is required")
            setattr(node, key, body[key])

@app.post("/api/nodes")
def create_node():
    body = request.get_json(force=True)
    if body.get("tab") not in TABS:
        abort(400, "bad tab")
    node = Node(tab=body["tab"])
    apply_node_fields(node, body)
    db.session.add(node)
    db.session.commit()
    cache_bust()
    return jsonify(node.to_dict()), 201

@app.patch("/api/nodes/<int:id_>")
def update_node(id_):
    node = get_or_404(Node, id_)
    apply_node_fields(node, request.get_json(force=True))
    db.session.commit()
    cache_bust()
    return jsonify(node.to_dict())

@app.delete("/api/nodes/<int:id_>")
def delete_node(id_):
    node = get_or_404(Node, id_)
    Node.query.filter_by(parent_id=id_).update({"parent_id": None})
    Link.query.filter((Link.source_id == id_) | (Link.target_id == id_)).delete()
    db.session.delete(node)
    db.session.commit()
    cache_bust()
    return "", 204

# ---------- links ----------
@app.post("/api/links")
def create_link():
    body = request.get_json(force=True)
    a, b = get_or_404(Node, body.get("source_id")), get_or_404(Node, body.get("target_id"))
    if a.id == b.id or a.tab != b.tab:
        abort(400, "link needs two different nodes in the same tab")
    link = Link.query.filter_by(source_id=a.id, target_id=b.id).first()
    if not link:
        link = Link(source_id=a.id, target_id=b.id)
        db.session.add(link)
        db.session.commit()
        cache_bust()
    return jsonify(link.to_dict()), 201

@app.delete("/api/links/<int:id_>")
def delete_link(id_):
    db.session.delete(get_or_404(Link, id_))
    db.session.commit()
    cache_bust()
    return "", 204

# ---------- members and departments ----------
@app.get("/api/members")
def list_members():
    return jsonify([m.to_dict() for m in Member.query.order_by(Member.id)])

@app.post("/api/members")
def create_member():
    member = Member(name=clean_name(request.get_json(force=True).get("name")))
    db.session.add(member)
    db.session.commit()
    return jsonify(member.to_dict()), 201

@app.patch("/api/members/<int:id_>")
def rename_member(id_):
    member = get_or_404(Member, id_)
    member.name = clean_name(request.get_json(force=True).get("name"))
    db.session.commit()
    return jsonify(member.to_dict())

@app.put("/api/members/<int:id_>/departments")
def set_member_departments(id_):
    member = get_or_404(Member, id_)
    ids = request.get_json(force=True).get("department_ids", [])
    member.departments = Department.query.filter(Department.id.in_(ids)).all()
    db.session.commit()
    return jsonify(member.to_dict())

@app.get("/api/departments")
def list_departments():
    return jsonify([d.to_dict() for d in Department.query.order_by(Department.id)])

@app.post("/api/departments")
def create_department():
    body = request.get_json(force=True)
    name = clean_name(body.get("name"))
    if Department.query.filter_by(name=name).first():
        abort(409, "department exists")
    dept = Department(name=name, color=body.get("color", "#6c757d"))
    db.session.add(dept)
    db.session.commit()
    return jsonify(dept.to_dict()), 201

@app.patch("/api/departments/<int:id_>")
def update_department(id_):
    dept = get_or_404(Department, id_)
    body = request.get_json(force=True)
    if "name" in body:
        dept.name = clean_name(body["name"])
    if "color" in body:
        dept.color = body["color"]
    db.session.commit()
    return jsonify(dept.to_dict())

@app.delete("/api/departments/<int:id_>")
def delete_department(id_):
    dept = get_or_404(Department, id_)
    Node.query.filter_by(department_id=id_).update({"department_id": None})
    dept.members = []
    db.session.delete(dept)
    db.session.commit()
    cache_bust()
    return "", 204

# ---------- pages ----------
@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(409)
def json_error(e):
    return jsonify(error=e.description), e.code

@app.get("/")
def index():
    return send_from_directory("static", "index.html")

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
