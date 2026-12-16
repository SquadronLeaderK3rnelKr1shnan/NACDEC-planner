"""Optional. Run by hand: python seed.py
Loads the NACDeC-X content into an EMPTY database."""
from app import app, db, Node, Department

DEPTS = [("Propulsion", "#d9480f"), ("Aerodynamics", "#1c7ed6"), ("Structures", "#5f3dc4"),
         ("Avionics", "#0b7285"), ("Trajectory & Simulation", "#2b8a3e"),
         ("Separation Systems", "#c2255c"), ("Launcher & GSE", "#5c940d")]
FILL = ["#fff3bf", "#d0ebff", "#e7f5ff", "#f8f9fa"]

def T(title, desc="", kids=(), dept=None):
    return {"title": title, "desc": desc, "kids": list(kids), "dept": dept}

WBS = [
    ("Propulsion Systems", "Motor selection (solid, liquid, hybrid), grain geometry, thermal design, nozzle sizing, total impulse.", "Propulsion"),
    ("Aerodynamic Design", "Nose cone profile, fin planform, interstage. Enough static margin in all Mach regimes. Drag estimate, aero-heating.", "Aerodynamics"),
    ("Structural Design", "Motor case, flanges, materials, stress and buckling limits, launch loads, max q, transonic, weight, internal mounts.", "Structures"),
    ("Avionics System Design", "Power distribution, sequencing logic boards, RF architecture, telemetry link budget, sensor data handling.", "Avionics"),
    ("Trajectory Design & Simulation", "6-DOF simulation, multi-stage optimization, wind-weighting dispersion, apogee validation, timeline.", "Trajectory & Simulation"),
    ("Separation System Design", "Nose cone, stage and payload separation. Staging layout, pyrotechnic or spring mechanisms, clean extraction.", "Separation Systems"),
    ("Launcher Requirements", "Launch guide length, tilt angles, GSE, structural limits of the launch pad.", "Launcher & GSE"),
]
TASKS = [
    ("M-1 Literature Survey", "MTR. Survey single/multi-stage sounding rockets for microgravity missions.", None),
    ("M-2 Propulsion System", "MTR. Motor, grain, thermal design, nozzle, total impulse.", "Propulsion"),
    ("M-3 Aerodynamic Design", "MTR. Nose cone, fins, interstage, static margin, drag, aero-heating.", "Aerodynamics"),
    ("M-4 Structural Design", "MTR. Motor case, flanges, materials, buckling, max q, mounts.", "Structures"),
    ("F-1 Avionics System Design", "FDR. Power, sequencing, RF, link budget, sensor data.", "Avionics"),
    ("F-2 Trajectory & Simulation", "FDR. 6-DOF, optimization, dispersion, apogee, timeline.", "Trajectory & Simulation"),
    ("F-3 Separation System Design", "FDR. Staging layout, mechanisms, extraction kinematics.", "Separation Systems"),
    ("F-4 Launcher Requirements", "FDR. Guide length, tilt, GSE, pad limits.", "Launcher & GSE"),
]
DATES = [("19 Oct 2026", "Problem statement released"), ("30 Nov 2026", "Team registration deadline"),
         ("15 Jan 2027", "Online Design Competency Exam"), ("31 Jan 2027", "Shortlist for Stage-I"),
         ("30 Apr 2027", "Mid Term Report due"), ("15 May 2027", "Shortlist for Stage-II"),
         ("30 Jul 2027", "Final Design Report due"), ("30 Aug 2027", "Shortlist for Stage-III"),
         ("15 Sep 2027", "Final round")]

SECTIONS = T("S-ARM / NACDeC-X", "Sounding rocket for Advanced Research in Microgravity.", [
    T("Mission", "Design a single- or multi-stage sounding rocket for scientific microgravity missions. Carry the payload safely."),
    T("Mass budget and boundaries", "The 25 kg limit belongs to the customer only.", [
        T("Customer payload (inside 25 kg)", "Experiment mechanisms, dedicated power, furnaces."),
        T("Excluded: avionics", "Telemetry, sequencing, telecommand, navigation."),
        T("Excluded: sensors", "Accelerometers, body rate, magnetometers, pressure taps, temperature transducers."),
        T("Excluded: operational", "Nose cone separation, DAQ baseboard nodes, core power bus.")]),
    T("WBS domains", "Seven engineering disciplines.", [T(n, d, dept=k) for n, d, k in WBS]),
    T("Launch sites", "Design trajectory, azimuth, elevation and range safety for one or more.", [
        T("TERLS", "Thiruvananthapuram, Kerala."), T("SDSC SHAR", "Sriharikota, Andhra Pradesh."),
        T("SLC", "Kulasekharapatnam, Tamil Nadu."), T("Mobile launcher", "Needs full transporter-erector-launcher (TEL) specification.")]),
    T("Optional extensions", "Extra value for teams with time.", [
        T("Fabrication outline", "Manufacturing routing, tooling, material certificates, assembly."),
        T("Recovery system", "Not scored. Parachutes, beacons, flotation.")]),
    T("Figure of Merit", "FoM = (T_ug x m_payload) / (log10(a_residual) x M_dry x C_complexity)"),
    T("Timeline", "Key dates.", [T(d, t) for d, t in DATES]),
    T("MTR tasks", "Stage-II.", [T(n, d, dept=k) for n, d, k in TASKS[:4]]),
    T("FDR tasks", "Stage-III. Includes the MTR.", [T(n, d, dept=k) for n, d, k in TASKS[4:]]),
])

LOOKUPS = T("Quick lookups", "Essential numbers.", [
    T("Requirements", "Minimum thresholds.", [
        T("Payload mass >= 25 kg", "Net customer experiment mass."),
        T("Payload volume >= dia 0.28 m x 1 m", "Or higher."),
        T("Microgravity >= 5 min (300 s)", "Continuous.")]),
    T("FoM variables", "Higher FoM is better.", [
        T("T_ug (s)", "Target >= 300 s. Starts when drag falls below 1e-4 g on ascent. Ends at re-entry into dense air."),
        T("m_payload (kg)", "Target >= 25 kg. No housekeeping avionics."),
        T("a_residual (ug)", "Minimize. Stable aero or cold-gas RCS lowers it."),
        T("M_dry (kg)", "Minimize."),
        T("C_complexity", "Single stage 1.0. Two stage 1.3. Active RCS/despin adds +0.2.")]),
    T("Microgravity", "Free fall after burnout.", [
        T("Level: 1e-4 g to 1e-6 g", "Removes buoyancy convection and sedimentation.")]),
    T("Dates", "Deadlines.", [T(d, t) for d, t in DATES]),
])

ASSIGN = T("Team assignments", "Assign people and track status.", [
    T(k, f"Department: {k}.", [T(n, d, dept=k) for n, d, kk in TASKS if kk == k], dept=k) for k, _ in DEPTS
] + [T("General", "Not tied to one department.", [T(n, d) for n, d, k in TASKS if k is None])])

def build(t, tab, parent, depth, ctr, depts):
    node = Node(tab=tab, title=t["title"], description=t["desc"], x=60 + depth * 250,
                color=FILL[min(depth, 3)], parent_id=parent.id if parent else None,
                department_id=depts.get(t["dept"]), status="todo")
    db.session.add(node)
    db.session.flush()
    ys = [build(k, tab, node, depth + 1, ctr, depts) for k in t["kids"]]
    if ys:
        node.y = (ys[0] + ys[-1]) / 2
    else:
        node.y = 40 + ctr[0] * 64
        ctr[0] += 1
    return node.y

with app.app_context():
    if Node.query.count():
        raise SystemExit("Database is not empty. Seed skipped.")
    depts = {}
    for name, color in DEPTS:
        d = Department.query.filter_by(name=name).first() or Department(name=name, color=color)
        db.session.add(d)
        db.session.flush()
        depts[name] = d.id
    for tab, tree in (("sections", SECTIONS), ("lookups", LOOKUPS), ("assignments", ASSIGN)):
        build(tree, tab, None, 0, [0], depts)
    db.session.commit()
    print("Seeded.")
