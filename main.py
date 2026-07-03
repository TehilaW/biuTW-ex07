import customtkinter as ctk
import queue
import threading
import os
from chat_engine import ChatEngine
import config_manager as cfg
from gui_components import ChatBubble, LoadingIndicator

class OllamaChatApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Load settings
        self.config = cfg.load_config()
        
        # Initialize Chat Engine
        self.engine = ChatEngine(
            api_url=self.config["api_url"],
            api_key=self.config["api_key"],
            model_name=self.config["model_name"]
        )

        # Queue for thread communication
        self.event_queue = queue.Queue()
        self.current_stream_bubble = None
        self.current_stream_text = ""

        # Set up Window
        self.title("צ'אט Ollama מקומי - BIU")
        self.geometry("1050x700")
        
        # Apply theme
        ctk.set_appearance_mode(self.config.get("theme", "Dark"))
        ctk.set_default_color_theme("blue")
        
        # Set layout structure
        self.grid_columnconfigure(0, weight=1)  # Sidebar (collapsible-like or fixed size)
        self.grid_columnconfigure(1, weight=4)  # Chat Panel
        self.grid_rowconfigure(0, weight=1)

        # ---------------- GUI COMPONENTS ----------------
        self.create_sidebar()
        self.create_chat_panel()

        # Start periodic queue checking
        self.check_queue()

        # Fetch models and test connection at startup (async)
        self.refresh_models_async()
        self.test_connection_async()

    def create_sidebar(self):
        sidebar = ctk.CTkFrame(self, width=280, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(12, weight=1) # Spacer row

        # Title
        title_lbl = ctk.CTkLabel(
            sidebar, 
            text="צ'אט Ollama מקומי", 
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#3b82f6"
        )
        title_lbl.grid(row=0, column=0, padx=20, pady=(20, 5), sticky="w")
        
        subtitle_lbl = ctk.CTkLabel(
            sidebar, 
            text="BIU - תרגיל 7", 
            font=ctk.CTkFont(size=11, slant="italic"),
            text_color="#71717a"
        )
        subtitle_lbl.grid(row=1, column=0, padx=20, pady=(0, 15), sticky="w")

        # Connection Status Line
        self.status_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        self.status_frame.grid(row=2, column=0, padx=20, pady=(0, 15), sticky="ew")
        
        self.status_dot = ctk.CTkLabel(
            self.status_frame, 
            text="●", 
            font=ctk.CTkFont(size=16),
            text_color="#e11d48" # Start red (disconnected)
        )
        self.status_dot.pack(side="left", padx=(0, 5))
        
        self.status_lbl = ctk.CTkLabel(
            self.status_frame, 
            text="בודק חיבור...", 
            font=ctk.CTkFont(size=12),
            text_color="#a1a1aa"
        )
        self.status_lbl.pack(side="left")

        # Config Inputs
        # 1. API URL
        url_lbl = ctk.CTkLabel(sidebar, text="כתובת שרת API:", font=ctk.CTkFont(size=12, weight="bold"))
        url_lbl.grid(row=3, column=0, padx=20, pady=(5, 2), sticky="w")
        
        self.url_entry = ctk.CTkEntry(sidebar, placeholder_text="http://localhost:11434")
        self.url_entry.insert(0, self.config["api_url"])
        self.url_entry.grid(row=4, column=0, padx=20, pady=(0, 10), sticky="ew")

        # 2. API Key (Password style)
        key_lbl = ctk.CTkLabel(sidebar, text="מפתח API (אופציונלי):", font=ctk.CTkFont(size=12, weight="bold"))
        key_lbl.grid(row=5, column=0, padx=20, pady=(5, 2), sticky="w")
        
        self.key_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        self.key_frame.grid(row=6, column=0, padx=20, pady=(0, 10), sticky="ew")
        self.key_frame.grid_columnconfigure(0, weight=1)
        
        self.key_entry = ctk.CTkEntry(self.key_frame, show="*", placeholder_text="אין מפתח מוגדר")
        self.key_entry.insert(0, self.config["api_key"])
        self.key_entry.grid(row=0, column=0, sticky="ew")
        
        self.show_key_var = ctk.BooleanVar(value=False)
        self.show_key_btn = ctk.CTkCheckBox(
            self.key_frame, 
            text="הצג", 
            variable=self.show_key_var, 
            command=self.toggle_key_visibility,
            width=50,
            font=ctk.CTkFont(size=10)
        )
        self.show_key_btn.grid(row=0, column=1, padx=(5, 0))

        # 3. Model Name Dropdown + Refresh Button
        model_lbl = ctk.CTkLabel(sidebar, text="בחירת מודל:", font=ctk.CTkFont(size=12, weight="bold"))
        model_lbl.grid(row=7, column=0, padx=20, pady=(5, 2), sticky="w")
        
        self.model_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        self.model_frame.grid(row=8, column=0, padx=20, pady=(0, 10), sticky="ew")
        self.model_frame.grid_columnconfigure(0, weight=1)
        
        self.model_dropdown = ctk.CTkComboBox(self.model_frame, values=["smollm2:135m"])
        self.model_dropdown.set(self.config["model_name"])
        self.model_dropdown.grid(row=0, column=0, sticky="ew")
        
        self.refresh_btn = ctk.CTkButton(
            self.model_frame, 
            text="🔄", 
            width=30, 
            height=30,
            fg_color="#27272a",
            hover_color="#3f3f46",
            command=self.refresh_models_async
        )
        self.refresh_btn.grid(row=0, column=1, padx=(5, 0))

        # 4. System Prompt
        sys_lbl = ctk.CTkLabel(sidebar, text="הנחיית מערכת (System):", font=ctk.CTkFont(size=12, weight="bold"))
        sys_lbl.grid(row=9, column=0, padx=20, pady=(5, 2), sticky="w")
        
        self.sys_prompt_box = ctk.CTkTextbox(sidebar, height=80, font=ctk.CTkFont(size=11))
        self.sys_prompt_box.insert("1.0", self.engine.system_prompt)
        self.sys_prompt_box.grid(row=10, column=0, padx=20, pady=(0, 10), sticky="ew")

        # 5. Buttons Frame
        self.btn_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        self.btn_frame.grid(row=11, column=0, padx=20, pady=(10, 10), sticky="ew")
        self.btn_frame.grid_columnconfigure(0, weight=1)

        self.test_conn_btn = ctk.CTkButton(
            self.btn_frame, 
            text="בדוק חיבור שרת", 
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            command=self.test_connection_async
        )
        self.test_conn_btn.grid(row=0, column=0, pady=(0, 5), sticky="ew")

        self.save_btn = ctk.CTkButton(
            self.btn_frame, 
            text="שמור הגדרות", 
            fg_color="#16a34a",
            hover_color="#15803d",
            command=self.save_settings
        )
        self.save_btn.grid(row=1, column=0, pady=(0, 5), sticky="ew")
        
        self.clear_btn = ctk.CTkButton(
            self.btn_frame, 
            text="נקה היסטוריית שיחה", 
            fg_color="#dc2626",
            hover_color="#b91c1c",
            command=self.clear_chat
        )
        self.clear_btn.grid(row=2, column=0, pady=(0, 5), sticky="ew")

        # Footer Version
        version_lbl = ctk.CTkLabel(sidebar, text="Version 1.0", font=ctk.CTkFont(size=9), text_color="#71717a")
        version_lbl.grid(row=13, column=0, padx=20, pady=10, sticky="s")

    def create_chat_panel(self):
        self.chat_panel = ctk.CTkFrame(self, fg_color="#121214")
        self.chat_panel.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)
        self.chat_panel.grid_columnconfigure(0, weight=1)
        self.chat_panel.grid_rowconfigure(0, weight=1) # Chat Feed scroll frame
        self.chat_panel.grid_rowconfigure(1, weight=0) # Loader indicator
        self.chat_panel.grid_rowconfigure(2, weight=0) # Message Input area

        # 1. Chat Feed scroll area
        self.feed_frame = ctk.CTkScrollableFrame(
            self.chat_panel, 
            fg_color="transparent", 
            scrollbar_button_color="#27272a",
            scrollbar_button_hover_color="#3f3f46"
        )
        self.feed_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))
        
        # Welcome message in feed
        self.show_welcome_message()

        # 2. Loading Indicator (hidden by default)
        self.loader = LoadingIndicator(self.chat_panel)
        self.loader.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        self.loader.grid_remove() # Hide initially

        # 3. Input Frame
        self.input_frame = ctk.CTkFrame(self.chat_panel, fg_color="transparent")
        self.input_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(5, 15))
        self.input_frame.grid_columnconfigure(0, weight=1)

        # Message Entry (CTkTextbox for multi-line support)
        self.msg_entry = ctk.CTkTextbox(
            self.input_frame, 
            height=60, 
            font=ctk.CTkFont(size=14),
            border_width=1,
            border_color="#27272a",
            fg_color="#1c1c1f"
        )
        self.msg_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.msg_entry.bind("<Return>", self.on_enter_key)
        
        # Send Button
        self.send_btn = ctk.CTkButton(
            self.input_frame, 
            text="שלח ➔", 
            width=100, 
            height=60,
            fg_color="#3b82f6",
            hover_color="#2563eb",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.send_message
        )
        self.send_btn.grid(row=0, column=1, sticky="ns")

    # ---------------- INTERACTION & LOGIC ----------------

    def toggle_key_visibility(self):
        if self.show_key_var.get():
            self.key_entry.configure(show="")
        else:
            self.key_entry.configure(show="*")

    def show_welcome_message(self):
        welcome_frame = ctk.CTkFrame(self.feed_frame, fg_color="#18181b", corner_radius=12, border_width=1, border_color="#27272a")
        welcome_frame.pack(fill="x", padx=15, pady=20)
        
        welcome_title = ctk.CTkLabel(
            welcome_frame, 
            text="ברוכים הבאים לצ'אט Ollama המקומי!", 
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#60a5fa",
            justify="right"
        )
        welcome_title.pack(anchor="e", padx=15, pady=(15, 5))
        
        instructions = (
            "לפני שנתחיל, ודא כי שרת ה-Ollama מותקן ורץ במחשב המקומי שלך.\n"
            "• תוכל לשנות את כתובת השרת או להגדיר מפתח API בסרגל הצד.\n"
            "• לחץ על כפתור הרענון (🔄) כדי לטעון את הדגמים המותקנים אצלך ב-Ollama.\n"
            "• הקש Enter כדי לשלוח הודעה, או Shift+Enter כדי לרדת שורה."
        )
        
        welcome_body = ctk.CTkLabel(
            welcome_frame, 
            text=instructions, 
            font=ctk.CTkFont(size=13),
            text_color="#d4d4d8",
            justify="right"
        )
        welcome_body.pack(anchor="e", padx=15, pady=(5, 15))

    def save_settings(self):
        url = self.url_entry.get().strip()
        key = self.key_entry.get().strip()
        model = self.model_dropdown.get().strip()
        theme = ctk.get_appearance_mode()
        
        self.config["api_url"] = url
        self.config["api_key"] = key
        self.config["model_name"] = model
        self.config["theme"] = theme
        
        cfg.save_config(self.config)
        self.engine.update_settings(url, key, model)
        self.engine.system_prompt = self.sys_prompt_box.get("1.0", "end-1c").strip()
        
        self.test_connection_async()
        
        # Flash visual indicator
        self.save_btn.configure(text="הגדרות נשמרו! ✔", fg_color="#15803d")
        self.after(2000, lambda: self.save_btn.configure(text="שמור הגדרות", fg_color="#16a34a"))

    def test_connection_async(self):
        self.status_dot.configure(text_color="#eab308") # Yellow (connecting)
        self.status_lbl.configure(text="מתחבר לשרת...", text_color="#eab308")
        
        self.engine.update_settings(
            self.url_entry.get().strip(),
            self.key_entry.get().strip(),
            self.model_dropdown.get().strip()
        )

        def worker():
            success, msg = self.engine.test_connection()
            self.event_queue.put(("conn_status", success, msg))
            
        threading.Thread(target=worker, daemon=True).start()

    def refresh_models_async(self):
        self.refresh_btn.configure(state="disabled", text="⏳")
        self.engine.update_settings(
            self.url_entry.get().strip(),
            self.key_entry.get().strip(),
            self.model_dropdown.get().strip()
        )

        def worker():
            models = self.engine.fetch_available_models()
            self.event_queue.put(("models_list", models))
            
        threading.Thread(target=worker, daemon=True).start()

    def on_enter_key(self, event):
        if event.state & 0x1:  # Shift pressed
            return  # Allow standard newline behavior
        else:
            self.send_message()
            return "break"  # Suppress key propagation to prevent double enter

    def send_message(self):
        prompt = self.msg_entry.get("1.0", "end-1c").strip()
        if not prompt:
            return
            
        # Disable input while waiting
        self.msg_entry.delete("1.0", "end")
        self.msg_entry.configure(state="disabled")
        self.send_btn.configure(state="disabled")
        
        # Update settings to latest GUI values
        self.engine.update_settings(
            self.url_entry.get().strip(),
            self.key_entry.get().strip(),
            self.model_dropdown.get().strip()
        )
        self.engine.system_prompt = self.sys_prompt_box.get("1.0", "end-1c").strip()

        # Display user message
        user_bubble = ChatBubble(self.feed_frame, sender="user", text=prompt)
        user_bubble.pack(fill="x", padx=10, pady=5)
        
        # Scroll to bottom
        self.scroll_to_bottom()
        
        # Show loader & Thinking bubble
        self.loader.grid()
        self.loader.start()
        
        # Initialize streaming bubble reference
        self.current_stream_text = ""
        self.current_stream_bubble = ChatBubble(self.feed_frame, sender="assistant", text="", is_streaming=True)
        self.current_stream_bubble.pack(fill="x", padx=10, pady=5)
        
        # Start streaming request in background thread
        self.engine.send_message_stream(prompt, self.event_queue)

    def scroll_to_bottom(self):
        # Schedule vertical scroll to the bottom of the feed frame
        self.after(50, lambda: self.feed_frame._parent_canvas.yview_moveto(1.0))

    def clear_chat(self):
        self.engine.clear_history()
        # Destroy all child widgets in feed frame
        for child in self.feed_frame.winfo_children():
            child.destroy()
        self.show_welcome_message()
        self.scroll_to_bottom()

    def check_queue(self):
        """Processes background thread events from the queue."""
        try:
            while True:
                event = self.event_queue.get_nowait()
                event_type = event[0]
                
                if event_type == "chunk":
                    chunk_text = event[1]
                    self.current_stream_text += chunk_text
                    if self.current_stream_bubble:
                        self.current_stream_bubble.update_text(self.current_stream_text)
                        self.scroll_to_bottom()
                        
                elif event_type == "done":
                    final_text = event[1]
                    # Stop loading animations
                    self.loader.stop()
                    self.loader.grid_remove()
                    
                    # Finalize bubble formatting (parsing markdown code blocks, etc)
                    if self.current_stream_bubble:
                        self.current_stream_bubble.finalize(final_text)
                    
                    self.current_stream_bubble = None
                    self.current_stream_text = ""
                    
                    # Re-enable inputs
                    self.msg_entry.configure(state="normal")
                    self.send_btn.configure(state="normal")
                    self.msg_entry.focus_set()
                    self.scroll_to_bottom()
                    
                elif event_type == "error":
                    error_msg = event[1]
                    self.loader.stop()
                    self.loader.grid_remove()
                    
                    # Destroy current stream bubble since request failed
                    if self.current_stream_bubble:
                        self.current_stream_bubble.destroy()
                        self.current_stream_bubble = None
                    
                    # Display error bubble
                    err_bubble = ChatBubble(self.feed_frame, sender="assistant", text=f"⚠️ שגיאה: {error_msg}")
                    err_bubble.pack(fill="x", padx=10, pady=5)
                    
                    # Re-enable inputs
                    self.msg_entry.configure(state="normal")
                    self.send_btn.configure(state="normal")
                    self.msg_entry.focus_set()
                    self.scroll_to_bottom()
                    
                elif event_type == "conn_status":
                    success = event[1]
                    msg = event[2]
                    if success:
                        self.status_dot.configure(text_color="#16a34a") # Green
                        self.status_lbl.configure(text="מחובר לשרת", text_color="#16a34a")
                    else:
                        self.status_dot.configure(text_color="#dc2626") # Red
                        self.status_lbl.configure(text="שרת כבוי", text_color="#dc2626")
                        
                elif event_type == "models_list":
                    models = event[1]
                    self.model_dropdown.configure(values=models)
                    if models:
                        # Keep selection if it exists in the new list, else set to first
                        current = self.model_dropdown.get()
                        if current not in models:
                            self.model_dropdown.set(models[0])
                    
                    self.refresh_btn.configure(state="normal", text="🔄")
                    
        except queue.Empty:
            pass
        
        # Poll again in 50ms
        self.after(50, self.check_queue)


if __name__ == "__main__":
    app = OllamaChatApp()
    app.mainloop()
