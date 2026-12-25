document.querySelectorAll('input[type="password"]').forEach(input => {
    const label = input.parentElement;
    const name = label.textContent.trim().toLowerCase();
    input.id = "field-" + input.name;
    label.htmlFor = input.id;
    const wrapper = document.createElement("div");
    wrapper.className = "password-field";
    label.after(wrapper);
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.setAttribute("aria-controls", input.id);
    toggle.innerHTML = `<svg width="21" height="21" viewBox="0 0 24 24" fill="none"
        stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
        <path d="M2 12Q12 -3 22 12Q12 27 2 12Z"/>
        <circle cx="12" cy="12" r="3"/>
        <path class="eye-slash" d="M3 3L21 21"/>
    </svg>`;
    function reveal(visible) {
        input.type = visible ? "text" : "password";
        toggle.classList.toggle("revealed", visible);
        toggle.title = (visible ? "Hide " : "Show ") + name;
        toggle.setAttribute("aria-label", toggle.title);
    }
    reveal(false);
    toggle.addEventListener("click", () => reveal(input.type === "password"));
    window.addEventListener("pagehide", () => reveal(false));
    wrapper.append(input, toggle);
});
