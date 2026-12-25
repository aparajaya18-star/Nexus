const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");

test("the first of the month lines up under Sunday-first weekday headers", async () => {
    const cells = [];
    const context = vm.createContext({
        document: {
            getElementById: () => ({addEventListener() {}, appendChild(cell) { cells.push(cell); }}),
            createElement: () => ({classList: {add() {}}, appendChild(child) { this.day = child.textContent; }})
        },
        apiFetch: async () => ({ok:true, json:async () => ({})})
    });
    vm.runInContext(fs.readFileSync("static/js/calendar.js", "utf8"), context);
    for (const [month, offset] of [[1, 0], [5, 1], [7, 6]]) {
        cells.length = 0;
        await vm.runInContext(`displayedYear=2026; displayedMonth=${month}; renderCalendar()`, context);
        assert.equal(cells.findIndex(cell => cell.day === 1), offset);
    }
});
