// Run with node --test tests/timer.test.js. No real sound or clock needed.
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");

function dashboard(supported = true) {
    const elements = {};
    function element(id) {
        return elements[id] ??= {
            dataset: {duration: "5"}, style: {setProperty() {}},
            classList: {remove() {this.active = null;}, toggle() {}, add(name) {this.active = name;}},
            showModal() {this.open = true;}, close() {this.open = false;},
            querySelector: element, setAttribute() {},
            addEventListener(event, handler) {this[event] = handler;}
        };
    }
    const tones = [];
    let pulses = 0, now = 0, tick;
    class AudioContext {
        state = "running";
        currentTime = 0;
        createOscillator() {
            const tone = {
                frequency:{}, connect() {}, disconnect() {this.disconnected = true;},
                start(at) {pulses++; this.startAt = at;}, stop(at) {this.stopAt = at;}
            };
            tones.push(tone);
            return tone;
        }
        createGain() {
            return {connect() {}, gain:{
                setValueAtTime() {}, linearRampToValueAtTime() {}, exponentialRampToValueAtTime() {}
            }};
        }
    }
    vm.runInNewContext(fs.readFileSync("static/js/clock.js", "utf8"), {
        document: {querySelector: element, getElementById: element, querySelectorAll: () => [], addEventListener() {}},
        window: supported ? {AudioContext} : {},
        setInterval(callback) {tick = callback; return 1;},
        clearInterval() {tick = null;},
        Date: class extends Date {static now() {return now;}}
    });
    return {element, tones, pulses: () => pulses, finish() {now += 301000; tick();}};
}

test("short preview and ten-second alarm after a delayed tick", () => {
    const ui = dashboard();
    ui.element("test-alarm").click();
    assert.equal(ui.pulses(), 2);
    ui.element("play-pause-button").click();
    ui.finish();
    assert.equal(ui.pulses(), 22);
    assert.ok(ui.tones.at(-1).startAt > 9);
    assert.ok(ui.tones.slice(2).every(t => t.stopAt <= 10));
    assert.equal(ui.element("timer-complete").open, true);
    assert.equal(ui.element("alarm-error").hidden, true);
});

test("no audio support leaves a visible completion message", () => {
    const ui = dashboard(false);
    ui.element("play-pause-button").click();
    ui.finish();
    assert.equal(ui.element("timer-complete").open, true);
    assert.equal(ui.element("alarm-error").hidden, false);
});

test("Continue silences active and scheduled pulses and resets the timer", () => {
    const ui = dashboard();
    ui.element("play-pause-button").click();
    ui.finish();
    ui.element("close-complete").click({preventDefault() {}});
    assert.equal(ui.tones.length, 20);
    assert.ok(ui.tones.every(t => t.disconnected && t.stopAt === undefined));
    assert.equal(ui.element("timer-complete").open, false);
    assert.equal(ui.element(".time").textContent, "5:00");
});

test("break dialog uses break copy and Escape dismisses the alarm", () => {
    const ui = dashboard();
    ui.element("short-break").click();
    ui.element("play-pause-button").click();
    ui.finish();
    assert.equal(ui.element("timer-result").textContent, "Break complete");
    ui.element("timer-complete").cancel({preventDefault() {}});
    assert.equal(ui.element("timer-complete").open, false);
    assert.ok(ui.tones.every(t => t.disconnected));
});
