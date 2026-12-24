const source = document.querySelector("textarea[data-editor]");

if (source && window.Quill) {
    const holder = document.createElement("div");
    const invalid = source.classList.contains("is-invalid");
    source.before(holder);
    source.hidden = true;

    const quill = new Quill(holder, {
        theme: "snow",
        placeholder: source.placeholder,
        modules: {
            toolbar: [
                [{ header: [2, 3, false] }],
                ["bold", "italic", "underline", "strike"],
                [{ list: "ordered" }, { list: "bullet" }],
                ["blockquote", "code-block", "link"],
                ["clean"],
            ],
        },
    });
    quill.clipboard.dangerouslyPasteHTML(source.value);
    quill.root.setAttribute("aria-label", "Текст поста");
    holder.classList.toggle("editor-invalid", invalid);

    source.form.addEventListener("submit", () => {
        source.value = quill.getText().trim() ? quill.getSemanticHTML() : "";
    });
}
