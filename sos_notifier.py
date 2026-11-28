"""Optional ntfy alert sender for the FlexVoice triple-tap SOS demo.

No notification is sent unless the operator explicitly supplies a topic.
Use a long, unguessable topic and avoid including personal or medical data.
"""
import re
import urllib.error
import urllib.request
from threading import Thread


def validate_topic(topic: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", topic):
        raise ValueError("ntfy topic must be 16-128 letters, digits, _ or -")
    return topic


def send_sos(topic: str, meet_link: str = "") -> None:
    body = (
        "FlexVoice detected a deliberate SOS request. "
        "Please check on the wearer. This is a prototype alert, not a verified emergency."
    )
    if meet_link:
        body += "\nJoin the pre-created meeting: " + meet_link
    request = urllib.request.Request(
        url="https://ntfy.sh/" + validate_topic(topic),
        data=body.encode("utf-8"),
        headers={
            "Title": "FlexVoice SOS - Assistance requested",
            "Priority": "5",
            "Tags": "warning",
            "Content-Type": "text/plain; charset=utf-8",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            print(f"SOS HTTP request accepted by ntfy (status {response.status}); phone delivery not verified.", flush=True)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"SOS NOTIFICATION FAILED: {exc}", flush=True)


def send_sos_background(topic: str, meet_link: str = "") -> None:
    Thread(target=send_sos, args=(topic, meet_link), daemon=True).start()