/* =====================================================
   TaskBoard — Frontend Logic
   ===================================================== */

const API = "/api/tasks";

/* ── DOM Refs ───────────────────────────────────────── */
const taskForm     = document.getElementById("task-form");
const taskTitle    = document.getElementById("task-title");
const taskDesc     = document.getElementById("task-desc");
const taskList     = document.getElementById("task-list");
const emptyState   = document.getElementById("empty-state");
const taskCount    = document.getElementById("task-count");
const statusDot    = document.getElementById("status-dot");
const statusText   = document.getElementById("status-text");
const editModal    = document.getElementById("edit-modal");
const editForm     = document.getElementById("edit-form");
const editId       = document.getElementById("edit-id");
const editTitle    = document.getElementById("edit-title");
const editDesc     = document.getElementById("edit-desc");
const btnCancel    = document.getElementById("btn-cancel-edit");

/* ── Toast System ───────────────────────────────────── */
let toastContainer = document.querySelector(".toast-container");
if (!toastContainer) {
    toastContainer = document.createElement("div");
    toastContainer.className = "toast-container";
    document.body.appendChild(toastContainer);
}

function toast(message, type = "success") {
    const el = document.createElement("div");
    el.className = `toast toast--${type}`;
    el.textContent = message;
    toastContainer.appendChild(el);
    setTimeout(() => {
        el.style.opacity = "0";
        el.style.transform = "translateY(8px)";
        el.style.transition = "all 0.25s ease";
        setTimeout(() => el.remove(), 300);
    }, 2800);
}

/* ── Health Check ───────────────────────────────────── */
async function checkHealth() {
    try {
        const res = await fetch("/health");
        const data = await res.json();
        if (data.status === "healthy") {
            statusDot.className = "status-dot healthy";
            statusText.textContent = "Healthy";
        } else {
            statusDot.className = "status-dot degraded";
            statusText.textContent = "Degraded";
        }
    } catch {
        statusDot.className = "status-dot degraded";
        statusText.textContent = "Offline";
    }
}

/* ── Render Tasks ───────────────────────────────────── */
function renderTasks(tasks) {
    taskList.innerHTML = "";
    taskCount.textContent = tasks.length;

    if (tasks.length === 0) {
        taskList.innerHTML = `<p class="empty-state" id="empty-state">No tasks yet — add one above ☝️</p>`;
        return;
    }

    tasks.forEach((t) => {
        const item = document.createElement("div");
        item.className = `task-item${t.completed ? " completed" : ""}`;
        item.dataset.id = t.id;

        const created = t.created_at ? new Date(t.created_at).toLocaleString() : "";

        item.innerHTML = `
            <input type="checkbox" class="task-item__check" id="check-${t.id}"
                   ${t.completed ? "checked" : ""} aria-label="Mark complete" />
            <div class="task-item__body">
                <div class="task-item__title">${escapeHtml(t.title)}</div>
                ${t.description ? `<div class="task-item__desc">${escapeHtml(t.description)}</div>` : ""}
                <div class="task-item__meta">${created}</div>
            </div>
            <div class="task-item__actions">
                <button class="btn--icon edit" aria-label="Edit task" id="edit-btn-${t.id}" title="Edit">✏️</button>
                <button class="btn--icon delete" aria-label="Delete task" id="delete-btn-${t.id}" title="Delete">🗑️</button>
            </div>
        `;

        // Toggle complete
        item.querySelector(".task-item__check").addEventListener("change", () => toggleComplete(t));
        // Edit
        item.querySelector(".edit").addEventListener("click", () => openEdit(t));
        // Delete
        item.querySelector(".delete").addEventListener("click", () => deleteTask(t.id));

        taskList.appendChild(item);
    });
}

/* ── Fetch Tasks ────────────────────────────────────── */
async function fetchTasks() {
    try {
        const res = await fetch(API);
        const tasks = await res.json();
        renderTasks(tasks);
    } catch (err) {
        toast("Failed to load tasks", "error");
    }
}

/* ── Create Task ────────────────────────────────────── */
taskForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = taskTitle.value.trim();
    if (!title) return;

    try {
        const res = await fetch(API, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title, description: taskDesc.value.trim() }),
        });
        if (!res.ok) throw new Error();
        taskForm.reset();
        toast("Task created");
        fetchTasks();
    } catch {
        toast("Failed to create task", "error");
    }
});

/* ── Toggle Complete ────────────────────────────────── */
async function toggleComplete(task) {
    try {
        await fetch(`${API}/${task.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ completed: !task.completed }),
        });
        fetchTasks();
    } catch {
        toast("Failed to update task", "error");
    }
}

/* ── Delete Task ────────────────────────────────────── */
async function deleteTask(id) {
    try {
        const res = await fetch(`${API}/${id}`, { method: "DELETE" });
        if (!res.ok) throw new Error();
        toast("Task deleted");
        fetchTasks();
    } catch {
        toast("Failed to delete task", "error");
    }
}

/* ── Edit Modal ─────────────────────────────────────── */
function openEdit(task) {
    editId.value = task.id;
    editTitle.value = task.title;
    editDesc.value = task.description || "";
    editModal.hidden = false;
}

btnCancel.addEventListener("click", () => { editModal.hidden = true; });
editModal.addEventListener("click", (e) => {
    if (e.target === editModal) editModal.hidden = true;
});

editForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = editId.value;
    try {
        const res = await fetch(`${API}/${id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                title: editTitle.value.trim(),
                description: editDesc.value.trim(),
            }),
        });
        if (!res.ok) throw new Error();
        editModal.hidden = true;
        toast("Task updated");
        fetchTasks();
    } catch {
        toast("Failed to update task", "error");
    }
});

/* ── XSS-safe helper ───────────────────────────────── */
function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

/* ── Init ───────────────────────────────────────────── */
checkHealth();
fetchTasks();
// Poll health every 30s
setInterval(checkHealth, 30000);
