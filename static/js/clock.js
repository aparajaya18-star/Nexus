const clockMode = document.querySelector(".clock-mode");
const timerMode = document.querySelector(".timer-mode");

const clockToggle = document.getElementById("clock-toggle");
const timerToggle = document.getElementById("timer-toggle");

function showClockMode() {
    clockMode.style.display = "flex";
    timerMode.style.display = "none";
}

function showTimerMode() {
    clockMode.style.display = "none";
    timerMode.style.display = "flex";
}

document.addEventListener('DOMContentLoaded', () => {
    showClockMode();
});

clockToggle.addEventListener("click", showTimerMode);
timerToggle.addEventListener("click", showClockMode);

function updateClock() {
    const now = new Date();

    // Format Time (e.g., "03:45:12 PM")
    const timeOptions = { hour: '2-digit', minute: '2-digit', hour12: true };
    const timeString = now.toLocaleTimeString('en-IN', timeOptions);

    // Format Date (e.g., "Monday, July 27, 2026")
    const dateOptions = { weekday: 'long', month: 'long', day: 'numeric' };
    const dateString = now.toLocaleDateString('en-US', dateOptions);

    // Update DOM
    document.getElementById('clock-time').textContent = timeString;
    document.getElementById('clock-date').textContent = dateString;
}

// Run the clock immediately on page load
updateClock();

// Refresh the clock every 1000 milliseconds (1 second)
setInterval(updateClock, 1000);

const timerCircle = document.querySelector(".pomodoro");

const pomodoro = document.getElementById("pomodoro-timer");
const short = document.getElementById("short-timer");
const long = document.getElementById("long-timer");

const timers = document.querySelectorAll(".timer-display");

// Timer mode buttons
const session = document.getElementById("pomodoro-session");
const shortBreak = document.getElementById("short-break");
const longBreak = document.getElementById("long-break");

// Timer controls
const playPauseBtn = document.getElementById("play-pause-button");
const resetBtn = document.getElementById("reset-button");

// Completion modal
const completionModal = document.getElementById("timer-complete");
const closeComplete = document.getElementById("close-complete");

let totalTime = 0;
let currentTimer = pomodoro;
let myInterval = null;

let remainingTime = Number(currentTimer.dataset.duration) * 60;
let isRunning = false;

// Timer Display

function updateProgress() {
    const progress = (remainingTime / totalTime) * 100;

    timerCircle.style.setProperty(
        "--progress",
        `${progress}%`
    );
}

function updateTimerDisplay() {
    const minutes = Math.floor(remainingTime / 60);
    const seconds = remainingTime % 60;

    const formattedTime =
        `${minutes}:${seconds.toString().padStart(2, "0")}`;

    const timeText = currentTimer.querySelector(".time");
    timeText.textContent = formattedTime;

    updateProgress();
}

// Play/Pause Button

function updatePlayPauseButton() {
    if (isRunning) {
        playPauseBtn.textContent = "Ⅱ";
        playPauseBtn.setAttribute("aria-label", "Pause timer");
    } else {
        playPauseBtn.textContent = "▶";
        playPauseBtn.setAttribute("aria-label", "Start timer");
    }
}

// Timer Selection

function hideAll() {
    timers.forEach((timer) => {
        timer.style.display = "none";
    });
}

function updateActiveButton(timer) {
    session.classList.toggle("active", timer === pomodoro);
    shortBreak.classList.toggle("active", timer === short);
    longBreak.classList.toggle("active", timer === long);
}

function selectTimer(timer) {
    clearInterval(myInterval);
    myInterval = null;
    isRunning = false;

    hideAll();

    timer.style.display = "block";
    currentTimer = timer;

    totalTime = Number(currentTimer.dataset.duration) * 60;
    remainingTime = totalTime;

    updateTimerDisplay();
    updateActiveButton(timer);
    updatePlayPauseButton();
}

// Default Timer

selectTimer(pomodoro);

// Timer Mode Buttons

session.addEventListener("click", () => {
    selectTimer(pomodoro);
});

shortBreak.addEventListener("click", () => {
    selectTimer(short);
});

longBreak.addEventListener("click", () => {
    selectTimer(long);
});

// Unlock audio on the user gesture, before the countdown finishes.
let alarmContext;
let deadline;
const alarmStatus = document.getElementById("alarm-status");
const alarmError = document.getElementById("alarm-error");

const alarmTones = new Set();
let alarmVersion = 0;

function stopAlarm() {
    alarmVersion++;
    for (const tone of alarmTones) {
        tone.disconnect();
        tone.stop();
    }
    alarmTones.clear();
}

async function alarm(seconds = 0) {
    stopAlarm();
    const version = alarmVersion;
    const requestedAt = Date.now();
    try {
        const AudioEngine = window.AudioContext || window.webkitAudioContext;
        if (!alarmContext || alarmContext.state === "closed") alarmContext = new AudioEngine();
        if (alarmContext.state !== "running") await alarmContext.resume();
        if (version !== alarmVersion) return;
        alarmStatus.hidden = alarmError.hidden = true;
        // Schedule on the audio clock so a throttled tab cannot extend the alarm.
        const duration = seconds - (Date.now() - requestedAt) / 1000;
        const base = alarmContext.currentTime;
        for (let i = 0; i < seconds * 2; i++) {
            const offset = Math.floor(i / 2) + (i % 2) * 0.42;
            if (offset + 0.37 > duration) break;
            const start = base + offset;
            const tone = alarmContext.createOscillator();
            const volume = alarmContext.createGain();
            tone.frequency.value = 880;
            volume.gain.setValueAtTime(0, start);
            volume.gain.linearRampToValueAtTime(0.18, start + 0.015);
            volume.gain.exponentialRampToValueAtTime(0.0001, start + 0.36);
            tone.connect(volume);
            volume.connect(alarmContext.destination);
            alarmTones.add(tone);
            tone.onended = () => alarmTones.delete(tone);
            tone.start(start);
            tone.stop(start + 0.37);
        }
    } catch {
        if (version !== alarmVersion) return;
        alarmStatus.textContent = "Sound unavailable. Check your browser’s audio settings.";
        alarmStatus.hidden = alarmError.hidden = false;
    }
}

document.getElementById("test-alarm").addEventListener("click", () => alarm(1));

// Start Timer

function startTimer() {
    if (isRunning) {
        return;
    }

    if (remainingTime <= 0) {
        remainingTime = totalTime;
    }

    alarm();
    deadline = Date.now() + remainingTime * 1000;
    isRunning = true;
    updatePlayPauseButton();

    myInterval = setInterval(() => {
        remainingTime = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));

        updateTimerDisplay();

        if (remainingTime <= 0) {
            clearInterval(myInterval);
            myInterval = null;

            isRunning = false;
            remainingTime = 0;

            updateTimerDisplay();
            updatePlayPauseButton();

            const focus = currentTimer === pomodoro;
            document.getElementById("timer-result").textContent =
                focus ? "Focus session complete" : "Break complete";
            document.getElementById("timer-next").textContent =
                focus ? "Nice work. Time for a break." : "Ready for another focus session?";
            completionModal.showModal();

            alarm(10);
        }
    }, 1000);
}

// Pause Timer

function pauseTimer() {
    if (!isRunning) {
        return;
    }

    clearInterval(myInterval);
    myInterval = null;

    isRunning = false;
    updatePlayPauseButton();
}

// Play/Pause

function toggleTimer() {
    if (isRunning) {
        pauseTimer();
    } else {
        startTimer();
    }
}

// Reset Timer

function resetTimer() {
    clearInterval(myInterval);
    myInterval = null;

    isRunning = false;

    totalTime = Number(currentTimer.dataset.duration) * 60;
    remainingTime = totalTime;

    updateTimerDisplay();
    updatePlayPauseButton();
}

// Controls

playPauseBtn.addEventListener("click", toggleTimer);

resetBtn.addEventListener("click", resetTimer);

// Completion Modal

function dismissTimer(event) {
    event.preventDefault();
    stopAlarm();
    completionModal.close();
    resetTimer();
}
closeComplete.addEventListener("click", dismissTimer);
completionModal.addEventListener("cancel", dismissTimer);
