const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

async function api(url, method = "GET", body) {
    const response = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
        body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (response.status === 401) {
        window.location.href = document.body.dataset.loginUrl;
        throw new Error("Потрібен вхід");
    }
    const data = response.status === 204 ? null : await response.json();
    if (!response.ok) {
        throw new Error(data.error || "Сталася помилка");
    }
    return data;
}

const labels = {
    follow: ["Підписатися", "Ви підписані"],
    bookmark: ["Зберегти", "Збережено"],
};

document.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-action]");
    if (!button) return;

    const active = button.getAttribute("aria-pressed") === "true";
    button.disabled = true;
    try {
        const result = await api(button.dataset.url, active ? "DELETE" : "PUT");
        const action = button.dataset.action;
        button.setAttribute("aria-pressed", String(result.active));
        if (action === "like") {
            button.querySelector("[data-count]").textContent = result.count;
        } else {
            button.textContent = labels[action][Number(result.active)];
        }
        if (action === "follow") {
            button.classList.toggle("btn-primary", !result.active);
            button.classList.toggle("btn-outline-secondary", result.active);
            const counter = document.querySelector("[data-followers]");
            if (counter) counter.textContent = result.count;
        }
    } catch (error) {
        alert(error.message);
    } finally {
        button.disabled = false;
    }
});

document.addEventListener("submit", (event) => {
    const question = event.target.dataset.confirm;
    if (question && !confirm(question)) event.preventDefault();
});

const badge = document.getElementById("unread-count");
if (badge) {
    setInterval(async () => {
        if (document.hidden) return;
        try {
            const { count } = await api(badge.dataset.url);
            badge.textContent = count;
            badge.hidden = count === 0;
        } catch (error) {
            console.warn(error.message);
        }
    }, 30000);
}
