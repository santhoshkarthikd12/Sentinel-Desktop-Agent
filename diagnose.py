"""
diagnose.py
-----------
Standalone SENTINEL voice diagnostic. Run this directly:

    python diagnose.py

It tests microphone input and TTS output in isolation and prints
the REAL error for each, instead of silently logging it like the
main app does.
"""

import sys


def section(title):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


# ----------------------------------------------------------------------
# 1. Check PyAudio is actually installed (most common Windows failure)
# ----------------------------------------------------------------------
section("1. Checking PyAudio")
try:
    import pyaudio
    p = pyaudio.PyAudio()
    print("PASS: PyAudio is installed and working.")
    print(f"  Found {p.get_device_count()} audio device(s):")
    for i in range(p.get_device_count()):
        info = p.get_device_info_by_index(i)
        if info.get("maxInputChannels", 0) > 0:
            print(f"    [{i}] {info['name']}  (input channels: {info['maxInputChannels']})")
    p.terminate()
except Exception as exc:
    print("FAIL: PyAudio is broken or not installed.")
    print(f"  Error: {exc}")
    print("  FIX: pip uninstall pyaudio -y")
    print("       pip install pipwin")
    print("       pipwin install pyaudio")
    print("  (pip install pyaudio alone frequently fails on Windows — pipwin")
    print("   installs a prebuilt wheel instead of compiling from source.)")

# ----------------------------------------------------------------------
# 2. Test actual microphone capture + recognition
# ----------------------------------------------------------------------
section("2. Testing microphone capture (say something when prompted)")
try:
    import speech_recognition as sr
    r = sr.Recognizer()
    with sr.Microphone() as source:
        print("Calibrating for ambient noise... (stay quiet for 1 sec)")
        r.adjust_for_ambient_noise(source, duration=1)
        print("Listening now — say something within 5 seconds...")
        audio = r.listen(source, timeout=5, phrase_time_limit=5)
    print("Captured audio. Sending to Google Speech Recognition...")
    text = r.recognize_google(audio)
    print(f"PASS: Heard you say: \"{text}\"")
except sr.WaitTimeoutError:
    print("FAIL: Timed out — no speech detected. Mic may not be capturing audio at all.")
    print("  FIX: Check Windows Settings > Privacy > Microphone — allow desktop apps access.")
except sr.UnknownValueError:
    print("PARTIAL: Mic captured audio but couldn't understand speech (try again, speak clearly).")
except sr.RequestError as exc:
    print(f"FAIL: Could not reach Google's speech service (internet/firewall issue): {exc}")
except OSError as exc:
    print(f"FAIL: Could not open microphone: {exc}")
    print("  FIX: No default input device found, or it's in use by another app.")
except Exception as exc:
    print(f"FAIL: Unexpected error: {exc}")

# ----------------------------------------------------------------------
# 3. Test pyttsx3 (primary TTS engine)
# ----------------------------------------------------------------------
section("3. Testing pyttsx3 TTS")
pyttsx3_ok = False
try:
    import pyttsx3
    engine = pyttsx3.init()
    voices = engine.getProperty("voices")
    print(f"  Found {len(voices)} voice(s) installed.")
    engine.say("Sentinel voice test successful.")
    engine.runAndWait()
    print("PASS: pyttsx3 spoke (if you heard it, output audio works).")
    pyttsx3_ok = True
except Exception as exc:
    print(f"FAIL: pyttsx3 failed: {exc}")
    print("  FIX: pip install --upgrade pyttsx3 pypiwin32 comtypes")

# ----------------------------------------------------------------------
# 4. Test PowerShell TTS fallback (used only if pyttsx3 fails)
# ----------------------------------------------------------------------
if not pyttsx3_ok:
    section("4. Testing PowerShell TTS fallback")
    try:
        import subprocess
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Speak('Sentinel powershell voice test.');"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0:
            print("PASS: PowerShell TTS ran (if you heard it, this fallback works).")
        else:
            print(f"FAIL: PowerShell TTS returned an error:\n{result.stderr}")
    except Exception as exc:
        print(f"FAIL: Could not run PowerShell TTS: {exc}")
else:
    print("\n(Skipping PowerShell fallback test — pyttsx3 already works.)")

section("Done")
print("Review any FAIL entries above and consult README.md for troubleshooting steps.")