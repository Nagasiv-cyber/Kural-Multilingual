from pathlib import Path
import csv
import math
import time

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "phrase_data_v23.csv"

FIELDS = [
    "label", "trial", "flex", "pot",
    "ax", "ay", "az", "gx", "gy", "gz"
]
FEATURES = ["flex", "pot", "ax", "ay", "az"]

GESTURES = [
    ("INTRO", "FLEX", "LEFT", "Point toward yourself: FLEX bent, POT low, wrist left"),
    ("HUNGRY", "FLEX", "UP", "FLEX bent, POT low, wrist up"),
    ("NEED_REST", "FLEX", "DOWN", "FLEX bent, POT low, wrist down"),
    ("COME_HERE", "FLEX", "RIGHT", "FLEX bent, POT low, wrist right"),
    ("FEEL_GOOD", "FLEX", "CENTER", "FLEX bent, POT low, wrist neutral"),
    ("FEEL_UNWELL", "POT", "LEFT", "FLEX straight, POT high, wrist left"),
    ("YES", "POT", "UP", "FLEX straight, POT high, wrist up"),
    ("NO", "POT", "DOWN", "FLEX straight, POT high, wrist down"),
    ("ASK_NAME", "POT", "RIGHT", "FLEX straight, POT high, wrist right"),
    ("ASK_FROM", "POT", "CENTER", "FLEX straight, POT high, wrist neutral"),
]

LABELS = ["REST"] + [g[0] for g in GESTURES]
HOW = {
    "REST": "FLEX straight, POT low, wrist neutral",
    **{g[0]: g[3] for g in GESTURES}
}
KIND = {"REST": "REST", **{g[0]: g[1] for g in GESTURES}}

# Original English phrase set is retained for compatibility with the
# existing training/model workflow.
PHRASES = {
    "INTRO": "Hello, my name is {name}.",
    "HUNGRY": "I'm hungry. I need something to eat.",
    "NEED_REST": "I need some rest.",
    "COME_HERE": "Please come here.",
    "FEEL_GOOD": "I'm feeling good.",
    "FEEL_UNWELL": "I'm not feeling well.",
    "YES": "Yes, please.",
    "NO": "No, thank you.",
    "ASK_NAME": "What is your name?",
    "ASK_FROM": "Where are you from?",
}

# Multilingual output phrases. The ESP32/ML gesture labels remain unchanged.
# The user's name is written in the target script for better pronunciation.
LOCALIZED_PHRASES = {
    "TAMIL": {
        "INTRO": "வணக்கம், நான் விசாகன்.",
        "HUNGRY": "எனக்குப் பசிக்கிறது. சாப்பிட ஏதாவது வேண்டும்.",
        "NEED_REST": "எனக்கு ஓய்வு தேவை.",
        "COME_HERE": "தயவுசெய்து இங்கே வாருங்கள்.",
        "FEEL_GOOD": "நான் நன்றாக உணர்கிறேன்.",
        "FEEL_UNWELL": "எனக்கு உடல்நிலை சரியில்லை.",
        "YES": "ஆம், தயவுசெய்து.",
        "NO": "வேண்டாம், நன்றி.",
        "ASK_NAME": "உங்கள் பெயர் என்ன?",
        "ASK_FROM": "நீங்கள் எங்கிருந்து வருகிறீர்கள்?",
    },
    "HINDI": {
        "INTRO": "नमस्ते, मैं विसागन हूँ।",
        "HUNGRY": "मुझे भूख लगी है। मुझे खाने के लिए कुछ चाहिए।",
        "NEED_REST": "मुझे आराम चाहिए।",
        "COME_HERE": "कृपया यहाँ आइए।",
        "FEEL_GOOD": "मैं अच्छा महसूस कर रहा हूँ।",
        "FEEL_UNWELL": "मेरी तबीयत ठीक नहीं है।",
        "YES": "हाँ, कृपया।",
        "NO": "नहीं, धन्यवाद।",
        "ASK_NAME": "आपका नाम क्या है?",
        "ASK_FROM": "आप कहाँ से हैं?",
    },
    "ENGLISH": PHRASES,
    "TELUGU": {
        "INTRO": "హలో, నేను విశాగన్.",
        "HUNGRY": "నాకు ఆకలిగా ఉంది. తినడానికి ఏదైనా కావాలి.",
        "NEED_REST": "నాకు విశ్రాంతి కావాలి.",
        "COME_HERE": "దయచేసి ఇక్కడికి రండి.",
        "FEEL_GOOD": "నేను బాగున్నాను.",
        "FEEL_UNWELL": "నా ఆరోగ్యం బాగాలేదు.",
        "YES": "అవును, దయచేసి.",
        "NO": "వద్దు, ధన్యవాదాలు.",
        "ASK_NAME": "మీ పేరు ఏమిటి?",
        "ASK_FROM": "మీరు ఎక్కడి నుండి వచ్చారు?",
    },
}

def parse(line):
    parts = line.strip().split(",")
    if len(parts) != 9 or parts[-1] != "OK":
        return None
    try:
        vals = [float(x) for x in parts[:-1]]
    except ValueError:
        return None
    if not all(math.isfinite(x) for x in vals):
        return None
    if not (0 < vals[0] < 4095 and 0 <= vals[1] <= 4095):
        return None
    return dict(zip(FIELDS[2:], vals))

def read_csv():
    if not DATA.exists():
        return []
    with DATA.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def append(label, trial, readings):
    new = not DATA.exists()
    with DATA.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            writer.writeheader()
        for reading in readings:
            writer.writerow({"label": label, "trial": trial, **reading})

def serial_open(port):
    import serial
    return serial.Serial(port, 115200, timeout=0.3)

def collect_samples(ser, count=25, timeout=8):
    ser.reset_input_buffer()
    end = time.monotonic() + timeout
    out = []
    while len(out) < count and time.monotonic() < end:
        row = parse(ser.readline().decode("utf-8", errors="replace"))
        if row:
            out.append(row)
    return out