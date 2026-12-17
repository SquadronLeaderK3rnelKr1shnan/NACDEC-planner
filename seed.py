from datetime import datetime


def seed_database(db, models):
    Member = models["Member"]
    FomConfig = models["FomConfig"]
    WbsItem = models["WbsItem"]
    LookupItem = models["LookupItem"]
    ChecklistItem = models["ChecklistItem"]
    Task = models["Task"]
    Milestone = models["Milestone"]
    Meeting = models["Meeting"]

    if Member.query.first() is not None:
        return

    members_data = [
        ("Pranav", "Avionics & Separation Lead", "Avionics, Separation, RF Link, DAQ", "#2563EB"),
        ("Ravi", "Propulsion Lead", "Propulsion, Motor Selection, Nozzle, Thermal", "#8B5CF6"),
        ("Himaghna", "Trajectory & Control Lead", "Trajectory, 6-DOF, Control, FoM", "#10B981"),
        ("Shreeya", "Structures Lead", "Structures, Motor Case, Airframe, Fabrication", "#F59E0B"),
        ("Ashish", "Aerodynamics Lead", "Aerodynamics, CFD, Stability, Range Safety", "#0EA5E9"),
    ]
    members = {}
    for name, role_title, subsystems, color in members_data:
        m = Member(name=name, role_title=role_title, subsystems=subsystems, color=color)
        db.session.add(m)
        members[name] = m
    db.session.flush()

    db.session.add(FomConfig(
        t_ug=320.0,
        m_payload=25.0,
        a_residual=50.0,
        m_dry=140.0,
        stages=1,
        has_rcs=False,
        launch_site="SDSC SHAR",
        updated_by="Pranav",
    ))

    wbs_data = [
        ("M-1", "MTR", "Literature", "Literature Survey",
         "Conduct a literature survey for single-stage and multi-stage sounding rockets optimized for microgravity.",
         "Comparative vehicle matrix, historical sounding rocket benchmarks, stage trade-off rationale",
         "Pranav", "doing", 60, "2027-02-15", ""),
        ("M-2", "MTR", "Propulsion", "Propulsion System Design",
         "Motor selection (solid, liquid, or hybrid), grain geometry design, thermal design, nozzle sizing, total impulse.",
         "Motor trade study, propellant grain CAD, nozzle contour, thrust-time curve, total impulse budget",
         "Ravi", "doing", 40, "2027-03-15", "M-1"),
        ("M-3", "MTR", "Aerodynamics", "Aerodynamic Design",
         "Nose cone profile, fin planform, interstage design ensuring static margin across all Mach regimes, Cd & aero-heating.",
         "Cp/Cg stability margin plots (Mach 0-6), drag polar, fin flutter check, aero-heating thermal profile",
         "Ashish", "todo", 20, "2027-03-25", "M-1"),
        ("M-4", "MTR", "Structures", "Structural Design",
         "Motor case, flange designs, material selection, stress/buckling under pressure, launch, max-Q & transonic loads.",
         "Airframe CAD, FEA stress & buckling safety factors, mass breakdown, internal component mounts",
         "Shreeya", "todo", 15, "2027-04-10", "M-2, M-3"),
        ("F-1", "FDR", "Avionics", "Avionics System Design",
         "Power distribution networks, sequencing logic boards, RF architecture, telemetry link budget, sensor DAQ.",
         "Power bus schematic, telemetry link margin (>10 dB), flight computer state machine, wiring harness",
         "Pranav", "todo", 10, "2027-05-30", "M-4"),
        ("F-2", "FDR", "Trajectory", "Trajectory Design & Simulation",
         "6-DOF flight dynamic simulation, multi-stage optimization, wind weighting dispersion, apogee validation, timeline.",
         "6-DOF Monte Carlo dispersion, microgravity duration >=300s proof, ascent/descent event timeline",
         "Himaghna", "todo", 10, "2027-06-15", "M-2, M-3"),
        ("F-3", "FDR", "Separation", "Separation System Design",
         "Nose cone/stage/payload separation design, mechanical staging, pyrotechnic or spring mechanisms, extraction kinematics.",
         "Separation mechanism CAD, spring/pyro impulse sizing, clean extraction clearance verification",
         "Pranav", "todo", 5, "2027-06-25", "M-4"),
        ("F-4", "FDR", "Launcher", "Launcher & GSE Requirements",
         "Launch guide length, tilt angles, ground support equipment (GSE), launch pad assembly structural limits.",
         "Rail/tower length calculation, tip-off velocity check, GSE interface spec, pad structural loads",
         "Shreeya", "todo", 5, "2027-07-05", "F-2"),
        ("R-1", "Range Safety", "Range Safety", "Launch Sites & Range Safety",
         "Design trajectory, azimuth & elevation angles, and Range Safety impact zones considering wind & dispersion.",
         "Azimuth/elevation spec, 3-sigma impact footprint map for selected site (TERLS/SHAR/SLC/TEL)",
         "Ashish", "todo", 10, "2027-07-10", "F-2"),
        ("E-1", "Extensions", "Fabrication", "Fabrication Outline (Value-Add)",
         "Manufacturing routing steps, tooling plans, material certifications, and assembly integration.",
         "Step-by-step machining/composite layup routing, NDT & QA plan, integration sequence",
         "Shreeya", "todo", 0, "2027-07-18", "M-4"),
        ("E-2", "Extensions", "Recovery", "Recovery System Design (Value-Add)",
         "Parachute deployment, deceleration systems, marine/land location beacons, floatation mechanisms.",
         "Drogue & main chute sizing, reefing/deployment sequence, GPS/RF beacon & floatation spec",
         "Himaghna", "todo", 0, "2027-07-20", "F-3"),
    ]
    for code, stage, sub, title, desc, deliv, owner_name, status, prog, due, deps in wbs_data:
        db.session.add(WbsItem(
            code=code, stage=stage, subsystem=sub, title=title,
            description=desc, deliverables=deliv,
            owner_id=members[owner_name].id, status=status,
            progress=prog, due_date=due, depends_on=deps,
        ))

    lookups_data = [
        ("Core Targets", "Scientific Payload Mass Capacity", ">= 25 kg", "primary",
         "Net customer experiment mass available. Includes internal mechanisms, dedicated power, and furnaces.", True),
        ("Core Targets", "Scientific Payload Volume", ">= phi 0.28 m x 1.0 m", "primary",
         "Minimum cylindrical envelope allocated strictly to the customer payload.", True),
        ("Core Targets", "Microgravity Experiment Window", ">= 5 minutes (300 s)", "success",
         "Continuous free-fall duration where atmospheric drag acceleration falls below 10^-4 g on ascent until re-entry.", True),
        ("Core Targets", "Microgravity Quality Target", "10^-4 g to 10^-6 g", "info",
         "Eliminates buoyancy-driven convection and sedimentation for uniform crystal growth and material synthesis.", True),
        ("Mass Budget", "Customer Scientific Payload", "Inside 25 kg Limit", "warning",
         "All experiment mechanisms, dedicated batteries/power supplies, and furnaces must fit inside 25 kg.", True),
        ("Mass Budget", "Excluded Vehicle Avionics", "Excluded from 25 kg", "success",
         "Telemetry systems, sequencing modules, telecommand packages, and navigation hardware are vehicle overhead.", True),
        ("Mass Budget", "Excluded Vehicle Sensors", "Excluded from 25 kg", "success",
         "Accelerometers, body rate sensors, magnetometers, chamber pressure taps, and temperature transducers.", True),
        ("Mass Budget", "Excluded Operational Mechanisms", "Excluded from 25 kg", "success",
         "Nose cone separation mechanics, DAQ baseboard nodes, and core vehicle power bus strings.", True),
        ("Launch Sites", "TERLS", "Thiruvananthapuram, Kerala", "info",
         "Thumba Equatorial Rocket Launching Station. Requires azimuth/elevation & coastal dispersion safety study.", True),
        ("Launch Sites", "SDSC SHAR", "Sriharikota, Andhra Pradesh", "info",
         "Satish Dhawan Space Centre. East-coast range with Bay of Bengal impact corridor.", True),
        ("Launch Sites", "SLC", "Kulasekharapatnam, Tamil Nadu", "info",
         "Small Satellite Launch Complex. Southern coastal launch corridor; check wind weighting & range safety.", True),
        ("Launch Sites", "Mobile Launchers (TEL)", "Transporter-Erector-Launcher", "secondary",
         "Alternative enterprising deployment mode requiring full TEL structural and kinematic specification.", False),
        ("FoM Parameters", "Complexity: Single-Stage", "C_complexity = 1.0", "success",
         "Lowest staging risk baseline multiplier.", True),
        ("FoM Parameters", "Complexity: Two-Stage", "C_complexity = 1.3", "warning",
         "Accounts for staging and interstage separation mechanics risk.", True),
        ("FoM Parameters", "Complexity: Active RCS / Despin", "Add +0.2 to C_complexity", "warning",
         "Penalty for added avionic and cold-gas/despin hardware complexity (reduces a_residual).", True),
    ]
    for cat, title, val, btype, det, pinned in lookups_data:
        db.session.add(LookupItem(
            category=cat, title=title, value=val, badge_type=btype, details=det, is_pinned=pinned
        ))

    checklist_data = [
        ("Payload & Spacecraft", "Verify payload meets minimum mass (>= 25 kg) and volume (>= phi 0.28 x 1 m) constraints", False, "", ""),
        ("Propulsion & Aero", "Confirm rocket design delivers 5+ mins (300+ s) continuous microgravity time", False, "", ""),
        ("Structures & Systems", "Perform structural safety factor & airframe stress/buckling analysis", False, "", ""),
        ("Avionics & Control", "Complete electrical wiring harness & telemetry link budget", False, "", ""),
        ("Trajectory & Safety", "Run 6-DOF simulation & map launch range safety impact zones", False, "", ""),
        ("Fabrication & Options", "Draft step-by-step manufacturing routing & optional recovery layers", False, "", ""),
    ]
    for sub, deliv, ver, by, notes in checklist_data:
        db.session.add(ChecklistItem(
            subsystem=sub, deliverable=deliv, verified=ver, verified_by=by, notes=notes
        ))

    tasks_data = [
        ("Compare solid vs hybrid motor candidates for 300s+ microgravity",
         "Evaluate Isp, burn time, dry mass fraction, and thermal insulation for single-stage vs two-stage.",
         "M-2", "Propulsion", "Pranav", "high", "doing", "2027-01-25"),
        ("Build OpenRocket / RASAero baseline nose cone & fin geometry",
         "Check static margin >= 1.5 calibers across subsonic, transonic, and supersonic Mach regimes.",
         "M-3", "Aerodynamics", "Ashish", "high", "todo", "2027-02-05"),
        ("Define payload bay CAD envelope (phi 0.28m x 1m) & mounting rings",
         "Reserve customer experiment volume and separate housekeeping avionics bay.",
         "M-4", "Structures", "Himaghna", "critical", "doing", "2027-01-28"),
        ("Draft telemetry link budget & sensor DAQ architecture",
         "Separate vehicle housekeeping sensors from customer payload bus per boundary rules.",
         "F-1", "Avionics", "Ravi", "medium", "todo", "2027-02-15"),
        ("Review DCE syllabus & split prep topics across all 5 members",
         "Prepare for Jan 15 Online Design Competency Exam (DCE).",
         "M-1", "Literature", "Shreeya", "critical", "doing", "2027-01-12"),
    ]
    for title, desc, wbs, sub, owner_name, prio, status, due in tasks_data:
        db.session.add(Task(
            title=title, description=desc, wbs_code=wbs, subsystem=sub,
            assignee_id=members[owner_name].id, priority=prio, status=status, due_date=due
        ))

    milestones_data = [
        ("Preparation", "Release of Problem Statement", "2026-10-19", "completed", "NACDeC-X S-ARM problem statement published."),
        ("Preparation", "Deadline for Team Registration", "2026-11-30", "completed", "Team registered for NACDeC-X."),
        ("Stage-I", "Online Design Competency Exam (DCE)", "2027-01-15", "active", "All 5 members participate in DCE."),
        ("Stage-I", "Shortlisting of Teams for Stage-I", "2027-01-31", "upcoming", "Stage-I qualification announcement."),
        ("Stage-II (MTR)", "Mid Term Report (MTR) Submission", "2027-04-30", "upcoming", "Covers M-1 Literature, M-2 Propulsion, M-3 Aero, M-4 Structures."),
        ("Stage-II (MTR)", "Shortlisting for Stage-02", "2027-05-15", "upcoming", "MTR evaluation results."),
        ("Stage-III (FDR)", "Final Design Report (FDR) Submission", "2027-07-30", "upcoming", "Full FDR including MTR + F-1 Avionics, F-2 Trajectory, F-3 Separation, F-4 Launcher."),
        ("Stage-III (FDR)", "Shortlisting for Stage-03", "2027-08-30", "upcoming", "Finalists announced."),
        ("Stage-III (FDR)", "Final Round Presentation", "2027-09-15", "upcoming", "Final jury defense."),
    ]
    for phase, title, tdate, status, notes in milestones_data:
        db.session.add(Milestone(phase=phase, title=title, target_date=tdate, status=status, notes=notes))

    meetings_data = [
        ("S-ARM Kickoff & DCE Strategy Sync", "2026-12-20 19:00",
         "Pranav, Ashish, Himaghna, Ravi, Shreeya",
         "1. Lock baseline single-stage vs two-stage trade-off\n2. Review mass budget boundaries\n3. Assign DCE prep topics",
         "Agreed to target SDSC SHAR first and validate >=300s microgravity with 25 kg payload.",
         "", "scheduled"),
        ("MTR Architecture & FoM Baseline Review", "2027-01-05 20:00",
         "Pranav, Ashish, Himaghna, Ravi, Shreeya",
         "1. Review initial propulsion total impulse\n2. Check Cp/Cg static margin\n3. Confirm dry mass estimate",
         "", "", "scheduled"),
    ]
    for title, mdate, att, agenda, notes, link, status in meetings_data:
        db.session.add(Meeting(
            title=title, meeting_date=mdate, attendees=att,
            agenda=agenda, notes=notes, meet_link=link, status=status
        ))

    db.session.commit()
