import argparse
import time
import collections
import math

import pandas as pd
import joblib

from common import *
from speech_windows import VoiceWorker
from sos_notifier import send_sos_background, validate_topic


def wrist_pitch_degrees(row):
    """Estimate pitch from accelerometer axes (degrees).

    The axis/sign depends on how the MPU6050 is mounted. Calibrate thresholds
    with the actual glove before treating the four ranges as final.
    """
    ax = row["ax"]
    ay = row["ay"]
    az = row["az"]
    return math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az)))


def language_from_pitch(pitch):
    """Four wrist-angle zones: Tamil, Hindi, English, Telugu."""
    if pitch < -20.0:
        return "TAMIL"
    if pitch <= 0.0:
        return "HINDI"
    if pitch <= 20.0:
        return "ENGLISH"
    return "TELUGU"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default="COM7")
    parser.add_argument("--name", default="Visagan")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--confidence", type=float, default=0.50)
    parser.add_argument("--ntfy-topic", default="", help="Optional private-ish ntfy topic for real alerts")
    parser.add_argument("--meet-link", default="", help="Optional pre-created Google Meet URL")
    args = parser.parse_args()

    if args.ntfy_topic:
        validate_topic(args.ntfy_topic)
    if args.meet_link and not args.meet_link.startswith("https://meet.google.com/"):
        parser.error("--meet-link must begin with https://meet.google.com/")

    # Load the existing v2.3 gesture model; no retraining or model changes.
    payload = joblib.load(ROOT / "phrase_model_v23.joblib")
    if payload.get("version") != "2.3":
        raise SystemExit("Wrong model version")

    model = payload["model"]
    features = payload["features"]

    speaker = VoiceWorker()
    window = collections.deque(maxlen=3)

    armed = True
    rest_count = 0
    last_said = 0
    last_debug = 0
    last_warning = 0
    last_sos = -1e9
    last_language = None

    print("\nKURAL / FlexVoice 2.4 multilingual live mode started!")
    print("Languages: Tamil / Hindi / English / Telugu")
    print("Angle zones: below -20 Tamil | -20..0 Hindi | 0..20 English | above 20 Telugu")
    print("Gesture recognition still uses the existing trained v2.3 model.")
    print("Return both sensors to REST between phrases.")
    print("Press Ctrl+C to stop.\n")

    try:
        with serial_open(args.port) as ser:
            time.sleep(1.5)
            ser.reset_input_buffer()

            while True:
                raw = ser.readline().decode("utf-8", errors="replace")

                # SOS is an independent serial event, not a 9-field ML row.
                if raw.strip() in ("SOS,TRIPLE_CLICK", "SOS,TRIPLE_TAP"):
                    now = time.monotonic()
                    if now - last_sos >= 15.0:
                        last_sos = now
                        if args.ntfy_topic:
                            print("\nSOS DETECTED: sending caregiver notification...\n", flush=True)
                            speaker.say("SOS request detected. Sending alert.", "ENGLISH")
                            send_sos_background(args.ntfy_topic, args.meet_link)
                        else:
                            print("\nSOS DETECTED: LOCAL TEST ONLY; no alert sent.\n", flush=True)
                            speaker.say("SOS test triggered.", "ENGLISH")
                    continue

                row = parse(raw)
                if row is None:
                    continue

                flex = row["flex"]
                pot = row["pot"]
                now = time.monotonic()

                # Estimate wrist angle from the MPU accelerometer fields.
                pitch = wrist_pitch_degrees(row)
                language = language_from_pitch(pitch)

                if language != last_language:
                    print(
                        f"\nLANGUAGE: {language} | wrist pitch: {pitch:.1f} degrees",
                        flush=True
                    )
                    last_language = language

                # Reject invalid potentiometer readings.
                if pot == 0:
                    window.clear()
                    rest_count = 0
                    if args.debug and now - last_warning >= 1.0:
                        print("WARNING: POT=0 - check GPIO34 wiring", flush=True)
                        last_warning = now
                    continue

                # Detect REST and unlock next gesture.
                if flex <= 235 and pot <= 1400:
                    rest_count += 1
                    window.clear()

                    if rest_count >= 3:
                        if not armed:
                            print("\nREADY: Next gesture enabled\n", flush=True)
                        armed = True

                    if args.debug and now - last_debug >= 0.5:
                        print(
                            f"REST | FLEX={flex:.0f} POT={pot:.0f} "
                            f"PITCH={pitch:.1f} LANGUAGE={language} ARMED={armed}",
                            flush=True
                        )
                        last_debug = now
                    continue

                rest_count = 0

                # Determine activated sensor.
                if flex >= 245 and pot <= 1400:
                    kind = "FLEX"
                elif flex <= 235 and pot >= 2400:
                    kind = "POT"
                else:
                    window.clear()
                    if args.debug and now - last_debug >= 0.5:
                        print(
                            f"WAIT | FLEX={flex:.0f} POT={pot:.0f} "
                            "Outside gesture ranges",
                            flush=True
                        )
                        last_debug = now
                    continue

                # Match existing model feature names and order.
                X = pd.DataFrame(
                    [[row[k] for k in features]],
                    columns=features
                )

                probabilities = model.predict_proba(X)[0]
                index = int(probabilities.argmax())
                label = model.classes_[index]
                confidence = float(probabilities[index])
                correct_kind = KIND.get(label) == kind
                accepted = correct_kind and confidence >= args.confidence

                if args.debug and now - last_debug >= 0.5:
                    print(
                        f"PRED={label:13} CONF={confidence:.0%} "
                        f"FLEX={flex:.0f} POT={pot:.0f} "
                        f"PITCH={pitch:.1f} LANG={language} "
                        f"EXPECTED={kind} ARMED={armed} ACCEPTED={accepted}",
                        flush=True
                    )
                    last_debug = now

                if not armed:
                    window.clear()
                    continue

                if not accepted:
                    window.clear()
                    continue

                window.append(label)

                if (
                    len(window) == 3
                    and window.count(label) >= 2
                    and now - last_said > 1.2
                ):
                    # Use translated phrase for the predicted gesture label.
                    phrase_template = LOCALIZED_PHRASES[language][label]
                    phrase = phrase_template.format(name=args.name)

                    print(
                        f"\nGESTURE: {label} | LANGUAGE: {language}\n"
                        f"SPEAK: {phrase}\n",
                        flush=True
                    )

                    speaker.say(phrase, language)

                    # Lock until REST is detected.
                    armed = False
                    last_said = now
                    window.clear()

    except KeyboardInterrupt:
        print("\nKURAL stopped.")

    finally:
        speaker.stop()


if __name__ == "__main__":
    main()