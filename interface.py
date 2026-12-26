
import customtkinter as ctk
import threading
import json
import os

from main import ask_medora

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")


class MedoraApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("MEDORA AI")
        self.geometry("1100x700")
        self.minsize(850, 550)

        self.configure(fg_color="#F2F7FA")

        os.makedirs("memory", exist_ok=True)

        self.history_file = "memory/chat_history.json"
        self.history = self.load_history()
        self.current_chat = []

        self.create_sidebar()
        self.create_chat_area()

    # LOAD SAVED HISTORY
    def load_history(self):
        try:
            with open(self.history_file, "r", encoding="utf-8") as file:
                return json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    # SAVE HISTORY
    def save_history(self):
        with open(self.history_file, "w", encoding="utf-8") as file:
            json.dump(
                self.history,
                file,
                indent=4,
                ensure_ascii=False
            )

    # SIDEBAR
    def create_sidebar(self):

        self.sidebar = ctk.CTkFrame(
            self,
            width=230,
            corner_radius=0,
            fg_color="#E5EFF4"
        )

        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        ctk.CTkLabel(
            self.sidebar,
            text="✚  MEDORA AI",
            font=("Arial", 23, "bold"),
            text_color="#087F78"
        ).pack(pady=(30, 5))

        ctk.CTkLabel(
            self.sidebar,
            text="HEALTH INTELLIGENCE",
            font=("Arial", 10, "bold"),
            text_color="#66818E"
        ).pack(pady=(0, 35))

        self.sidebar_button("＋  New Chat", self.new_chat)
        self.sidebar_button("◷  History", self.show_history)
        self.sidebar_button("✚  Conditions", self.show_conditions)
        self.sidebar_button("⌕  Medical Terms", self.show_terms)

        ctk.CTkLabel(
            self.sidebar,
            text="MEDORA AI • Version 1.1",
            font=("Arial", 10),
            text_color="#8299A3"
        ).pack(side="bottom", pady=20)

    def sidebar_button(self, text, command):

        ctk.CTkButton(
            self.sidebar,
            text=text,
            height=42,
            corner_radius=9,
            anchor="w",
            fg_color="transparent",
            hover_color="#D2E5E9",
            text_color="#294B5A",
            font=("Arial", 14),
            command=command
        ).pack(fill="x", padx=15, pady=4)

    # CHAT AREA
    def create_chat_area(self):

        self.main_area = ctk.CTkFrame(
            self,
            fg_color="#F2F7FA",
            corner_radius=0
        )

        self.main_area.pack(
            side="right",
            fill="both",
            expand=True
        )

        self.header = ctk.CTkFrame(
            self.main_area,
            fg_color="#FFFFFF",
            height=65,
            corner_radius=0
        )

        self.header.pack(fill="x")
        self.header.pack_propagate(False)

        ctk.CTkLabel(
            self.header,
            text="MEDORA AI",
            font=("Arial", 18, "bold"),
            text_color="#183B4A"
        ).pack(side="left", padx=25)

        ctk.CTkLabel(
            self.header,
            text="● Online",
            font=("Arial", 12),
            text_color="#159B78"
        ).pack(side="right", padx=25)

        self.chat = ctk.CTkScrollableFrame(
            self.main_area,
            fg_color="#F2F7FA"
        )

        self.chat.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=15
        )

        self.add_message(
            "MEDORA",
            "Hey! Welcome to MEDORA AI. "
            "What would you like to learn about today?"
        )

        self.input_area = ctk.CTkFrame(
            self.main_area,
            fg_color="#FFFFFF",
            corner_radius=15
        )

        self.input_area.pack(
            fill="x",
            padx=20,
            pady=(0, 8)
        )

        self.message_input = ctk.CTkEntry(
            self.input_area,
            placeholder_text="Ask MEDORA anything about health...",
            height=48,
            border_width=0,
            fg_color="#FFFFFF",
            text_color="#183B4A",
            font=("Arial", 14)
        )

        self.message_input.pack(
            side="left",
            fill="x",
            expand=True,
            padx=12,
            pady=8
        )

        self.message_input.bind(
            "<Return>",
            lambda event: self.send_message()
        )

        self.send_button = ctk.CTkButton(
            self.input_area,
            text="➤",
            width=48,
            height=42,
            corner_radius=10,
            fg_color="#087F78",
            hover_color="#06665F",
            command=self.send_message
        )

        self.send_button.pack(side="right", padx=8)

        ctk.CTkLabel(
            self.main_area,
            text="Educational information only • Not a medical diagnosis",
            font=("Arial", 10),
            text_color="#81949D"
        ).pack(pady=(0, 12))

    # DISPLAY MESSAGES
    def add_message(self, sender, message):

        is_ai = sender == "MEDORA"

        bubble = ctk.CTkFrame(
            self.chat,
            fg_color="#FFFFFF" if is_ai else "#DDF2EF",
            corner_radius=12
        )

        bubble.pack(
            anchor="w" if is_ai else "e",
            padx=10,
            pady=8
        )

        ctk.CTkLabel(
            bubble,
            text=sender,
            font=("Arial", 11, "bold"),
            text_color="#087F78",
            anchor="w"
        ).pack(fill="x", padx=12, pady=(9, 2))

        ctk.CTkLabel(
            bubble,
            text=message,
            font=("Arial", 13),
            text_color="#294653",
            wraplength=600,
            justify="left"
        ).pack(padx=12, pady=(2, 10))

        self.after(
            100,
            lambda: self.chat._parent_canvas.yview_moveto(1.0)
        )

    # SEND MESSAGE
    def send_message(self):

        question = self.message_input.get().strip()

        if not question:
            return

        self.message_input.delete(0, "end")

        self.add_message("YOU", question)

        self.current_chat.append({
            "question": question,
            "answer": ""
        })

        self.send_button.configure(state="disabled")

        self.thinking_message = ctk.CTkLabel(
            self.chat,
            text="MEDORA is thinking...",
            text_color="#087F78",
            font=("Arial", 12, "italic")
        )

        self.thinking_message.pack(
            anchor="w",
            padx=15,
            pady=10
        )

        threading.Thread(
            target=self.get_answer,
            args=(question, list(self.current_chat[:-1])),
            daemon=True
        ).start()

    # GET GEMINI ANSWER
    def get_answer(self, question, previous_history):

        try:
            answer = ask_medora(question, previous_history)

        except Exception as error:
            answer = "I couldn't process that just now. Please try again. Error: " + str(error)

        self.after(
            0,
            lambda: self.finish_answer(question, answer)
        )

    # DISPLAY ANSWER
    def finish_answer(self, question, answer):

        if self.thinking_message.winfo_exists():
            self.thinking_message.destroy()

        self.add_message("MEDORA", answer)

        if self.current_chat:
            self.current_chat[-1]["answer"] = answer

        self.history.append({
            "question": question,
            "answer": answer
        })

        self.save_history()

        self.send_button.configure(state="normal")

    # NEW CHAT
    def new_chat(self):

        for child in self.chat.winfo_children():
            child.destroy()

        self.current_chat = []

        self.add_message(
            "MEDORA",
            "Fresh conversation! What's on your mind?"
        )

    # HISTORY
    def show_history(self):

        for child in self.chat.winfo_children():
            child.destroy()

        self.add_message(
            "MEDORA",
            "Here are your saved conversations."
        )

        if not self.history:
            self.add_message(
                "MEDORA",
                "No conversations saved yet."
            )
            return

        for item in self.history[-20:]:
            self.add_message("YOU", item["question"])
            self.add_message("MEDORA", item["answer"])

    # PLACEHOLDER SECTIONS
    def show_conditions(self):
        self.add_message(
            "MEDORA",
            "The medical conditions library is coming soon!"
        )

    def show_terms(self):
        self.add_message(
            "MEDORA",
            "The medical terminology library is coming soon!"
        )


if __name__ == "__main__":

    app = MedoraApp()
    app.mainloop()
