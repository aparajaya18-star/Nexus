const button = document.querySelector(".navbar");
const menu = document.querySelector(".navbar-options");

button.addEventListener("click", () => {
    menu.classList.toggle("open");
});

document.addEventListener("click", (e) => {

    if (
        !menu.contains(e.target) &&
        !button.contains(e.target)
    ){
        menu.classList.remove("open");
    }

});
function escapeText(value) {
    const span = document.createElement("span");
    span.textContent = value ?? "";
    return span.innerHTML;
}

async function apiFetch(path, options = {}) {
    const headers = new Headers(options.headers);
    headers.set("X-CSRF-Token", document.querySelector(".sign-out [name=csrf]").value);
    const response = await fetch(path, {...options, headers});
    if (response.status === 401) window.location.replace("/login");
    return response;
}

window.addEventListener("pageshow", event => {
    if (event.persisted) window.location.reload();
});
