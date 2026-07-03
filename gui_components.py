import customtkinter as ctk
import time

class ChatBubble(ctk.CTkFrame):
    def __init__(self, parent, sender, text, is_streaming=False, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.sender = sender
        self.text = text
        self.is_streaming = is_streaming
        
        # Configure grid/alignment based on sender
        self.grid_columnconfigure(0, weight=1)
        
        # Outer container for the bubble
        bubble_fg = "#1e3a8a" if sender == "user" else "#27272a"  # indigo-like for user, zinc-like for assistant
        anchor_val = "e" if sender == "user" else "w"
        padx_val = (60, 10) if sender == "user" else (10, 60)
        
        self.bubble_frame = ctk.CTkFrame(
            self,
            fg_color=bubble_fg,
            corner_radius=16,
            border_width=1,
            border_color="#3b82f6" if sender == "user" else "#3f3f46"
        )
        self.bubble_frame.pack(anchor=anchor_val, padx=padx_val, pady=4, fill="both")
        
        # Header (Sender name + time)
        header_text = "אני" if sender == "user" else "עוזר AI"
        header_color = "#93c5fd" if sender == "user" else "#a1a1aa"
        
        self.header_label = ctk.CTkLabel(
            self.bubble_frame,
            text=header_text,
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=header_color
        )
        self.header_label.pack(anchor="w", padx=14, pady=(8, 2))
        
        # Content Rendering
        if self.is_streaming:
            self.stream_label = ctk.CTkLabel(
                self.bubble_frame,
                text="",
                font=ctk.CTkFont(size=14),
                text_color="#f4f4f5",
                wraplength=420,
                justify="left",
                anchor="w"
            )
            self.stream_label.pack(anchor="w", padx=14, pady=(4, 6))
        else:
            self.render_content()

    def update_text(self, new_text):
        """Update streaming text in real time."""
        if self.is_streaming:
            self.text = new_text
            self.stream_label.configure(text=new_text)

    def finalize(self, final_text):
        """Finalize streaming text and parse markdown/code blocks."""
        if self.is_streaming:
            self.is_streaming = False
            self.stream_label.destroy()
            self.text = final_text
            self.render_content()

    def render_content(self):
        parts = self.text.split("```")
        for i, part in enumerate(parts):
            if i % 2 == 0:
                # Normal Text
                if part.strip():
                    lbl = ctk.CTkLabel(
                        self.bubble_frame,
                        text=part.strip(),
                        font=ctk.CTkFont(size=14),
                        text_color="#f4f4f5",
                        wraplength=420,
                        justify="right" if self.sender == "user" else "left",
                        anchor="w"
                    )
                    lbl.pack(anchor="w", padx=14, pady=(4, 6))
            else:
                # Code Block
                self.render_code_block(part)

    def render_code_block(self, code_text):
        # Extract language if specified (e.g. python\nprint("hello"))
        lines = code_text.split("\n")
        lang = "code"
        code_content = code_text
        if lines and len(lines[0]) < 15 and not any(c in lines[0] for c in " =():[]{}"):
            lang = lines[0].strip() or "code"
            code_content = "\n".join(lines[1:])
            
        code_frame = ctk.CTkFrame(self.bubble_frame, fg_color="#09090b", corner_radius=8)
        code_frame.pack(fill="x", padx=10, pady=6, anchor="w")
        
        # Code header (Language + Copy Button)
        header = ctk.CTkFrame(code_frame, fg_color="#18181b", height=30)
        header.pack(fill="x")
        
        lang_lbl = ctk.CTkLabel(
            header,
            text=lang.upper(),
            font=ctk.CTkFont(size=10, family="Courier", weight="bold"),
            text_color="#71717a"
        )
        lang_lbl.pack(side="left", padx=10, pady=2)
        
        copy_btn = ctk.CTkButton(
            header,
            text="העתק קוד",
            font=ctk.CTkFont(size=10),
            width=60,
            height=20,
            fg_color="transparent",
            hover_color="#27272a",
            text_color="#a1a1aa",
            command=lambda: self.copy_to_clipboard(code_content)
        )
        copy_btn.pack(side="right", padx=10, pady=2)
        
        # Code text box (read-only)
        # Determine number of lines to set dynamic height
        num_lines = max(2, min(len(code_content.split("\n")), 15))
        code_box = ctk.CTkTextbox(
            code_frame,
            font=ctk.CTkFont(family="Courier", size=12),
            fg_color="transparent",
            text_color="#34d399",  # green text for code look
            height=num_lines * 18 + 10,
            wrap="none"
        )
        code_box.insert("1.0", code_content.strip())
        code_box.configure(state="disabled")
        code_box.pack(fill="x", padx=10, pady=5)

    def copy_to_clipboard(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)



class LoadingIndicator(ctk.CTkFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.bubble = ctk.CTkFrame(
            self,
            fg_color="#27272a",
            corner_radius=16,
            border_width=1,
            border_color="#3f3f46"
        )
        self.bubble.pack(anchor="w", padx=(10, 60), pady=4)
        
        self.label = ctk.CTkLabel(
            self.bubble,
            text="עוזר AI חושב . . .",
            font=ctk.CTkFont(size=13, slant="italic"),
            text_color="#a1a1aa"
        )
        self.label.pack(padx=14, pady=10)
        self.dots_state = 0
        self.animating = False

    def start(self):
        if not self.animating:
            self.animating = True
            self.animate()

    def stop(self):
        self.animating = False

    def animate(self):
        if not self.animating:
            return
        
        self.dots_state = (self.dots_state + 1) % 4
        dots = "." * self.dots_state + " " * (3 - self.dots_state)
        self.label.configure(text=f"עוזר AI חושב {dots}")
        
        self.after(400, self.animate)
