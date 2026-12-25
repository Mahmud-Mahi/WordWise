import json
import re
import requests
import Levenshtein
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, simpledialog
from tkinter import *
import threading
import os, sys
import platform
from gtts import gTTS
import subprocess
import shutil
import pygame

# ---------------------------
# Dracula Theme
# ---------------------------

DRACULA = {
    "bg": "#282a36",
    "current": "#44475a",
    "fg": "#f8f8f2",
    "comment": "#6272a4",
    "cyan": "#8be9fd",
    "green": "#50fa7b",
    "orange": "#ffb86c",
    "pink": "#ff79c6",
    "purple": "#bd93f9",
    "red": "#ff5555",
    "yellow": "#f1fa8c",
}

FONT_FAMILY = "Sans"

APP_NAME = "WordWise"
APP_VERSION = "0.1.0"

def get_system_font_family():
    """Prefer Comic Sans MS, falling back to the system UI font if missing."""
    preferred = "Comic Sans MS"
    try:
        if preferred in set(tkfont.families()):
            return preferred
        return tkfont.nametofont("TkDefaultFont").actual("family")
    except Exception:
        return preferred

def ui_font(size=11, bold=False):
    return (FONT_FAMILY, size, "bold" if bold else "normal")

def make_button(parent, text, command=None, accent=None, **kwargs):
    """Create a flat Dracula-styled button with hover feedback."""
    accent = accent or DRACULA["purple"]
    normal_fg = kwargs.pop("fg", DRACULA["fg"])
    padx = kwargs.pop("padx", 13)
    pady = kwargs.pop("pady", 6)
    btn = tk.Button(
        parent, text=text, command=command, font=ui_font(10, True),
        bg=DRACULA["current"], fg=normal_fg,
        activebackground=accent, activeforeground=DRACULA["bg"],
        disabledforeground=DRACULA["comment"], relief=tk.FLAT, bd=0,
        padx=padx, pady=pady, cursor="hand2", highlightthickness=0, **kwargs
    )
    def on_enter(event):
        if str(btn.cget("state")) != "disabled":
            btn.config(bg=accent, fg=DRACULA["bg"])
    def on_leave(event):
        btn.config(bg=DRACULA["current"], fg=normal_fg)
    btn.bind("<Enter>", on_enter)
    btn.bind("<Leave>", on_leave)
    return btn

def make_entry(parent, textvariable=None, width=40, show=None, font_size=12):
    """Create a Dracula-styled entry widget."""
    entry = tk.Entry(
        parent, font=ui_font(font_size), bg=DRACULA["current"],
        fg=DRACULA["fg"], insertbackground=DRACULA["pink"],
        relief=tk.FLAT, highlightthickness=2,
        highlightbackground=DRACULA["comment"], highlightcolor=DRACULA["pink"],
        selectbackground=DRACULA["purple"], selectforeground=DRACULA["bg"],
        width=width, bd=0
    )
    if textvariable is not None:
        entry.configure(textvariable=textvariable)
    if show is not None:
        entry.configure(show=show)
    return entry

if getattr(sys, 'frozen', False):
    dependencies_path = sys._MEIPASS
    os.chdir(dependencies_path)
    print("Running in a PyInstaller bundle")
    print("Dependencies path:", dependencies_path)
else:
    print("Running in a normal Python environment")
    dependencies_path = os.path.dirname(os.path.abspath(__file__))
    print("Dependencies path:", dependencies_path)
    os.chdir(dependencies_path)

bundled_icon_path = os.path.join(dependencies_path, "wordwise.png")

# ---------------------------
# Data Handling Functions
# ---------------------------

# Global dictionary variable for offline words.
wordnet_data = {}

def get_app_dir():
    """Return platform-specific path for storing the dictionary file."""
    system = platform.system()

    if system == "Linux":
        base_dir = os.path.expanduser("~/.local/share/WordWise")
    elif system == "Windows":
        base_dir = os.path.join(os.getenv("APPDATA"), "WordWise")
    elif system == "Darwin":  # macOS
        base_dir = os.path.expanduser("~/Library/Application Support/WordWise")
    else:
        base_dir = os.path.expanduser("~/.WordWise")

    # Ensure the directory exists
    os.makedirs(base_dir, exist_ok=True)
    return base_dir

# Define the application directory and the new AI-only dictionary file path.
# The original bundled dictionary.json is kept out of the app as a backup.
app_dir = get_app_dir()
json_file = os.path.join(app_dir, "ai_dictionary.json")
print(f"AI dictionary file: {json_file}")

def load_json(file_name):
    """Load JSON data from a file."""
    try:
        with open(file_name, "r", encoding="utf-8") as file:
            data = json.load(file)
        return data 
    except FileNotFoundError:
        print("File not found")
        return {}
    except json.JSONDecodeError:
        print("Invalid JSON")
        return {}

# Load offline dictionary data.
wordnet_data = load_json(json_file)

def save_json():
    """Save the updated wordnet_data to the JSON file."""
    with open(json_file, "w", encoding="utf-8") as file:
        json.dump(wordnet_data, file, indent=4, ensure_ascii=False)
    print("Dictionary updated.")

# ---------------------------
# AI Provider Configuration
# ---------------------------

# Only these NVIDIA models are currently working with the API.
NVIDIA_MODELS = [
    "thinkingmachines/inkling-2-mini",
    "qwen/qwen4-35b-a3b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "poolside/laguna-xs-2.1",
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
]

# Small local models (<= 3B params, ~1-1.5 GB). Not downloaded automatically.
OLLAMA_MODEL_SUGGESTIONS = [
    "granite4.2:3b",
    "qwen2.5:1.5b-instruct",
    "llama3.2:1b",
    "gemma2:2b",
]

config_file = os.path.join(app_dir, "config.json")

DEFAULT_CONFIG = {
    "provider": "nvidia",
    "nvidia": {
        "endpoint": "https://integrate.api.nvidia.com/v1/chat/completions",
        "api_key": "",
        "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
    },
    "ollama": {
        "endpoint": "http://localhost:11434",
        "model": "granite4.2:3b",
    },
}

def load_config():
    """Load AI settings, filling in any missing defaults."""
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        if os.path.exists(config_file):
            with open(config_file, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                if saved.get("provider") in ("nvidia", "ollama"):
                    cfg["provider"] = saved["provider"]
                for section in ("nvidia", "ollama"):
                    if isinstance(saved.get(section), dict):
                        cfg[section].update(saved[section])
    except Exception as e:
        print("Failed to load config:", e)
    return cfg

def save_config():
    """Persist AI settings to config.json in the app data directory."""
    try:
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4)
    except Exception as e:
        print("Failed to save config:", e)

config = load_config()

# Ensure provider/model values are valid.
if config["nvidia"].get("model") not in NVIDIA_MODELS:
    config["nvidia"]["model"] = DEFAULT_CONFIG["nvidia"]["model"]


def normalize_nvidia_endpoint(endpoint):
    endpoint = (endpoint or "").strip()
    if not endpoint:
        endpoint = DEFAULT_CONFIG["nvidia"]["endpoint"]
    if endpoint.endswith("/chat/completions"):
        return endpoint
    endpoint = endpoint.rstrip("/")
    if endpoint.endswith("/v1"):
        return endpoint + "/chat/completions"
    return endpoint + "/v1/chat/completions"


def normalize_ollama_endpoint(endpoint):
    endpoint = (endpoint or "").strip()
    if not endpoint:
        endpoint = DEFAULT_CONFIG["ollama"]["endpoint"]
    if endpoint.endswith("/api/chat"):
        return endpoint
    endpoint = endpoint.rstrip("/")
    if endpoint.endswith("/api"):
        return endpoint + "/chat"
    return endpoint + "/api/chat"


def parse_ai_json(text):
    """Extract and validate the dictionary JSON returned by an AI model."""
    if not text or not text.strip():
        raise ValueError("AI returned an empty response.")
    raw = text.strip()
    # Remove markdown code fences if the model added them.
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\s*```$", "", raw)
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("AI response did not contain valid JSON.")
    raw = raw[start:end + 1]
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("AI response JSON was not an object.")

    lower = {str(k).strip().lower(): v for k, v in data.items()}
    if lower.get("error"):
        raise ValueError(str(lower["error"]))

    def get_field(*names):
        for name in names:
            if name in lower:
                return lower[name]
        return ""

    def to_list(value):
        if value is None:
            return []
        if isinstance(value, list):
            return [str(v).strip() for v in value if str(v).strip()]
        if isinstance(value, str):
            return [v.strip() for v in value.split(",") if v.strip()]
        return [str(value).strip()]

    definition = str(get_field("definition", "meaning", "definitions") or "").strip()
    if isinstance(get_field("definition", "meaning", "definitions"), list):
        defs = to_list(get_field("definition", "meaning", "definitions"))
        definition = defs[0] if defs else ""
    if not definition:
        raise ValueError("AI response was missing a definition.")

    return {
        "definition": definition,
        "examples": to_list(get_field("examples", "example")),
        "synonyms": to_list(get_field("synonyms", "synonym")),
        "antonyms": to_list(get_field("antonyms", "antonym")),
    }


def build_word_messages(word):
    """Build the chat messages asking the AI for a dictionary entry."""
    system_prompt = (
        "You are a precise English dictionary API. Respond with ONE raw JSON object and nothing else.\n\n"
        "Output rules:\n"
        "1. Return valid JSON only. Do not use markdown, code fences, comments, or any text before or after the JSON.\n"
        "2. Use exactly these keys: \"definition\", \"examples\", \"synonyms\", \"antonyms\".\n"
        "3. \"definition\" must be one clear sentence as a string.\n"
        "4. \"examples\" must be an array of 2-3 example sentences as strings.\n"
        "5. \"synonyms\" and \"antonyms\" must be arrays of strings; use [] when there are none.\n"
        "6. The first character of your response must be { and the last character must be }.\n"
        "7. If the input is not a valid English word or phrase, return exactly: "
        "{\"error\": \"not a valid word\"}\n\n"
        "Example response for the word \"brisk\":\n"
        "{\"definition\": \"quick and energetic\", "
        "\"examples\": [\"She took a brisk walk in the morning.\", "
        "\"The store did brisk business during the holidays.\"], "
        "\"synonyms\": [\"quick\", \"lively\", \"energetic\"], "
        "\"antonyms\": [\"slow\", \"sluggish\"]}"
    )
    return [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                f"Give the dictionary entry for the English word: {word}. "
                "Return only the JSON object."
            ),
        },
    ]


def query_nvidia(word):
    """Fetch a dictionary entry from NVIDIA's OpenAI-compatible API."""
    cfg = config["nvidia"]
    api_key = (cfg.get("api_key") or "").strip()
    if not api_key:
        raise ValueError("NVIDIA API key is not set. Open AI Settings to add it.")
    endpoint = normalize_nvidia_endpoint(cfg.get("endpoint"))
    model = cfg.get("model") or NVIDIA_MODELS[0]
    if model not in NVIDIA_MODELS:
        raise ValueError(f"Model '{model}' is not in the working NVIDIA model list.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": build_word_messages(word),
        "temperature": 0.2,
        "max_tokens": 800,
        "stream": False,
    }
    try:
        response = requests.post(endpoint, headers=headers, json=payload, timeout=90)
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Could not reach NVIDIA API: {e}")

    if response.status_code != 200:
        detail = response.text[:300].strip()
        try:
            body = response.json()
            detail = body.get("error", {}).get("message", detail) if isinstance(body.get("error"), dict) else body.get("error", detail)
        except Exception:
            pass
        raise RuntimeError(f"NVIDIA API error ({response.status_code}): {detail}")

    try:
        data = response.json()
        message = data["choices"][0]["message"]
        content = message.get("content") or message.get("reasoning_content") or ""
    except Exception:
        raise RuntimeError("Unexpected response from NVIDIA API.")
    return parse_ai_json(content)


def query_ollama(word):
    """Fetch a dictionary entry from a local Ollama model."""
    cfg = config["ollama"]
    endpoint = normalize_ollama_endpoint(cfg.get("endpoint"))
    model = (cfg.get("model") or "").strip()
    if not model:
        raise ValueError("Ollama model is not set. Open AI Settings to choose one.")

    payload = {
        "model": model,
        "messages": build_word_messages(word),
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.2},
    }
    try:
        response = requests.post(endpoint, json=payload, timeout=180)
    except requests.exceptions.RequestException as e:
        raise RuntimeError(
            f"Could not reach Ollama at {endpoint}. Is Ollama running? ({e})"
        )

    if response.status_code != 200:
        detail = response.text[:300].strip()
        try:
            detail = response.json().get("error", detail)
        except Exception:
            pass
        if "not found" in str(detail).lower():
            raise RuntimeError(
                f"Ollama model '{model}' is not installed. Run: ollama pull {model}"
            )
        raise RuntimeError(f"Ollama error ({response.status_code}): {detail}")

    try:
        data = response.json()
        content = data["message"]["content"]
    except Exception:
        raise RuntimeError("Unexpected response from Ollama.")
    return parse_ai_json(content)


def fetch_word_ai(word):
    """Query the currently selected AI provider for a word entry."""
    if config["provider"] == "ollama":
        return query_ollama(word)
    return query_nvidia(word)

def output(word):
    """Retrieve and format word details from wordnet_data."""
    word = word.strip().lower()
    # To avoid potential key error
    if word not in wordnet_data:
        return {"Word": word.capitalize(),
                "Definition": "Not found",
                "Examples": "",
                "Synonyms": "",
                "Antonyms": ""}
    return {
        "Word": word.capitalize(),
        "Definition": wordnet_data[word]['definition'],
        "Examples": ', '.join(wordnet_data[word]['examples']),
        "Synonyms": ', '.join(wordnet_data[word]['synonyms']),
        "Antonyms": ', '.join(wordnet_data[word]['antonyms'])
    }

def find_closest_match(word):
    """Find the closest match from the offline dictionary using Levenshtein distance."""
    words = list(wordnet_data.keys())
    if not words:
        return ""
    closest_match = min(words, key=lambda w: Levenshtein.distance(word, w))
    if Levenshtein.distance(word, closest_match) <= 2 and closest_match.lower() != word.lower():
        return closest_match
    return ""

def add_word(word):
    """Add a new word to the offline dictionary after confirmation."""
    word = word.strip().lower()  # Normalize the input word
    answer = messagebox.askyesno("Confirmation", f"Add '{word}' to dictionary?")
    if not answer:
        print("Word not added.")
        messagebox.showinfo("Info", f"{word} not added")
        return
    if answer:
        definition = simpledialog.askstring("Enter definition", f"Definition for '{word}':")
        examples = simpledialog.askstring("Enter examples", f"Examples for '{word}' (separate by commas):")
        synonyms = simpledialog.askstring("Enter synonyms", f"Synonyms for '{word}' (separate by commas):")
        antonyms = simpledialog.askstring("Enter antonyms", f"Antonyms for '{word}' (separate by commas):")

        # Check if all fields are empty or None
        if not any([definition, examples, synonyms, antonyms]):
            messagebox.showinfo("Info", "Word not added. All fields are empty.")
            return
        
        # Update the global dictionary
        wordnet_data[word] = {
            "definition": definition if definition else "",
            "examples": [e.strip() for e in examples.split(",")] if examples else [],
            "synonyms": [s.strip() for s in synonyms.split(",")] if synonyms else [],
            "antonyms": [a.strip() for a in antonyms.split(",")] if antonyms else []
        }
    try:
        save_json()
        messagebox.showinfo("Updated", f"The word '{word}' added.")
        entry_word.focus_set()
        suggestion_yes.pack_forget()
        suggestion_no.pack_forget()
        frame_btn.pack_forget()
        display_result(output(word), word)

    except Exception as e:
        messagebox.showerror("Error", f"An error occurred while saving: {e}")

def overwrite(word):
    """Overwrite the searched word after conformation"""
    word = word.strip().lower()
    answer = messagebox.askyesno("Conformation", f"the word '{word}' already exists. \nWant to overwrite it?")
    if not answer:
        print("Cancelled overwrite")
        messagebox.showinfo("Info", f"Overwrite cancelled")
        return

    existing_data = wordnet_data.get(word, {})  # Get existing data if available

    definition = simpledialog.askstring("Enter definition", f"Definition for '{word}':") or existing_data.get("definition", "")
    examples = simpledialog.askstring("Enter examples", f"Examples for '{word}' (separate by commas):")
    synonyms = simpledialog.askstring("Enter synonyms", f"Synonyms for '{word}' (separate by commas):")
    antonyms = simpledialog.askstring("Enter antonyms", f"Antonyms for '{word}' (separate by commas):")
    
    # If the user skips an entry, keep the existing data
    wordnet_data[word] = {
        "definition": definition,  # Definition is updated (can be empty)
        "examples": [e.strip() for e in examples.split(",")] if examples else existing_data.get("examples", []),
        "synonyms": [s.strip() for s in synonyms.split(",")] if synonyms else existing_data.get("synonyms", []),
        "antonyms": [a.strip() for a in antonyms.split(",")] if antonyms else existing_data.get("antonyms", [])
    }
    try:
        save_json()
        messagebox.showinfo("Success", f"'{word}' has been updated.")
        entry_word.focus_set()
        display_result(output(word), word)

    except Exception as e:
        messagebox.showerror("Error", f"An error occurred while saving: {e}")


def search_word(word):
    """Use the saved AI dictionary if present; otherwise fetch from AI and save."""
    word = word.strip().lower()
    if not word:
        return {}
    if word in wordnet_data:
        print(f"Loaded '{word}' from local AI dictionary.")
        return output(word)
    entry = fetch_word_ai(word)
    wordnet_data[word] = {
        "definition": entry["definition"],
        "examples": entry["examples"],
        "synonyms": entry["synonyms"],
        "antonyms": entry["antonyms"],
    }
    save_json()
    return output(word)

def play_audio(file_path):
    """Play an audio file using system's default media player."""
    pygame.mixer.init()
    try:
        pygame.mixer.music.load(file_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)
    except Exception as e:
        print(f"Error playing audio: {e}")
    
    pygame.mixer.quit()

    # system = platform.system()
    # try:
    #     if system == "Windows":
    #         os.startfile(file_path)
    #     elif system == "Darwin":  # macOS
    #         subprocess.run(["open", file_path], check=False)
    #     elif system == "Linux":
    #         if os.system(f"command -v mplayer >/dev/null") == 0:
    #             subprocess.run(["mplayer", file_path], check=False)
    #         elif os.system(f"command -v aplay >/dev/null") == 0:
    #             subprocess.run(["aplay", file_path], check=False)
    #         elif os.system(f"command -v ffplay >/dev/null") == 0:
    #             subprocess.run(["ffplay", "-nodisp", "-autoexit", file_path], check=False)
    #         elif os.sytem(f"command -v xdg-open >/dev/null") == 0:
    #             subprocess.run(["xdg-open", file_path], check=False)
    #         else:
    #             messagebox.showerror("Error", "No suitable audio player found. Please install ffplay, aplay, mplayer, or xdg-open.")
    #     else:
    #         messagebox.showerror("Error", "Unsupported OS for audio playback.")
    # except Exception as e:
    #     messagebox.showerror("Error", f"An error occurred while playing audio: {e}")
            

# ---------------------------
# GUI Functions
# ---------------------------

def clear_suggestions():
    suggestion_yes.pack_forget()
    suggestion_no.pack_forget()
    frame_btn.pack_forget()

current_result = None

def clear_result():
    global current_result
    current_result = None
    for child in result_frame.winfo_children():
        child.destroy()

def set_status(text, color=None):
    status_label.config(text=text, fg=color or DRACULA["comment"])

def copy_to_clipboard(text, message="Copied to clipboard"):
    try:
        window.clipboard_clear()
        window.clipboard_append(text)
        window.update_idletasks()
        set_status(message, DRACULA["cyan"])
    except Exception as e:
        set_status(f"Could not copy: {e}", DRACULA["red"])

def format_full_result(result):
    return (
        f"Word: {result.get('Word', '')}\n"
        f"Definition: {result.get('Definition', '')}\n"
        f"Examples: {result.get('Examples', '')}\n"
        f"Synonyms: {result.get('Synonyms', '')}\n"
        f"Antonyms: {result.get('Antonyms', '')}"
    )

def bind_copy_behavior(widget, section_text, heading=None):
    """Allow text selection, Ctrl+C/Ctrl+A, and right-click copy options."""
    menu = tk.Menu(
        widget, tearoff=0, bg=DRACULA["current"], fg=DRACULA["fg"],
        activebackground=DRACULA["purple"], activeforeground=DRACULA["bg"],
        disabledforeground=DRACULA["comment"], bd=0, relief=tk.FLAT
    )

    def selected_text():
        try:
            return widget.get("sel.first", "sel.last")
        except tk.TclError:
            return ""

    def copy_selection():
        selected = selected_text()
        if selected:
            copy_to_clipboard(selected, "Copied selection")
        else:
            copy_to_clipboard(section_text, "Copied section")

    def copy_section():
        copy_to_clipboard(section_text, "Copied section")

    def copy_all():
        if current_result:
            copy_to_clipboard(format_full_result(current_result), "Copied full result")
        else:
            copy_to_clipboard(section_text, "Copied section")

    menu.add_command(label="Copy Selection", command=copy_selection)
    menu.add_command(label="Copy Section", command=copy_section)
    menu.add_command(label="Copy Full Result", command=copy_all)

    def popup(event):
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def on_ctrl_c(event=None):
        selected = selected_text()
        copy_to_clipboard(selected if selected else section_text)
        return "break"

    def on_ctrl_a(event=None):
        widget.tag_add("sel", "1.0", "end-1c")
        widget.mark_set("insert", "1.0")
        return "break"

    def block_keys(event):
        if event.keysym in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next"):
            return None
        return "break"

    widget.bind("<Control-c>", on_ctrl_c)
    widget.bind("<Control-C>", on_ctrl_c)
    widget.bind("<Control-a>", on_ctrl_a)
    widget.bind("<Control-A>", on_ctrl_a)
    widget.bind("<Key>", block_keys)
    widget.bind("<Button-3>", popup)
    widget.bind("<Button-2>", lambda event: "break")
    if heading is not None:
        heading.bind("<Button-3>", popup)


def add_section(title, content, color, big=False):
    """Render one result section with a bold heading and selectable text."""
    block = tk.Frame(result_frame, bg=DRACULA["bg"])
    block.pack(fill="x", pady=(0, 12))
    heading = tk.Label(
        block, text=title, font=ui_font(10, True),
        bg=DRACULA["bg"], fg=color, anchor="w"
    )
    heading.pack(fill="x")
    value = content if content else "—"
    text_font = ui_font(15 if big else 12, bold=big)
    char_width = max(1, tkfont.Font(font=text_font).measure("0"))
    text_width_chars = max(20, 350 // char_width)
    text_widget = tk.Text(
        block, font=text_font,
        bg=DRACULA["bg"], fg=DRACULA["fg"],
        relief=tk.FLAT, bd=0, highlightthickness=0,
        wrap="word", height=1, width=text_width_chars, padx=0, pady=0,
        cursor="xterm", insertwidth=0,
        selectbackground=DRACULA["purple"], selectforeground=DRACULA["bg"]
    )
    text_widget.insert("1.0", value)
    text_widget.pack(fill="x", pady=(2, 0))
    text_widget.update_idletasks()
    try:
        lines = text_widget.count("1.0", "end-1c", "displaylines")
        if isinstance(lines, (tuple, list)):
            lines = lines[0] if lines else 1
        lines = int(lines or 1)
    except Exception:
        lines = max(1, value.count("\n") + 1)
    text_widget.configure(height=max(1, lines))
    bind_copy_behavior(text_widget, value, heading)

def display_result(result, search_term):
    """Update the GUI with structured, themed search results."""
    clear_suggestions()
    clear_result()

    global current_result
    if isinstance(result, dict) and result:
        current_result = result
        set_status("Loaded from dictionary", DRACULA["comment"])
        add_section("Word", result["Word"], DRACULA["pink"], big=True)
        add_section("Definition", result["Definition"], DRACULA["cyan"])
        add_section("Examples", result["Examples"], DRACULA["green"])
        add_section("Synonyms", result["Synonyms"], DRACULA["purple"])
        add_section("Antonyms", result["Antonyms"], DRACULA["orange"])
    else:
        # Legacy fallback: suggest a close match or offer to add the word.
        match = find_closest_match(search_term)
        print(f"DEBUG: For search term '{search_term}', found suggestion: '{match}'")
        if match:
            set_status(f"Did you mean '{match}'?", DRACULA["yellow"])
            suggestion_yes.config(command=lambda m=match: yes(m))
            suggestion_no.config(command=lambda w=search_term: handle_no(w))
        else:
            set_status(f"No similar words found. Would you like to add '{search_term}'?", DRACULA["yellow"])
            suggestion_yes.config(command=lambda w=search_term: add_word(w))
            suggestion_no.config(command=lambda w=search_term: handle_no(w))
        suggestion_yes.pack(side="left", padx=10, pady=10)
        suggestion_no.pack(side="right", padx=10, pady=10)
        frame_btn.pack(side="bottom", padx=40, pady=0)
        suggestion_yes.focus_set()
    window.update_idletasks()

def update_overwrite_button(event=None):
    """Enable the overwrite button if the searched word exists in the dictionary."""
    if entry_word.get().strip().lower() in wordnet_data:
        overwrite_button.config(state=tk.NORMAL)
    else:
        overwrite_button.config(state=tk.DISABLED)

def show_search_error(message, word):
    """Display an AI/search error without changing the dictionary."""
    clear_suggestions()
    clear_result()
    set_status(f"Error: {message}", DRACULA["red"])
    search_button.config(state=tk.NORMAL if entry_word.get().strip() else tk.DISABLED)
    entry_word.focus_set()

def async_search(word):
    """Run the AI search in a separate thread and update the GUI in the main thread."""
    try:
        result = search_word(word)
    except Exception as e:
        print(f"Search error for '{word}': {e}")
        window.after(0, show_search_error, str(e), word)
        return
    window.after(0, display_result, result, word)
    window.after(0, update_overwrite_button, word)
    window.after(0, lambda: search_button.config(state=tk.NORMAL if entry_word.get().strip() else tk.DISABLED))

def update_label(event=None):
    """Start a new search thread using the word in the entry widget."""
    clear_suggestions()
    clear_result()
    search_term = entry_word.get().strip().lower()
    if search_term:
        provider_name = "Ollama" if config["provider"] == "ollama" else "NVIDIA"
        set_status(f"Searching '{search_term}' with {provider_name}...", DRACULA["purple"])
        search_button.config(state=tk.DISABLED)
        threading.Thread(target=async_search, args=(search_term,), daemon=True).start()
        entry_word.focus_set()   # Automatically select the entry box
    else:
        set_status("Please enter a word.", DRACULA["yellow"])

def check_entry(event=None):
    """Enable or disable the search button based on entry content."""
    if entry_word.get().strip():
        search_button.config(state=tk.NORMAL)
    else:
        search_button.config(state=tk.DISABLED)
    entry_word.focus_set()

def delete():
    """Clear the entry widget."""
    entry_word.delete(0, tk.END)
    entry_word.focus_set()

def yes(match):
    """When a suggestion is accepted, search using the suggested word."""
    result = search_word(match)
    display_result(result, match)
    entry_word.focus_set()

def handle_no(word):
    """Handle the case where the suggestion is declined."""
    clear_suggestions()
    clear_result()
    entry_word.focus_set()
    set_status(f"'{word}' not found.", DRACULA["orange"])

def pronounce_word(word):
    """Pronounce the given word using gTTS."""
    try:
        tts = gTTS(text=word, lang='en')
        audio_file = os.path.join(app_dir, 'temp_audio.mp3')
        tts.save(audio_file)
        print(f"Playing audio...",{audio_file})
        play_audio(audio_file)
        os.remove(audio_file)
    except Exception as e:
        messagebox.showerror("Error", f"An error occurred while pronouncing the word: {e}")


# ---------------------------
# Creating the GUI
# ---------------------------

window = tk.Tk()
window.title(f"{APP_NAME} v{APP_VERSION}")
FONT_FAMILY = get_system_font_family()
window.configure(bg=DRACULA["bg"])
window.resizable(False, True)

# Set the application icon. (Adjust the path as needed.)
try:
    icon_path = os.path.join(app_dir, "wordwise.png")
    if not os.path.exists(icon_path):
        shutil.copy(bundled_icon_path, icon_path)
    icon = tk.PhotoImage(file=icon_path)
    window.iconphoto(True, icon)
except Exception as e:
    print("Icon not loaded:", e)

settings_window = None

def open_settings():
    """Open the separate AI settings window for NVIDIA and Ollama."""
    global settings_window
    if settings_window is not None and settings_window.winfo_exists():
        settings_window.lift()
        settings_window.focus_set()
        return

    settings_window = tk.Toplevel(window)
    settings_window.title("AI Settings")
    settings_window.configure(bg=DRACULA["bg"])
    settings_window.resizable(False, False)
    settings_window.transient(window)

    content = tk.Frame(settings_window, bg=DRACULA["bg"])
    content.pack(fill="both", expand=True, padx=22, pady=18)

    def field_label(parent, text):
        return tk.Label(
            parent, text=text, font=ui_font(10),
            bg=DRACULA["bg"], fg=DRACULA["comment"], anchor="w"
        )

    tk.Label(
        content, text="NVIDIA (Cloud)", font=ui_font(13, True),
        bg=DRACULA["bg"], fg=DRACULA["pink"], anchor="w"
    ).pack(fill="x", pady=(0, 8))

    field_label(content, "Endpoint:").pack(fill="x")
    nvidia_endpoint_var = tk.StringVar(value=config["nvidia"].get("endpoint", ""))
    make_entry(content, textvariable=nvidia_endpoint_var, width=54, font_size=11).pack(fill="x", pady=(2, 8))

    field_label(content, "API Key:").pack(fill="x")
    nvidia_key_var = tk.StringVar(value=config["nvidia"].get("api_key", ""))
    key_entry = make_entry(content, textvariable=nvidia_key_var, width=54, show="*", font_size=11)
    key_entry.pack(fill="x", pady=(2, 4))

    show_key_var = tk.BooleanVar(value=False)
    def toggle_key():
        key_entry.config(show="" if show_key_var.get() else "*")
    tk.Checkbutton(
        content, text="Show API key", variable=show_key_var, command=toggle_key,
        font=ui_font(10), bg=DRACULA["bg"], fg=DRACULA["fg"],
        selectcolor=DRACULA["current"], activebackground=DRACULA["bg"],
        activeforeground=DRACULA["pink"], highlightthickness=0, bd=0
    ).pack(anchor="w", pady=(0, 8))

    field_label(content, "Model (working models only):").pack(fill="x")
    nvidia_model_var = tk.StringVar(value=config["nvidia"].get("model", NVIDIA_MODELS[0]))
    nvidia_model_menu = tk.OptionMenu(content, nvidia_model_var, *NVIDIA_MODELS)
    nvidia_model_menu.config(
        font=ui_font(10), bg=DRACULA["current"], fg=DRACULA["fg"],
        activebackground=DRACULA["purple"], activeforeground=DRACULA["bg"],
        highlightthickness=0, bd=0, anchor="w", width=48
    )
    nvidia_model_menu["menu"].config(
        font=ui_font(10), bg=DRACULA["current"], fg=DRACULA["fg"],
        activebackground=DRACULA["purple"], activeforeground=DRACULA["bg"], bd=0
    )
    nvidia_model_menu.pack(fill="x", pady=(2, 4))

    tk.Frame(content, height=1, bg=DRACULA["comment"]).pack(fill="x", pady=12)

    tk.Label(
        content, text="Ollama (Local)", font=ui_font(13, True),
        bg=DRACULA["bg"], fg=DRACULA["green"], anchor="w"
    ).pack(fill="x", pady=(0, 8))

    field_label(content, "Endpoint:").pack(fill="x")
    ollama_endpoint_var = tk.StringVar(value=config["ollama"].get("endpoint", ""))
    make_entry(content, textvariable=ollama_endpoint_var, width=54, font_size=11).pack(fill="x", pady=(2, 8))

    field_label(content, "Model:").pack(fill="x")
    ollama_model_var = tk.StringVar(value=config["ollama"].get("model", ""))
    make_entry(content, textvariable=ollama_model_var, width=54, font_size=11).pack(fill="x", pady=(2, 4))
    tk.Label(
        content,
        text="Current model: granite4.2:3b (local Ollama).\n"
             "Nothing is downloaded automatically.",
        font=ui_font(9), bg=DRACULA["bg"], fg=DRACULA["comment"],
        justify="left", anchor="w", wraplength=420
    ).pack(fill="x", pady=(2, 0))

    def save_settings():
        config["nvidia"]["endpoint"] = nvidia_endpoint_var.get().strip()
        config["nvidia"]["api_key"] = nvidia_key_var.get().strip()
        model = nvidia_model_var.get().strip()
        config["nvidia"]["model"] = model if model in NVIDIA_MODELS else NVIDIA_MODELS[0]
        config["ollama"]["endpoint"] = ollama_endpoint_var.get().strip()
        config["ollama"]["model"] = ollama_model_var.get().strip()
        save_config()
        messagebox.showinfo("Settings", "AI settings saved.", parent=settings_window)
        settings_window.destroy()

    btn_frame = tk.Frame(settings_window, bg=DRACULA["bg"])
    btn_frame.pack(pady=(0, 18))
    make_button(btn_frame, "Save", command=save_settings, accent=DRACULA["green"]).pack(side="left", padx=8)
    make_button(btn_frame, "Cancel", command=settings_window.destroy, accent=DRACULA["red"]).pack(side="left", padx=8)

# Frame for the AI provider selector
provider_frame = tk.Frame(window, bg=DRACULA["bg"])
provider_frame.pack(side="top", pady=(8, 0))
tk.Label(provider_frame, text="AI Provider:", font=ui_font(10),
         bg=DRACULA["bg"], fg=DRACULA["fg"]).pack(side="left", padx=(5, 3))
provider_var = tk.StringVar(value=config["provider"])

def on_provider_change():
    config["provider"] = provider_var.get()
    save_config()

for key, label_text in (("nvidia", "NVIDIA"), ("ollama", "Ollama (local)")):
    tk.Radiobutton(
        provider_frame, text=label_text, value=key, variable=provider_var,
        command=on_provider_change, font=ui_font(10),
        bg=DRACULA["bg"], fg=DRACULA["fg"], selectcolor=DRACULA["current"],
        activebackground=DRACULA["bg"], activeforeground=DRACULA["pink"],
        highlightthickness=0, bd=0
    ).pack(side="left", padx=3)

settings_button = make_button(provider_frame, "AI Settings", command=open_settings,
                              accent=DRACULA["cyan"], padx=10, pady=4)
settings_button.pack(side="left", padx=8)

# Frame for the entrybox & primary buttons
frame = Frame(window, bg=DRACULA["bg"])
frame.pack(side="top")

# Entry widget for word search.
entry_word = make_entry(frame, width=35, font_size=13)
entry_word.pack(pady=10, padx=5)
entry_word.bind("<KeyRelease>", check_entry)
entry_word.bind("<Return>", update_label)

# Main control buttons.
search_button = make_button(frame, "Search", command=update_label,
                            accent=DRACULA["purple"], state="disabled")
delete_button = make_button(frame, "Delete", command=delete, accent=DRACULA["orange"])
pronounce_button = make_button(frame, "Pronounce",
                               command=lambda: pronounce_word(entry_word.get().strip().lower()),
                               accent=DRACULA["green"])
overwrite_button = make_button(frame, "Edit",
                               command=lambda: overwrite(entry_word.get()),
                               accent=DRACULA["red"], state="disabled")

# Frame for suggestion button
frame_btn = Frame(window, bg=DRACULA["bg"])
suggestion_yes = make_button(frame_btn, "Yes", accent=DRACULA["green"])
suggestion_yes.bind("<Return>", lambda event: suggestion_yes.invoke())
suggestion_no = make_button(frame_btn, "No", accent=DRACULA["red"])

# Status line
status_label = tk.Label(
    window, text="Type a word and press Enter", font=ui_font(10),
    bg=DRACULA["bg"], fg=DRACULA["comment"], anchor="w",
    justify="left", wraplength=380
)
status_label.pack(side="top", pady=(10, 4), padx=5)

# Result area: each section has a bold, color-coded heading.
result_frame = tk.Frame(window, bg=DRACULA["bg"])
result_frame.pack(side="top", padx=15, pady=(0, 15))

# Pack the main control buttons in the original positions.
search_button.pack(side="left", padx=14, pady=10)
delete_button.pack(side="left", padx=14, pady=10)
overwrite_button.pack(side="left", padx=14, pady=10)
pronounce_button.pack(side="right", padx=14, pady=10)

# Automatically focus the entry box when app starts
entry_word.focus_set()

# ---------------------------
# Start the Application
# ---------------------------
window.mainloop()
