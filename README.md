# Sentinel

Sentinel is a voice-controlled Windows desktop assistant built with Python, CustomTkinter, SpeechRecognition, and Google Gemini. It interprets spoken or typed commands into allowlisted desktop and browser actions while gating sensitive operations behind user confirmation.

## Supported Features

- **First-Time API Key Setup & Settings**: Guided onboarding and Settings modal (`onboarding_dialog.py`) to validate and store your personal Google Gemini API key using Windows Credential Manager (`keyring`), with explicit session-only memory fallback if OS credential storage is unavailable.
- **Voice & Text Command Input**:
  - Toggle microphone listening on/off (`Voice Input` switch and `Start Listening` / `Pause Listening` control).
  - Wake word (`"Sentinel"`) and standby word (`"Sentinel rest"`), plus live volume meter and transcript status.
  - Text command input bar for silent operation or when microphone input is unavailable.
- **Intent Routing & Conversation**: Maps commands to structured JSON intents (`brain.py`, `router.py`) and answers general questions via Gemini.
- **Allowlisted Desktop & Browser Actions**:
  - Launch or close allowlisted applications (`notepad`, `chrome`, `edge`, `explorer`, `calculator`, `paint`, `vscode`, `word`, `excel`, `spotify`, `vlc`, `obs`, `settings`, `control panel`, `discord`, `slack`, `outlook`).
  - Open allowlisted web services (`youtube`, `whatsapp`, `gmail`, `github`, `maps`, `drive`, etc.) and validated `http`/`https` URLs.
  - Web search (`Google`, `Bing`, `DuckDuckGo`) and YouTube search in the user's default browser.
  - Basic desktop controls: system volume, mute, screen brightness, clipboard copy/paste, screenshots (saved under `~/Pictures/SENTINEL Screenshots`), and browser navigation shortcuts.
- **Confirmation Gate for Sensitive Actions**: System power commands (`shutdown`, `restart`, `sleep`, `lock_pc`), `close_app`, and browser data clearing actions require explicit user confirmation (`Confirm` / `Cancel` UI buttons or `"confirm"` / `"cancel"` command) before execution.
- **System Telemetry Sidebar**: Live CPU, RAM, GPU (via `nvidia-smi` if present), storage, battery, network interface status, uptime, and clock.

## System Requirements

- **Python**: 3.10 or newer (tested on Python 3.12)
- **Hardware**: Microphone and speakers/headphones for voice interaction
- **Network**: Internet connection for Google Gemini API and Google Speech Recognition

## Supported Operating Systems

- **Windows 10 / Windows 11** (verified on Windows; `taskkill`, `rundll32`, `pycaw`, `pywin32`, and Windows Credential Manager are Windows-specific).
- macOS and Linux are not currently supported without replacing Windows-specific system skill modules.

## Technology Stack

- **UI**: Python `customtkinter`, `tkinter`, `Pillow`
- **AI Provider**: Google Gemini (`google-genai`)
- **Credential Storage**: `keyring` (Windows Credential Manager)
- **Speech**: `SpeechRecognition` (Google Speech Recognition), `PyAudio`, `pyttsx3` (with PowerShell `System.Speech` fallback)
- **Automation & Monitoring**: `pyautogui`, `pyperclip`, `pycaw`, `screen_brightness_control`, `psutil`

## Installation

1. Clone the repository:

   ```powershell
   git clone <your-repository-url>
   cd SENTINEL
   ```

2. Create and activate a virtual environment:

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

   If `PyAudio` fails to build on Windows, install a prebuilt wheel or ensure the matching Python Windows binary wheel is used.

4. Launch Sentinel:

   ```powershell
   python main.py
   ```

## First-Time Setup

When Sentinel starts without a configured API key, it displays the **Welcome to Sentinel** setup window before opening the main interface:

1. Obtain your own Gemini API key (see below).
2. Paste the key into the masked input field.
3. Click **Validate & Save Key** to verify the key against the Gemini API and save it to Windows Credential Manager.
4. Click **Continue** to enter Sentinel.

To update or delete your key later, click **Settings** in the top toolbar.

## How to Obtain and Configure a Personal API Key

Sentinel does **not** include any developer API key. Each user must supply their own key:

1. Visit Google AI Studio: https://aistudio.google.com/apikey
2. Sign in with your Google account and create an API key.
3. Follow Google's official API key documentation: https://ai.google.dev/gemini-api/docs/api-key

**Account & Billing Responsibility**: You are solely responsible for your Google account, API key security, usage limits, billing charges, and compliance with Google's terms of service. Google Gemini API usage is subject to provider quotas and pricing.

## Using Voice Commands

1. Ensure Windows microphone permissions are enabled (**Settings > Privacy & security > Microphone > Let desktop apps access your microphone**).
2. Click **Start Listening** in the toolbar (or say `"Sentinel"` while in Standby mode).
3. Speak a command when the status indicator shows `LISTENING`.
4. Click **Pause Listening** or say `"Sentinel rest"` to return to standby, or toggle **Voice Input** off to stop the microphone stream completely.

To test microphone and speaker output independently, run:

```powershell
python diagnose.py
```

## Supported Desktop Commands

Examples of supported commands:

- **Applications**: `"Open Notepad"`, `"Open Google Chrome"`, `"Open Calculator"`, `"Open Settings"`
- **Websites & Search**: `"Open YouTube"`, `"Open https://example.com"`, `"Search Google for Python dataclasses"`, `"Play lo-fi beats on YouTube"`
- **Typing & Clipboard**: `"Open Notepad and type meeting notes"`, `"Copy hello world"`
- **System & Media**: `"Volume up"`, `"Volume down"`, `"Mute"`, `"Set brightness to 60"`, `"Take a screenshot"`
- **Confirmation-Gated Actions**: `"Lock my PC"`, `"Sleep"`, `"Restart"`, `"Shutdown"`, `"Close Chrome"`
- **General Q&A**: Any conversational question not matching a desktop action.

**What Sentinel Cannot Perform**: Sentinel cannot execute arbitrary shell/PowerShell scripts, launch command-line interpreters (`cmd`, `powershell`, `wt`), edit system files, install software, or access arbitrary filesystem paths.

## Security and Privacy Information

- **API Key Storage**: API keys are stored in Windows Credential Manager via `keyring` (`sentinel-desktop-agent`) and are never written to plaintext config files or logs. If secure OS storage is unavailable, Sentinel offers explicit session-only in-memory storage instead of plaintext fallback.
- **External Services**:
  - **Google Speech Recognition**: When Voice Input is enabled, captured audio utterances are sent to Google's Speech Recognition web service via `SpeechRecognition.recognize_google()`. Sentinel does not save audio recordings to disk.
  - **Google Gemini API**: Typed or transcribed commands and chat messages are sent to Google Gemini (`google-genai`) using your personal API key.
- **Command Allowlisting**: Application launching, closing, and URL opening enforce strict allowlists and `http`/`https` URL validation without `shell=True`.
- **Confirmation Gates**: Destructive or sensitive actions require explicit confirmation before running.

## Troubleshooting

- **Microphone not detected or timing out**: Run `python diagnose.py` and verify Windows microphone privacy permissions.
- **Voice Input toggle**: Turning off **Voice Input** stops microphone capture completely. Turn it back on and click **Start Listening** to resume.
- **API key rejected**: Open **Settings**, verify your Gemini key is active in Google AI Studio, and click **Validate & Save Key**.

## Known Limitations

- **Windows-only**: Desktop automation skills rely on Windows APIs (`taskkill`, `rundll32`, `pycaw`, `pywin32`).
- **Online Dependencies**: Speech-to-text (`recognize_google`) and intent routing (`google-genai`) require an active internet connection.
- **Browser Shortcut Reliance**: Browser tab/history/bookmark controls send keyboard shortcuts (`Ctrl+T`, `Ctrl+W`, etc.) to the currently focused window.

## Contributing

1. Fork the repository and create a feature branch.
2. Keep changes focused and avoid adding unvalidated shell execution or hardcoded credentials.
3. Run the automated test suite before opening a pull request:

   ```powershell
   python -m unittest discover -s tests -v
   ```

## Packaging

If packaging for Windows distribution with PyInstaller, ensure `.env`, `logs/`, and any local credentials are excluded, and test onboarding from a clean environment so users configure their own API key via Windows Credential Manager.

## License

Licensed under the [MIT License](LICENSE).
