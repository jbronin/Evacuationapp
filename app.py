import tkinter as tk
from tkinter import ttk


WINDOW_TITLE = "Stadium Evacuation Desktop"


class StadiumEvacuationMockup(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(WINDOW_TITLE)
        self.geometry("1180x760")
        self.minsize(920, 650)

        self.configure(background="#eef2f5")
        self._configure_styles()

        root = ttk.Frame(self, padding=12)
        root.grid(row=0, column=0, sticky="nsew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        root.columnconfigure(0, weight=3)
        root.columnconfigure(1, weight=2)

        self._build_header(root)

        left = ttk.Frame(root)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(8, 0))
        left.rowconfigure(0, weight=3)
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)
        self._build_floor_plan(left)
        self._build_plot(left)

        right = ttk.Frame(root)
        right.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(8, 0))
        right.rowconfigure(0, weight=0)
        right.rowconfigure(1, weight=0)
        right.rowconfigure(2, weight=1)
        right.columnconfigure(0, weight=1)
        self._build_scenario_controls(right)
        self._build_actions(right)
        self._build_results(right)

    def _configure_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#eef2f5")
        style.configure("Card.TFrame", background="#ffffff", borderwidth=1, relief="solid")
        style.configure("TLabel", background="#ffffff", foreground="#263238")
        style.configure("Title.TLabel", background="#ffffff", font=("TkDefaultFont", 15, "bold"))
        style.configure("Subtitle.TLabel", background="#ffffff", foreground="#607d8b")
        style.configure("Ready.TLabel", background="#e4f3ea", foreground="#22664a")
        style.configure("Tool.TButton", padding=5)
        style.configure("Run.TButton", background="#1769aa", foreground="#ffffff", padding=8)
        style.map("Run.TButton", background=[("disabled", "#b7c8d7"), ("active", "#245a89")])

    def _build_header(self, parent):
        header = ttk.Frame(parent)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")

        brand = ttk.Frame(header)
        brand.grid(row=0, column=0, sticky="w")
        ttk.Label(brand, text="EV", width=4, anchor="center",
                  font=("TkDefaultFont", 13, "bold"),
                  foreground="#ffffff", background="#376b8a").grid(row=0, column=0, padx=(0, 8))
        ttk.Label(brand, text="Stadium Evacuation", style="Title.TLabel").grid(row=0, column=1)

        actions = ttk.Frame(header)
        actions.grid(row=0, column=1, sticky="e")
        ttk.Label(actions, text="Simplified MSG layout", foreground="#35627c").grid(row=0, column=0, padx=5)
        ttk.Button(actions, text="Run mode: Normal", state="disabled").grid(row=0, column=1, padx=3)
        ttk.Button(actions, text="Party mode", state="disabled").grid(row=0, column=2, padx=3)
        header.columnconfigure(1, weight=1)

    def _build_floor_plan(self, parent):
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=0, column=0, sticky="nsew")
        card.rowconfigure(1, weight=1)
        card.columnconfigure(1, weight=1)

        head = ttk.Frame(card)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(head, text="Floor plan", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(head, text="4 bowl-to-hall doors | 3 exterior exits",
                  style="Subtitle.TLabel").grid(row=0, column=1, sticky="e")
        head.columnconfigure(1, weight=1)

        toolbar = ttk.Frame(card)
        toolbar.grid(row=1, column=0, sticky="ns", padx=(0, 8))
        tools = [
            ("Select", "↖"), ("Wall", "╱"), ("Bowl door", "↦"),
            ("Exit", "⇥"), ("Stair", "▤"), ("Obstacle", "▧"),
            ("Crowd region", "◌"), ("Erase", "⌫"), ("Undo", "↶"),
            ("Redo", "↷"), ("Pan", "✥"), ("Zoom", "＋"),
            ("Snap", "#"),
        ]
        for index, (name, symbol) in enumerate(tools):
            button = ttk.Button(toolbar, text=symbol, width=3, style="Tool.TButton",
                                state="normal")
            button.grid(row=index, column=0, pady=1)
            button.configure(takefocus=False)

        canvas_frame = ttk.Frame(card)
        canvas_frame.grid(row=1, column=1, sticky="nsew")
        canvas_frame.rowconfigure(0, weight=1)
        canvas_frame.columnconfigure(0, weight=1)
        canvas = tk.Canvas(canvas_frame, background="#f8fafb", highlightthickness=1,
                           highlightbackground="#aebbc4")
        canvas.grid(row=0, column=0, sticky="nsew")
        canvas.bind("<Configure>", lambda event, c=canvas: self._draw_preset(c))

        footer = ttk.Frame(card)
        footer.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Label(
            footer,
            text="Exterior 425 ft approx. | Roof 404 ft approx. | Concourse 40 ft approx. "
                 "| Simplified model, not an approved life-safety layout.",
            wraplength=680,
            style="Subtitle.TLabel",
        ).grid(row=0, column=0, sticky="w")

    def _draw_preset(self, canvas):
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 20 or height < 20:
            return

        cx = width // 2
        cy = height // 2
        radius = max(80, min(width, height) // 2 - 24)

        canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                           fill="#edf3f6", outline="#78909c", width=2)
        canvas.create_oval(cx - int(radius * 0.94), cy - int(radius * 0.94),
                           cx + int(radius * 0.94), cy + int(radius * 0.94),
                           outline="#ccd8df", dash=(3, 5))
        canvas.create_oval(cx - int(radius * 0.82), cy - int(radius * 0.82),
                           cx + int(radius * 0.82), cy + int(radius * 0.82),
                           fill="#dfeaf1", outline="#9eb2bf")

        bowl_radius = int(radius * 0.75)
        canvas.create_oval(cx - bowl_radius, cy - bowl_radius,
                           cx + bowl_radius, cy + bowl_radius,
                           fill="#bfd4e1", outline="#d8e3e9")

        wedge_count = 8
        for index in range(wedge_count):
            start = index * 45
            canvas.create_arc(cx - bowl_radius, cy - bowl_radius,
                              cx + bowl_radius, cy + bowl_radius,
                              start=start, extent=45, style="pieslice",
                              fill="#d5e5ef" if index % 2 == 0 else "#c8ddeb",
                              outline="#ffffff")

        central_radius = int(radius * 0.29)
        canvas.create_oval(cx - central_radius, cy - central_radius,
                           cx + central_radius, cy + central_radius,
                           fill="#ffffff", outline="#b5c5ce")
        canvas.create_text(cx, cy - 8, text="SEATING BOWL",
                           fill="#607d8b", font=("TkDefaultFont", 9, "bold"))
        canvas.create_text(cx, cy + 8, text="PIE-SHAPED SECTIONS",
                           fill="#607d8b", font=("TkDefaultFont", 8))

        portal_points = [
            ("N", cx, cy - int(radius * 0.75)),
            ("E", cx + int(radius * 0.75), cy),
            ("S", cx, cy + int(radius * 0.75)),
            ("W", cx - int(radius * 0.75), cy),
        ]
        for name, x, y in portal_points:
            canvas.create_line(x - 8, y - 8, x + 8, y + 8,
                               fill="#628eaa", width=5)
            canvas.create_text(x, y - 18, text=f"{name} 6 ft",
                               fill="#456a81", font=("TkDefaultFont", 8, "bold"))

        exit_points = [
            ("Exit N", cx, cy - radius),
            ("Exit W", cx - radius, cy),
            ("Exit S", cx, cy + radius),
        ]
        for name, x, y in exit_points:
            canvas.create_rectangle(x - 12, y - 7, x + 12, y + 7,
                                    fill="#72a88d", outline="#2f7658")
            canvas.create_text(x, y - 18, text=name,
                               fill="#2f7658", font=("TkDefaultFont", 8, "bold"))

        canvas.create_text(cx, 12, text="N", fill="#607d8b")
        canvas.create_text(cx, height - 12,
                           text="Approximate preset - not to scale",
                           fill="#607d8b", font=("TkDefaultFont", 8))

    def _build_plot(self, parent):
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        card.rowconfigure(1, weight=1)
        card.columnconfigure(0, weight=1)

        head = ttk.Frame(card)
        head.grid(row=0, column=0, sticky="ew")
        ttk.Label(head, text="People remaining", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(head, text="Export CSV", state="disabled").grid(row=0, column=1, sticky="e")
        head.columnconfigure(0, weight=1)

        plot = tk.Canvas(card, height=130, background="#ffffff",
                         highlightthickness=1, highlightbackground="#c8d2d8")
        plot.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        plot.bind("<Configure>", lambda event, c=plot: self._draw_plot_placeholder(c))

    def _draw_plot_placeholder(self, plot):
        plot.delete("all")
        width = plot.winfo_width()
        height = plot.winfo_height()
        left = 44
        right = 12
        top = 12
        bottom = 28
        if width > left + right and height > top + bottom:
            plot.create_line(left, top, left, height - bottom,
                             fill="#81909c")
            plot.create_line(left, height - bottom, width - right, height - bottom,
                             fill="#81909c")
            plot.create_text(left - 6, top, text="500", anchor="e")
            plot.create_text(left - 6, height - bottom, text="0", anchor="e")
            plot.create_text(width // 2, height - 9, text="Time (seconds)", anchor="n")
            plot.create_text(10, height // 2, text="People", angle=90)
            plot.create_text(width // 2, height // 2,
                             text="Plot placeholder - run not available",
                             fill="#607d8b")

    def _build_scenario_controls(self, parent):
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=0, column=0, sticky="ew")
        card.columnconfigure(0, weight=1)

        head = ttk.Frame(card)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(head, text="Scenario setup", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(head, text="Ready", style="Ready.TLabel", padding=(8, 3)).grid(row=0, column=1, sticky="e")
        head.columnconfigure(0, weight=1)

        fields = ttk.Frame(card)
        fields.grid(row=1, column=0, sticky="ew")
        fields.columnconfigure(0, weight=1)
        fields.columnconfigure(1, weight=1)

        self.people_var = tk.StringVar(value="500")
        self.speed_var = tk.StringVar(value="4")
        self.placement_var = tk.StringVar(value="Random")
        self.exit_width_var = tk.StringVar(value="6")
        self.width_var = tk.StringVar(value="425")
        self.length_var = tk.StringVar(value="425")
        self.seed_var = tk.StringVar(value="1")
        self.animation_var = tk.StringVar(value="1")

        self._labeled_entry(fields, "People", self.people_var, "people", 0, 0)
        self._labeled_entry(fields, "Average walking speed", self.speed_var, "ft/s", 0, 1)
        self._labeled_combobox(fields, "Crowd placement", self.placement_var,
                               ("Random", "Draw a region"), 1, 0)
        self._labeled_entry(fields, "Exit width", self.exit_width_var, "ft", 1, 1)
        self._labeled_entry(fields, "Floor-plan width", self.width_var, "ft", 2, 0)
        self._labeled_entry(fields, "Floor-plan length", self.length_var, "ft", 2, 1)
        self._labeled_entry(fields, "Random seed", self.seed_var, "integer", 3, 0)
        self._labeled_entry(fields, "Animation speed", self.animation_var, "×", 3, 1)

    def _labeled_entry(self, parent, label, variable, unit, row, column):
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=column, sticky="ew", padx=4, pady=5)
        ttk.Label(frame, text=label).grid(row=0, column=0, columnspan=2, sticky="w")
        entry = ttk.Entry(frame, textvariable=variable)
        entry.grid(row=1, column=0, sticky="ew")
        ttk.Label(frame, text=unit).grid(row=1, column=1, padx=(5, 0))
        frame.columnconfigure(0, weight=1)

    def _labeled_combobox(self, parent, label, variable, values, row, column):
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=column, sticky="ew", padx=4, pady=5)
        ttk.Label(frame, text=label).grid(row=0, column=0, sticky="w")
        combo = ttk.Combobox(frame, textvariable=variable, values=values, state="readonly")
        combo.grid(row=1, column=0, sticky="ew")
        frame.columnconfigure(0, weight=1)

    def _build_actions(self, parent):
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=1, column=0, sticky="ew", pady=(8, 0))

        ttk.Button(card, text="Run evacuation", style="Run.TButton",
                   state="disabled").grid(row=0, column=0, padx=(0, 5))
        ttk.Button(card, text="Reset", state="normal").grid(row=0, column=1, padx=5)
        ttk.Button(card, text="Replay", state="disabled").grid(row=0, column=2, padx=5)
        ttk.Label(card, text="Mockup - simulation not implemented",
                  style="Subtitle.TLabel").grid(row=0, column=3, padx=(8, 0), sticky="e")
        card.columnconfigure(3, weight=1)

    def _build_results(self, parent):
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=2, column=0, sticky="nsew", pady=(8, 0))
        card.columnconfigure(0, weight=1)

        ttk.Label(card, text="Evacuation results", style="Title.TLabel").grid(
            row=0, column=0, sticky="w")
        ttk.Label(card, text="— / — people out", style="Subtitle.TLabel").grid(
            row=0, column=1, sticky="e")
        card.columnconfigure(1, weight=1)

        metrics = ttk.Frame(card)
        metrics.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        for index, title in enumerate(("Total time", "50% out", "90% out")):
            metric = ttk.Frame(metrics, relief="solid", borderwidth=1)
            metric.grid(row=0, column=index, sticky="nsew", padx=3)
            ttk.Label(metric, text=title, style="Subtitle.TLabel").grid(
                row=0, column=0, sticky="w", padx=6, pady=(5, 0))
            ttk.Label(metric, text="—", font=("TkDefaultFont", 18, "bold")).grid(
                row=1, column=0, sticky="w", padx=6, pady=(0, 5))
            metrics.columnconfigure(index, weight=1)

        details = [
            ("Simulation time", "—"),
            ("Exit usage", "—"),
            ("Largest queue", "—"),
            ("Evacuation mode", "Normal"),
        ]
        detail_frame = ttk.Frame(card)
        detail_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
        for row, (label, value) in enumerate(details):
            ttk.Label(detail_frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Label(detail_frame, text=value).grid(row=row, column=1, sticky="e", pady=3)
        detail_frame.columnconfigure(1, weight=1)

        ttk.Label(
            card,
            text="Assumptions: 500 people, 4 ft/s, random placement, seed 1, "
                 "normal mode, 6 ft exits.",
            wraplength=420,
            style="Subtitle.TLabel",
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run the stadium evacuation desktop app.")
    parser.add_argument(
        "--validation-case",
        choices=("hand-6ft",),
        help="Load the exact fixed 500-person, 6-ft door validation fixture.",
    )
    arguments = parser.parse_args()

    validation_case = None
    if arguments.validation_case == "hand-6ft":
        from validation_cases import hand_case

        validation_case = hand_case("hand-6ft")

    from desktop_app import StadiumEvacuationApp

    app = StadiumEvacuationApp(validation_case=validation_case)
    app.mainloop()
