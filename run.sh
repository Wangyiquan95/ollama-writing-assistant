#!/bin/bash

# macOS Writing Assistant Launcher Script

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if we're on macOS
if [[ "$OSTYPE" != "darwin"* ]]; then
    print_error "This script is designed for macOS only!"
    exit 1
fi

print_status "Starting macOS Writing Assistant..."

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed. Please install Python 3.7 or later."
    exit 1
fi

# Check Python version
PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
REQUIRED_VERSION="3.7"

if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    print_error "Python $PYTHON_VERSION found, but Python $REQUIRED_VERSION or later is required."
    exit 1
fi

print_success "Python $PYTHON_VERSION detected"

# Check if Ollama is installed
if ! command -v ollama &> /dev/null; then
    print_error "Ollama is not installed!"
    echo "Please install Ollama first:"
    echo "  curl -fsSL https://ollama.ai/install.sh | sh"
    echo "  or: brew install ollama"
    exit 1
fi

print_success "Ollama is installed"

# Check if Ollama is running
if ! ollama list &> /dev/null; then
    print_warning "Ollama service is not running. Starting Ollama..."
    ollama serve &
    OLLAMA_PID=$!
    sleep 3
    
    # Check if Ollama started successfully
    if ! ollama list &> /dev/null; then
        print_error "Failed to start Ollama service"
        exit 1
    fi
    
    print_success "Ollama service started"
else
    print_success "Ollama service is running"
fi

# Check if any models are available
MODELS=$(ollama list | tail -n +2 | wc -l)
if [ "$MODELS" -eq 0 ]; then
    print_warning "No Ollama models found. Downloading llama2..."
    ollama pull llama2
    if [ $? -eq 0 ]; then
        print_success "llama2 model downloaded successfully"
    else
        print_error "Failed to download llama2 model"
        exit 1
    fi
else
    print_success "$MODELS Ollama model(s) available"
fi

# Install Python dependencies if requirements.txt exists
if [ -f "requirements.txt" ]; then
    print_status "Installing Python dependencies..."
    
    # Check if virtual environment should be used
    if [ ! -d "venv" ]; then
        print_status "Creating virtual environment..."
        python3 -m venv venv
    fi
    
    # Activate virtual environment
    source venv/bin/activate
    
    # Install dependencies
    pip install -r requirements.txt
    
    if [ $? -eq 0 ]; then
        print_success "Dependencies installed successfully"
    else
        print_error "Failed to install dependencies"
        exit 1
    fi
else
    print_warning "requirements.txt not found. Installing dependencies manually..."
    pip3 install tkinter pynput pyperclip requests
fi

# Check accessibility permissions
print_status "Checking accessibility permissions..."
print_warning "The app may need accessibility permissions to work properly."
print_warning "If hotkeys don't work, please:"
print_warning "1. Go to System Preferences → Security & Privacy → Privacy"
print_warning "2. Select 'Accessibility'"
print_warning "3. Add Terminal or Python to allowed apps"

# Run the application
print_status "Starting Writing Assistant..."
print_success "Application is starting..."
print_success "Use Cmd+Shift+G (default) to activate the assistant"
print_success "Press Ctrl+C in this terminal to quit"

# Run with virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
    python main.py
else
    python3 main.py
fi

# Cleanup
if [ ! -z "$OLLAMA_PID" ]; then
    print_status "Stopping Ollama service..."
    kill $OLLAMA_PID 2>/dev/null || true
fi

print_success "Writing Assistant stopped" 