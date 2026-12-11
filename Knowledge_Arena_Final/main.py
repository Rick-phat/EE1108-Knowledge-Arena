import json
import os
import random
import time
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox


# -------------------- OOP GAME CLASSES --------------------

class Question:
    def __init__(self, prompt, choices, answer, category="General",
                 difficulty="Easy", hint=""):
        self.prompt = prompt
        self.choices = choices
        self.answer = answer
        self.category = category
        self.difficulty = difficulty
        self.hint = hint

    def is_correct(self, choice):
        return choice == self.answer


class QuestionBank:
    def __init__(self, filename="questions.json"):
        self.filename = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)

    def load_questions(self):
        if not os.path.exists(self.filename):
            raise ValueError(
                "questions.json was not found. Keep it in the same folder as main.py."
            )
        try:
            with open(self.filename, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError(f"Could not read questions.json: {error}") from error

        questions = []
        for item in data:
            if not isinstance(item, dict):
                continue
            if not all(key in item for key in ("prompt", "choices", "answer")):
                continue
            if item["answer"] not in item["choices"]:
                continue
            questions.append(Question(
                item["prompt"], item["choices"], item["answer"],
                item.get("category", "General"),
                item.get("difficulty", "Easy"),
                item.get("hint", "")
            ))
        if not questions:
            raise ValueError("No valid questions were found in questions.json.")
        return questions


class Player:
    def __init__(self, name):
        self.name = name.strip()
        self.score = 0
        self.streak = 0
        self.best_streak = 0

    def award_points(self, points):
        self.score += points
        self.streak += 1
        self.best_streak = max(self.best_streak, self.streak)

    def reset_streak(self):
        self.streak = 0


class Quiz:
    POINTS = {"Easy": 1, "Medium": 2, "Hard": 3}

    def __init__(self, questions, players):
        self.questions = list(questions)
        random.shuffle(self.questions)
        for question in self.questions:
            random.shuffle(question.choices)
        self.players = players
        self.index = 0
        self.player_index = 0
        self.used_hint = False
        self.used_skip = False
        self.used_fifty = False
        self.missed = []

    @property
    def current_question(self):
        return self.questions[self.index] if self.index < len(self.questions) else None

    @property
    def current_player(self):
        return self.players[self.player_index]

    def answer(self, choice, elapsed=0, limit=15):
        question = self.current_question
        if elapsed < limit and question.is_correct(choice):
            ratio = elapsed / limit
            bonus = 5 if ratio <= .25 else 3 if ratio <= .5 else 1 if ratio <= .75 else 0
            streak = self.current_player.streak + 1
            points = (10 + bonus + (1 if 4 <= streak < 7 else 0)) * (2 if streak >= 7 else 1)
            self.current_player.award_points(points)
            return True, points
        self.record_miss(choice, "Incorrect" if elapsed < limit else "Timed out")
        return False, 0

    def record_miss(self, choice, status):
        q = self.current_question
        self.missed.append((self.index + 1, self.current_player.name, q.prompt, choice, q.answer, status))
        self.current_player.reset_streak()

    def next_question(self):
        self.index += 1
        if len(self.players) > 1:
            self.player_index = (self.player_index + 1) % len(self.players)

    def finished(self):
        return self.index >= len(self.questions)


class Leaderboard:
    def __init__(self, filename="leaderboard.json"):
        self.filename = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
        self.scores = self.load()

    def load(self):
        try:
            with open(self.filename, "r", encoding="utf-8") as file:
                data = json.load(file)
            if isinstance(data, list):
                return sorted(
                    [x for x in data if isinstance(x, dict)
                     and isinstance(x.get("name"), str)
                     and isinstance(x.get("score"), int)],
                    key=lambda x: x["score"], reverse=True
                )[:10]
        except (OSError, json.JSONDecodeError):
            pass
        return []

    def add(self, name, score):
        entry = {"name": name, "score": score}
        self.scores.append(entry)
        self.scores = sorted(
            self.scores, key=lambda x: x["score"], reverse=True
        )[:10]
        try:
            with open(self.filename, "w", encoding="utf-8") as file:
                json.dump(self.scores, file, indent=4)
        except OSError as error:
            messagebox.showwarning("Leaderboard", f"Could not save scores: {error}")
        return next((rank for rank, item in enumerate(self.scores, 1) if item is entry), None)


    def clear(self):
        # Replace the saved leaderboard only after writing successfully.
        temporary = self.filename + ".tmp"
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump([], file)
        os.replace(temporary, self.filename)
        self.scores = []


class MusicManager:
    """Optional looping background music using the MP3 files in the music folder beside main.py."""
    def __init__(self):
        self.pygame = None
        self.enabled = True
        self.initialized = False
        self.current_choice = "Acoustic Music"
        self.last_error = ""
        project_folder = os.path.dirname(os.path.abspath(__file__))
        self.files = {
            "Acoustic Music": os.path.join(project_folder, "music", "music1.mp3"),
            "Latin Fiesta": os.path.join(project_folder, "music", "music2.mp3"),
            "We Wish You a Merry Christmas": os.path.join(project_folder, "music", "music3.mp3")
        }

    def play(self, choice):
        self.current_choice = choice
        self.last_error = ""
        if choice == "No Music" or not self.enabled:
            self.stop()
            return
        path = self.files.get(choice)
        if path:
            mp3 = os.path.splitext(path)[0] + ".mp3"
            if os.path.isfile(mp3):
                path = mp3
        if not path or not os.path.isfile(path):
            self.last_error = f"Music file not found: {path or choice}"
            print(self.last_error)
            return
        try:
            import pygame
            if not self.initialized:
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
                self.pygame = pygame
                self.initialized = True
            self.pygame.mixer.music.stop()
            self.pygame.mixer.music.load(path)
            self.pygame.mixer.music.set_volume(0.45)
            self.pygame.mixer.music.play(-1)
            print(f"Playing {choice}: {path}")
        except Exception as error:
            self.last_error = f"Could not play music: {error}"
            print(self.last_error)
            self.pygame = None
            self.initialized = False

    def toggle(self):
        self.enabled = not self.enabled
        if self.enabled:
            self.play(self.current_choice)
            return True
        self.stop()
        return False

    def stop(self):
        if self.initialized and self.pygame:
            try:
                self.pygame.mixer.music.stop()
            except Exception:
                pass


# -------------------- TKINTER APPLICATION --------------------

THEMES = {
    "Dark": {
        "bg": "#111827", "panel": "#1F2937", "text": "#F9FAFB",
        "muted": "#CBD5E1", "button": "#334155", "button_text": "#FFFFFF",
        "hover": "#475569", "accent": "#2563EB", "good": "#86EFAC",
        "bad": "#FCA5A5"
    },
    "Light": {
        "bg": "#F1F5F9", "panel": "#FFFFFF", "text": "#172033",
        "muted": "#475569", "button": "#DCE6F1", "button_text": "#172033",
        "hover": "#BFDBFE", "accent": "#0D9488", "good": "#047857",
        "bad": "#B91C1C"
    },
    "Colorful": {
        "bg": "#24113D", "panel": "#3B1D5E", "text": "#FFFFFF",
        "muted": "#E9D5FF", "button": "#6D28D9", "button_text": "#FFFFFF",
        "hover": "#A21CAF", "accent": "#DB2777", "good": "#86EFAC",
        "bad": "#FCA5A5"
    }
}


class QuizApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EE1108 Programming Quiz")
        self.root.geometry("980x760")
        self.root.minsize(800, 650)

        self.bank = QuestionBank()
        self.leaderboard = Leaderboard()
        self.music = MusicManager()
        self.quiz = None
        self.timer_id = None
        self.advance_id = None
        self.time_left = 15
        self.locked = False
        self.answer_buttons = []

        self.theme_choice = tk.StringVar(value="Dark")
        self.category_choice = tk.StringVar(value="All")
        self.difficulty_choice = tk.StringVar(value="All")
        self.timer_choice = tk.StringVar(value="15")
        self.music_choice = tk.StringVar(value="Acoustic Music")
        self.name1 = None
        self.name2 = None
        self.apply_theme()
        self.build_start_screen()
        self.root.bind("<m>", self.toggle_music)
        self.root.bind("<M>", self.toggle_music)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    @property
    def c(self):
        return THEMES[self.theme_choice.get()]

    def apply_theme(self):
        self.root.configure(bg=self.c["bg"])

    def clear(self):
        self.stop_timer()
        if self.advance_id is not None:
            self.root.after_cancel(self.advance_id)
            self.advance_id = None
        for widget in self.root.winfo_children():
            widget.destroy()

    def label(self, parent, text, size=11, color=None, bg=None, bold=False):
        return tk.Label(
            parent, text=text, bg=bg or self.c["bg"],
            fg=color or self.c["text"],
            font=("Arial", size, "bold" if bold else "normal"),
            wraplength=690, justify="center"
        )

    def make_button(self, parent, text, command, bg=None, fg=None, **kwargs):
        options = dict(text=text, command=command, font=("Arial", 11, "bold"), cursor="hand2", padx=12, pady=8)
        options.update(kwargs)
        return tk.Button(parent, **options)

    def add_option(self, parent, title, variable, options):
        self.label(parent, title, 10, self.c["muted"], self.c["panel"], True).pack(anchor="w", pady=(8, 2))
        menu = tk.OptionMenu(parent, variable, *options, command=self.change_theme if variable is self.theme_choice else None)
        menu.config(
            bg=self.c["button"], fg=self.c["button_text"],
            activebackground=self.c["hover"], activeforeground=self.c["text"],
            relief="flat", highlightthickness=0, font=("Arial", 10)
        )
        menu["menu"].config(bg=self.c["panel"], fg=self.c["text"])
        menu.pack(anchor="w")

    def change_theme(self, selected):
        names = [self.name1.get(), self.name2.get()]
        self.build_start_screen()
        for entry, name in zip((self.name1, self.name2), names):
            entry.insert(0, name)

    def build_start_screen(self):
        self.clear()
        self.apply_theme()
        self.label(self.root, "EE1108   /   KNOWLEDGE ARENA", 12, self.c["muted"], bold=True).pack(pady=(25, 6))
        self.label(self.root, "Challenge your knowledge.", 30, bold=True).pack()
        self.label(self.root, "SOLO  •  10 QUESTIONS     |     DUEL  •  20 QUESTIONS", 11, self.c["muted"]).pack(pady=12)
        body = tk.Frame(self.root, bg=self.c["bg"])
        body.pack(fill="both", expand=True, padx=35, pady=12)
        body.columnconfigure((0,1), weight=1, uniform="cards")
        left = tk.Frame(body, bg=self.c["panel"], padx=22, pady=20)
        right = tk.Frame(body, bg=self.c["panel"], padx=22, pady=20)
        left.grid(row=0,column=0,sticky="nsew",padx=(0,8))
        right.grid(row=0,column=1,sticky="nsew",padx=(8,0))
        self.label(left,"01  /  PLAYERS",16,bg=self.c["panel"],bold=True).pack(anchor="w",pady=(0,15))
        for i in (1,2):
            self.label(left, "Player 1" if i==1 else "Player 2 (optional)", 11,bg=self.c["panel"]).pack(anchor="w")
            entry=tk.Entry(left,font=("Arial",14),bg="#FFFFFF",fg="#111827",insertbackground="#111827")
            entry.pack(fill="x",ipady=8,pady=(4,18))
            setattr(self,f"name{i}",entry)
        self.label(left,"Enter a second name to unlock duel mode. Players alternate turns.",11,self.c["muted"],self.c["panel"]).pack(fill="x",pady=12)
        self.label(right,"02  /  MATCH SETTINGS",16,bg=self.c["panel"],bold=True).pack(anchor="w")
        for title,var,opts in [("Category",self.category_choice,["All","Python","OOP","Computer Engineering","Technology"]),("Difficulty",self.difficulty_choice,["All","Easy","Medium","Hard"]),("Seconds per question",self.timer_choice,["10","15","20","30"]),("Background music",self.music_choice,["No Music", *self.music.files]),("Color theme",self.theme_choice,list(THEMES))]:
            self.add_option(right,title,var,opts)
        footer=tk.Frame(self.root,bg=self.c["bg"])
        footer.pack(pady=(0,22))
        self.make_button(footer,"START MATCH",self.start_quiz).pack(side="left",padx=8)
        self.make_button(footer,"LEADERBOARD",self.show_leaderboard).pack(side="left",padx=8)

    def start_quiz(self):
        player1 = self.name1.get().strip()
        player2 = self.name2.get().strip()
        if not player1:
            messagebox.showerror("Missing name", "Please enter Player 1's name.")
            return
        players = [Player(player1)]
        if player2:
            players.append(Player(player2))
        try:
            questions = self.bank.load_questions()
            category = self.category_choice.get()
            difficulty = self.difficulty_choice.get()
            if category != "All":
                questions = [q for q in questions if q.category == category]
            if difficulty != "All":
                questions = [q for q in questions if q.difficulty == difficulty]
            if not questions:
                raise ValueError("No questions match those filters. Choose All or another option.")
            random.shuffle(questions)
            count = 10 * len(players)
            if len(questions) < count:
                raise ValueError(f"This mode needs {count} questions, but only {len(questions)} match. Choose broader filters or add questions to questions.json.")
            self.quiz = Quiz(questions[:count], players)
        except ValueError as error:
            messagebox.showerror("Cannot start quiz", str(error))
            return

        self.music.play(self.music_choice.get())
        if self.music.last_error:
            messagebox.showwarning(
                "Music could not start",
                self.music.last_error + "\\n\\nMake sure the music folder is beside main.py and install pygame with:\\npython3.11 -m pip install pygame"
            )
        self.build_quiz_screen()
        self.show_question()

    def build_quiz_screen(self):
        self.clear()
        self.apply_theme()
        top=tk.Frame(self.root,bg=self.c["panel"],padx=18,pady=10)
        top.pack(fill="x",padx=22,pady=12)
        self.label(top,"KNOWLEDGE ARENA",15,bg=self.c["panel"],bold=True).pack(side="left")
        self.make_button(top,"HOME",self.go_home).pack(side="right",padx=4)
        self.make_button(top,"RESTART",self.restart_quiz).pack(side="right",padx=4)
        self.progress=self.label(self.root,"",11,self.c["muted"],bold=True)
        self.progress.pack()
        self.match_bar=ttk.Progressbar(self.root,maximum=len(self.quiz.questions),mode="determinate")
        self.match_bar.pack(fill="x",padx=28,pady=6)
        body=tk.Frame(self.root,bg=self.c["bg"])
        body.pack(fill="both",expand=True,padx=22,pady=8)
        side=tk.Frame(body,bg=self.c["panel"],padx=14,pady=18,width=230)
        side.pack(side="right",fill="y",padx=(12,0)); side.pack_propagate(False)
        self.label(side,"LIVE SCORE",13,bg=self.c["panel"],bold=True).pack()
        self.score_label=self.label(side,"",14,bg=self.c["panel"],bold=True)
        self.score_label.config(wraplength=195); self.score_label.pack(pady=18)
        self.timer_label=self.label(side,"",22,"#F59E0B",self.c["panel"],True); self.timer_label.pack(pady=8)
        self.time_bar=ttk.Progressbar(side,maximum=int(self.timer_choice.get())); self.time_bar.pack(fill="x",pady=8)
        for title,fn in [("50/50",self.use_fifty),("HINT",self.show_hint),("SKIP",self.skip_question)]:
            self.make_button(side,title,fn).pack(fill="x",pady=5)
        self.mute_button=self.make_button(side,"MUTE MUSIC (M)" if self.music.enabled else "UNMUTE MUSIC (M)",self.toggle_music); self.mute_button.pack(fill="x",pady=12)
        main=tk.Frame(body,bg=self.c["bg"]); main.pack(side="left",fill="both",expand=True)
        self.player_label=self.label(main,"",16,bold=True); self.player_label.pack(anchor="w",pady=6)
        self.question_label=self.label(main,"",18,self.c["text"],self.c["panel"],True)
        self.question_label.config(wraplength=490); self.question_label.pack(fill="x",ipady=18,pady=8)
        self.answer_frame=tk.Frame(main,bg=self.c["bg"]); self.answer_frame.pack(fill="both",expand=True)
        self.feedback=self.label(main,"",11,self.c["good"]); self.feedback.config(wraplength=490); self.feedback.pack(pady=8)

    def show_question(self):
        if self.quiz.finished():
            self.finish_quiz()
            return
        self.locked = False
        self.removed_answers = set()
        question = self.quiz.current_question
        self.progress.config(text=f"MATCH {self.quiz.index + 1} / {len(self.quiz.questions)}   •   PLAYER QUESTION {self.quiz.index // len(self.quiz.players) + 1} / 10")
        self.match_bar["value"] = self.quiz.index + 1
        self.player_label.config(text=f"{self.quiz.current_player.name}'s turn")
        self.score_label.config(text="\n\n".join(f"{p.name}: {p.score} | Streak: {p.streak}" for p in self.quiz.players))
        self.question_label.config(text=question.prompt)
        self.feedback.config(text=f"{question.category}  •  {question.difficulty}", fg=self.c["muted"])

        for widget in self.answer_frame.winfo_children():
            widget.destroy()
        self.answer_buttons = []

        # High-contrast answer cards: white background + dark text.
        # Using Labels/Frames avoids macOS native Button color overrides.
        for answer in question.choices:
            answer_box = tk.Frame(
                self.answer_frame,
                bg="#FFFFFF",
                highlightthickness=2,
                highlightbackground="#94A3B8"
            )
            answer_box.pack(fill="x", pady=6)

            answer_label = tk.Label(
                answer_box,
                text=answer,
                anchor="w",
                justify="left",
                bg="#FFFFFF",
                fg="#111827",
                font=("Arial", 12, "bold"),
                padx=18,
                pady=9,
                wraplength=440,
                cursor="hand2"
            )
            answer_label.pack(fill="x")
            click_answer = lambda event, selected=answer: self.submit_answer(selected)
            answer_label.bind("<Button-1>", click_answer)
            answer_box.bind("<Button-1>", click_answer)

            # Subtle hover feedback while keeping the text high contrast.
            def on_enter(event, box=answer_box, label=answer_label):
                if not self.locked:
                    box.config(bg="#DBEAFE", highlightbackground="#2563EB")
                    label.config(bg="#DBEAFE")

            def on_leave(event, box=answer_box, label=answer_label):
                box.config(bg="#FFFFFF", highlightbackground="#94A3B8")
                label.config(bg="#FFFFFF")

            answer_box.bind("<Enter>", on_enter)
            answer_label.bind("<Enter>", on_enter)
            answer_box.bind("<Leave>", on_leave)
            answer_label.bind("<Leave>", on_leave)
            self.answer_buttons.append(answer_label)

        self.question_started = time.monotonic()
        self.time_left = int(self.timer_choice.get())
        self.start_timer()

    def start_timer(self):
        self.stop_timer()
        self.update_timer()

    def update_timer(self):
        self.timer_label.config(text=f"{self.time_left:02d} s")
        self.time_bar["value"] = self.time_left
        if self.time_left <= 0:
            self.timeout()
        else:
            self.time_left -= 1
            self.timer_id = self.root.after(1000, self.update_timer)

    def stop_timer(self):
        if self.timer_id is not None:
            try:
                self.root.after_cancel(self.timer_id)
            except tk.TclError:
                pass
            self.timer_id = None

    def lock_answers(self):
        # The submit methods check self.locked, so keep labels enabled and readable.
        self.locked = True
        for answer_label in self.answer_buttons:
            answer_label.config(cursor="arrow")

    def submit_answer(self, answer):
        if self.locked or answer in self.removed_answers:
            return
        self.stop_timer()
        self.lock_answers()
        elapsed = time.monotonic() - self.question_started
        if elapsed >= int(self.timer_choice.get()):
            self.locked = False
            self.timeout()
            return
        correct, points = self.quiz.answer(answer, elapsed, int(self.timer_choice.get()))
        if correct:
            self.feedback.config(text=f"Correct! +{points} points" + (" | DOUBLE POINTS!" if self.quiz.current_player.streak >= 7 else " | HOT STREAK!" if self.quiz.current_player.streak >= 4 else ""), fg=self.c["good"])
        else:
            self.feedback.config(
                text=f"Incorrect. Correct answer: {self.quiz.current_question.answer}",
                fg=self.c["bad"]
            )
        self.score_label.config(text="\n\n".join(f"{p.name}: {p.score} | Streak: {p.streak}" for p in self.quiz.players))
        self.advance_id = self.root.after(1100, self.advance)

    def timeout(self):
        self.stop_timer()
        if self.locked:
            return
        self.lock_answers()
        self.quiz.record_miss(None, "Timed out")
        self.feedback.config(
            text=f"Time's up! Answer: {self.quiz.current_question.answer}",
            fg=self.c["bad"]
        )
        self.score_label.config(text="\n\n".join(f"{p.name}: {p.score} | Streak: {p.streak}" for p in self.quiz.players))
        self.advance_id = self.root.after(1100, self.advance)

    def advance(self):
        self.advance_id = None
        self.quiz.next_question()
        self.show_question()

    def use_fifty(self):
        if self.locked or self.quiz.used_fifty:
            return
        question = self.quiz.current_question
        wrong = [choice for choice in question.choices if choice != question.answer]
        random.shuffle(wrong)
        removed = set(wrong[:2])
        self.removed_answers = removed
        for answer_label in self.answer_buttons:
            if answer_label.cget("text") in removed:
                answer_label.config(
                    text=answer_label.cget("text") + "  (removed)",
                    fg="#64748B", cursor="arrow"
                )
        self.quiz.used_fifty = True
        self.feedback.config(text="Two incorrect answers removed.", fg=self.c["muted"])

    def show_hint(self):
        if self.locked:
            return
        if self.quiz.used_hint:
            self.feedback.config(text="You already used your hint.", fg=self.c["muted"])
            return
        hint = self.quiz.current_question.hint or "Think about the main concept in the question."
        self.feedback.config(text=f"Hint: {hint}", fg=self.c["muted"])
        self.quiz.used_hint = True

    def skip_question(self):
        if self.locked or self.quiz.used_skip:
            return
        self.stop_timer()
        self.lock_answers()
        self.quiz.record_miss(None, "Skipped")
        self.quiz.used_skip = True
        self.feedback.config(text="Question skipped.", fg=self.c["muted"])
        self.advance_id = self.root.after(700, self.advance)

    def go_home(self):
        self.stop_timer()
        self.music.stop()
        self.build_start_screen()

    def restart_quiz(self):
        if self.quiz is None:
            return
        self.stop_timer()
        self.music.stop()
        player_names = [player.name for player in self.quiz.players]
        players = [Player(name) for name in player_names]
        questions = list(self.quiz.questions)
        self.quiz = Quiz(questions, players)
        self.music.play(self.music_choice.get())
        self.build_quiz_screen()
        self.show_question()

    def toggle_music(self, event=None):
        if event is not None and isinstance(event.widget, tk.Entry):
            return
        enabled = self.music.toggle()
        if hasattr(self, "mute_button") and self.mute_button.winfo_exists():
            self.mute_button.config(text="MUTE MUSIC (M)" if enabled else "UNMUTE MUSIC (M)")
        return "break"

    def finish_quiz(self):
        self.stop_timer()
        self.music.stop()
        self.clear()
        self.apply_theme()
        self.label(self.root, "QUIZ COMPLETE!", 27, bold=True).pack(pady=25)
        ranked = sorted(self.quiz.players, key=lambda player: player.score, reverse=True)
        achievements = []
        for player in ranked:
            rank = self.leaderboard.add(player.name, player.score)
            panel = tk.Frame(self.root, bg=self.c["panel"], padx=18, pady=13)
            panel.pack(fill="x", padx=55, pady=6)
            self.label(panel, f"{player.name}: {player.score} points  |  Best streak: {player.best_streak}",
                       13, self.c["text"], self.c["panel"], True).pack()
            if rank in (1, 2, 3):
                awards = {1: ("🏆 NEW #1 — Leaderboard champion!", "#B8860B"),
                          2: ("🥈 Amazing! You placed 2nd!", "#64748B"),
                          3: ("🥉 Great job! You placed 3rd!", "#B87333")}
                message, color = awards[rank]
                achievements.append(f"{player.name}: {message}")
                tk.Label(panel, text=message, bg=color, fg="#FFFFFF",
                         font=("Arial", 13, "bold"), padx=12, pady=7).pack(fill="x", pady=(8, 0))
        if len(ranked) == 1:
            result = f"Nice work, {ranked[0].name}!"
        elif ranked[0].score == ranked[1].score:
            result = "It's a tie!"
        else:
            result = f"{ranked[0].name} wins!"
        self.label(self.root, result, 18, "#F59E0B", bold=True).pack(pady=14)
        self.make_button(self.root, "REVIEW ANSWERS", self.show_review).pack(pady=5)
        self.make_button(self.root, "VIEW LEADERBOARD", self.show_leaderboard,
                         bg=self.c["accent"], fg="#FFFFFF").pack(pady=5)
        self.make_button(self.root, "RESTART QUIZ", self.restart_quiz).pack(pady=5)
        self.make_button(self.root, "HOME", self.go_home).pack(pady=5)

        if achievements:
            self.root.update_idletasks()
            messagebox.showinfo("Top 3 Achievement!", "\n\n".join(achievements), parent=self.root)

    def show_review(self):
        window = tk.Toplevel(self.root)
        window.title("Knowledge Arena | Answer Review")
        window.geometry("780x600")
        window.configure(bg=self.c["bg"])
        missed = self.quiz.missed
        self.label(window, "ANSWER REVIEW", 23, bold=True).pack(pady=(18, 5))
        self.label(window, f"{len(missed)} missed out of {len(self.quiz.questions)} questions", 12, self.c["muted"]).pack(pady=(0, 12))
        self.make_button(window, "BACK TO RESULTS", window.destroy).pack(side="bottom", pady=12)
        if not missed:
            self.label(window, "Perfect score! No missed questions.", 18, self.c["good"], bold=True).pack(pady=40)
            return
        body = tk.Frame(window, bg=self.c["bg"])
        body.pack(fill="both", expand=True, padx=20)
        canvas = tk.Canvas(body, bg=self.c["bg"], highlightthickness=0)
        scroll = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        content = tk.Frame(canvas, bg=self.c["bg"])
        item = canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))
        for number, player, prompt, choice, answer, status in missed:
            panel = tk.Frame(content, bg=self.c["panel"], padx=16, pady=12)
            panel.pack(fill="x", pady=5)
            for text, color, size, bold in [
                (f"QUESTION {number}  |  {player}  |  {status}", self.c["muted"], 10, True),
                (prompt, self.c["text"], 13, True),
                (f"Your answer: {choice if choice is not None else 'No answer'}", self.c["bad"], 12, False),
                (f"Correct answer: {answer}", self.c["good"], 12, True)]:
                label = self.label(panel, text, size, color, self.c["panel"], bold)
                label.configure(anchor="w", justify="left", wraplength=640)
                label.pack(fill="x", pady=3)
        window.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, "units") if e.delta else None)
        window.bind("<Button-4>", lambda e: canvas.yview_scroll(-1, "units"))
        window.bind("<Button-5>", lambda e: canvas.yview_scroll(1, "units"))

    def show_leaderboard(self):
        window = tk.Toplevel(self.root)
        window.title("Leaderboard")
        window.geometry("480x620")
        window.configure(bg=self.c["bg"])
        self.label(window, "TOP 10 LEADERBOARD", 19, bold=True).pack(pady=18)
        controls = tk.Frame(window, bg=self.c["bg"])
        controls.pack(side="bottom", fill="x", pady=12)
        scores_frame = tk.Frame(window, bg=self.c["bg"])
        scores_frame.pack(fill="both", expand=True)

        def refresh():
            for widget in scores_frame.winfo_children():
                widget.destroy()
            if not self.leaderboard.scores:
                self.label(scores_frame, "No scores yet. Complete a quiz to add one.",
                           11, self.c["muted"]).pack(pady=20)
            for rank, item in enumerate(self.leaderboard.scores, start=1):
                medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, str(rank) + ".")
                self.label(scores_frame, f"{medal}  {item['name']} — {item['score']} points",
                           12, self.c["text"], self.c["panel"]).pack(fill="x", padx=25, pady=3, ipady=5)
            clear_button.config(state="normal" if self.leaderboard.scores else "disabled")

        def clear_scores():
            if not messagebox.askyesno("Clear leaderboard?",
                    "Permanently delete all saved scores? This cannot be undone.", parent=window):
                return
            try:
                self.leaderboard.clear()
            except OSError as error:
                messagebox.showerror("Leaderboard", f"Could not clear scores: {error}", parent=window)
                return
            refresh()
            messagebox.showinfo("Leaderboard", "All saved scores have been cleared.", parent=window)

        clear_button = self.make_button(controls, "CLEAR LEADERBOARD", clear_scores,
                                        bg="#B91C1C", fg="#FFFFFF")
        clear_button.pack(side="left", expand=True, padx=8)
        self.make_button(controls, "CLOSE", window.destroy).pack(side="right", expand=True, padx=8)
        refresh()

    def close(self):
        self.stop_timer()
        self.music.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = QuizApp(root)
    root.mainloop()
