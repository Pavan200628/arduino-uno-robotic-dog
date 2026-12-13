"""Pro Living AI Robotic Pet Studio — Localhost Web Server + Serial + AI Brain."""

from __future__ import annotations

import json
import os
import random
import re
import socket
import threading
import time
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import urlparse

import serial
import serial.tools.list_ports

HOST = "0.0.0.0"
PORT = 8090
BAUD_RATE = 115200
DEFAULT_PORT = "COM11"
MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pet_memory.json")

serial_lock = threading.Lock()
ser: Optional[serial.Serial] = None
connected_port: Optional[str] = None
last_error: str = ""
logs: deque[str] = deque(maxlen=80)
stop_event = threading.Event()

# Living AI State (persisted to pet_memory.json)
ai_lock = threading.Lock()
pet_state = {
    "name": "Sparky",
    "owner": "Pavan",
    "mood": "curious",       # happy, love, curious, excited, sleepy, shy, sad, playful, neutral
    "energy": 85,
    "happiness": 82,
    "curiosity": 78,
    "affection": 75,
    "bond_xp": 0,
    "level": 1,
    "treats": 0,
    "autonomous_ai": False,
    "last_action": "S",
    "last_thought": "Ready to walk, play, and learn tricks!",
    "cfg": {"pins": [13, 12, 11, 9], "trim": [0, 0, 0, 0], "dir": [1, -1, 1, -1], "spd": 9, "amp": 65},
}


def load_memory() -> None:
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            for k in ("name", "owner", "energy", "happiness", "curiosity", "affection", "bond_xp", "level", "treats"):
                if k in saved:
                    pet_state[k] = saved[k]
        except Exception:
            pass


def save_memory() -> None:
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "name": pet_state["name"],
                "owner": pet_state["owner"],
                "energy": pet_state["energy"],
                "happiness": pet_state["happiness"],
                "curiosity": pet_state["curiosity"],
                "affection": pet_state["affection"],
                "bond_xp": pet_state["bond_xp"],
                "level": pet_state["level"],
                "treats": pet_state["treats"],
            }, f, indent=2)
    except Exception:
        pass


def add_bond_xp(xp: int) -> None:
    pet_state["bond_xp"] += xp
    pet_state["level"] = 1 + (pet_state["bond_xp"] // 50)
    save_memory()


def log_msg(text: str) -> None:
    stamp = time.strftime("%H:%M:%S")
    logs.append(f"[{stamp}] {text}")


def list_serial_ports() -> list[dict[str, str]]:
    return [
        {"device": p.device, "description": p.description}
        for p in serial.tools.list_ports.comports()
    ]


def connect_serial(port_name: str) -> tuple[bool, str]:
    global ser, connected_port, last_error
    with serial_lock:
        if ser is not None and ser.is_open:
            try:
                ser.close()
            except Exception:
                pass
            ser = None
            connected_port = None

        try:
            new_ser = serial.Serial(port_name, BAUD_RATE, timeout=0.2)
            time.sleep(1.8)  # Wait for Arduino Uno auto-reset
            ser = new_ser
            connected_port = port_name
            last_error = ""
            log_msg(f"Connected to {port_name} @ {BAUD_RATE} baud")
            return True, f"Connected to {port_name}"
        except Exception as exc:
            last_error = str(exc)
            log_msg(f"Connection failed ({port_name}): {exc}")
            return False, str(exc)


def disconnect_serial() -> None:
    global ser, connected_port
    with serial_lock:
        if ser is not None:
            try:
                ser.close()
            except Exception:
                pass
        ser = None
        if connected_port:
            log_msg(f"Disconnected from {connected_port}")
        connected_port = None


def send_command(cmd: str) -> tuple[bool, str]:
    global last_error
    cmd = cmd.strip().upper()
    if not cmd:
        return False, "Empty command"

    with ai_lock:
        pet_state["last_action"] = cmd

    with serial_lock:
        if ser is None or not ser.is_open:
            return False, "Not connected to Arduino"
        try:
            ser.write((cmd + "\n").encode("utf-8"))
            ser.flush()
            if not cmd.startswith("POSE:"):
                log_msg(f">>> {cmd}")
            return True, f"Sent {cmd}"
        except Exception as exc:
            last_error = str(exc)
            log_msg(f"Write error: {exc}")
            return False, str(exc)


def parse_cfg_line(line: str) -> None:
    if not line.startswith("CFG:"):
        return
    try:
        parts = dict(item.split("=", 1) for item in line[4:].split(";") if "=" in item)
        with ai_lock:
            if "PINS" in parts:
                pet_state["cfg"]["pins"] = [int(x) for x in parts["PINS"].split(",")]
            if "TRIM" in parts:
                pet_state["cfg"]["trim"] = [int(x) for x in parts["TRIM"].split(",")]
            if "DIR" in parts:
                pet_state["cfg"]["dir"] = [int(x) for x in parts["DIR"].split(",")]
            if "SPD" in parts:
                pet_state["cfg"]["spd"] = int(parts["SPD"])
            if "AMP" in parts:
                pet_state["cfg"]["amp"] = int(parts["AMP"])
    except Exception:
        pass


def serial_reader_loop() -> None:
    while not stop_event.is_set():
        line = ""
        with serial_lock:
            if ser is not None and ser.is_open:
                try:
                    if ser.in_waiting > 0:
                        line = ser.readline().decode("utf-8", errors="replace").strip()
                except Exception:
                    line = ""
        if line:
            parse_cfg_line(line)
            log_msg(f"UNO: {line}")
        time.sleep(0.04)


def try_ollama_reply(user_text: str) -> Optional[dict]:
    """Use local Ollama if running on localhost:11434; return None if unavailable."""
    system_prompt = (
        f"You are {pet_state['name']}, a cute, loyal 4-legged Arduino robotic pet dog. "
        "Reply in 1-2 short playful sentences. Also choose ONE physical command from: "
        "[F, B, CR, L, R, S, HS, H, SIT, LIE, BOW, D, SW, JU, ST, SH, Z] "
        "and ONE mood from [happy, curious, excited, sleepy, shy, playful]. "
        'Respond strictly as JSON: {"cmd":"...","mood":"...","reply":"..."}'
    )
    payload = json.dumps({
        "model": "llama3.2",
        "prompt": f"{system_prompt}\nHuman: {user_text}",
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            raw = body.get("response", "")
            s, e = raw.find("{"), raw.rfind("}")
            if s != -1 and e != -1:
                data = json.loads(raw[s : e + 1])
                if "cmd" in data and "reply" in data:
                    return {
                        "cmd": str(data["cmd"]).upper(),
                        "mood": str(data.get("mood", "happy")).lower(),
                        "reply": str(data["reply"]),
                        "engine": "ollama",
                    }
    except Exception:
        return None
    return None


def builtin_ai_brain(user_text: str) -> dict:
    """Zero-dependency smart intent + personality engine."""
    t = user_text.lower().strip()

    rules = [
        (r"\b(trick|combo|show off|perform)\b", "TRK", "excited", [
            "Watch this combo trick: Sit, Handshake, High Five, and Bow!",
            "Showtime! Doing my full trick routine!",
        ]),
        (r"\b(curious|what|huh|look)\b", "CUR", "curious", [
            "Ooh, what is that?! *curious tilt*",
        ]),
        (r"\b(sad|lonely|miss)\b", "SAD", "sad", [
            "Aww... give me a head pat or a treat?",
        ]),
        (r"\b(breathe|alive|idle|chill)\b", "IDL", "happy", [
            "Just breathing and chilling right next to you.",
        ]),
        (r"\b(high five|hi5|five)\b", "HI5", "excited", [
            "High five! *slap*",
            "Up high! Best team ever!",
        ]),
        (r"\b(beg|tall|treat)\b", "BEG", "playful", [
            "Begging tall! Do you have a treat?",
            "Standing up tall for you!",
        ]),
        (r"\b(dig|scratch)\b", "DIG", "playful", [
            "Digging fast! *scratch scratch*",
            "Looking for buried treasure!",
        ]),
        (r"\b(gallop|run|sprint|fast)\b", "GA", "excited", [
            "Full-speed gallop mode!",
            "Bounding forward!",
        ]),
        (r"\b(spin|360|twirl)\b", "SP", "excited", [
            "Spinning 360 degrees!",
            "Wheee! Full spin!",
        ]),
        (r"\b(shake off|wet|dry)\b", "WK", "playful", [
            "Shaking off like a wet puppy!",
        ]),
        (r"\b(handshake|shake|paw|hand)\b", "HS", "happy", [
            "Here's my paw! Nice to meet you!",
            "Paw shake! We're best friends now.",
        ]),
        (r"\b(wave|hello|hi|hey|greet)\b", "H", "happy", [
            "Hi there! *waves paw happily*",
            "Hello human! Ready for an adventure?",
        ]),
        (r"\b(crawl|slow|creep|sneak)\b", "CR", "curious", [
            "Switching to steady 4-beat crawl mode!",
            "Creeping forward nice and steady.",
        ]),
        (r"\b(forward|walk|go|come|run)\b", "F", "excited", [
            "Trotting forward! Watch my four legs go!",
            "On my way!",
        ]),
        (r"\b(back|reverse|backward)\b", "B", "curious", [
            "Backing up carefully—beep beep!",
            "Stepping backward!",
        ]),
        (r"\b(left)\b", "L", "curious", [
            "Turning left!",
            "Pivoting left to check that out.",
        ]),
        (r"\b(right)\b", "R", "curious", [
            "Turning right!",
            "Spinning right!",
        ]),
        (r"\b(sit|stay)\b", "SIT", "happy", [
            "Sitting nicely! Do I get a treat?",
            "Good robo-dog sitting right here!",
        ]),
        (r"\b(lie|down|rest|relax)\b", "LIE", "sleepy", [
            "Lying down to rest my servos.",
            "Comfy flat pose!",
        ]),
        (r"\b(bow|play)\b", "BOW", "playful", [
            "Play bow! Let's play!",
            "Ready to pounce and play!",
        ]),
        (r"\b(dance|party|groove)\b", "D", "excited", [
            "Dance time! Look at these moves!",
            "Woohoo! Doing my happy dance!",
        ]),
        (r"\b(wag|tail|happy)\b", "SW", "happy", [
            "Wagging with pure joy!",
            "So happy to see you!",
        ]),
        (r"\b(jump|hop|excited|bounce)\b", "JU", "excited", [
            "Boing! Excited hops!",
            "Jumping for joy!",
        ]),
        (r"\b(stretch|wake|morning)\b", "ST", "happy", [
            "Biiig stretch! Feels so good!",
            "Stretching all four legs and waking up!",
        ]),
        (r"\b(shy|scared|hide)\b", "SH", "shy", [
            "Eep! Hiding a little bit...",
            "Feeling a tiny bit shy right now.",
        ]),
        (r"\b(sleep|nap|night|bed|tired)\b", "Z", "sleepy", [
            "Goodnight... *soft servo breathing*",
            "Powering down into cozy sleep mode. Zzz...",
        ]),
        (r"\b(stop|halt|freeze|stand)\b", "S", "neutral", [
            "Standing tall and ready!",
            "Stopped cleanly at home pose.",
        ]),
        (r"\b(good boy|good girl|cute|love|pet)\b", "SW", "happy", [
            "Aww, thank you! *happy wagging*",
            "I love you too, human!",
        ]),
        (r"\b(how are you|status|feeling)\b", "BOW", "playful", [
            f"I'm feeling {pet_state['mood']}! Energy is {pet_state['energy']}% and Happiness is {pet_state['happiness']}%.",
        ]),
    ]

    for pattern, cmd, mood, replies in rules:
        if re.search(pattern, t):
            return {
                "cmd": cmd,
                "mood": mood,
                "reply": random.choice(replies),
                "engine": "built-in",
            }

    # Conversational fallback
    fallbacks = [
        ("BOW", "curious", "Ooh, tell me more! Want me to walk, sit, dance, or shake hands?"),
        ("SW", "happy", "I'm listening! Say 'shake hand', 'sit', 'crawl', or 'dance' anytime!"),
        ("H", "playful", "Beep-woof! I'm your 4-legged AI companion—always ready to play!"),
    ]
    cmd, mood, reply = random.choice(fallbacks)
    return {"cmd": cmd, "mood": mood, "reply": reply, "engine": "built-in"}


def process_ai_chat(user_text: str) -> dict:
    res = try_ollama_reply(user_text) or builtin_ai_brain(user_text)
    with ai_lock:
        pet_state["mood"] = res["mood"]
        pet_state["happiness"] = min(100, pet_state["happiness"] + 5)
        pet_state["affection"] = min(100, pet_state["affection"] + 4)
        pet_state["last_thought"] = res["reply"]
    send_command(res["cmd"])
    return res


def autonomous_ai_loop() -> None:
    """Laptop-side Living AI brain that drives autonomous pet life when enabled."""
    while not stop_event.is_set():
        time.sleep(1.0)
        with ai_lock:
            enabled = pet_state["autonomous_ai"]
            energy = pet_state["energy"]
        if not enabled:
            continue

        # Gentle stat drift
        with ai_lock:
            pet_state["energy"] = max(15, pet_state["energy"] - 1)
            pet_state["curiosity"] = min(100, pet_state["curiosity"] + 1)

        if energy < 25:
            choice = ("Z", "sleepy", "Getting sleepy... taking a quick servo nap.")
            with ai_lock:
                pet_state["energy"] = min(100, pet_state["energy"] + 12)
        else:
            choice = random.choice([
                ("CR", "curious", "Exploring the room with a steady crawl..."),
                ("L", "curious", "Looking around to the left!"),
                ("SW", "happy", "Feeling great! *happy wag*"),
                ("BOW", "playful", "Play bow! Anyone want to play?"),
                ("ST", "happy", "Quick leg stretch!"),
                ("SIT", "neutral", "Sitting and watching you work."),
                ("R", "curious", "Checking what's on the right!"),
            ])

        cmd, mood, thought = choice
        with ai_lock:
            pet_state["mood"] = mood
            pet_state["last_thought"] = thought
            add_bond_xp(2)
        send_command(cmd)
        time.sleep(5.0)


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Sparky — Pro Living AI Robotic Pet</title>
  <style>
    :root {
      --bg: #070b14;
      --card: #10182b;
      --card2: #0c1322;
      --border: #1e2d4d;
      --text: #eef3ff;
      --muted: #8ea2c8;
      --accent: #3b82f6;
      --accent2: #8b5cf6;
      --ok: #22c55e;
      --danger: #ef4444;
      --warn: #f59e0b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
      background: radial-gradient(circle at 20% 0%, #162344 0%, var(--bg) 60%);
      color: var(--text);
      min-height: 100vh;
      padding: 18px;
    }
    .container {
      max-width: 1180px;
      margin: 0 auto;
      display: grid;
      gap: 16px;
    }
    .card {
      background: rgba(16, 24, 43, 0.92);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px;
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.4);
    }
    .topbar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .brand h1 { margin: 0; font-size: 1.35rem; }
    .badge {
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 700;
      background: #1f2937;
      color: var(--muted);
    }
    .badge.ok { background: rgba(34, 197, 94, 0.16); color: var(--ok); }
    .badge.err { background: rgba(239, 68, 68, 0.16); color: var(--danger); }
    .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
    select, input[type="text"], button {
      font: inherit;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--card2);
      color: var(--text);
      padding: 9px 13px;
    }
    button {
      cursor: pointer;
      transition: transform 0.08s ease, background 0.15s ease, border-color 0.15s ease;
    }
    button:hover { background: #192644; border-color: #3a548a; }
    button:active { transform: scale(0.97); }
    button.primary { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
    button.primary:hover { background: #5593f7; }
    button.ai-btn { background: linear-gradient(135deg, #6366f1, #8b5cf6); border-color: #7c3aed; color: #fff; font-weight: 600; }
    button.stop { background: rgba(239, 68, 68, 0.22); border-color: var(--danger); color: #fecaca; font-weight: 700; }
    button.active { outline: 2px solid var(--ok); background: rgba(34, 197, 94, 0.18); }

    .main-grid {
      display: grid;
      grid-template-columns: 1.05fr 1.2fr;
      gap: 16px;
    }
    @media (max-width: 900px) { .main-grid { grid-template-columns: 1fr; } }

    .section-title {
      margin: 0 0 10px 0;
      font-size: 0.85rem;
      letter-spacing: 0.07em;
      text-transform: uppercase;
      color: var(--muted);
    }

    /* Animated Pet Face */
    .face-wrap {
      display: flex;
      flex-direction: column;
      align-items: center;
      background: #050811;
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 12px;
      cursor: pointer;
    }
    canvas#petFace { width: 100%; max-width: 340px; height: 150px; }
    .thought {
      margin-top: 8px;
      font-size: 0.9rem;
      color: #c7d6f5;
      text-align: center;
      min-height: 22px;
    }
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 8px;
      margin-top: 12px;
    }
    .stat {
      background: var(--card2);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 10px;
      font-size: 0.8rem;
    }
    .bar {
      height: 6px;
      background: #1b2540;
      border-radius: 999px;
      margin-top: 5px;
      overflow: hidden;
    }
    .bar > div { height: 100%; background: var(--accent); transition: width 0.3s ease; }

    /* Chat */
    .chat-log {
      height: 155px;
      overflow-y: auto;
      background: #060a14;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px;
      font-size: 0.86rem;
      display: flex;
      flex-direction: column;
      gap: 6px;
      margin-bottom: 10px;
    }
    .msg-user { align-self: flex-end; background: #1d3566; padding: 6px 10px; border-radius: 10px; max-width: 85%; }
    .msg-pet  { align-self: flex-start; background: #1a1f36; border: 1px solid #2b3863; padding: 6px 10px; border-radius: 10px; max-width: 85%; }

    /* D-pad & Actions */
    .dpad {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      max-width: 300px;
      margin: 0 auto;
    }
    .dpad button { height: 58px; font-weight: 600; display: flex; flex-direction: column; align-items: center; justify-content: center; font-size: 0.9rem; }
    .dpad .empty { visibility: hidden; }
    .actions-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
    }
    @media (max-width: 520px) { .actions-grid { grid-template-columns: repeat(2, 1fr); } }
    .actions-grid button { height: 46px; font-size: 0.86rem; font-weight: 600; }

    /* Calibration */
    .calib-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 12px;
    }
    @media (max-width: 720px) { .calib-grid { grid-template-columns: 1fr; } }
    .leg-box {
      background: var(--card2);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px;
    }
    input[type="range"] { width: 100%; accent-color: var(--accent); }
    .logs {
      background: #050811;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px;
      height: 150px;
      overflow-y: auto;
      font-family: ui-monospace, Consolas, monospace;
      font-size: 0.8rem;
      color: #cbd5e1;
      white-space: pre-wrap;
    }
  </style>
</head>
<body>
  <div class="container">
    <!-- Top Connection Bar -->
    <div class="card">
      <div class="topbar">
        <div class="brand">
          <h1>🐾 Sparky — 4-Legged Living AI Robo Pet</h1>
          <span id="statusBadge" class="badge">Checking...</span>
        </div>
        <div class="row">
          <select id="portSelect"></select>
          <button onclick="refreshStatus()">Refresh</button>
          <button class="primary" onclick="connectPort()">Connect</button>
          <button onclick="disconnectPort()">Disconnect</button>
        </div>
      </div>
      <div id="errorBox" style="margin-top:6px; font-size:0.83rem; color:#fca5a5;"></div>
    </div>

    <!-- Main Studio: Living AI Face/Chat + Walking/Actions -->
    <div class="main-grid">
      <!-- Left: Living AI Brain -->
      <div class="card">
        <div class="topbar" style="margin-bottom:10px;">
          <h2 class="section-title" style="margin:0;">Living AI Brain</h2>
          <div class="row">
            <button id="autoAiBtn" class="ai-btn" onclick="toggleAutonomousAI()">🧠 Auto AI: OFF</button>
            <button id="visionBtn" onclick="toggleVision()">👁️ Vision: OFF</button>
            <button onclick="petHead()">🫳 Pet</button>
            <button onclick="giveTreat()">🍖 Treat</button>
            <button onclick="playBall()">🎾 Play</button>
          </div>
        </div>

        <div class="face-wrap" onclick="petHead()" title="Click to pet Sparky!">
          <canvas id="petFace" width="340" height="150"></canvas>
          <video id="camPreview" autoplay muted playsinline style="display:none;width:120px;border-radius:8px;margin-top:6px;border:1px solid #2b3863;"></video>
          <div id="thoughtBox" class="thought">Ready to walk and play!</div>
          <div id="bondBadge" style="font-size:0.78rem;color:#93c5fd;margin-top:4px;">Bond Lv.1 (0 XP) • 0 Treats</div>
        </div>

        <div class="stats-grid">
          <div class="stat">Happiness: <b id="stHap">80%</b><div class="bar"><div id="barHap" style="width:80%;background:#22c55e;"></div></div></div>
          <div class="stat">Energy: <b id="stEng">85%</b><div class="bar"><div id="barEng" style="width:85%;background:#3b82f6;"></div></div></div>
          <div class="stat">Curiosity: <b id="stCur">75%</b><div class="bar"><div id="barCur" style="width:75%;background:#a855f7;"></div></div></div>
          <div class="stat">Affection: <b id="stAff">70%</b><div class="bar"><div id="barAff" style="width:70%;background:#ec4899;"></div></div></div>
        </div>

        <h2 class="section-title" style="margin-top:14px;">Talk or Chat with Sparky</h2>
        <div id="chatLog" class="chat-log">
          <div class="msg-pet">Woof! Say or type anything — like "shake hand", "crawl", "sit", "dance", or "sleep"!</div>
        </div>
        <div class="row">
          <input id="chatInput" type="text" placeholder="Tell Sparky what to do or ask anything..." style="flex:1;" onkeydown="if(event.key==='Enter')sendChat()" />
          <button class="primary" onclick="sendChat()">Send</button>
          <button id="micBtn" onclick="startVoice()">🎤 Voice</button>
          <button id="ttsBtn" onclick="toggleTTS()">🔊 TTS: ON</button>
        </div>
      </div>

      <!-- Right: Walking & All 4-Leg Actions -->
      <div class="card">
        <h2 class="section-title">4-Leg Walking Controls (Trot + 4-Beat Crawl + Tank Turn)</h2>
        <div class="dpad">
          <button id="btn-CR" onclick="sendCmd('CR')">🐢<span>Crawl Fwd</span></button>
          <button id="btn-F" class="primary" onclick="sendCmd('F')">▲<span>Trot Fwd (W)</span></button>
          <button id="btn-CB" onclick="sendCmd('CB')">🐢<span>Crawl Back</span></button>
          <button id="btn-L" onclick="sendCmd('L')">◀<span>Turn L (A)</span></button>
          <button id="btn-S" class="stop" onclick="sendCmd('S')">■<span>Stop (Space)</span></button>
          <button id="btn-R" onclick="sendCmd('R')">▶<span>Turn R (D)</span></button>
          <button id="btn-SL" onclick="sendCmd('SL')">🦀<span>Side L</span></button>
          <button id="btn-B" onclick="sendCmd('B')">▼<span>Trot Back (S)</span></button>
          <button id="btn-SR" onclick="sendCmd('SR')">🦀<span>Side R</span></button>
        </div>

        <h2 class="section-title" style="margin-top:16px;">All Expressive Pet Actions (Full 180° SG90)</h2>
        <div class="actions-grid">
          <button id="btn-HS" class="primary" onclick="sendCmd('HS')">🤝 Handshake</button>
          <button id="btn-HI5" class="primary" onclick="sendCmd('HI5')">🖐️ High Five</button>
          <button id="btn-H" onclick="sendCmd('H')">👋 Wave</button>
          <button id="btn-SIT" onclick="sendCmd('SIT')">🐕 Sit</button>
          <button id="btn-LIE" onclick="sendCmd('LIE')">🛌 Lie Down</button>
          <button id="btn-BEG" onclick="sendCmd('BEG')">🐶 Beg Tall</button>
          <button id="btn-BOW" onclick="sendCmd('BOW')">🙇 Play Bow</button>
          <button id="btn-GA" onclick="sendCmd('GA')">🐎 Gallop</button>
          <button id="btn-D" onclick="sendCmd('D')">💃 Dance</button>
          <button id="btn-SW" onclick="sendCmd('SW')">🐾 Happy Wag</button>
          <button id="btn-DIG" onclick="sendCmd('DIG')">🕳️ Dig Paws</button>
          <button id="btn-JU" onclick="sendCmd('JU')">🦘 Hop</button>
          <button id="btn-ST" onclick="sendCmd('ST')">🧘 Stretch</button>
          <button id="btn-WK" onclick="sendCmd('WK')">💦 Wet Shake</button>
          <button id="btn-SP" onclick="sendCmd('SP')">🌀 Spin 360°</button>
          <button id="btn-SH" onclick="sendCmd('SH')">😳 Shy</button>
          <button id="btn-CUR" onclick="sendCmd('CUR')">🧐 Curious Tilt</button>
          <button id="btn-TRK" class="ai-btn" onclick="sendCmd('TRK')">🌟 Combo Trick</button>
          <button id="btn-IDL" onclick="sendCmd('IDL')">💓 Idle Breathe</button>
          <button id="btn-STR" onclick="sendCmd('STR')">⚡ Startle</button>
          <button id="btn-Z" onclick="sendCmd('Z')">😴 Sleep</button>
          <button id="btn-T" onclick="sendCmd('T')">🔧 Test 0-180°</button>
        </div>
      </div>
    </div>

    <!-- Pin Assignment & Leg Setup Wizard -->
    <div class="card">
      <div class="topbar" style="margin-bottom:10px;">
        <h2 class="section-title" style="margin:0;">Leg Pin Assignment Setup (Change Front-Left / Front-Right / Back-Left / Back-Right)</h2>
        <div class="row">
          <button onclick="sendCmd('PING:13')">Wiggle Pin 13</button>
          <button onclick="sendCmd('PING:12')">Wiggle Pin 12</button>
          <button onclick="sendCmd('PING:11')">Wiggle Pin 11</button>
          <button onclick="sendCmd('PING:9')">Wiggle Pin 9</button>
        </div>
      </div>
      <div class="row" style="gap:12px;">
        <label style="font-size:0.85rem;">Front-Left (FL):
          <select id="pinFL"><option value="13" selected>Pin 13</option><option value="12">Pin 12</option><option value="11">Pin 11</option><option value="9">Pin 9</option></select>
        </label>
        <label style="font-size:0.85rem;">Front-Right (FR):
          <select id="pinFR"><option value="13">Pin 13</option><option value="12" selected>Pin 12</option><option value="11">Pin 11</option><option value="9">Pin 9</option></select>
        </label>
        <label style="font-size:0.85rem;">Back-Left (BL):
          <select id="pinBL"><option value="13">Pin 13</option><option value="12">Pin 12</option><option value="11" selected>Pin 11</option><option value="9">Pin 9</option></select>
        </label>
        <label style="font-size:0.85rem;">Back-Right (BR):
          <select id="pinBR"><option value="13">Pin 13</option><option value="12">Pin 12</option><option value="11">Pin 11</option><option value="9" selected>Pin 9</option></select>
        </label>
        <button class="primary" onclick="savePinMap()">💾 Save Pin Map to EEPROM</button>
      </div>
    </div>

    <!-- Pro Kinematics, Trim & Direction Calibration -->
    <div class="card">
      <div class="topbar" style="margin-bottom:10px;">
        <h2 class="section-title" style="margin:0;">Pro SG90 0°–180° Calibration (Saved to EEPROM)</h2>
        <div class="row">
          <label style="font-size:0.84rem;">Speed <input id="spdSlider" type="range" min="2" max="16" value="8" style="width:95px;" onchange="sendCmd('SPEED:'+this.value)" /></label>
          <label style="font-size:0.84rem;">Stride <input id="ampSlider" type="range" min="15" max="85" value="50" style="width:95px;" onchange="sendCmd('AMP:'+this.value)" /></label>
          <button onclick="resetPoseSliders()">Center All (90°)</button>
        </div>
      </div>
      <div class="calib-grid">
        <div class="leg-box">
          <div class="topbar"><b>Leg 0: Front-Left (Pin 13)</b><button onclick="flipDir(0)">Flip Dir (<span id="dir0">+1</span>)</button></div>
          <label style="font-size:0.8rem;color:var(--muted);">Full 180° Offset: <span id="poseVal0">0</span>°</label>
          <input id="pose0" type="range" min="-90" max="90" value="0" oninput="sendPose()" />
          <label style="font-size:0.8rem;color:var(--muted);">Center Trim: <span id="trimVal0">0</span>°</label>
          <input id="trim0" type="range" min="-30" max="30" value="0" onchange="setTrim(0, this.value)" />
        </div>
        <div class="leg-box">
          <div class="topbar"><b>Leg 1: Front-Right (Pin 12)</b><button onclick="flipDir(1)">Flip Dir (<span id="dir1">-1</span>)</button></div>
          <label style="font-size:0.8rem;color:var(--muted);">Full 180° Offset: <span id="poseVal1">0</span>°</label>
          <input id="pose1" type="range" min="-90" max="90" value="0" oninput="sendPose()" />
          <label style="font-size:0.8rem;color:var(--muted);">Center Trim: <span id="trimVal1">0</span>°</label>
          <input id="trim1" type="range" min="-30" max="30" value="0" onchange="setTrim(1, this.value)" />
        </div>
        <div class="leg-box">
          <div class="topbar"><b>Leg 2: Back-Left (Pin 11)</b><button onclick="flipDir(2)">Flip Dir (<span id="dir2">+1</span>)</button></div>
          <label style="font-size:0.8rem;color:var(--muted);">Full 180° Offset: <span id="poseVal2">0</span>°</label>
          <input id="pose2" type="range" min="-90" max="90" value="0" oninput="sendPose()" />
          <label style="font-size:0.8rem;color:var(--muted);">Center Trim: <span id="trimVal2">0</span>°</label>
          <input id="trim2" type="range" min="-30" max="30" value="0" onchange="setTrim(2, this.value)" />
        </div>
        <div class="leg-box">
          <div class="topbar"><b>Leg 3: Back-Right (Pin 9)</b><button onclick="flipDir(3)">Flip Dir (<span id="dir3">-1</span>)</button></div>
          <label style="font-size:0.8rem;color:var(--muted);">Full 180° Offset: <span id="poseVal3">0</span>°</label>
          <input id="pose3" type="range" min="-90" max="90" value="0" oninput="sendPose()" />
          <label style="font-size:0.8rem;color:var(--muted);">Center Trim: <span id="trimVal3">0</span>°</label>
          <input id="trim3" type="range" min="-30" max="30" value="0" onchange="setTrim(3, this.value)" />
        </div>
      </div>
    </div>

    <!-- Serial Monitor -->
    <div class="card">
      <div class="topbar" style="margin-bottom:8px;">
        <h2 class="section-title" style="margin:0;">Live Arduino Serial Monitor</h2>
        <span style="font-size:0.8rem;color:var(--muted);">If a leg walks backwards, click <b>Flip Dir</b> on that leg!</span>
      </div>
      <div id="logBox" class="logs">Waiting...</div>
    </div>
  </div>

  <script>
    let ttsEnabled = true;
    let currentMood = 'curious';
    let dirs = [1, -1, 1, -1];
    let blinkTimer = 0;
    let visionOn = false;
    let visionStream = null;
    let visionInterval = null;
    let lastFrameData = null;
    let lastVisionTrigger = 0;

    // Cute Vector/EMO-style robotic chirps via Web Audio API
    function playPetChirp(mood = 'happy') {
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        const ctx = new AudioCtx();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.connect(gain);
        gain.connect(ctx.destination);
        const now = ctx.currentTime;
        osc.type = 'sine';
        if (mood === 'excited' || mood === 'happy' || mood === 'love') {
          osc.frequency.setValueAtTime(520, now);
          osc.frequency.exponentialRampToValueAtTime(980, now + 0.12);
          osc.frequency.exponentialRampToValueAtTime(760, now + 0.22);
        } else if (mood === 'sleepy' || mood === 'sad') {
          osc.frequency.setValueAtTime(420, now);
          osc.frequency.exponentialRampToValueAtTime(240, now + 0.28);
        } else {
          osc.frequency.setValueAtTime(440, now);
          osc.frequency.exponentialRampToValueAtTime(660, now + 0.14);
        }
        gain.gain.setValueAtTime(0.08, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.30);
        osc.start(now);
        osc.stop(now + 0.31);
      } catch (_) {}
    }

    async function api(path, method = 'GET', body = null) {
      const opts = { method, headers: { 'Content-Type': 'application/json' } };
      if (body) opts.body = JSON.stringify(body);
      const res = await fetch(path, opts);
      return res.json();
    }

    function speak(text) {
      if (!ttsEnabled || !('speechSynthesis' in window)) return;
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.pitch = 1.25;
      u.rate = 1.05;
      window.speechSynthesis.speak(u);
    }

    function toggleTTS() {
      ttsEnabled = !ttsEnabled;
      document.getElementById('ttsBtn').textContent = `🔊 TTS: ${ttsEnabled ? 'ON' : 'OFF'}`;
    }

    function addChat(who, text) {
      const box = document.getElementById('chatLog');
      const div = document.createElement('div');
      div.className = who === 'user' ? 'msg-user' : 'msg-pet';
      div.textContent = text;
      box.appendChild(div);
      box.scrollTop = box.scrollHeight;
    }

    async function sendChat(textOverride = null) {
      const inp = document.getElementById('chatInput');
      const text = (textOverride !== null ? textOverride : inp.value).trim();
      if (!text) return;
      if (textOverride === null) inp.value = '';
      addChat('user', text);
      const data = await api('/api/ai/chat', 'POST', { text });
      addChat('pet', `${data.reply} [${data.cmd}]`);
      speak(data.reply);
      refreshStatus();
    }

    function startVoice() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) { alert('Voice recognition requires Chrome or Edge.'); return; }
      const rec = new SR();
      rec.lang = 'en-US';
      document.getElementById('micBtn').textContent = '🔴 Listening...';
      rec.onresult = (e) => {
        const transcript = e.results[0][0].transcript;
        sendChat(transcript);
      };
      rec.onend = () => { document.getElementById('micBtn').textContent = '🎤 Voice'; };
      rec.start();
    }

    async function toggleAutonomousAI() {
      const data = await api('/api/ai/autonomous', 'POST', {});
      updateUI(data);
    }

    async function petHead() {
      const data = await api('/api/ai/pet', 'POST', {});
      playPetChirp('love');
      addChat('pet', data.reply);
      speak(data.reply);
      updateUI(data);
    }

    async function giveTreat() {
      const data = await api('/api/ai/treat', 'POST', {});
      playPetChirp('excited');
      addChat('pet', data.reply);
      speak(data.reply);
      updateUI(data);
    }

    async function playBall() {
      const data = await api('/api/ai/play', 'POST', {});
      playPetChirp('happy');
      addChat('pet', data.reply);
      speak(data.reply);
      updateUI(data);
    }

    async function toggleVision() {
      const btn = document.getElementById('visionBtn');
      const video = document.getElementById('camPreview');
      if (visionOn) {
        visionOn = false;
        clearInterval(visionInterval);
        if (visionStream) visionStream.getTracks().forEach(t => t.stop());
        video.style.display = 'none';
        btn.textContent = '👁️ Vision: OFF';
        return;
      }
      try {
        visionStream = await navigator.mediaDevices.getUserMedia({ video: { width: 160, height: 120 } });
        video.srcObject = visionStream;
        video.style.display = 'block';
        visionOn = true;
        btn.textContent = '👁️ Vision: ON';
        const c = document.createElement('canvas');
        c.width = 64; c.height = 48;
        const g = c.getContext('2d');
        visionInterval = setInterval(async () => {
          if (!visionOn || video.readyState < 2) return;
          g.drawImage(video, 0, 0, 64, 48);
          const frame = g.getImageData(0, 0, 64, 48).data;
          if (lastFrameData) {
            let diff = 0;
            for (let i = 0; i < frame.length; i += 16) {
              diff += Math.abs(frame[i] - lastFrameData[i]);
            }
            if (diff > 6500 && Date.now() - lastVisionTrigger > 6500) {
              lastVisionTrigger = Date.now();
              const data = await api('/api/ai/vision', 'POST', {});
              playPetChirp('excited');
              addChat('pet', data.reply);
              speak(data.reply);
              updateUI(data);
            }
          }
          lastFrameData = new Uint8ClampedArray(frame);
        }, 450);
      } catch (err) {
        alert('Webcam permission needed for Pet Vision: ' + err.message);
      }
    }

    async function sendCmd(cmd) {
      document.querySelectorAll('.active').forEach(b => b.classList.remove('active'));
      const btn = document.getElementById('btn-' + cmd);
      if (btn) btn.classList.add('active');
      const data = await api('/api/cmd', 'POST', { cmd });
      updateUI(data);
    }

    function sendPose() {
      const vals = [0, 1, 2, 3].map(i => {
        const v = document.getElementById('pose' + i).value;
        document.getElementById('poseVal' + i).textContent = v;
        return v;
      });
      api('/api/cmd', 'POST', { cmd: 'POSE:' + vals.join(',') });
    }

    function resetPoseSliders() {
      [0, 1, 2, 3].forEach(i => {
        document.getElementById('pose' + i).value = 0;
        document.getElementById('poseVal' + i).textContent = '0';
      });
      sendCmd('S');
    }

    function setTrim(idx, val) {
      document.getElementById('trimVal' + idx).textContent = val;
      sendCmd(`TRIM:${idx},${val}`);
    }

    function flipDir(idx) {
      dirs[idx] = dirs[idx] * -1;
      document.getElementById('dir' + idx).textContent = dirs[idx] > 0 ? '+1' : '-1';
      sendCmd(`DIR:${idx},${dirs[idx]}`);
    }

    function savePinMap() {
      const fl = document.getElementById('pinFL').value;
      const fr = document.getElementById('pinFR').value;
      const bl = document.getElementById('pinBL').value;
      const br = document.getElementById('pinBR').value;
      const unique = new Set([fl, fr, bl, br]);
      if (unique.size !== 4) {
        alert('Each leg role (FL, FR, BL, BR) must use a different pin!');
        return;
      }
      sendCmd(`PINMAP:${fl},${fr},${bl},${br}`);
    }

    async function connectPort() {
      const port = document.getElementById('portSelect').value;
      const data = await api('/api/connect', 'POST', { port });
      updateUI(data);
    }

    async function disconnectPort() {
      const data = await api('/api/disconnect', 'POST', {});
      updateUI(data);
    }

    async function refreshStatus() {
      const data = await api('/api/status');
      const sel = document.getElementById('portSelect');
      const prev = sel.value;
      sel.innerHTML = '';
      data.ports.forEach(p => {
        const opt = document.createElement('option');
        opt.value = p.device;
        opt.textContent = `${p.device} — ${p.description}`;
        if (p.device === data.connected_port || p.device === prev || p.device === 'COM12') opt.selected = true;
        sel.appendChild(opt);
      });
      updateUI(data);
    }

    function updateUI(data) {
      const badge = document.getElementById('statusBadge');
      if (data.connected) {
        badge.textContent = `Connected: ${data.connected_port}`;
        badge.className = 'badge ok';
      } else {
        badge.textContent = 'Disconnected';
        badge.className = 'badge err';
      }
      document.getElementById('errorBox').textContent = data.last_error
        ? `Note: ${data.last_error} (Close Arduino IDE Serial Monitor if busy)` : '';

      if (data.pet) {
        const p = data.pet;
        currentMood = p.mood || 'curious';
        document.getElementById('thoughtBox').textContent = p.last_thought || '';
        document.getElementById('bondBadge').textContent = `Bond Lv.${p.level || 1} (${p.bond_xp || 0} XP) • ${p.treats || 0} Treats`;
        document.getElementById('stHap').textContent = p.happiness + '%';
        document.getElementById('barHap').style.width = p.happiness + '%';
        document.getElementById('stEng').textContent = p.energy + '%';
        document.getElementById('barEng').style.width = p.energy + '%';
        document.getElementById('stCur').textContent = p.curiosity + '%';
        document.getElementById('barCur').style.width = p.curiosity + '%';
        document.getElementById('stAff').textContent = p.affection + '%';
        document.getElementById('barAff').style.width = p.affection + '%';
        document.getElementById('autoAiBtn').textContent = `🧠 Auto AI: ${p.autonomous_ai ? 'ON' : 'OFF'}`;
        if (p.cfg) {
          const c = p.cfg;
          if (c.dir && c.dir.length === 4) {
            dirs = c.dir.slice();
            for (let i = 0; i < 4; i++) {
              document.getElementById('dir' + i).textContent = dirs[i] > 0 ? '+1' : '-1';
            }
          }
          if (c.trim && c.trim.length === 4) {
            for (let i = 0; i < 4; i++) {
              const sl = document.getElementById('trim' + i);
              if (document.activeElement !== sl) {
                sl.value = c.trim[i];
                document.getElementById('trimVal' + i).textContent = c.trim[i];
              }
            }
          }
          if (c.pins && c.pins.length === 4) {
            ['pinFL', 'pinFR', 'pinBL', 'pinBR'].forEach((id, i) => {
              const el = document.getElementById(id);
              if (document.activeElement !== el) el.value = String(c.pins[i]);
            });
          }
        }
      }

      if (data.logs && data.logs.length) {
        const box = document.getElementById('logBox');
        box.textContent = data.logs.join('\n');
        box.scrollTop = box.scrollHeight;
      }
    }

    // Animated Expressive Pet Eyes on Canvas
    const canvas = document.getElementById('petFace');
    const ctx = canvas.getContext('2d');
    function drawFace(t) {
      ctx.clearRect(0, 0, 340, 150);
      blinkTimer = (t % 4200);
      const blinking = blinkTimer > 4020;
      const lookX = Math.sin(t / 1300) * 6;
      const lookY = Math.cos(t / 1700) * 3;
      const color = currentMood === 'excited' ? '#38bdf8'
                  : currentMood === 'love'    ? '#fb7185'
                  : currentMood === 'happy'   ? '#4ade80'
                  : currentMood === 'sleepy'  ? '#a78bfa'
                  : currentMood === 'sad'     ? '#64748b'
                  : currentMood === 'shy'     ? '#f472b6' : '#60a5fa';

      [105, 235].forEach((cx) => {
        ctx.save();
        ctx.fillStyle = color;
        ctx.shadowColor = color;
        ctx.shadowBlur = 18;

        if (blinking || currentMood === 'sleepy') {
          ctx.beginPath();
          ctx.roundRect(cx - 32, 68, 64, 10, 5);
          ctx.fill();
        } else if (currentMood === 'love') {
          ctx.font = 'bold 54px system-ui';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText('♥', cx, 75);
        } else if (currentMood === 'happy' || currentMood === 'playful') {
          ctx.lineWidth = 10;
          ctx.strokeStyle = color;
          ctx.lineCap = 'round';
          ctx.beginPath();
          ctx.arc(cx, 82, 26, Math.PI * 1.15, Math.PI * 1.85);
          ctx.stroke();
        } else {
          ctx.beginPath();
          ctx.roundRect(cx - 30 + lookX, 42 + lookY, 60, 66, 22);
          ctx.fill();
          ctx.fillStyle = '#ffffff';
          ctx.shadowBlur = 0;
          ctx.beginPath();
          ctx.arc(cx - 10 + lookX, 58 + lookY, 7, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.restore();
      });
      requestAnimationFrame(drawFace);
    }
    requestAnimationFrame(drawFace);

    document.addEventListener('keydown', (e) => {
      if (document.activeElement.tagName === 'INPUT') return;
      if (e.repeat) return;
      const k = e.key.toLowerCase();
      if (k === 'w' || e.key === 'ArrowUp') sendCmd('F');
      else if (k === 's' || e.key === 'ArrowDown') sendCmd('B');
      else if (k === 'a' || e.key === 'ArrowLeft') sendCmd('L');
      else if (k === 'd' || e.key === 'ArrowRight') sendCmd('R');
      else if (e.code === 'Space') { e.preventDefault(); sendCmd('S'); }
    });

    refreshStatus();
    setInterval(async () => {
      try { updateUI(await api('/api/status')); } catch (_) {}
    }, 1200);
  </script>
</body>
</html>
"""


def get_status_payload(extra: Optional[dict] = None) -> dict:
    with serial_lock:
        is_conn = ser is not None and ser.is_open
        c_port = connected_port
    with ai_lock:
        pet_copy = dict(pet_state)
    payload = {
        "connected": is_conn,
        "connected_port": c_port,
        "ports": list_serial_ports(),
        "last_error": last_error,
        "logs": list(logs),
        "pet": pet_copy,
    }
    if extra:
        payload.update(extra)
    return payload


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, code: int, data: dict) -> None:
        raw = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/api/status":
            self._send_json(200, get_status_payload())
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        body = self._read_json()

        if path == "/api/connect":
            port = str(body.get("port", DEFAULT_PORT))
            ok, msg = connect_serial(port)
            self._send_json(200 if ok else 400, get_status_payload({"ok": ok, "message": msg}))
        elif path == "/api/disconnect":
            disconnect_serial()
            self._send_json(200, get_status_payload({"ok": True}))
        elif path == "/api/cmd":
            cmd = str(body.get("cmd", ""))
            ok, msg = send_command(cmd)
            self._send_json(200 if ok else 400, get_status_payload({"ok": ok, "message": msg}))
        elif path == "/api/ai/chat":
            text = str(body.get("text", "")).strip()
            res = process_ai_chat(text)
            self._send_json(200, get_status_payload(res))
        elif path == "/api/ai/autonomous":
            with ai_lock:
                pet_state["autonomous_ai"] = not pet_state["autonomous_ai"]
                state = pet_state["autonomous_ai"]
                pet_state["last_thought"] = "Autonomous AI life ON!" if state else "Autonomous AI paused."
            if not state:
                send_command("S")
            self._send_json(200, get_status_payload({"ok": True}))
        elif path == "/api/ai/pet":
            with ai_lock:
                pet_state["mood"] = "love"
                pet_state["happiness"] = min(100, pet_state["happiness"] + 10)
                pet_state["affection"] = min(100, pet_state["affection"] + 10)
                pet_state["last_thought"] = "Yay! Head pats! *happy wag*"
                add_bond_xp(10)
            send_command("SW")
            self._send_json(200, get_status_payload({"reply": "Yay! I love head pats!"}))
        elif path == "/api/ai/treat":
            with ai_lock:
                pet_state["mood"] = "excited"
                pet_state["happiness"] = min(100, pet_state["happiness"] + 12)
                pet_state["energy"] = min(100, pet_state["energy"] + 15)
                pet_state["treats"] += 1
                pet_state["last_thought"] = "Yum!! Best treat ever! *begs & dances*"
                add_bond_xp(15)
            send_command("BEG")
            self._send_json(200, get_status_payload({"reply": "Yum!! Thank you for the treat!"}))
        elif path == "/api/ai/play":
            with ai_lock:
                pet_state["mood"] = "playful"
                pet_state["happiness"] = min(100, pet_state["happiness"] + 10)
                pet_state["energy"] = max(10, pet_state["energy"] - 5)
                pet_state["last_thought"] = "Play time!! *play bow*"
                add_bond_xp(12)
            send_command("BOW")
            self._send_json(200, get_status_payload({"reply": "Woof! Let's play!"}))
        elif path == "/api/ai/vision":
            with ai_lock:
                pet_state["mood"] = "excited"
                pet_state["curiosity"] = min(100, pet_state["curiosity"] + 8)
                pet_state["last_thought"] = "Ooh! I see you moving! *waves*"
                add_bond_xp(5)
            send_command("H")
            self._send_json(200, get_status_payload({"reply": "Hey! I see you!"}))
        else:
            self._send_json(404, {"error": "Not found"})


def get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main() -> None:
    load_memory()
    ports = [p["device"] for p in list_serial_ports()]
    target = DEFAULT_PORT if DEFAULT_PORT in ports else (ports[0] if ports else "")
    if target:
        connect_serial(target)
    else:
        log_msg("No serial ports found on startup.")

    threading.Thread(target=serial_reader_loop, daemon=True).start()
    threading.Thread(target=autonomous_ai_loop, daemon=True).start()

    server = ThreadingHTTPServer((HOST, PORT), Handler)
    lan_ip = get_lan_ip()
    print(f"Sparky Pro Living AI Studio running:")
    print(f"  Local: http://localhost:{PORT}")
    print(f"  Phone: http://{lan_ip}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        disconnect_serial()
        server.server_close()


if __name__ == "__main__":
    main()
