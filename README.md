# macOS Intelligent Writing Assistant

A powerful Python-based writing assistant for macOS that integrates with Ollama AI models to provide intelligent writing suggestions, corrections, and content generation directly into any application.

## Features

- **🔥 Hotkey Activation**: Trigger the assistant instantly with customizable hotkeys (default: Cmd+Shift+G)
- **📋 Clipboard Integration**: Automatically uses clipboard content as context for AI responses
- **🤖 Ollama Integration**: Leverages local Ollama models for privacy-focused AI assistance
- **💬 Multi-turn Conversations**: Maintains conversation context for follow-up questions
- **📚 History Management**: Saves all interactions locally in SQLite database
- **🎯 Auto-insertion**: Generated text can be automatically inserted into any application
- **⚙️ Customizable Settings**: Configure hotkeys, AI models, and preferences
- **📱 Cross-application**: Works with emails, chats, documents, and any text input

## Prerequisites

### 1. Install Ollama

First, install Ollama on your macOS system:

```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Or using Homebrew
brew install ollama
```

### 2. Download AI Models

After installing Ollama, download your preferred models:

```bash
# Download Llama 2 (default)
ollama pull llama2

# Or other recommended models
ollama pull mistral
ollama pull codellama
ollama pull phi
```

### 3. Start Ollama Service

Make sure Ollama is running:

```bash
ollama serve
```

## Installation

### Option 1: Clone and Install

```bash
# Clone the repository
git clone <repository-url>
cd writing-assistant

# Install Python dependencies
pip install -r requirements.txt

# Run the application
python main.py
```

### Option 2: Direct Download

1. Download all files to a folder
2. Install dependencies: `pip install -r requirements.txt`
3. Run: `python main.py`

## Usage

### Starting the Application

```bash
python main.py
```

The application will start in the background. You'll see a message confirming the hotkey is active.

### Activating the Assistant

1. **Copy text to clipboard** (Cmd+C) - This becomes the context for your request
2. **Press the hotkey** (default: Cmd+Shift+G) to open the assistant
3. **Enter your request** in the prompt field
4. **Click "Generate"** to get AI-powered assistance
5. **Use "Insert & Hide"** to copy the response and close the assistant for pasting

### Example Workflows

#### Email Writing
1. Copy the email thread or draft to clipboard
2. Activate assistant (Cmd+Shift+G)
3. Request: "Make this email more professional and concise"
4. Insert the generated response

#### Code Documentation
1. Copy your code to clipboard
2. Activate assistant
3. Request: "Write documentation for this function"
4. Insert the generated documentation

#### Content Improvement
1. Copy your paragraph to clipboard
2. Activate assistant
3. Request: "Improve the clarity and flow of this text"
4. Review and insert improvements

## Configuration

### Changing Hotkeys

1. Open the assistant
2. Go to "Settings" tab
3. Enter new hotkey combination (e.g., `<cmd>+<alt>+w`)
4. Click "Apply"

### Switching AI Models

1. Go to "Settings" tab
2. Select different model from dropdown
3. Click "Apply"

Available models depend on what you've downloaded with Ollama.

### Managing Sessions

- Click "New Session" to start fresh conversations
- Each session maintains its own context and history
- Sessions are automatically saved with timestamps

## History Management

### Viewing History
1. Go to "History" tab
2. See all previous conversations with timestamps
3. Double-click any entry to view full details

### Clearing History
- Use "Clear All History" button in History tab
- Individual conversations cannot be deleted (prevents accidental loss)

## Database

The application stores all data locally in `writing_assistant.db`:

- **Conversations**: All prompts, responses, and context
- **Settings**: User preferences and configurations
- **Sessions**: Conversation groupings with timestamps

## Troubleshooting

### Ollama Issues

**Error: "Ollama not running"**
```bash
# Start Ollama service
ollama serve

# Verify it's working
ollama list
```

**Error: "Model not found"**
```bash
# Download the model
ollama pull llama2

# List available models
ollama list
```

### Hotkey Issues

**Hotkeys not working:**
1. Check macOS Privacy & Security settings
2. Grant Accessibility permissions to Terminal/Python
3. Try different hotkey combinations

### Permission Issues

The app may need accessibility permissions:
1. System Preferences → Security & Privacy → Privacy
2. Select "Accessibility" 
3. Add Terminal or Python to allowed apps

## Advanced Usage

### Custom Prompts

Create specialized prompts for different use cases:

- **Grammar Check**: "Fix grammar and spelling errors in this text"
- **Tone Adjustment**: "Make this message more friendly and approachable"
- **Summarization**: "Provide a concise summary of this content"
- **Translation**: "Translate this to [language] while maintaining the tone"

### Integration Tips

- Use with email clients (Mail, Outlook, Gmail)
- Enhance messaging apps (Slack, Teams, Messages)
- Improve document writing (Word, Google Docs, Notion)
- Code documentation (VS Code, Xcode, any editor)

## Privacy & Security

- **Local Processing**: All AI processing happens locally via Ollama
- **No Cloud Sending**: Your data never leaves your machine
- **Local Storage**: History stored in local SQLite database
- **Open Source**: Full source code available for inspection

## Performance Tips

- **Model Selection**: Smaller models (phi) are faster, larger models (llama2) are more capable
- **Context Length**: Shorter clipboard content processes faster
- **Hardware**: More RAM allows for larger models and faster processing

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly on macOS
5. Submit a pull request

## License

[Add your license here]

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review Ollama documentation
3. Open an issue on GitHub

---

**Note**: This application is designed specifically for macOS and requires Python 3.7+ and Ollama to be installed. 