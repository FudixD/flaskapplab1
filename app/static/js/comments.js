const section = document.getElementById("comments");
const list = document.getElementById("comment-list");
const more = document.getElementById("comments-more");
const total = document.getElementById("comments-total");
const canWrite = section.dataset.canWrite === "1";
let nextPage = 1;

function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function commentUrl(id) {
    return section.dataset.commentUrl.replace(/0$/, id);
}

function changeTotal(value) {
    total.textContent = Number(total.textContent) + value;
    const counter = document.querySelector("[data-comments]");
    if (counter) counter.textContent = total.textContent;
}

function avatar(author) {
    if (author.avatar) {
        const image = element("img", "avatar");
        image.src = author.avatar;
        image.alt = author.username;
        return image;
    }
    return element("span", "avatar avatar-letter", author.username[0].toUpperCase());
}

function textForm(value, label, onSubmit, onCancel) {
    const form = element("form", "mt-2");
    const input = element("textarea", "form-control form-control-sm mb-2");
    input.value = value;
    input.maxLength = 1000;
    input.required = true;
    input.rows = 2;
    input.setAttribute("aria-label", label);
    const cancel = element("button", "btn btn-link btn-sm", "Скасувати");
    cancel.type = "button";
    cancel.addEventListener("click", onCancel);
    form.append(input, element("button", "btn btn-primary btn-sm", label), cancel);
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        try {
            await onSubmit(input.value);
        } catch (error) {
            alert(error.message);
        }
    });
    return form;
}

function link(text, handler) {
    const button = element("button", "btn btn-link btn-sm p-0 me-3", text);
    button.type = "button";
    button.addEventListener("click", handler);
    return button;
}

function render(comment) {
    const root = element("div", "comment");
    const body = element("div", "comment-body");
    const head = element("div", "small text-muted");
    const author = element("a", "fw-semibold text-decoration-none", comment.author.username);
    author.href = comment.author.url;
    const edited = element("span", "", comment.edited ? " · змінено" : "");
    head.append(author, ` · ${comment.created_at}`, edited);

    const text = element("div", "comment-text", comment.content);
    const actions = element("div");
    const slot = element("div");
    const replies = element("div", "comment-replies");
    const close = () => slot.replaceChildren();

    if (canWrite) {
        actions.append(link("Відповісти", () => {
            slot.replaceChildren(textForm("", "Відповісти", async (content) => {
                const reply = await api(section.dataset.url, "POST", { content, parent_id: comment.id });
                const target = root.parentElement.closest(".comment");
                (target ? target.querySelector(":scope > .comment-body > .comment-replies") : replies).append(render(reply));
                changeTotal(1);
                close();
            }, close));
            slot.querySelector("textarea").focus();
        }));
    }
    if (comment.can_edit) {
        actions.append(link("Редагувати", () => {
            slot.replaceChildren(textForm(text.textContent, "Зберегти", async (content) => {
                const updated = await api(commentUrl(comment.id), "PATCH", { content });
                text.textContent = updated.content;
                edited.textContent = " · змінено";
                close();
            }, close));
        }));
    }
    if (comment.can_delete) {
        actions.append(link("Видалити", async () => {
            if (!confirm("Видалити коментар?")) return;
            try {
                await api(commentUrl(comment.id), "DELETE");
                changeTotal(-1 - replies.children.length);
                root.remove();
            } catch (error) {
                alert(error.message);
            }
        }));
    }

    replies.append(...comment.replies.map(render));
    body.append(head, text, actions, slot, replies);
    root.append(avatar(comment.author), body);
    return root;
}

async function loadComments() {
    more.disabled = true;
    try {
        const data = await api(`${section.dataset.url}?page=${nextPage}`);
        const known = new Set([...list.children].map((node) => node.dataset.id));
        for (const comment of data.items) {
            if (known.has(String(comment.id))) continue;
            const node = render(comment);
            node.dataset.id = comment.id;
            list.append(node);
        }
        nextPage = data.page + 1;
        more.hidden = data.page >= data.pages;
    } catch (error) {
        list.append(element("p", "text-danger", "Не вдалося завантажити коментарі."));
    } finally {
        more.disabled = false;
    }
}

more.addEventListener("click", loadComments);

const form = document.getElementById("comment-form");
if (form) {
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const input = document.getElementById("comment-text");
        const button = form.querySelector("button");
        button.disabled = true;
        try {
            const comment = await api(section.dataset.url, "POST", { content: input.value });
            const node = render(comment);
            node.dataset.id = comment.id;
            list.prepend(node);
            changeTotal(1);
            input.value = "";
        } catch (error) {
            alert(error.message);
        } finally {
            button.disabled = false;
        }
    });
}

loadComments();
