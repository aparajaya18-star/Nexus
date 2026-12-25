const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");

test("eye controls reveal only their own field and re-hide on navigation", () => {
    const controls = [], hide = [];
    const fields = ["password","confirm"].map(name => ({
        name, parentElement: {textContent:name, after() {}}
    }));
    function createElement(tag) {
        const el = {
            classList: {toggle() {}},
            append() {},
            setAttribute(name, value) {this[name] = value;},
            addEventListener(event, handler) {this[event] = handler;}
        };
        if (tag === "button") controls.push(el);
        return el;
    }
    vm.runInNewContext(fs.readFileSync("static/js/password.js", "utf8"), {
        document: {querySelectorAll: () => fields, createElement},
        window: {addEventListener(event, handler) {if (event === "pagehide") hide.push(handler);}}
    });
    assert.equal(controls[0].type, "button");
    assert.match(controls[0].innerHTML, /<svg/);
    assert.equal(controls[0]["aria-label"], "Show password");
    controls[0].click();
    assert.equal(controls[0]["aria-label"], "Hide password");
    assert.deepEqual(fields.map(input => input.type), ["text", "password"]);
    hide.forEach(fn => fn());
    assert.equal(fields[0].type, "password");
});
