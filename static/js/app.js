const { createApp, ref, reactive, computed, onMounted } = Vue;

const TEAM_NAMES = ["Pranav", "Ashish", "Himaghna", "Ravi", "Shreeya"];

const SUBSYSTEM_OPTIONS = [
  "Avionics",
  "Separation",
  "Propulsion",
  "Trajectory",
  "Control",
  "Structures",
  "Aerodynamics",
  "Range Safety",
  "Launcher/GSE",
  "Recovery",
  "Fabrication",
];

const TABS = [
  { key: "overview", label: "Overview & FoM", icon: "bi-grid-fill" },
  { key: "sections", label: "Competition WBS", icon: "bi-diagram-3-fill" },
  { key: "lookups", label: "Lookups & Compliance", icon: "bi-journal-check" },
  { key: "assignments", label: "Team & Tasks", icon: "bi-people-fill" },
  { key: "roles", label: "Team Roles", icon: "bi-person-badge-fill" },
  { key: "schedule", label: "Schedule & Meets", icon: "bi-calendar-event-fill" },
];

async function api(url, method = "GET", body = null) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body !== null) opts.body = JSON.stringify(body);
  const res = await fetch(url, opts);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed (${res.status})`);
  }
  return res.json();
}

createApp({
  setup() {
    const collapsed = ref(false);
    const activeTab = ref("overview");
    const me = ref(null);
    const loginName = ref("");
    const loginError = ref("");
    const toastMsg = ref("");
    const loading = ref(true);

    // Workspace state
    const members = ref([]);
    const fom = reactive({
      t_ug: 320,
      m_payload: 25,
      a_residual: 50,
      m_dry: 140,
      stages: 1,
      has_rcs: false,
      launch_site: "SDSC SHAR",
      updated_by: "Pranav",
    });
    const wbs = ref([]);
    const lookups = ref([]);
    const checklist = ref([]);
    const tasks = ref([]);
    const milestones = ref([]);
    const meetings = ref([]);

    // Filters & View Modes
    const wbsStageFilter = ref("All");
    const wbsSearch = ref("");
    const lookupCatFilter = ref("All");
    const taskMemberFilter = ref("All");
    const taskViewMode = ref("kanban");

    // Modal state
    const modal = reactive({
      type: null, // 'wbs' | 'lookup' | 'checklist' | 'task' | 'milestone' | 'meeting' | 'member'
      isNew: false,
      data: {},
    });

    function notify(msg) {
      toastMsg.value = msg;
      setTimeout(() => {
        if (toastMsg.value === msg) toastMsg.value = "";
      }, 2800);
    }

    function setTab(key) {
      activeTab.value = key;
      const url = new URL(window.location.href);
      url.searchParams.set("tab", key);
      window.history.replaceState({}, "", url.toString());
    }

    function copyShareLink() {
      const url = new URL(window.location.href);
      url.searchParams.set("tab", activeTab.value);
      navigator.clipboard.writeText(url.toString());
      notify("Shareable link copied to clipboard");
    }

    // Passwordless login
    async function enterWorkspace(chosenName = null) {
      loginError.value = "";
      const nameToTry = (chosenName || loginName.value || "").trim();
      if (!nameToTry) {
        loginError.value = "Please enter or select your name.";
        return;
      }
      try {
        const user = await api("/api/auth/enter", "POST", { name: nameToTry });
        me.value = user;
        localStorage.setItem("sarm_member", JSON.stringify(user));
        notify(`Welcome back, ${user.name}`);
      } catch (err) {
        loginError.value = "Use one of: Pranav, Ashish, Himaghna, Ravi, Shreeya.";
      }
    }

    function signOut() {
      me.value = null;
      localStorage.removeItem("sarm_member");
      loginName.value = "";
    }

    async function loadBootstrap() {
      loading.value = true;
      try {
        const data = await api("/api/bootstrap");
        members.value = data.members || [];
        if (data.fom) Object.assign(fom, data.fom);
        wbs.value = data.wbs || [];
        lookups.value = data.lookups || [];
        checklist.value = data.checklist || [];
        tasks.value = data.tasks || [];
        milestones.value = data.milestones || [];
        meetings.value = data.meetings || [];
      } finally {
        loading.value = false;
      }
    }

    // Computed FoM
    const liveComplexity = computed(() => {
      const base = Number(fom.stages) === 2 ? 1.3 : 1.0;
      return Number((base + (fom.has_rcs ? 0.2 : 0)).toFixed(2));
    });

    const liveFomScore = computed(() => {
      const denomLog = Math.log10(Math.max(Number(fom.a_residual) || 1.01, 1.01));
      const denom = denomLog * Math.max(Number(fom.m_dry) || 1, 1) * liveComplexity.value;
      if (!denom) return "0.000";
      return ((Number(fom.t_ug) * Number(fom.m_payload)) / denom).toFixed(3);
    });

    const targetsMetCount = computed(() => {
      let ok = 0;
      if (Number(fom.m_payload) >= 25) ok++;
      if (Number(fom.t_ug) >= 300) ok++;
      if (Number(fom.a_residual) <= 100) ok++;
      return ok;
    });

    async function saveFom() {
      const payload = { ...fom, updated_by: me.value ? me.value.name : "Team" };
      const res = await api("/api/fom", "PUT", payload);
      Object.assign(fom, res);
      notify("FoM baseline & launch site saved");
    }

    // Computed KPIs & Filtered Lists
    const avgWbsProgress = computed(() => {
      if (!wbs.value.length) return 0;
      const sum = wbs.value.reduce((acc, item) => acc + (Number(item.progress) || 0), 0);
      return Math.round(sum / wbs.value.length);
    });

    const openTasksCount = computed(() => tasks.value.filter((t) => t.status !== "done").length);
    const verifiedCount = computed(() => checklist.value.filter((c) => c.verified).length);

    const filteredWbs = computed(() => {
      return wbs.value.filter((item) => {
        const stageOk = wbsStageFilter.value === "All" || item.stage === wbsStageFilter.value;
        const q = wbsSearch.value.trim().toLowerCase();
        const searchOk =
          !q ||
          item.code.toLowerCase().includes(q) ||
          item.title.toLowerCase().includes(q) ||
          item.subsystem.toLowerCase().includes(q);
        return stageOk && searchOk;
      });
    });

    const lookupCategories = computed(() => {
      const cats = new Set(lookups.value.map((l) => l.category));
      return ["All", ...Array.from(cats)];
    });

    const filteredLookups = computed(() => {
      if (lookupCatFilter.value === "All") return lookups.value;
      return lookups.value.filter((l) => l.category === lookupCatFilter.value);
    });

    const filteredTasks = computed(() => {
      if (taskMemberFilter.value === "All") return tasks.value;
      return tasks.value.filter((t) => String(t.assignee_id) === String(taskMemberFilter.value));
    });

    const nextMilestone = computed(() => {
      return milestones.value.find((m) => m.status !== "completed") || milestones.value[0] || null;
    });

    const nextMeeting = computed(() => {
      return meetings.value.find((m) => m.status === "scheduled") || meetings.value[0] || null;
    });

    function memberTaskCount(memberId) {
      return tasks.value.filter((t) => t.assignee_id === memberId && t.status !== "done").length;
    }

    function memberWbsCount(memberId) {
      return wbs.value.filter((w) => w.owner_id === memberId).length;
    }

    function memberSubsystems(m) {
      return (m.subsystems || "")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
    }

    async function toggleMemberSubsystem(m, sub) {
      const list = memberSubsystems(m);
      const exists = list.some((s) => s.toLowerCase() === sub.toLowerCase());
      const next = exists
        ? list.filter((s) => s.toLowerCase() !== sub.toLowerCase())
        : [...list, sub];
      m.subsystems = next.join(", ");
      await saveMemberRole(m);
    }

    async function saveMemberRole(m) {
      const updated = await api(`/api/members/${m.id}`, "PATCH", {
        role_title: m.role_title,
        subsystems: m.subsystems,
        color: m.color,
      });
      Object.assign(m, updated);
      if (me.value && me.value.id === updated.id) {
        me.value = updated;
        localStorage.setItem("sarm_member", JSON.stringify(updated));
      }
      notify(`Updated ${m.name}'s role`);
    }

    function memberColor(memberId) {
      const found = members.value.find((m) => m.id === memberId);
      return found ? found.color : "#64748B";
    }

    function initial(name) {
      return (name || "?").charAt(0).toUpperCase();
    }

    // Inline Quick Updates
    async function toggleChecklist(item) {
      const nextVal = !item.verified;
      const updated = await api(`/api/checklist/${item.id}`, "PATCH", {
        verified: nextVal,
        verified_by: nextVal && me.value ? me.value.name : "",
      });
      Object.assign(item, updated);
      notify(nextVal ? "Checklist item verified" : "Checklist item reopened");
    }

    async function updateTaskStatus(task, newStatus) {
      const updated = await api(`/api/tasks/${task.id}`, "PATCH", { status: newStatus });
      Object.assign(task, updated);
      notify(`Task moved to ${newStatus}`);
    }

    async function updateWbsStatus(item, newStatus) {
      const progress = newStatus === "done" ? 100 : item.progress;
      const updated = await api(`/api/wbs/${item.id}`, "PATCH", { status: newStatus, progress });
      Object.assign(item, updated);
      notify(`${item.code} updated`);
    }

    async function toggleMilestoneStatus(ms) {
      const order = ["upcoming", "active", "completed"];
      const next = order[(order.indexOf(ms.status) + 1) % order.length];
      const updated = await api(`/api/milestones/${ms.id}`, "PATCH", { status: next });
      Object.assign(ms, updated);
    }

    async function toggleMeetingStatus(mt) {
      const next = mt.status === "scheduled" ? "completed" : "scheduled";
      const updated = await api(`/api/meetings/${mt.id}`, "PATCH", { status: next });
      Object.assign(mt, updated);
    }

    // Modal CRUD
    function openModal(type, item = null) {
      modal.type = type;
      modal.isNew = !item;
      if (item) {
        modal.data = JSON.parse(JSON.stringify(item));
      } else {
        const defaults = {
          wbs: { code: "W-1", stage: "MTR", subsystem: "Propulsion", title: "", description: "", deliverables: "", owner_id: me.value?.id || null, status: "todo", progress: 0, due_date: "", depends_on: "" },
          lookup: { category: "Core Targets", title: "", value: "", badge_type: "info", details: "", is_pinned: true },
          checklist: { subsystem: "Payload & Spacecraft", deliverable: "", verified: false, notes: "" },
          task: { title: "", description: "", wbs_code: "", subsystem: "Propulsion", assignee_id: me.value?.id || null, priority: "medium", status: "todo", due_date: "" },
          milestone: { phase: "Team Internal", title: "", target_date: "2027-02-01", status: "upcoming", notes: "" },
          meeting: { title: "", meeting_date: "2027-01-10 19:00", attendees: TEAM_NAMES.join(", "), agenda: "", notes: "", meet_link: "", status: "scheduled" },
        };
        modal.data = defaults[type] || {};
      }
    }

    function closeModal() {
      modal.type = null;
      modal.data = {};
    }

    async function saveModal() {
      const endpointMap = {
        wbs: { url: "/api/wbs", list: wbs },
        lookup: { url: "/api/lookups", list: lookups },
        checklist: { url: "/api/checklist", list: checklist },
        task: { url: "/api/tasks", list: tasks },
        milestone: { url: "/api/milestones", list: milestones },
        meeting: { url: "/api/meetings", list: meetings },
        member: { url: "/api/members", list: members },
      };
      const cfg = endpointMap[modal.type];
      if (!cfg) return;

      if (modal.isNew) {
        const created = await api(cfg.url, "POST", modal.data);
        if (modal.type === "task") cfg.list.value.unshift(created);
        else cfg.list.value.push(created);
        notify("Created successfully");
      } else {
        const updated = await api(`${cfg.url}/${modal.data.id}`, "PATCH", modal.data);
        const idx = cfg.list.value.findIndex((x) => x.id === updated.id);
        if (idx !== -1) cfg.list.value[idx] = updated;
        if (modal.type === "member" && me.value && me.value.id === updated.id) {
          me.value = updated;
          localStorage.setItem("sarm_member", JSON.stringify(updated));
        }
        notify("Saved changes");
      }
      closeModal();
    }

    async function deleteModalItem() {
      const endpointMap = {
        wbs: { url: "/api/wbs", list: wbs },
        lookup: { url: "/api/lookups", list: lookups },
        checklist: { url: "/api/checklist", list: checklist },
        task: { url: "/api/tasks", list: tasks },
        milestone: { url: "/api/milestones", list: milestones },
        meeting: { url: "/api/meetings", list: meetings },
      };
      const cfg = endpointMap[modal.type];
      if (!cfg || modal.isNew) return;
      await api(`${cfg.url}/${modal.data.id}`, "DELETE");
      cfg.list.value = cfg.list.value.filter((x) => x.id !== modal.data.id);
      notify("Deleted");
      closeModal();
    }

    onMounted(async () => {
      const params = new URLSearchParams(window.location.search);
      const urlTab = params.get("tab");
      if (urlTab && TABS.some((t) => t.key === urlTab)) {
        activeTab.value = urlTab;
      }
      const saved = localStorage.getItem("sarm_member");
      if (saved) {
        try {
          me.value = JSON.parse(saved);
        } catch {
          localStorage.removeItem("sarm_member");
        }
      }
      await loadBootstrap();
    });

    return {
      TEAM_NAMES,
      SUBSYSTEM_OPTIONS,
      TABS,
      collapsed,
      activeTab,
      me,
      loginName,
      loginError,
      toastMsg,
      loading,
      members,
      fom,
      wbs,
      lookups,
      checklist,
      tasks,
      milestones,
      meetings,
      wbsStageFilter,
      wbsSearch,
      lookupCatFilter,
      taskMemberFilter,
      taskViewMode,
      modal,
      liveComplexity,
      liveFomScore,
      targetsMetCount,
      avgWbsProgress,
      openTasksCount,
      verifiedCount,
      filteredWbs,
      lookupCategories,
      filteredLookups,
      filteredTasks,
      nextMilestone,
      nextMeeting,
      setTab,
      copyShareLink,
      enterWorkspace,
      signOut,
      saveFom,
      memberTaskCount,
      memberWbsCount,
      memberSubsystems,
      toggleMemberSubsystem,
      saveMemberRole,
      memberColor,
      initial,
      toggleChecklist,
      updateTaskStatus,
      updateWbsStatus,
      toggleMilestoneStatus,
      toggleMeetingStatus,
      openModal,
      closeModal,
      saveModal,
      deleteModalItem,
    };
  },
}).mount("#app");
