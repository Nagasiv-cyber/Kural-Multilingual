"""Queued multilingual Edge TTS speech output for KURAL.

Requires an internet connection:
    py -m pip install edge-tts pygame
"""
from queue import Queue, Full
from threading import Thread
import asyncio
import os
import tempfile
import time

import edge_tts
import pygame


VOICE_BY_LANGUAGE = {
    "TAMIL": "ta-IN-ValluvarNeural",
    "HINDI": "hi-IN-MadhurNeural",
    "ENGLISH": "en-US-GuyNeural",
    "TELUGU": "te-IN-ShrutiNeural",
}


class VoiceWorker:
    """Generate and play speech sequentially on a background worker."""

    def __init__(self):
        self.queue = Queue(maxsize=4)
        self.thread = Thread(target=self._run, daemon=True)
        self.thread.start()

    def say(self, sentence, language="ENGLISH"):
        language = str(language).upper()
        if language not in VOICE_BY_LANGUAGE:
            language = "ENGLISH"
        try:
            self.queue.put_nowait((str(sentence), language))
        except Full:
            print("Speech queue full; skipped duplicate gesture.")

    async def _generate(self, sentence, voice_name, filename):
        communicate = edge_tts.Communicate(
            text=sentence,
            voice=voice_name,
            rate="+0%"
        )
        await communicate.save(filename)

    def _run(self):
        pygame.mixer.init()
        try:
            while True:
                item = self.queue.get()
                try:
                    if item is None:
                        return

                    sentence, language = item
                    voice_name = VOICE_BY_LANGUAGE[language]
                    filename = None

                    try:
                        with tempfile.NamedTemporaryFile(
                            suffix=".mp3", delete=False
                        ) as temp:
                            filename = temp.name

                        print(
                            f"\nKURAL SPEAKING [{language}]: {sentence}",
                            flush=True
                        )

                        asyncio.run(
                            self._generate(sentence, voice_name, filename)
                        )

                        pygame.mixer.music.load(filename)
                        pygame.mixer.music.play()

                        while pygame.mixer.music.get_busy():
                            time.sleep(0.05)

                    except Exception as exc:
                        print(f"Speech error ({language}): {exc}", flush=True)

                    finally:
                        try:
                            pygame.mixer.music.stop()
                            pygame.mixer.music.unload()
                        except Exception:
                            pass

                        if filename and os.path.exists(filename):
                            try:
                                os.remove(filename)
                            except PermissionError:
                                # Windows can briefly retain the file handle.
                                time.sleep(0.2)
                                try:
                                    os.remove(filename)
                                except OSError:
                                    pass

                finally:
                    self.queue.task_done()
        finally:
            try:
                pygame.mixer.quit()
            except Exception:
                pass

    def stop(self):
        self.queue.put(None)
        self.thread.join(timeout=30)