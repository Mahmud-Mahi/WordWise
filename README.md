# WordWise

A dictionary app with a simple graphical interface, built with **Tkinter**. WordWise looks up words with an AI provider. You can use **NVIDIA** (cloud API) or **Ollama** (a local model). Each word is saved on your computer after the first lookup, so the next search does not call the AI again.

### Screenshots

<img width="415" alt="WordWise v0.1.0 search result" src="screenshots/search.png" />

<img width="540" alt="WordWise AI Settings" src="screenshots/settings.png" />

*Searching a word in WordWise v0.1.0 &nbsp;·&nbsp; AI Settings window*

## Features

- **AI word lookup** – Gets the definition, examples, synonyms and antonyms of a word from NVIDIA or Ollama.
- **Local cache** – Saves each result in a local JSON file. Later searches for the same word load from the file.
- **Two AI providers** – Use the NVIDIA cloud API, or a local model with Ollama. Switch between them in the main window.
- **AI Settings window** – Set the endpoint, API key and model for NVIDIA. Set the endpoint and model for Ollama.
- **Edit words** – Overwrite the saved details of an existing word.
- **Copy text** – Select text in the result area and press `Ctrl+C`. Use `Ctrl+A` to select a section. Right-click for **Copy Selection**, **Copy Section** or **Copy Full Result**.
- **Pronounce** – Reads the word aloud with `gTTS` and plays the audio with `pygame`. This feature needs an Internet connection.
- **Dracula theme** – Dark colors and a simple layout.

## Requirements

- Python 3.14 (the project uses `venv/`)
- An NVIDIA API key, **or** a running Ollama server with a local model

To install the Python packages:

```sh
pip install -r requirements.txt
```

## Setup

### NVIDIA (cloud)

1. Get an API key from [NVIDIA NIM](https://build.nvidia.com/).
2. Start the app and click **AI Settings**.
3. Enter the API key. The default endpoint is `https://integrate.api.nvidia.com/v1/chat/completions`.
4. Choose a model from the list.
5. Click **Save**.

Only these NVIDIA models work with the app:

- `thinkingmachines/inkling-2-mini`
- `qwen/qwen4-35b-a3b`
- `nvidia/nemotron-3.5-super-vl-120b-a12b`
- `nvidia/nemotron-3.5-lightning-30b-a3b`
- `poolside/laguna-xs-2.1`
- `nvidia/nemotron-3-ultra-550b-a55b`
- `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`

### Ollama (local)

1. Install and start [Ollama](https://ollama.com/).
2. Download a model, for example:

```sh
ollama pull granite4.2:3b
```

3. In the app, select **Ollama (local)**.
4. Open **AI Settings** and set the endpoint and model. The default endpoint is `http://localhost:11434`.
5. Click **Save**.

The app does not download models. Suggested small models are `granite4.2:3b`, `qwen2.5:1.5b-instruct`, `llama3.2:1b` and `gemma2:2b`.

## How to Run

From the project folder:

```sh
python main.py
```

### Standalone build (optional)

You can build a single executable with PyInstaller:

```sh
pip install pyinstaller
pyinstaller --onefile --windowed --add-data "wordwise.png:." main.py
```

## How to Use

1. Type a word in the search box and press **Enter**, or click **Search**.
2. The app checks the local cache first. If the word is not in the cache, it asks the selected AI provider.
3. The result shows five sections: **Word**, **Definition**, **Examples**, **Synonyms** and **Antonyms**.
4. Click **Edit** to overwrite the details of the word in the cache.
5. Click **Delete** to clear the search box.
6. Click **Pronounce** to hear the word.
7. Set **AI Provider** to **NVIDIA** or **Ollama (local)** to change the provider. The app saves this choice.

## Where WordWise Stores Data

The app keeps its files in your user data folder:

| System | Folder |
| --- | --- |
| Linux | `~/.local/share/WordWise/` |
| Windows | `%APPDATA%\WordWise\` |
| macOS | `~/Library/Application Support/WordWise/` |

| File | Contents |
| --- | --- |
| `ai_dictionary.json` | Saved words and their details |
| `config.json` | Provider, endpoint, API key and model |
| `wordwise.png` | App icon |
| `temp_audio.mp3` | Temporary audio file for **Pronounce**. Deleted after playback. |

To remove a saved word, delete its entry from `ai_dictionary.json`.

The root `dictionary.json` file is the old offline dictionary. The app does not read it at this time.

## License

This project is open-source and licensed under the **MIT License**.

## Contributions & Issues

You are welcome to contribute with pull requests. If you find an issue, open a ticket in the GitHub **Issues** section.
