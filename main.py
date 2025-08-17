#!/usr/bin/env python3
"""
macOS Intelligent Writing Assistant
A Python + Tkinter + Ollama CLI writing assistant with hotkey triggers and clipboard integration
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import json
import sqlite3
import subprocess
import threading
import time
from datetime import datetime
import pyperclip
from pynput import keyboard
import os
import sys

class DatabaseManager:
    """Manages SQLite database for conversation history"""
    
    def __init__(self, db_path="writing_assistant.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with necessary tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                context TEXT,
                prompt TEXT NOT NULL,
                response TEXT NOT NULL,
                session_id TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def save_conversation(self, context, prompt, response, session_id):
        """Save a conversation to the database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        timestamp = datetime.now().isoformat()
        cursor.execute('''
            INSERT INTO conversations (timestamp, context, prompt, response, session_id)
            VALUES (?, ?, ?, ?, ?)
        ''', (timestamp, context, prompt, response, session_id))
        
        conn.commit()
        conn.close()
    
    def get_conversation_history(self, session_id, limit=10):
        """Get conversation history for a session"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT timestamp, context, prompt, response 
            FROM conversations 
            WHERE session_id = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (session_id, limit))
        
        results = cursor.fetchall()
        conn.close()
        return list(reversed(results))  # Return in chronological order
    
    def get_all_conversations(self, limit=50):
        """Get all conversations for history view"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, timestamp, context, prompt, response, session_id
            FROM conversations 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
        
        results = cursor.fetchall()
        conn.close()
        return results
    
    def save_setting(self, key, value):
        """Save a setting to the database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO settings (key, value)
            VALUES (?, ?)
        ''', (key, value))
        
        conn.commit()
        conn.close()
    
    def get_setting(self, key, default=None):
        """Get a setting from the database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT value FROM settings WHERE key = ?', (key,))
        result = cursor.fetchone()
        conn.close()
        
        return result[0] if result else default

class OllamaManager:
    """Manages communication with Ollama CLI"""
    
    def __init__(self):
        self.model = "llama2"  # Default model
        self.check_ollama_installation()
    
    def check_ollama_installation(self):
        """Check if Ollama is installed and running"""
        try:
            result = subprocess.run(['ollama', 'list'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                raise Exception("Ollama not running")
        except Exception as e:
            messagebox.showerror("Ollama Error", 
                               f"Ollama is not installed or not running.\n"
                               f"Please install Ollama and ensure it's running.\n"
                               f"Error: {str(e)}")
    
    def set_model(self, model_name):
        """Set the Ollama model to use"""
        self.model = model_name
    
    def generate_response(self, prompt, context="", conversation_history=None, system_prompt=""):
        """Generate response using Ollama CLI"""
        try:
            # Build the full prompt with context and history
            full_prompt = self._build_full_prompt(prompt, context, conversation_history, system_prompt)
            
            # Call Ollama CLI with standard format
            process = subprocess.Popen(
                ['ollama', 'run', self.model],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            stdout, stderr = process.communicate(input=full_prompt, timeout=60)
            
            if process.returncode != 0:
                raise Exception(f"Ollama error: {stderr}")
            
            # Clean the response to remove thinking patterns
            return self._clean_response(stdout.strip())
            
        except subprocess.TimeoutExpired:
            process.kill()
            raise Exception("Ollama request timed out")
        except Exception as e:
            raise Exception(f"Error generating response: {str(e)}")
    
    def _clean_response(self, response):
        """Clean the response to remove thinking blocks and other patterns"""
        import re
        
        # First, remove the specific "Thinking..." to "...done thinking." blocks
        # This regex matches the thinking block including all content between
        thinking_pattern = r'(?i)thinking\..*?\.\.\.done thinking\.'
        response = re.sub(thinking_pattern, '', response, flags=re.DOTALL)
        
        # Also handle variations like "Thinking:" or just "Thinking" blocks
        thinking_variations = [
            r'(?i)thinking:.*?(?=\n\n|\n[A-Z]|\n\*|\n-|\n\d+\.|\Z)',  # Thinking: until next paragraph/list/etc
            r'(?i)^thinking\s*\n.*?(?=\n\n|\n[A-Z]|\n\*|\n-|\n\d+\.|\Z)',  # Thinking on its own line
            r'(?i)let me think.*?(?=\n\n|\n[A-Z]|\n\*|\n-|\n\d+\.|\Z)',  # Let me think variations
        ]
        
        for pattern in thinking_variations:
            response = re.sub(pattern, '', response, flags=re.DOTALL | re.MULTILINE)
        
        # Remove other common reasoning patterns at the start of lines
        reasoning_patterns = [
            r'(?i)^(analysis|reasoning|approach|strategy|let me|i think|i need|i should|first,|second,|third,|looking at|considering|based on).*?\n',
            r'(?i)^(here\'s my|my approach|step by step).*?\n',
        ]
        
        for pattern in reasoning_patterns:
            response = re.sub(pattern, '', response, flags=re.MULTILINE)
        
        # Clean up the result
        lines = response.split('\n')
        cleaned_lines = []
        
        for line in lines:
            stripped_line = line.strip()
            
            # Skip empty lines at the beginning
            if not cleaned_lines and not stripped_line:
                continue
            
            # Skip lines that are just punctuation or very short reasoning fragments
            if stripped_line and not re.match(r'^[.,:;!?-]*$', stripped_line):
                cleaned_lines.append(line)
        
        # Join lines and clean up whitespace
        result = '\n'.join(cleaned_lines).strip()
        
        # Remove multiple consecutive newlines (more than 2)
        result = re.sub(r'\n\s*\n\s*\n+', '\n\n', result)
        
        # Remove leading/trailing whitespace from each line while preserving structure
        lines = result.split('\n')
        result = '\n'.join(line.rstrip() for line in lines)
        
        return result.strip()
    
    def _build_full_prompt(self, prompt, context="", conversation_history=None, system_prompt=""):
        """Build the full prompt with context and conversation history"""
        full_prompt = ""
        
        # Add system prompt if provided
        if system_prompt:
            full_prompt += f"System: {system_prompt}\n\n"
        else:
            full_prompt += "System: You are a helpful writing assistant. Provide a short plain-text response. Do not use markdown tables, bullet points, or step-by-step formatting.\n\n"
        
        if context:
            full_prompt += f"Context from clipboard:\n{context}\n\n"
        
        if conversation_history:
            full_prompt += "Previous conversation:\n"
            for _, _, prev_prompt, prev_response in conversation_history[-3:]:  # Last 3 exchanges
                full_prompt += f"User: {prev_prompt}\nAssistant: {prev_response}\n\n"
        
        full_prompt += f"User: {prompt}\n\n"
        full_prompt += "Assistant:"
        
        return full_prompt
    
    def get_available_models(self):
        """Get list of available Ollama models"""
        try:
            result = subprocess.run(['ollama', 'list'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')[1:]  # Skip header
                models = [line.split()[0] for line in lines if line.strip()]
                return models
            return [self.model]
        except:
            return [self.model]

class HotkeyManager:
    """Manages global hotkeys using pynput"""
    
    def __init__(self, callback):
        self.callback = callback
        self.hotkey = '<cmd>+<shift>+g'  # Default hotkey
        self.listener = None
        self.start_listener()
    
    def start_listener(self):
        """Start the global hotkey listener"""
        try:
            if self.listener:
                self.listener.stop()
            
            self.listener = keyboard.GlobalHotKeys({
                self.hotkey: self.callback
            })
            self.listener.start()
        except Exception as e:
            print(f"Error starting hotkey listener: {e}")
    
    def set_hotkey(self, new_hotkey):
        """Change the hotkey combination"""
        self.hotkey = new_hotkey
        self.start_listener()
    
    def stop(self):
        """Stop the hotkey listener"""
        if self.listener:
            self.listener.stop()

class WritingAssistantGUI:
    """Main GUI application"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("macOS Writing Assistant")
        self.root.geometry("800x600")
        self.root.configure(bg='#f0f0f0')
        
        # Initialize managers
        self.db_manager = DatabaseManager()
        self.ollama_manager = OllamaManager()
        self.hotkey_manager = HotkeyManager(self.show_assistant)
        
        # Session management
        self.current_session_id = self.generate_session_id()
        self.conversation_history = []
        
        # GUI state
        self.is_visible = False
        self.setup_gui()
        self.load_settings()
        
        # Hide window initially
        self.root.withdraw()
        
        # Handle window closing
        self.root.protocol("WM_DELETE_WINDOW", self.hide_assistant)
    
    def generate_session_id(self):
        """Generate a unique session ID"""
        return f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    def setup_gui(self):
        """Setup the main GUI"""
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Main assistant tab
        self.setup_assistant_tab()
        
        # Settings tab
        self.setup_settings_tab()
        
        # History tab
        self.setup_history_tab()
    
    def setup_assistant_tab(self):
        """Setup the main assistant tab"""
        assistant_frame = ttk.Frame(self.notebook)
        self.notebook.add(assistant_frame, text="Assistant")
        
        # Context display
        ttk.Label(assistant_frame, text="Clipboard Context:").pack(anchor='w', pady=(5, 0))
        self.context_text = scrolledtext.ScrolledText(
            assistant_frame, height=4, wrap='word', state='disabled'
        )
        self.context_text.pack(fill='x', pady=(0, 10))
        
        # Prompt input
        ttk.Label(assistant_frame, text="Your Request:").pack(anchor='w')
        self.prompt_text = scrolledtext.ScrolledText(
            assistant_frame, height=3, wrap='word'
        )
        self.prompt_text.pack(fill='x', pady=(0, 10))
        
        # Buttons frame
        buttons_frame = ttk.Frame(assistant_frame)
        buttons_frame.pack(fill='x', pady=(0, 10))
        
        ttk.Button(buttons_frame, text="Generate", 
                  command=self.generate_response).pack(side='left', padx=(0, 5))
        ttk.Button(buttons_frame, text="Clear", 
                  command=self.clear_inputs).pack(side='left', padx=(0, 5))
        ttk.Button(buttons_frame, text="Copy Response", 
                  command=self.copy_response).pack(side='left', padx=(0, 5))
        ttk.Button(buttons_frame, text="Insert & Hide", 
                  command=self.insert_and_hide).pack(side='left')
        
        # Response display
        ttk.Label(assistant_frame, text="Generated Response:").pack(anchor='w')
        self.response_text = scrolledtext.ScrolledText(
            assistant_frame, height=12, wrap='word', state='disabled'
        )
        self.response_text.pack(fill='both', expand=True)
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(assistant_frame, textvariable=self.status_var, 
                              relief='sunken', anchor='w')
        status_bar.pack(fill='x', pady=(5, 0))
    
    def setup_settings_tab(self):
        """Setup the settings tab"""
        settings_frame = ttk.Frame(self.notebook)
        self.notebook.add(settings_frame, text="Settings")
        
        # Hotkey settings
        hotkey_frame = ttk.LabelFrame(settings_frame, text="Hotkey Settings", padding=10)
        hotkey_frame.pack(fill='x', pady=(0, 10))
        
        ttk.Label(hotkey_frame, text="Activation Hotkey:").grid(row=0, column=0, sticky='w')
        self.hotkey_var = tk.StringVar(value="<cmd>+<shift>+g")
        hotkey_entry = ttk.Entry(hotkey_frame, textvariable=self.hotkey_var, width=20)
        hotkey_entry.grid(row=0, column=1, padx=(10, 0))
        ttk.Button(hotkey_frame, text="Apply", 
                  command=self.apply_hotkey).grid(row=0, column=2, padx=(10, 0))
        
        # Model settings
        model_frame = ttk.LabelFrame(settings_frame, text="Ollama Settings", padding=10)
        model_frame.pack(fill='x', pady=(0, 10))
        
        ttk.Label(model_frame, text="Model:").grid(row=0, column=0, sticky='w')
        self.model_var = tk.StringVar()
        model_combo = ttk.Combobox(model_frame, textvariable=self.model_var, width=20)
        model_combo.grid(row=0, column=1, padx=(10, 0))
        model_combo['values'] = self.ollama_manager.get_available_models()
        model_combo.set(self.ollama_manager.model)
        ttk.Button(model_frame, text="Apply", 
                  command=self.apply_model).grid(row=0, column=2, padx=(10, 0))
        
        # System prompt settings
        system_frame = ttk.LabelFrame(settings_frame, text="System Prompt", padding=10)
        system_frame.pack(fill='x', pady=(0, 10))
        
        ttk.Label(system_frame, text="Custom System Prompt:").pack(anchor='w', pady=(0, 5))
        self.system_prompt_text = scrolledtext.ScrolledText(
            system_frame, height=4, wrap='word'
        )
        self.system_prompt_text.pack(fill='x', pady=(0, 10))
        
        # System prompt buttons
        system_buttons_frame = ttk.Frame(system_frame)
        system_buttons_frame.pack(fill='x')
        
        ttk.Button(system_buttons_frame, text="Apply System Prompt", 
                  command=self.apply_system_prompt).pack(side='left', padx=(0, 5))
        ttk.Button(system_buttons_frame, text="Reset to Default", 
                  command=self.reset_system_prompt).pack(side='left', padx=(0, 5))
        ttk.Button(system_buttons_frame, text="Load Presets", 
                  command=self.show_system_prompt_presets).pack(side='left')
        
        # Session settings
        session_frame = ttk.LabelFrame(settings_frame, text="Session Settings", padding=10)
        session_frame.pack(fill='x')
        
        ttk.Button(session_frame, text="New Session", 
                  command=self.new_session).pack(side='left', padx=(0, 10))
        ttk.Label(session_frame, text=f"Current: {self.current_session_id}").pack(side='left')
    
    def setup_history_tab(self):
        """Setup the history tab"""
        history_frame = ttk.Frame(self.notebook)
        self.notebook.add(history_frame, text="History")
        
        # History controls
        controls_frame = ttk.Frame(history_frame)
        controls_frame.pack(fill='x', pady=(0, 10))
        
        ttk.Button(controls_frame, text="Refresh", 
                  command=self.refresh_history).pack(side='left', padx=(0, 5))
        ttk.Button(controls_frame, text="Delete Selected", 
                  command=self.delete_selected_history).pack(side='left', padx=(0, 5))
        ttk.Button(controls_frame, text="Delete Multiple", 
                  command=self.delete_multiple_history).pack(side='left', padx=(0, 5))
        ttk.Button(controls_frame, text="Clear All History", 
                  command=self.clear_history).pack(side='left')
        
        # History list with frame for better layout
        history_list_frame = ttk.Frame(history_frame)
        history_list_frame.pack(fill='both', expand=True)
        
        self.history_tree = ttk.Treeview(history_list_frame, columns=('id', 'timestamp', 'prompt', 'session'), 
                                        show='headings', height=20, selectmode='extended')
        self.history_tree.heading('id', text='ID')
        self.history_tree.heading('timestamp', text='Timestamp')
        self.history_tree.heading('prompt', text='Prompt')
        self.history_tree.heading('session', text='Session')
        
        self.history_tree.column('id', width=50)
        self.history_tree.column('timestamp', width=150)
        self.history_tree.column('prompt', width=350)
        self.history_tree.column('session', width=200)
        
        scrollbar = ttk.Scrollbar(history_list_frame, orient='vertical', command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=scrollbar.set)
        
        self.history_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Bind events
        self.history_tree.bind('<Double-1>', self.view_history_details)
        self.history_tree.bind('<Button-1>', self.on_history_select)
    
    def show_assistant(self):
        """Show the assistant window and load clipboard content"""
        if not self.is_visible:
            # Get clipboard content
            try:
                clipboard_content = pyperclip.paste()
                self.update_context(clipboard_content)
            except Exception as e:
                self.update_context(f"Error reading clipboard: {str(e)}")
            
            # Show window
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            self.prompt_text.focus_set()
            self.is_visible = True
            self.status_var.set("Assistant activated - Clipboard loaded")
    
    def hide_assistant(self):
        """Hide the assistant window"""
        self.root.withdraw()
        self.is_visible = False
        self.status_var.set("Assistant hidden")
    
    def update_context(self, content):
        """Update the context display with clipboard content"""
        self.context_text.config(state='normal')
        self.context_text.delete(1.0, tk.END)
        self.context_text.insert(1.0, content[:1000] + "..." if len(content) > 1000 else content)
        self.context_text.config(state='disabled')
    
    def generate_response(self):
        """Generate response using Ollama"""
        prompt = self.prompt_text.get(1.0, tk.END).strip()
        if not prompt:
            messagebox.showwarning("Warning", "Please enter a prompt")
            return
        
        context = self.context_text.get(1.0, tk.END).strip()
        
        # Show loading status
        self.status_var.set("Generating response...")
        self.root.update()
        
        # Get system prompt
        system_prompt = self.system_prompt_text.get(1.0, tk.END).strip()
        
        # Generate response in a separate thread
        threading.Thread(target=self._generate_response_thread, 
                        args=(prompt, context, system_prompt), daemon=True).start()
    
    def _generate_response_thread(self, prompt, context, system_prompt=""):
        """Generate response in a separate thread"""
        try:
            response = self.ollama_manager.generate_response(
                prompt, context, self.conversation_history, system_prompt
            )
            
            # Update GUI in main thread
            self.root.after(0, self._update_response, prompt, context, response)
            
        except Exception as e:
            self.root.after(0, self._show_error, str(e))
    
    def _update_response(self, prompt, context, response):
        """Update the response display"""
        self.response_text.config(state='normal')
        self.response_text.delete(1.0, tk.END)
        self.response_text.insert(1.0, response)
        self.response_text.config(state='disabled')
        
        # Save to database and history
        self.db_manager.save_conversation(context, prompt, response, self.current_session_id)
        self.conversation_history.append((datetime.now().isoformat(), context, prompt, response))
        
        self.status_var.set("Response generated successfully")
    
    def _show_error(self, error_message):
        """Show error message"""
        self.status_var.set(f"Error: {error_message}")
        messagebox.showerror("Error", error_message)
    
    def clear_inputs(self):
        """Clear input fields"""
        self.prompt_text.delete(1.0, tk.END)
        self.response_text.config(state='normal')
        self.response_text.delete(1.0, tk.END)
        self.response_text.config(state='disabled')
        self.status_var.set("Inputs cleared")
    
    def copy_response(self):
        """Copy response to clipboard"""
        response = self.response_text.get(1.0, tk.END).strip()
        if response:
            pyperclip.copy(response)
            self.status_var.set("Response copied to clipboard")
        else:
            messagebox.showwarning("Warning", "No response to copy")
    
    def insert_and_hide(self):
        """Copy response to clipboard and hide assistant for auto-insertion"""
        response = self.response_text.get(1.0, tk.END).strip()
        if response:
            pyperclip.copy(response)
            self.hide_assistant()
            self.status_var.set("Response copied - paste with Cmd+V")
        else:
            messagebox.showwarning("Warning", "No response to insert")
    
    def apply_hotkey(self):
        """Apply new hotkey setting"""
        new_hotkey = self.hotkey_var.get()
        try:
            self.hotkey_manager.set_hotkey(new_hotkey)
            self.db_manager.save_setting('hotkey', new_hotkey)
            self.status_var.set(f"Hotkey updated to: {new_hotkey}")
        except Exception as e:
            messagebox.showerror("Error", f"Invalid hotkey: {str(e)}")
    
    def apply_model(self):
        """Apply new model setting"""
        new_model = self.model_var.get()
        self.ollama_manager.set_model(new_model)
        self.db_manager.save_setting('model', new_model)
        self.status_var.set(f"Model updated to: {new_model}")
    
    def apply_system_prompt(self):
        """Apply new system prompt setting"""
        system_prompt = self.system_prompt_text.get(1.0, tk.END).strip()
        self.db_manager.save_setting('system_prompt', system_prompt)
        self.status_var.set("System prompt updated")
    
    def reset_system_prompt(self):
        """Reset system prompt to default"""
        default_prompt = "You are a helpful writing assistant. Provide a short plain-text response. Do not use markdown tables, bullet points, or step-by-step formatting."
        self.system_prompt_text.delete(1.0, tk.END)
        self.system_prompt_text.insert(1.0, default_prompt)
        self.db_manager.save_setting('system_prompt', default_prompt)
        self.status_var.set("System prompt reset to default")
    
    def show_system_prompt_presets(self):
        """Show system prompt presets window"""
        presets_window = tk.Toplevel(self.root)
        presets_window.title("System Prompt Presets")
        presets_window.geometry("600x400")
        presets_window.configure(bg='#f0f0f0')
        
        # Presets list
        presets = {
            "Default Writing Assistant": "You are a helpful writing assistant. Provide a short plain-text response. Do not use markdown tables, bullet points, or step-by-step formatting.",
            
            "Professional Email": "You are a professional email writing assistant. Help users write clear, concise, and professional emails. Focus on proper tone, structure, and business etiquette.",
            
            "Creative Writing": "You are a creative writing assistant. Help users with storytelling, character development, plot structure, and creative expression. Be imaginative and inspiring.",
            
            "Academic Writing": "You are an academic writing assistant. Help users with research papers, essays, citations, and scholarly writing. Focus on clarity, evidence, and proper academic style.",
            
            "Technical Documentation": "You are a technical writing assistant. Help users create clear, accurate, and well-structured technical documentation, manuals, and guides.",
            
            "Casual/Friendly": "You are a friendly writing assistant. Help users write in a casual, conversational tone while maintaining clarity and helpfulness.",
            
            "Grammar & Style": "You are a grammar and style expert. Focus on correcting errors, improving sentence structure, and enhancing writing clarity and flow.",
            
            "Concise & Direct": "You are a concise writing assistant. Help users write brief, direct, and to-the-point content. Eliminate unnecessary words and improve clarity."
        }
        
        # Instructions
        ttk.Label(presets_window, text="Select a preset to load into the system prompt:").pack(pady=10)
        
        # Presets listbox with scrollbar
        frame = ttk.Frame(presets_window)
        frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        listbox = tk.Listbox(frame, height=15)
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)
        
        for preset_name in presets.keys():
            listbox.insert(tk.END, preset_name)
        
        listbox.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Preview area
        ttk.Label(presets_window, text="Preview:").pack(pady=(10, 5))
        preview_text = scrolledtext.ScrolledText(presets_window, height=6, wrap='word', state='disabled')
        preview_text.pack(fill='x', padx=10, pady=(0, 10))
        
        def on_preset_select(event):
            selection = listbox.curselection()
            if selection:
                preset_name = listbox.get(selection[0])
                preview_text.config(state='normal')
                preview_text.delete(1.0, tk.END)
                preview_text.insert(1.0, presets[preset_name])
                preview_text.config(state='disabled')
        
        def load_preset():
            selection = listbox.curselection()
            if selection:
                preset_name = listbox.get(selection[0])
                self.system_prompt_text.delete(1.0, tk.END)
                self.system_prompt_text.insert(1.0, presets[preset_name])
                presets_window.destroy()
                self.status_var.set(f"Loaded preset: {preset_name}")
        
        listbox.bind('<<ListboxSelect>>', on_preset_select)
        
        # Buttons
        button_frame = ttk.Frame(presets_window)
        button_frame.pack(pady=10)
        
        ttk.Button(button_frame, text="Load Selected", command=load_preset).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Cancel", command=presets_window.destroy).pack(side='left', padx=5)
    
    def new_session(self):
        """Start a new conversation session"""
        self.current_session_id = self.generate_session_id()
        self.conversation_history = []
        self.status_var.set(f"New session started: {self.current_session_id}")
    
    def refresh_history(self):
        """Refresh the history display"""
        # Clear existing items
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        
        # Load history from database
        history = self.db_manager.get_all_conversations()
        for item in history:
            id_, timestamp, context, prompt, response, session_id = item
            # Format timestamp
            dt = datetime.fromisoformat(timestamp)
            formatted_time = dt.strftime('%Y-%m-%d %H:%M')
            # Truncate prompt for display
            display_prompt = prompt[:50] + "..." if len(prompt) > 50 else prompt
            
            # Store the database ID as the first column (hidden in display but accessible)
            self.history_tree.insert('', 'end', values=(id_, formatted_time, display_prompt, session_id))
    
    def view_history_details(self, event):
        """View details of selected history item"""
        selection = self.history_tree.selection()
        if not selection:
            return
        
        # Get the database ID from the first column
        item = self.history_tree.item(selection[0])
        db_id = item['values'][0]
        
        # Create details window
        details_window = tk.Toplevel(self.root)
        details_window.title("Conversation Details")
        details_window.geometry("600x400")
        
        # Details content
        details_text = scrolledtext.ScrolledText(details_window, wrap='word')
        details_text.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Find and display the full conversation by ID
        history = self.db_manager.get_all_conversations()
        for item in history:
            id_, ts, context, prompt, response, session_id = item
            if id_ == db_id:
                details_text.insert(tk.END, f"ID: {id_}\n")
                details_text.insert(tk.END, f"Timestamp: {ts}\n")
                details_text.insert(tk.END, f"Session: {session_id}\n")
                details_text.insert(tk.END, f"\nContext:\n{context}\n")
                details_text.insert(tk.END, f"\nPrompt:\n{prompt}\n")
                details_text.insert(tk.END, f"\nResponse:\n{response}\n")
                break
        
        details_text.config(state='disabled')
    
    def on_history_select(self, event):
        """Handle history item selection"""
        selection = self.history_tree.selection()
        if selection:
            count = len(selection)
            if count == 1:
                self.status_var.set("1 history item selected")
            else:
                self.status_var.set(f"{count} history items selected")
    
    def delete_selected_history(self):
        """Delete the currently selected history item"""
        selection = self.history_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a history item to delete.")
            return
        
        if len(selection) == 1:
            # Single item deletion
            item = self.history_tree.item(selection[0])
            db_id = item['values'][0]
            prompt_preview = item['values'][2]  # Truncated prompt for display
            
            if messagebox.askyesno("Confirm Deletion", 
                                 f"Are you sure you want to delete this conversation?\n\n"
                                 f"Prompt: {prompt_preview}"):
                self._delete_history_by_id(db_id)
                self.refresh_history()
                self.status_var.set("History item deleted")
        else:
            # Multiple items selected, redirect to multiple deletion
            self.delete_multiple_history()
    
    def delete_multiple_history(self):
        """Delete multiple selected history items"""
        selection = self.history_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select history items to delete.")
            return
        
        count = len(selection)
        if messagebox.askyesno("Confirm Multiple Deletion", 
                             f"Are you sure you want to delete {count} conversation(s)?\n\n"
                             f"This action cannot be undone."):
            
            # Collect all database IDs
            db_ids = []
            for item_id in selection:
                item = self.history_tree.item(item_id)
                db_ids.append(item['values'][0])
            
            # Delete all selected items
            for db_id in db_ids:
                self._delete_history_by_id(db_id)
            
            self.refresh_history()
            self.status_var.set(f"{count} history items deleted")
    
    def _delete_history_by_id(self, db_id):
        """Delete a single history item by database ID"""
        conn = sqlite3.connect(self.db_manager.db_path)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM conversations WHERE id = ?', (db_id,))
        conn.commit()
        conn.close()
    
    def clear_history(self):
        """Clear all conversation history"""
        if messagebox.askyesno("Confirm", "Are you sure you want to clear all history?"):
            conn = sqlite3.connect(self.db_manager.db_path)
            cursor = conn.cursor()
            cursor.execute('DELETE FROM conversations')
            conn.commit()
            conn.close()
            self.refresh_history()
            self.status_var.set("History cleared")
    
    def load_settings(self):
        """Load saved settings"""
        # Load hotkey
        saved_hotkey = self.db_manager.get_setting('hotkey', '<cmd>+<shift>+g')
        self.hotkey_var.set(saved_hotkey)
        self.hotkey_manager.set_hotkey(saved_hotkey)
        
        # Load model
        saved_model = self.db_manager.get_setting('model', 'llama2')
        self.model_var.set(saved_model)
        self.ollama_manager.set_model(saved_model)
        
        # Load system prompt
        default_system_prompt = "You are a helpful writing assistant. Provide a short plain-text response. Do not use markdown tables, bullet points, or step-by-step formatting."
        saved_system_prompt = self.db_manager.get_setting('system_prompt', default_system_prompt)
        self.system_prompt_text.delete(1.0, tk.END)
        self.system_prompt_text.insert(1.0, saved_system_prompt)
    
    def run(self):
        """Run the application"""
        print("Writing Assistant started. Use the configured hotkey to activate.")
        print(f"Current hotkey: {self.hotkey_manager.hotkey}")
        print("Close this terminal or press Ctrl+C to quit.")
        
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            print("\nShutting down...")
        finally:
            self.hotkey_manager.stop()

def main():
    """Main entry point"""
    if sys.platform != 'darwin':
        print("This application is designed for macOS only.")
        sys.exit(1)
    
    try:
        app = WritingAssistantGUI()
        app.run()
    except Exception as e:
        print(f"Error starting application: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 