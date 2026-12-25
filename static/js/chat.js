const chatInput = 
    document.querySelector(".chat-input textarea");
const sendChatBtn =
    document.querySelector(".chat-input button");
const chatbox = document.querySelector('.chatbox')
const url = "/chat";


// ----- Rendering Lists Logic -----

async function refreshDashboard(){
    // Get fresh lists from database
    const response = await apiFetch("/task",{
            method: "GET",
            headers: {
                "Accept": "application/json"
            }
        });
    if (!response.ok) throw new Error("Dashboard unavailable");
    const data = await response.json();

    // Clear old list
    clearLists();

    // Add new items to all lists
    renderList("todo",data.todos);
    renderList("event",data.events);
    renderList("goal",data.goals);
    renderList("overdue",data.overdue);
    updateProfile(data.summary);
}

function clearLists() {
    document.querySelectorAll(".task-list").forEach(list => {
        list.innerHTML = "";
    });
}

function getHTML(item, list_type)
{
    switch(list_type)
    {
        case "todo":
            return `
            <label class="task-entry">
                <input
                        type="checkbox"
                        class="task-check"
                        data-id="${item.id}"
                        ${item.completed ? "checked" : ""}>
                <span>${escapeText(item.title)}</span>
            </label>
            `;
        case "event":
            return `
                <label class="task-entry">
                    <input
                        type="checkbox"
                        class="task-check"
                        data-id="${item.id}"
                        ${item.completed ? "checked" : ""}>
                    <div>
                        <strong>${escapeText(item.title)}</strong>
                        <div class="task-meta">${item.date || "Date needed"}</div>
                        ${item.time ? `<div class="task-meta">${item.time}</div>` : ""}
                    </div>
                </label>
            `;
        case "goal":
            return `
                <label class="task-entry">
                    <input
                        type="checkbox"
                        class="task-check"
                        data-id="${item.id}"
                        ${item.completed ? "checked" : ""}>
                    <div>
                        <strong>${escapeText(item.title)}</strong>
                        ${item.details ? `<br>${escapeText(item.details)}` : ""}
                    </div>
                </label>
            `;
        case "overdue":
            return `
                <label class="task-entry">
                    <input
                        type="checkbox"
                        class="task-check"
                        data-id="${item.id}"
                        ${item.completed ? "checked" : ""}>
                    <div>
                        <strong>${escapeText(item.title)}</strong>
                        ${item.details ? `<br>${escapeText(item.details)}` : ""}
                        ${item.date ? `<br>${item.date}` : ""}
                        ${item.time ? `<br>${item.time}` : ""}
                    </div>
                </label>
            `;
        default:
            throw new Error(`Unknown list type: ${list_type}`);
    }
    
}

function createTaskElement(item, listType) {
    const taskLi = document.createElement("li");
    taskLi.classList.add("task-item");
    taskLi.innerHTML = getHTML(item, listType);

    if (item.completed) {
        taskLi.classList.add("completed");
    }

    const checkbox = taskLi.querySelector(".task-check");
    checkbox.addEventListener("change", () => handleCheckboxChange(checkbox));

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "task-delete";
    remove.textContent = "×";
    remove.title = "Delete task";
    remove.setAttribute("aria-label", "Delete " + item.title);
    remove.addEventListener("click", async () => {
        if (!confirm("Delete “" + item.title + "”? The conversation will stay in History.")) return;
        remove.disabled = true;
        try {
            const result = await apiFetch("/task/" + item.id, {method:"DELETE"});
            if (!result.ok) throw new Error();
            refreshViews();
        } catch {
            remove.disabled = false;
            showChatError("Couldn’t confirm deletion. Refresh to check the task.");
        }
    });
    taskLi.appendChild(remove);
    return taskLi;
}

function renderPlaceholder(list, listName) {
    const placeholder_text = {
        "todo": "No tasks today.",
        "event": "No upcoming events.",
        "goal": "No goals.",
        "overdue": "Nothing overdue"
    }
    const li = document.createElement("li");
    li.classList.add("placeholder");
    li.textContent = placeholder_text[listName];
    list.appendChild(li);
}

function renderList(listName, items) {
    const list = document.querySelector(`.${listName} .task-list`);

    if (!items.length) {
        renderPlaceholder(list, listName);
        return;
    }

    for (const item of items) {
        list.appendChild(createTaskElement(item, listName));
    }
}

// ----- Task Update Logic ----

// Function to handle checkbox change event
async function handleCheckboxChange(checkbox) {
    checkbox.disabled = true;
    try {
        const result = await apiFetch("/update_task", {
            method: "POST", headers: {"Content-Type":"application/json"},
            body: JSON.stringify({id: Number(checkbox.dataset.id), completed: checkbox.checked})
        });
        if (!result.ok) throw new Error();
    } catch {
        checkbox.checked = !checkbox.checked;
        checkbox.disabled = false;
        showChatError("Couldn’t confirm that change. Refresh to check the task.");
        return;
    }
    refreshViews();
}

function showChatError(message) {
    chatbox.appendChild(createChatLi(message, "chat-incoming"));
    chatbox.scrollTop = chatbox.scrollHeight;
}

function refreshViews() {
    Promise.all([refreshDashboard(), renderCalendar()]).catch(() =>
        showChatError("Couldn’t refresh the lists. Reload to see your latest changes."));
}

document.addEventListener("DOMContentLoaded", refreshViews);

const guestLeft = document.getElementById("guest-left");
function showAllowance(count) {
    if (!guestLeft || count == null) return;
    guestLeft.dataset.count = count;
    guestLeft.textContent = count ? count + " guest " + (count === 1 ? "reply" : "replies") + " left" : "Guest limit reached";
    document.getElementById("guest-login").textContent = count ? "Sign in" : "Sign in to continue";
    chatInput.closest(".chat-input").hidden = count === 0;
    chatInput.disabled = count === 0;
}
if (guestLeft) showAllowance(Number(guestLeft.dataset.count));

const handleChat = async () => {
    const message = chatInput.value.trim();
    if (!message || sendChatBtn.disabled) return;
    sendChatBtn.disabled = true;
    chatInput.value = "";
    chatbox.appendChild(createChatLi(message, "chat-outgoing"));
    const reply = createChatLi("Thinking…", "chat-incoming");
    chatbox.appendChild(reply);
    chatbox.scrollTop = chatbox.scrollHeight;
    const bubble = reply.firstElementChild;
    try {
        const res = await apiFetch(url, {
            method: "POST", headers: {"Content-Type":"application/json"},
            body: JSON.stringify({message: [{role:"user", content:message}]})
        });
        const data = await res.json();
        showAllowance(data.remaining);
        if (!res.ok) {
            bubble.textContent = data.error || data.response || "Couldn’t process your request.";
            if (!chatInput.value) chatInput.value = message;
            return;
        }
        bubble.innerHTML = data.response;
        refreshViews();
    } catch {
        bubble.textContent = "Connection interrupted. Refresh to check what was saved before retrying.";
    } finally {
        sendChatBtn.disabled = false;
        chatbox.scrollTop = chatbox.scrollHeight;
    }
};

function createChatLi(message, className) {
    const item = document.createElement("li");
    item.classList.add("chat", className);
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = message;
    item.appendChild(bubble);
    return item;
}

sendChatBtn.addEventListener("click", handleChat);
chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleChat();
    }
});

function updateProfile(summary) {
    const eventContainer = document.getElementById("profile-event");
    const overdue = document.getElementById("profile-overdue");
    const today = document.getElementById("profile-today");
    const footer = document.getElementById("profile-footer");

    overdue.textContent = summary.overdue_tasks;
    today.textContent = summary.today_tasks;

    eventContainer.innerHTML = "";

    if (summary.events.length > 0) {
        const event = summary.events[0];
        const remaining = summary.events.length - 1;

        eventContainer.innerHTML = `
            <div class="profile-event-label">${event.date}</div>
            <strong>${escapeText(event.title)}</strong>
            ${event.time ? `<span>${event.time}</span>` : ""}
            ${remaining > 0 ? `<span class="profile-event-more">+${remaining} more</span>` : ""}
        `;
    } else {
        eventContainer.innerHTML = `
            <div class="profile-event-empty">
                No events today or tomorrow.
            </div>
        `;
    }

    const completed = summary.completed_tasks;

    const messages = completed === 0
        ? [
            "A fresh page. Let's make something happen.",
            "Nothing checked off yet. Plenty of room.",
            "Your list is waiting patiently."
        ]
        : completed === 1
            ? [
                "One thing down. Nice start.",
                "First one done. Keep going.",
                "A little progress is still progress."
            ]
            : completed < 5
                ? [
                    `${completed} things done today. Not bad.`,
                    `${completed} checked off already. Nice work.`,
                    `You've cleared ${completed} things today.`
                ]
                : [
                    `${completed} things done today. You're on a roll.`,
                    `${completed} checked off. Look at you go.`,
                    `${completed} things finished today. Very productive.`
                ];

    footer.textContent =
        messages[Math.floor(Math.random() * messages.length)];
}