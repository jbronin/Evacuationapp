from __future__ import annotations

from array import array
import math
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from engine import (
    GRID_STEP,
    MODEL_RADIUS,
    MODEL_UNITS_PER_FOOT,
    PlanItem,
    SimulationConfig,
    SimulationFrame,
    SimulationResult,
    FloorPlan,
    Point,
    simulate,
)
from plan_io import PlanFileError, PlanSettings, deserialize_plan, serialize_plan
from validation_cases import ValidationCase


LIGHT_THEME = {
    "app_bg": "#eef2f5",
    "card_bg": "#ffffff",
    "card_border": "#c8d2d8",
    "text": "#263238",
    "secondary_text": "#607d8b",
    "brand_bg": "#376b8a",
    "brand_fg": "#ffffff",
    "button_bg": "#f0f3f5",
    "button_active": "#dce5eb",
    "disabled_bg": "#e3e9ed",
    "disabled_text": "#81909c",
    "entry_bg": "#ffffff",
    "canvas_bg": "#f8fafb",
    "canvas_border": "#aebbc4",
    "floor_fill": "#edf3f6",
    "floor_outline": "#78909c",
    "roof_outline": "#ccd8df",
    "concourse_fill": "#dfeaf1",
    "concourse_outline": "#9eb2bf",
    "bowl_fill": "#d5e5ef",
    "bowl_alt": "#c8ddeb",
    "bowl_outline": "#d8e3e9",
    "center_fill": "#ffffff",
    "center_outline": "#b5c5ce",
    "canvas_text": "#607d8b",
    "seat": "#4d7f9f",
    "seat_outline": "#ffffff",
    "portal": "#628eaa",
    "exit": "#2f7658",
    "wall": "#344955",
    "stair": "#d18a25",
    "obstacle": "#cc785e",
    "obstacle_line": "#8d513e",
    "crowd": "#8a63a8",
    "selection": "#1769aa",
    "people": "#477ca4",
    "plot_axis": "#81909c",
    "plot_line": "#1769aa",
    "plot_milestone": "#237b61",
    "run_bg": "#1769aa",
    "run_active": "#245a89",
    "run_disabled": "#b7c8d7",
    "ready_bg": "#e4f3ea",
    "ready_fg": "#22664a",
    "running_bg": "#e3f0fa",
    "running_fg": "#1769aa",
    "invalid_bg": "#fbe8e7",
    "invalid_fg": "#a7433d",
}

DARK_THEME = {
    "app_bg": "#111827",
    "card_bg": "#1f2937",
    "card_border": "#3c4b5e",
    "text": "#e5edf5",
    "secondary_text": "#aab9c9",
    "brand_bg": "#23536e",
    "brand_fg": "#f7fbff",
    "button_bg": "#29384a",
    "button_active": "#3a5068",
    "disabled_bg": "#253140",
    "disabled_text": "#8595a8",
    "entry_bg": "#172332",
    "canvas_bg": "#101a27",
    "canvas_border": "#52677e",
    "floor_fill": "#1a2838",
    "floor_outline": "#9aafc4",
    "roof_outline": "#5c7188",
    "concourse_fill": "#26394c",
    "concourse_outline": "#627c95",
    "bowl_fill": "#344d65",
    "bowl_alt": "#2d455b",
    "bowl_outline": "#7890a8",
    "center_fill": "#152231",
    "center_outline": "#94a9bd",
    "canvas_text": "#d2dfec",
    "seat": "#65b6e4",
    "seat_outline": "#dbeafe",
    "portal": "#69c5eb",
    "exit": "#57d6a3",
    "wall": "#c0cedb",
    "stair": "#f6bd60",
    "obstacle": "#bd674d",
    "obstacle_line": "#ffd0b5",
    "crowd": "#b18bd8",
    "selection": "#7dbaff",
    "people": "#59b9eb",
    "plot_axis": "#94a7ba",
    "plot_line": "#70c3f5",
    "plot_milestone": "#64dfad",
    "run_bg": "#1d75aa",
    "run_active": "#288fca",
    "run_disabled": "#33475a",
    "ready_bg": "#193c36",
    "ready_fg": "#a8efd1",
    "running_bg": "#19344d",
    "running_fg": "#a5d6ff",
    "invalid_bg": "#4a292d",
    "invalid_fg": "#ffc2bc",
}


class StadiumEvacuationApp(tk.Tk):
    def __init__(self, validation_case: ValidationCase | None = None) -> None:
        super().__init__()
        self.title("Stadium Evacuation Desktop")
        self.geometry("1280x860")
        self.minsize(1000, 680)
        self.dark_mode = False
        self.dark_mode_var = tk.BooleanVar(value=False)
        self.colors = LIGHT_THEME
        self.configure(background=self.colors["app_bg"])

        self.plan = FloorPlan.msg_preset()
        self.active_tool = "select"
        self.selected_id: str | None = None
        self.snap_enabled = True
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.next_id = 1
        self.undo_stack: list[tuple[PlanItem, ...]] = []
        self.redo_stack: list[tuple[PlanItem, ...]] = []
        self.drag_state: dict[str, object] | None = None
        self.preview_shape: int | None = None
        self.people_shapes: list[int] = []
        self.last_frame: SimulationFrame | None = None
        self.result: SimulationResult | None = None
        self.worker_active = False
        self.worker_messages: queue.Queue[tuple[str, object]] = queue.Queue()
        self.animation_started = 0.0
        self.animation_id: str | None = None
        self.animation_speed = 1.0
        self.last_animated_frame = 0
        self.validation_case = validation_case
        self.display_units_per_foot = MODEL_UNITS_PER_FOOT
        self.scenario_controls: list[tk.Widget] = []
        self.scenario_control_states: list[str] = []
        self.scenario_scales: list[tk.Scale] = []
        self.scenario_scale_values: dict[tk.Scale, float] = {}
        self.legend_swatches: list[tuple[tk.Canvas, str]] = []

        self._configure_styles()
        self._build_window()
        self._update_plan_file_buttons()
        if self.validation_case is not None:
            self._load_validation_case(self.validation_case)
        self.after(100, self._poll_worker)

    def _load_validation_case(self, case: ValidationCase) -> None:
        self.plan = case.plan
        self.variables["people"].set(str(case.config.population))
        self.variables["speed"].set(str(case.config.walking_speed_ft_s))
        self.variables["placement"].set("Random")
        self.variables["exit_width"].set(str(case.plan.exits[0].width))
        self.variables["plan_width"].set(
            f"{case.plan.width_units / case.config.units_per_foot:g}"
        )
        self.variables["plan_length"].set(
            f"{case.plan.height_units / case.config.units_per_foot:g}"
        )
        self.variables["seed"].set(str(case.config.seed))
        self.display_units_per_foot = case.config.units_per_foot
        self.scenario_control_states = [
            str(control.cget("state")) for control in self.scenario_controls
        ]
        for control in self.scenario_controls:
            control.configure(state="disabled")
        for button in self.tool_buttons.values():
            button.configure(state="disabled")
        self.snap_button.configure(state="disabled")
        self.plan_canvas.configure(state="disabled")
        self.scenario_note.configure(
            text=(f"Fixed {case.case_id} fixture loaded: exact geometry and "
                  f"{len(case.starting_positions)} saved starting positions. "
                  "Run without editing this fixture.")
        )
        self.live_status.configure(text="Fixed validation fixture ready")
        self._update_plan_file_buttons()
        self._draw_plan()

    def _configure_styles(self) -> None:
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self._apply_theme()

    def _apply_theme(self) -> None:
        colors = DARK_THEME if self.dark_mode else LIGHT_THEME
        self.colors = colors
        self.configure(background=colors["app_bg"])

        style = self.style
        style.configure("TFrame", background=colors["app_bg"])
        style.configure(
            "Card.TFrame",
            background=colors["card_bg"],
            borderwidth=1,
            relief="solid",
        )
        style.configure(
            "TLabel", background=colors["card_bg"], foreground=colors["text"]
        )
        style.configure(
            "Title.TLabel",
            background=colors["card_bg"],
            foreground=colors["text"],
            font=("TkDefaultFont", 15, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=colors["card_bg"],
            foreground=colors["secondary_text"],
        )
        style.configure(
            "HeaderTitle.TLabel",
            background=colors["app_bg"],
            foreground=colors["text"],
            font=("TkDefaultFont", 15, "bold"),
        )
        style.configure(
            "HeaderSubtitle.TLabel",
            background=colors["app_bg"],
            foreground=colors["secondary_text"],
        )
        style.configure(
            "Brand.TLabel",
            background=colors["brand_bg"],
            foreground=colors["brand_fg"],
            font=("TkDefaultFont", 13, "bold"),
        )
        style.configure(
            "StatusReady.TLabel",
            background=colors["ready_bg"],
            foreground=colors["ready_fg"],
        )
        style.configure(
            "StatusRunning.TLabel",
            background=colors["running_bg"],
            foreground=colors["running_fg"],
        )
        style.configure(
            "StatusInvalid.TLabel",
            background=colors["invalid_bg"],
            foreground=colors["invalid_fg"],
        )
        style.configure(
            "TButton",
            background=colors["button_bg"],
            foreground=colors["text"],
            bordercolor=colors["card_border"],
            padding=5,
        )
        style.map(
            "TButton",
            background=[
                ("disabled", colors["disabled_bg"]),
                ("active", colors["button_active"]),
            ],
            foreground=[("disabled", colors["disabled_text"])],
        )
        style.configure(
            "Tool.TButton",
            background=colors["button_bg"],
            foreground=colors["text"],
            bordercolor=colors["card_border"],
            padding=(4, 5),
        )
        style.configure(
            "ToolActive.TButton",
            background=colors["button_active"],
            foreground=colors["text"],
            bordercolor=colors["card_border"],
            padding=(4, 5),
            relief="sunken",
        )
        style.map(
            "Tool.TButton",
            background=[
                ("disabled", colors["disabled_bg"]),
                ("active", colors["button_active"]),
            ],
            foreground=[("disabled", colors["disabled_text"])],
        )
        style.map(
            "ToolActive.TButton",
            background=[
                ("disabled", colors["disabled_bg"]),
                ("active", colors["button_active"]),
            ],
            foreground=[("disabled", colors["disabled_text"])],
        )
        style.configure(
            "Run.TButton",
            background=colors["run_bg"],
            foreground="#ffffff",
            padding=8,
        )
        style.map(
            "Run.TButton",
            background=[
                ("disabled", colors["run_disabled"]),
                ("active", colors["run_active"]),
            ],
        )
        style.configure(
            "TEntry",
            fieldbackground=colors["entry_bg"],
            foreground=colors["text"],
            bordercolor=colors["card_border"],
            insertcolor=colors["text"],
        )
        style.configure(
            "TCombobox",
            fieldbackground=colors["entry_bg"],
            foreground=colors["text"],
            background=colors["button_bg"],
            arrowcolor=colors["text"],
            bordercolor=colors["card_border"],
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", colors["entry_bg"])],
            foreground=[("readonly", colors["text"])],
        )
        style.configure(
            "TCheckbutton",
            background=colors["app_bg"],
            foreground=colors["text"],
            indicatorcolor=colors["button_bg"],
        )
        style.map(
            "TCheckbutton",
            background=[("active", colors["app_bg"])],
            foreground=[("disabled", colors["disabled_text"])],
            indicatorcolor=[("selected", colors["run_bg"])],
        )
        style.configure("TSeparator", background=colors["card_border"])

        if hasattr(self, "plan_canvas"):
            variable_values = {
                key: variable.get() for key, variable in self.variables.items()
            }
            self.plan_canvas.configure(
                background=colors["canvas_bg"],
                highlightbackground=colors["canvas_border"],
            )
            self.plot_canvas.configure(
                background=colors["card_bg"],
                highlightbackground=colors["card_border"],
            )
            for swatch, color_key in self.legend_swatches:
                swatch.configure(background=colors[color_key])
            for scale in self.scenario_scales:
                command = scale.cget("command")
                scale.configure(command="")
                scale.configure(
                    background=colors["card_bg"],
                    foreground=colors["text"],
                    troughcolor=colors["button_bg"],
                    activebackground=colors["run_bg"],
                    highlightbackground=colors["card_bg"],
                )
                scale.configure(command=command)
            for key, value in variable_values.items():
                self.variables[key].set(value)

    def _toggle_dark_mode(self) -> None:
        self.dark_mode = self.dark_mode_var.get()
        self._apply_theme()
        self._draw_plan()
        self._draw_plot()

    def _build_window(self) -> None:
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

    def _build_header(self, parent: ttk.Frame) -> None:
        header = ttk.Frame(parent)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(header, text="EV", width=4, anchor="center",
                  style="Brand.TLabel").grid(row=0, column=0, padx=(0, 8))
        ttk.Label(header, text="Stadium Evacuation", style="HeaderTitle.TLabel").grid(
            row=0, column=1, sticky="w")
        ttk.Label(header, text="Simplified MSG layout", style="HeaderSubtitle.TLabel").grid(
            row=0, column=2, padx=8)
        ttk.Label(header, text="Editable desktop model", style="HeaderSubtitle.TLabel").grid(
            row=0, column=3, sticky="e")
        ttk.Checkbutton(
            header,
            text="Dark mode",
            variable=self.dark_mode_var,
            command=self._toggle_dark_mode,
        ).grid(row=0, column=4, padx=(12, 0), sticky="e")
        header.columnconfigure(3, weight=1)

    def _build_floor_plan(self, parent: ttk.Frame) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=0, column=0, sticky="nsew")
        card.rowconfigure(1, weight=1)
        card.columnconfigure(1, weight=1)

        head = ttk.Frame(card)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(head, text="Floor plan", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        self.layout_summary = ttk.Label(head, text="", style="Subtitle.TLabel")
        self.layout_summary.grid(row=0, column=1, sticky="e")
        self.open_plan_button = ttk.Button(head, text="Open", command=self._open_plan)
        self.open_plan_button.grid(row=0, column=2, padx=(8, 0))
        self.save_plan_button = ttk.Button(head, text="Save", command=self._save_plan)
        self.save_plan_button.grid(row=0, column=3, padx=(4, 0))
        head.columnconfigure(1, weight=1)

        toolbar = ttk.Frame(card)
        toolbar.grid(row=1, column=0, sticky="ns", padx=(0, 8))
        tools = (
            ("select", "↖ Select"),
            ("wall", "╱ Wall"),
            ("portal", "↦ Bowl door"),
            ("exit", "⇥ Exit"),
            ("stair", "▤ Stair aisle"),
            ("obstacle", "▧ Seat row / obstacle"),
            ("crowd", "◌ Crowd region"),
            ("delete", "⌫ Delete"),
        )
        self.tool_buttons: dict[str, ttk.Button] = {}
        for index, (tool, label) in enumerate(tools):
            button = ttk.Button(toolbar, text=label, width=19,
                                style="ToolActive.TButton" if tool == "select" else "Tool.TButton",
                                command=lambda selected=tool: self._set_tool(selected))
            button.grid(row=index, column=0, pady=2, sticky="ew")
            self.tool_buttons[tool] = button

        ttk.Separator(toolbar, orient="horizontal").grid(row=len(tools), column=0, sticky="ew", pady=6)
        ttk.Button(toolbar, text="Undo", command=self._undo).grid(row=len(tools) + 1, column=0, sticky="ew", pady=2)
        ttk.Button(toolbar, text="Redo", command=self._redo).grid(row=len(tools) + 2, column=0, sticky="ew", pady=2)
        ttk.Button(toolbar, text="Pan", command=lambda: self._set_tool("pan")).grid(
            row=len(tools) + 3, column=0, sticky="ew", pady=2)
        ttk.Button(toolbar, text="Zoom +", command=lambda: self._set_zoom(self.zoom + 0.2)).grid(
            row=len(tools) + 4, column=0, sticky="ew", pady=2)
        ttk.Button(toolbar, text="Zoom −", command=lambda: self._set_zoom(self.zoom - 0.2)).grid(
            row=len(tools) + 5, column=0, sticky="ew", pady=2)
        self.snap_button = ttk.Button(toolbar, text="Grid snap: On", command=self._toggle_snap)
        self.snap_button.grid(row=len(tools) + 6, column=0, sticky="ew", pady=2)

        canvas_frame = ttk.Frame(card)
        canvas_frame.grid(row=1, column=1, sticky="nsew")
        canvas_frame.rowconfigure(0, weight=1)
        canvas_frame.columnconfigure(0, weight=1)
        self.plan_canvas = tk.Canvas(
            canvas_frame,
            background=self.colors["canvas_bg"],
            highlightthickness=1,
            highlightbackground=self.colors["canvas_border"],
        )
        self.plan_canvas.grid(row=0, column=0, sticky="nsew")
        self.plan_canvas.bind("<Configure>", lambda _event: self._draw_plan())
        self.plan_canvas.bind("<ButtonPress-1>", self._on_plan_press)
        self.plan_canvas.bind("<B1-Motion>", self._on_plan_drag)
        self.plan_canvas.bind("<ButtonRelease-1>", self._on_plan_release)

        legend = ttk.Frame(card)
        legend.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        for column, (color_key, text) in enumerate((
            ("bowl_fill", "Seating bowl"),
            ("concourse_fill", "Walkable concourse"),
            ("portal", "Bowl-to-hall door"),
            ("exit", "Exterior exit"),
            ("obstacle", "Seat row / obstacle"),
        )):
            swatch = tk.Canvas(
                legend,
                width=12,
                height=12,
                background=self.colors[color_key],
                highlightthickness=0,
            )
            swatch.grid(row=0, column=column * 2, padx=(4, 2))
            self.legend_swatches.append((swatch, color_key))
            ttk.Label(legend, text=text, style="Subtitle.TLabel").grid(
                row=0, column=column * 2 + 1, padx=(0, 5))
        legend.columnconfigure(10, weight=1)

        footer = ttk.Frame(card)
        footer.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Label(
            footer,
            text="Exterior ≈425 ft | structural roof ≈404 ft | concourse ≈40 ft. "
                 "Other dimensions are model assumptions. Simplified model, not an approved life-safety layout.",
            wraplength=800,
            style="Subtitle.TLabel",
        ).grid(row=0, column=0, sticky="w")
        self._update_layout_summary()

    def _build_plot(self, parent: ttk.Frame) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        card.rowconfigure(1, weight=1)
        card.columnconfigure(0, weight=1)
        head = ttk.Frame(card)
        head.grid(row=0, column=0, sticky="ew")
        ttk.Label(head, text="People remaining", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        self.export_button = ttk.Button(head, text="Export CSV", command=self._export_csv, state="disabled")
        self.export_button.grid(row=0, column=1, sticky="e")
        head.columnconfigure(0, weight=1)
        self.plot_canvas = tk.Canvas(
            card,
            height=150,
            background=self.colors["card_bg"],
            highlightthickness=1,
            highlightbackground=self.colors["card_border"],
        )
        self.plot_canvas.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.plot_canvas.bind("<Configure>", lambda _event: self._draw_plot())

    def _build_scenario_controls(self, parent: ttk.Frame) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=0, column=0, sticky="ew")
        card.columnconfigure(0, weight=1)
        head = ttk.Frame(card)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(head, text="Scenario setup", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        self.status_label = ttk.Label(head, text="Ready", style="StatusReady.TLabel", padding=(8, 3))
        self.status_label.grid(row=0, column=1, sticky="e")
        head.columnconfigure(0, weight=1)

        self.variables = {
            "people": tk.StringVar(value="500"),
            "speed": tk.StringVar(value="4"),
            "placement": tk.StringVar(value="Random"),
            "exit_width": tk.StringVar(value="6"),
            "plan_width": tk.StringVar(value="425"),
            "plan_length": tk.StringVar(value="425"),
            "seed": tk.StringVar(value="1"),
            "animation_speed": tk.StringVar(value="1"),
        }
        fields = ttk.Frame(card)
        fields.grid(row=1, column=0, sticky="ew")
        fields.columnconfigure(0, weight=1)
        fields.columnconfigure(1, weight=1)

        self._add_field(fields, "People", "people", "people", 0, 0, scale=(100, 2000, 1))
        self._add_field(fields, "Average walking speed", "speed", "ft/s", 0, 1, scale=(1, 8, 0.1))
        self._add_combo(fields, "Crowd placement", "placement", ("Random", "Draw a region"), 1, 0)
        self._add_field(fields, "Selected / new doorway width", "exit_width", "ft", 1, 1)
        self._add_field(fields, "Floor-plan width", "plan_width", "ft", 2, 0)
        self._add_field(fields, "Floor-plan length", "plan_length", "ft", 2, 1)
        self._add_field(fields, "Random seed", "seed", "integer", 3, 0)
        self._add_field(fields, "Animation speed", "animation_speed", "×", 3, 1, scale=(0.25, 8, 0.25))
        self.scenario_note = ttk.Label(
            card,
            text="Approximate MSG preset; measurements beyond the stated exterior and roof sizes are assumptions.",
            wraplength=480,
            style="Subtitle.TLabel",
        )
        self.scenario_note.grid(row=2, column=0, sticky="w", pady=(8, 0))

    def _add_field(
        self,
        parent: ttk.Frame,
        label: str,
        key: str,
        unit: str,
        row: int,
        column: int,
        scale: tuple[float, float, float] | None = None,
    ) -> None:
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=column, sticky="ew", padx=4, pady=4)
        ttk.Label(frame, text=label).grid(row=0, column=0, columnspan=2, sticky="w")
        entry = ttk.Entry(frame, textvariable=self.variables[key], width=10)
        entry.grid(row=1, column=0, sticky="ew")
        self.scenario_controls.append(entry)
        ttk.Label(frame, text=unit).grid(row=1, column=1, padx=(4, 0))
        frame.columnconfigure(0, weight=1)
        if scale is not None:
            low, high, resolution = scale
            slider = tk.Scale(
                frame,
                from_=low,
                to=high,
                resolution=resolution,
                orient="horizontal",
                showvalue=False,
                highlightthickness=0,
                background=self.colors["card_bg"],
                foreground=self.colors["text"],
                troughcolor=self.colors["button_bg"],
                activebackground=self.colors["run_bg"],
                highlightbackground=self.colors["card_bg"],
            )
            slider.set(float(self.variables[key].get()))
            slider.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(1, 0))
            self.scenario_controls.append(slider)
            self.scenario_scales.append(slider)
            self.scenario_scale_values[slider] = float(slider.get())
            slider.configure(
                command=lambda value, control=slider, variable=self.variables[key]:
                self._scale_changed(control, variable, value)
            )
            entry.bind("<FocusOut>", lambda _event, control=slider, var=self.variables[key]:
                       self._sync_scale(control, var))
            entry.bind("<Return>", lambda _event, control=slider, var=self.variables[key]:
                       self._sync_scale(control, var))

    @staticmethod
    def _sync_scale(slider: tk.Scale, variable: tk.StringVar) -> None:
        try:
            slider.set(float(variable.get()))
        except ValueError:
            return

    def _scale_changed(
        self,
        slider: tk.Scale,
        variable: tk.StringVar,
        value: str,
    ) -> None:
        numeric_value = float(value)
        previous_value = self.scenario_scale_values.get(slider)
        self.scenario_scale_values[slider] = numeric_value
        if previous_value is None or not math.isclose(numeric_value, previous_value):
            variable.set(value)

    def _add_combo(
        self,
        parent: ttk.Frame,
        label: str,
        key: str,
        values: tuple[str, ...],
        row: int,
        column: int,
    ) -> None:
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=column, sticky="ew", padx=4, pady=4)
        ttk.Label(frame, text=label).grid(row=0, column=0, sticky="w")
        combo = ttk.Combobox(
            frame, textvariable=self.variables[key], values=values, state="readonly"
        )
        combo.grid(row=1, column=0, sticky="ew")
        self.scenario_controls.append(combo)
        combo.bind("<<ComboboxSelected>>", self._placement_changed)
        frame.columnconfigure(0, weight=1)

    def _build_actions(self, parent: ttk.Frame) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.run_button = ttk.Button(
            card, text="Run evacuation", style="Run.TButton", command=self._run_simulation
        )
        self.run_button.grid(row=0, column=0, padx=(0, 5))
        self.reset_button = ttk.Button(card, text="Reset", command=self._reset)
        self.reset_button.grid(row=0, column=1, padx=5)
        self.replay_button = ttk.Button(
            card, text="Replay", command=self._replay, state="disabled"
        )
        self.replay_button.grid(row=0, column=2, padx=5)
        self.live_status = ttk.Label(card, text="Ready", style="Subtitle.TLabel")
        self.live_status.grid(row=0, column=3, padx=(8, 0), sticky="e")
        card.columnconfigure(3, weight=1)

    def _build_results(self, parent: ttk.Frame) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=10)
        card.grid(row=2, column=0, sticky="nsew", pady=(8, 0))
        card.columnconfigure(0, weight=1)
        head = ttk.Frame(card)
        head.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(head, text="Evacuation results", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        self.evacuated_label = ttk.Label(head, text="— / — people out", style="Subtitle.TLabel")
        self.evacuated_label.grid(row=0, column=1, sticky="e")
        head.columnconfigure(0, weight=1)

        metrics = ttk.Frame(card)
        metrics.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        self.metric_values: dict[str, ttk.Label] = {}
        for index, (key, title) in enumerate((
            ("total", "Total time"),
            ("t50", "T50"),
            ("t90", "T90"),
        )):
            metric = ttk.Frame(metrics, relief="solid", borderwidth=1)
            metric.grid(row=0, column=index, sticky="nsew", padx=3)
            ttk.Label(metric, text=title, style="Subtitle.TLabel").grid(
                row=0, column=0, sticky="w", padx=6, pady=(5, 0)
            )
            value = ttk.Label(metric, text="—", font=("TkDefaultFont", 17, "bold"))
            value.grid(row=1, column=0, sticky="w", padx=6)
            self.metric_values[key] = value
            metrics.columnconfigure(index, weight=1)

        self.detail_values: dict[str, ttk.Label] = {}
        detail_frame = ttk.Frame(card)
        detail_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
        for row, (key, label) in enumerate((
            ("simulation_time", "Simulation time"),
            ("exit_usage", "Exit usage"),
            ("largest_queue", "Largest queue"),
            ("assumptions", "Assumptions"),
        )):
            ttk.Label(detail_frame, text=label).grid(row=row, column=0, sticky="nw", pady=3)
            value = ttk.Label(detail_frame, text="—", wraplength=330, justify="left")
            value.grid(row=row, column=1, sticky="ew", pady=3)
            self.detail_values[key] = value
        detail_frame.columnconfigure(1, weight=1)

        ttk.Label(
            card,
            text="Result fields are placeholders until a run completes. Simplified model, not an approved life-safety layout.",
            style="Subtitle.TLabel",
            wraplength=480,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))

    def _world_to_canvas(self, point: tuple[float, float]) -> tuple[float, float]:
        scale = self._canvas_scale() * self.zoom
        cx = self.plan_canvas.winfo_width() / 2 + self.pan_x
        cy = self.plan_canvas.winfo_height() / 2 + self.pan_y
        return cx + point[0] * scale, cy - point[1] * scale

    def _canvas_to_world(self, x: float, y: float) -> tuple[float, float]:
        scale = max(1e-6, self._canvas_scale() * self.zoom)
        cx = self.plan_canvas.winfo_width() / 2 + self.pan_x
        cy = self.plan_canvas.winfo_height() / 2 + self.pan_y
        point = ((x - cx) / scale, (cy - y) / scale)
        if self.snap_enabled:
            return (
                round(point[0] / GRID_STEP) * GRID_STEP,
                round(point[1] / GRID_STEP) * GRID_STEP,
            )
        return point

    def _canvas_scale(self) -> float:
        if self.plan.shape == "rectangular":
            return max(0.1, min(
                (self.plan_canvas.winfo_width() - 28) / self.plan.width_units,
                (self.plan_canvas.winfo_height() - 28) / self.plan.height_units,
            ))
        return max(0.1, min(
            (self.plan_canvas.winfo_width() - 28) / (MODEL_RADIUS * 2),
            (self.plan_canvas.winfo_height() - 28) / (MODEL_RADIUS * 2),
        ))

    def _draw_plan(self) -> None:
        canvas = self.plan_canvas
        canvas.delete("all")
        self.people_shapes.clear()
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width < 50 or height < 50:
            return
        scale = self._canvas_scale() * self.zoom
        cx, cy = self._world_to_canvas((0, 0))

        if self.plan.shape == "circular":
            self._draw_circle(
                cx, cy, 184, scale, self.colors["floor_fill"],
                self.colors["floor_outline"], 2,
            )
            self._draw_circle(
                cx, cy, 175, scale, "", self.colors["roof_outline"], 1, dash=(3, 5)
            )
            self._draw_circle(
                cx, cy, 151, scale, self.colors["concourse_fill"],
                self.colors["concourse_outline"], 1,
            )
            self._draw_circle(
                cx, cy, 139, scale, self.colors["bowl_fill"],
                self.colors["bowl_outline"], 1,
            )
            self._draw_circle(
                cx, cy, 53, scale, self.colors["center_fill"],
                self.colors["center_outline"], 1.5,
            )

            for wedge in range(8):
                canvas.create_arc(
                    cx - 139 * scale,
                    cy - 139 * scale,
                    cx + 139 * scale,
                    cy + 139 * scale,
                    start=wedge * 45,
                    extent=45,
                    style="pieslice",
                    fill=(
                        self.colors["bowl_fill"]
                        if wedge % 2 == 0
                        else self.colors["bowl_alt"]
                    ),
                    outline=self.colors["center_fill"],
                )
            self._draw_circle(
                cx, cy, 53, scale, self.colors["center_fill"],
                self.colors["center_outline"], 1.5,
            )
            self._draw_circle(
                cx, cy, 117, scale, "", self.colors["concourse_outline"],
                1, dash=(5, 5),
            )
            canvas.create_text(cx, cy - 8, text="SEATING BOWL",
                               fill=self.colors["canvas_text"],
                               font=("TkDefaultFont", 9, "bold"))
            canvas.create_text(cx, cy + 8, text="PIE-SHAPED SECTIONS",
                               fill=self.colors["canvas_text"],
                               font=("TkDefaultFont", 8))
            canvas.create_text(cx, cy - 153 * scale, text="CIRCULAR CONCOURSE",
                               fill=self.colors["canvas_text"],
                               font=("TkDefaultFont", 8, "bold"))

            for x, y in (
                (-24, -83), (-12, -89), (14, -91), (27, -84), (78, -5),
                (82, 12), (70, 18), (-75, 4), (-81, 17), (-65, 23),
                (25, 77), (9, 86), (-18, 82), (48, -69), (-49, -67),
            ):
                px, py = self._world_to_canvas((x, y))
                canvas.create_oval(px - 3, py - 3, px + 3, py + 3,
                                   fill=self.colors["seat"],
                                   outline=self.colors["seat_outline"])
        else:
            top_left = self._world_to_canvas(
                (-self.plan.width_units / 2, self.plan.height_units / 2)
            )
            bottom_right = self._world_to_canvas(
                (self.plan.width_units / 2, -self.plan.height_units / 2)
            )
            canvas.create_rectangle(
                *top_left,
                *bottom_right,
                fill=self.colors["floor_fill"],
                outline=self.colors["floor_outline"],
                width=2,
            )
            canvas.create_text(
                cx, cy, text="FIXED VALIDATION ROOM",
                fill=self.colors["canvas_text"],
                font=("TkDefaultFont", 10, "bold"),
            )

        for item in self.plan.items:
            self._draw_item(item)
        self._draw_people()
        canvas.create_text(cx, 12, text="N", fill=self.colors["canvas_text"])
        footer = (
            "Approximate MSG preset · not to scale"
            if self.plan.shape == "circular"
            else "Fixed 100 ft × 20 ft hand-validation fixture"
        )
        canvas.create_text(cx, height - 12, text=footer,
                           fill=self.colors["canvas_text"],
                           font=("TkDefaultFont", 8))
        self._update_layout_summary()

    def _draw_circle(
        self,
        cx: float,
        cy: float,
        radius: float,
        scale: float,
        fill: str,
        outline: str,
        width: float,
        **options: object,
    ) -> None:
        self.plan_canvas.create_oval(
            cx - radius * scale, cy - radius * scale,
            cx + radius * scale, cy + radius * scale,
            fill=fill, outline=outline, width=width, **options,
        )

    def _draw_item(self, item: PlanItem) -> None:
        canvas = self.plan_canvas
        x1, y1 = self._world_to_canvas((item.x1, item.y1))
        x2, y2 = self._world_to_canvas((item.x2, item.y2))
        tag = ("editable", f"item:{item.id}")
        if item.type in ("portal", "exit"):
            center = item.center
            radius = math.hypot(*center)
            if radius:
                ux, uy = center[0] / radius, center[1] / radius
                half = item.width * self.display_units_per_foot / 2
                tangent = (-uy, ux)
                a = self._world_to_canvas((center[0] + tangent[0] * half,
                                           center[1] + tangent[1] * half))
                b = self._world_to_canvas((center[0] - tangent[0] * half,
                                           center[1] - tangent[1] * half))
            else:
                a, b = (x1 - 6, y1), (x1 + 6, y1)
            if item.type == "portal":
                color, label = (
                    self.colors["portal"],
                    f"{item.id[-1:].upper()} {item.width:g} ft",
                )
            else:
                color, label = (
                    self.colors["exit"],
                    f"{item.id.replace('exit-', '').upper()} exit {item.width:g} ft",
                )
            canvas.create_line(*a, *b, fill=color, width=6, capstyle=tk.ROUND, tags=tag)
            if radius and item.type == "exit":
                label_position = (center[0] - ux * 24, center[1] - uy * 24)
            elif radius:
                label_position = (center[0] - uy * 12, center[1] + ux * 12)
            else:
                label_position = (center[0], center[1] - 12)
            lx, ly = self._world_to_canvas(label_position)
            canvas.create_text(lx, ly, text=label, fill=color,
                               font=("TkDefaultFont", 8, "bold"), tags=tag)
        elif item.type == "wall":
            canvas.create_line(x1, y1, x2, y2, fill=self.colors["wall"],
                               width=max(3, item.width * self._canvas_scale() * self.zoom),
                               capstyle=tk.ROUND, tags=tag)
        elif item.type == "stair":
            canvas.create_line(x1, y1, x2, y2, fill=self.colors["stair"],
                               width=max(4, item.width * self._canvas_scale() * self.zoom),
                               dash=(4, 3), tags=tag)
        elif item.type in ("obstacle", "crowd"):
            left, right = sorted((x1, x2))
            top, bottom = sorted((y1, y2))
            color = (
                self.colors["obstacle"]
                if item.type == "obstacle"
                else self.colors["crowd"]
            )
            canvas.create_rectangle(left, top, right, bottom, fill=color,
                                    stipple="gray50", outline=color,
                                    dash=(3, 2) if item.type == "crowd" else (),
                                    tags=tag)
            if item.type == "obstacle":
                for fraction in (0.25, 0.5, 0.75):
                    sx = left + (right - left) * fraction
                    canvas.create_line(
                        sx, top, sx, bottom, fill=self.colors["obstacle_line"],
                        dash=(3, 2),
                        tags=tag,
                    )
        if self.selected_id == item.id:
            center = self._world_to_canvas(item.center)
            canvas.create_oval(center[0] - 8, center[1] - 8, center[0] + 8, center[1] + 8,
                               outline=self.colors["selection"], width=2)

    def _draw_people(self) -> None:
        if self.last_frame is None:
            return
        values = self.last_frame.people
        scale = self._canvas_scale() * self.zoom
        size = max(2, min(5, scale * 2.2))
        if len(self.people_shapes) != len(values) // 3:
            self.plan_canvas.delete("person")
            self.people_shapes.clear()
            for index in range(len(values) // 3):
                shape = self.plan_canvas.create_oval(0, 0, 0, 0,
                                                     fill=self.colors["people"],
                                                     outline="", tags=("person",))
                self.people_shapes.append(shape)
        for index, shape in enumerate(self.people_shapes):
            offset = index * 3
            x, y, exited = values[offset], values[offset + 1], values[offset + 2]
            if exited:
                self.plan_canvas.itemconfigure(shape, state="hidden")
            else:
                px, py = self._world_to_canvas((x, y))
                self.plan_canvas.coords(shape, px - size, py - size, px + size, py + size)
                self.plan_canvas.itemconfigure(shape, state="normal")

    def _update_layout_summary(self) -> None:
        if not hasattr(self, "layout_summary"):
            return
        portals = sum(item.type == "portal" for item in self.plan.items)
        exits = sum(item.type == "exit" for item in self.plan.items)
        self.layout_summary.configure(text=f"{portals} bowl-to-hall doors · {exits} exterior exits")

    def _draw_plot(self) -> None:
        canvas = self.plot_canvas
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        left, right, top, bottom = 44, 14, 14, 30
        if width <= left + right or height <= top + bottom:
            return
        x_end, y_end = width - right, height - bottom
        canvas.create_line(left, top, left, y_end, fill=self.colors["plot_axis"])
        canvas.create_line(left, y_end, x_end, y_end, fill=self.colors["plot_axis"])
        people_count = self.result.total_people if self.result else 500
        canvas.create_text(
            left - 6, top, text=str(people_count), anchor="e",
            fill=self.colors["canvas_text"],
        )
        canvas.create_text(
            left - 6, y_end, text="0", anchor="e",
            fill=self.colors["canvas_text"],
        )
        canvas.create_text(
            width // 2, height - 9, text="Time (seconds)", anchor="n",
            fill=self.colors["canvas_text"],
        )
        canvas.create_text(
            11, height // 2, text="People remaining", angle=90,
            fill=self.colors["canvas_text"],
        )
        if self.result is None:
            canvas.create_text(width // 2, (top + y_end) // 2,
                               text="Plot placeholder · run evacuation to see results",
                               fill=self.colors["secondary_text"])
            return

        samples = self.result.remaining_history
        max_time = max(self.result.elapsed_s, 1e-9)
        max_people = max(self.result.total_people, 1)
        points: list[float] = []
        for time_s, remaining in samples:
            points.extend((
                left + (time_s / max_time) * (x_end - left),
                y_end - (remaining / max_people) * (y_end - top),
            ))
        if len(points) >= 4:
            canvas.create_line(*points, fill=self.colors["plot_line"], width=2)
        for milestone, time_s in (("T50", self.result.t50_s), ("T90", self.result.t90_s)):
            if time_s is None:
                continue
            population_target = math.ceil(
                self.result.total_people * (0.5 if milestone == "T50" else 0.9)
            )
            remaining = self.result.total_people - population_target
            x = left + (time_s / max_time) * (x_end - left)
            y = y_end - (remaining / max_people) * (y_end - top)
            canvas.create_oval(x - 4, y - 4, x + 4, y + 4,
                               fill=self.colors["plot_milestone"],
                               outline=self.colors["card_bg"])
            canvas.create_text(x, max(top + 6, y - 10), text=milestone,
                               fill=self.colors["plot_milestone"],
                               font=("TkDefaultFont", 8, "bold"))

    def _set_tool(self, tool: str) -> None:
        self.active_tool = tool
        for name, button in self.tool_buttons.items():
            button.configure(style="ToolActive.TButton" if name == tool else "Tool.TButton")
        if tool == "crowd":
            self.live_status.configure(text="Draw a crowd placement region")
        else:
            self.live_status.configure(text=f"Tool: {tool}")

    def _toggle_snap(self) -> None:
        self.snap_enabled = not self.snap_enabled
        self.snap_button.configure(text=f"Grid snap: {'On' if self.snap_enabled else 'Off'}")

    def _set_zoom(self, zoom: float) -> None:
        self.zoom = max(0.5, min(2.5, zoom))
        self._draw_plan()

    def _snapshot(self) -> None:
        self.undo_stack.append(tuple(self.plan.items))
        if len(self.undo_stack) > 50:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _undo(self) -> None:
        if not self.undo_stack:
            return
        self.redo_stack.append(tuple(self.plan.items))
        self.plan = self.plan.with_items(self.undo_stack.pop())
        self.selected_id = None
        self._draw_plan()

    def _redo(self) -> None:
        if not self.redo_stack:
            return
        self.undo_stack.append(tuple(self.plan.items))
        self.plan = self.plan.with_items(self.redo_stack.pop())
        self.selected_id = None
        self._draw_plan()

    def _snap_door(self, point: tuple[float, float], kind: str) -> tuple[float, float]:
        radius = 139.0 if kind == "portal" else MODEL_RADIUS
        angle = math.atan2(point[1], point[0])
        angle = round(angle / (math.pi / 2)) * (math.pi / 2)
        return math.cos(angle) * radius, math.sin(angle) * radius

    def _hit_item(self, point: tuple[float, float]) -> PlanItem | None:
        for item in reversed(self.plan.items):
            if item.type in ("portal", "exit"):
                threshold = max(8, item.width * MODEL_UNITS_PER_FOOT)
                if math.hypot(point[0] - item.x1, point[1] - item.y1) <= threshold:
                    return item
            elif item.type in ("obstacle", "crowd"):
                if (
                    min(item.x1, item.x2) - 5 <= point[0] <= max(item.x1, item.x2) + 5
                    and min(item.y1, item.y2) - 5 <= point[1] <= max(item.y1, item.y2) + 5
                ):
                    return item
            else:
                dx, dy = item.x2 - item.x1, item.y2 - item.y1
                denom = dx * dx + dy * dy
                fraction = 0 if denom == 0 else max(
                    0, min(1, ((point[0] - item.x1) * dx + (point[1] - item.y1) * dy) / denom)
                )
                distance = math.hypot(
                    point[0] - (item.x1 + fraction * dx),
                    point[1] - (item.y1 + fraction * dy),
                )
                if distance <= 8:
                    return item
        return None

    def _on_plan_press(self, event: tk.Event) -> None:
        point = self._canvas_to_world(event.x, event.y)
        if self.active_tool == "pan":
            self.drag_state = {"kind": "pan", "screen": (event.x, event.y),
                               "origin": (self.pan_x, self.pan_y)}
            return
        if self.active_tool == "select":
            item = self._hit_item(point)
            self.selected_id = item.id if item else None
            if item and item.type in ("portal", "exit"):
                self.variables["exit_width"].set(f"{item.width:g}")
            self.drag_state = {
                "kind": "move", "item": item, "point": point,
                "items": tuple(self.plan.items),
            } if item else None
            self._draw_plan()
            return
        if self.active_tool == "delete":
            item = self._hit_item(point)
            if item:
                self._snapshot()
                self.plan = self.plan.with_items(tuple(
                    candidate for candidate in self.plan.items if candidate.id != item.id
                ))
                self.selected_id = None
                self._draw_plan()
            return
        if self.active_tool in ("portal", "exit"):
            self._add_door(point, self.active_tool)
            return
        if self.active_tool in ("wall", "stair", "obstacle", "crowd"):
            self.drag_state = {"kind": "draw", "tool": self.active_tool, "start": point}
            return

    def _on_plan_drag(self, event: tk.Event) -> None:
        if not self.drag_state:
            return
        kind = self.drag_state["kind"]
        if kind == "pan":
            screen = self.drag_state["screen"]
            origin = self.drag_state["origin"]
            self.pan_x = origin[0] + event.x - screen[0]
            self.pan_y = origin[1] + event.y - screen[1]
            self._draw_plan()
        elif kind == "move":
            item = self.drag_state["item"]
            if item is None:
                return
            origin = self.drag_state["point"]
            current = self._canvas_to_world(event.x, event.y)
            dx, dy = current[0] - origin[0], current[1] - origin[1]
            if item.type in ("portal", "exit"):
                center = self._snap_door((item.x1 + dx, item.y1 + dy), item.type)
                updated = PlanItem(item.id, item.type, *center, *center, item.width)
            else:
                updated = PlanItem(item.id, item.type, item.x1 + dx, item.y1 + dy,
                                   item.x2 + dx, item.y2 + dy, item.width)
            items = tuple(updated if candidate.id == item.id else candidate
                          for candidate in self.drag_state["items"])
            self.plan = self.plan.with_items(items)
            self._draw_plan()
        elif kind == "draw":
            start = self.drag_state["start"]
            end = self._canvas_to_world(event.x, event.y)
            self._draw_preview(start, end)

    def _draw_preview(self, start: tuple[float, float], end: tuple[float, float]) -> None:
        if self.preview_shape is not None:
            self.plan_canvas.delete(self.preview_shape)
        x1, y1 = self._world_to_canvas(start)
        x2, y2 = self._world_to_canvas(end)
        tool = self.drag_state["tool"] if self.drag_state else ""
        if tool in ("obstacle", "crowd"):
            self.preview_shape = self.plan_canvas.create_rectangle(
                x1, y1, x2, y2,
                outline=(
                    self.colors["crowd"]
                    if tool == "crowd"
                    else self.colors["obstacle"]
                ),
                dash=(4, 3), tags=("preview",),
            )
        else:
            self.preview_shape = self.plan_canvas.create_line(
                x1, y1, x2, y2,
                fill=(
                    self.colors["wall"]
                    if tool == "wall"
                    else self.colors["stair"]
                ),
                dash=(4, 3), width=3, tags=("preview",),
            )

    def _on_plan_release(self, event: tk.Event) -> None:
        if not self.drag_state:
            return
        state = self.drag_state
        self.drag_state = None
        if state["kind"] == "draw":
            self.plan_canvas.delete("preview")
            self.preview_shape = None
            start = state["start"]
            end = self._canvas_to_world(event.x, event.y)
            if math.hypot(end[0] - start[0], end[1] - start[1]) < 4:
                self._draw_plan()
                return
            self._snapshot()
            tool = state["tool"]
            item_type = "obstacle" if tool == "obstacle" else tool
            item = PlanItem(
                f"{item_type}-{self.next_id}", item_type,
                start[0], start[1], end[0], end[1],
            )
            self.next_id += 1
            self.plan = self.plan.with_items((*self.plan.items, item))
            self.selected_id = item.id
        elif state["kind"] == "move":
            self.undo_stack.append(state["items"])
            self.redo_stack.clear()
        self._draw_plan()

    def _add_door(self, point: tuple[float, float], kind: str) -> None:
        try:
            width = float(self.variables["exit_width"].get())
            if not 1 <= width <= 20:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid doorway width", "Door width must be from 1 to 20 ft.")
            return
        self._snapshot()
        snapped = self._snap_door(point, kind)
        item_type = "portal" if kind == "portal" else "exit"
        item = PlanItem(f"{item_type}-{self.next_id}", item_type,
                        *snapped, *snapped, width)
        self.next_id += 1
        self.plan = self.plan.with_items((*self.plan.items, item))
        self.selected_id = item.id
        self._draw_plan()

    def _placement_changed(self, _event: tk.Event | None = None) -> None:
        if self.variables["placement"].get() == "Draw a region" and not any(
            item.type == "crowd" for item in self.plan.items
        ):
            self._set_tool("crowd")
            self.live_status.configure(text="Draw a crowd region before running this placement mode")

    def _validated_config(self) -> tuple[SimulationConfig, str, tuple[float, float, float, float] | None]:
        try:
            people = int(self.variables["people"].get())
            speed = float(self.variables["speed"].get())
            seed = int(self.variables["seed"].get())
            exit_width = float(self.variables["exit_width"].get())
            width_ft = float(self.variables["plan_width"].get())
            length_ft = float(self.variables["plan_length"].get())
            animation_speed = float(self.variables["animation_speed"].get())
            if not 100 <= people <= 2000:
                raise ValueError("People must be between 100 and 2,000.")
            if not 1 <= speed <= 8:
                raise ValueError("Walking speed must be from 1 to 8 ft/s.")
            if not 0 <= seed <= 2_147_483_647:
                raise ValueError("Seed must be an integer from 0 to 2,147,483,647.")
            if not 1 <= exit_width <= 20:
                raise ValueError("Door width must be from 1 to 20 ft.")
            if not 20 <= width_ft <= 500 or not 20 <= length_ft <= 500:
                raise ValueError("Floor-plan dimensions must be from 20 to 500 ft.")
            if not 0.25 <= animation_speed <= 8:
                raise ValueError("Animation speed must be from 0.25× to 8×.")
        except ValueError as exc:
            if str(exc).startswith(("People", "Walking", "Seed", "Door", "Floor-plan", "Animation")):
                raise
            raise ValueError("Enter valid numeric values for all scenario inputs.") from exc

        placement: str = "random"
        region = None
        if self.variables["placement"].get() == "Draw a region":
            crowds = [item for item in self.plan.items if item.type == "crowd"]
            if not crowds:
                raise ValueError("Draw a crowd placement region before running.")
            crowd = crowds[-1]
            region = (
                min(crowd.x1, crowd.x2), min(crowd.y1, crowd.y2),
                max(crowd.x1, crowd.x2), max(crowd.y1, crowd.y2),
            )
            placement = "region"

        config = SimulationConfig(
            population=people,
            walking_speed_ft_s=speed,
            seed=seed,
            units_per_foot=(368 / width_ft),
        )
        self.animation_speed = animation_speed
        return config, placement, region

    def _run_simulation(self) -> None:
        if self.validation_case is not None:
            config = self.validation_case.config
            placement = "random"
            region = None
            starting_positions = self.validation_case.starting_positions
        else:
            try:
                config, placement, region = self._validated_config()
            except ValueError as exc:
                self.status_label.configure(text="Invalid", style="StatusInvalid.TLabel")
                self.live_status.configure(text=str(exc))
                return
            starting_positions = None
        self.result = None
        self.last_frame = None
        self.people_shapes.clear()
        self.export_button.configure(state="disabled")
        self.replay_button.configure(state="disabled")
        self.status_label.configure(text="Running", style="StatusRunning.TLabel")
        self.live_status.configure(text="Preparing routes and running simulation…")
        self.run_button.configure(state="disabled")
        self.reset_button.configure(state="disabled")
        self.worker_active = True
        self._update_plan_file_buttons()
        worker = threading.Thread(
            target=self._simulation_worker,
            args=(self.plan, config, placement, region, starting_positions),
            daemon=True,
        )
        worker.start()

    def _simulation_worker(
        self,
        plan: FloorPlan,
        config: SimulationConfig,
        placement: str,
        region: tuple[float, float, float, float] | None,
        starting_positions: tuple[Point, ...] | None,
    ) -> None:
        last_reported_second = [-1]

        def report(time_s: float, evacuated: int, total: int) -> None:
            second = int(time_s)
            if second > last_reported_second[0]:
                last_reported_second[0] = second
                self.worker_messages.put(("progress", (time_s, evacuated, total)))

        try:
            result = simulate(
                plan,
                config,
                placement=placement,  # type: ignore[arg-type]
                region=region,
                starting_positions=starting_positions,
                progress=report,
            )
        except (ValueError, RuntimeError, MemoryError) as exc:
            self.worker_messages.put(("error", str(exc)))
            return
        self.worker_messages.put(("result", result))

    def _poll_worker(self) -> None:
        try:
            while True:
                kind, payload = self.worker_messages.get_nowait()
                if kind == "progress":
                    time_s, evacuated, total = payload
                    self.live_status.configure(
                        text=f"Simulation {time_s:.0f} s · {evacuated}/{total} evacuated"
                    )
                elif kind == "error":
                    self.worker_active = False
                    self._update_plan_file_buttons()
                    self.run_button.configure(state="normal")
                    self.reset_button.configure(state="normal")
                    self.status_label.configure(text="Invalid", style="StatusInvalid.TLabel")
                    self.live_status.configure(text=str(payload))
                    messagebox.showerror("Simulation error", str(payload))
                elif kind == "result":
                    self.worker_active = False
                    self._update_plan_file_buttons()
                    self.run_button.configure(state="normal")
                    self.reset_button.configure(state="normal")
                    self._show_result(payload)
        except queue.Empty:
            pass
        self.after(100, self._poll_worker)

    def _show_result(self, result: SimulationResult) -> None:
        self.result = result
        self.export_button.configure(state="normal" if result.status == "complete" else "disabled")
        self.replay_button.configure(state="normal" if result.frames else "disabled")
        self._update_result_fields(0, 0)
        self._draw_plot()
        if result.status == "invalid":
            self.status_label.configure(text="Invalid", style="StatusInvalid.TLabel")
            self.live_status.configure(text=result.error or "Invalid layout.")
            messagebox.showerror("Invalid evacuation layout", result.error or "No valid routes.")
            return
        if result.status == "timeout":
            self.status_label.configure(text="Invalid", style="StatusInvalid.TLabel")
            self.live_status.configure(
                text=f"Timed out after {result.elapsed_s:.0f} s; {result.evacuated}/{result.total_people} evacuated."
            )
            return
        self.status_label.configure(text="Running", style="StatusRunning.TLabel")
        self.live_status.configure(text="Playing evacuation animation")
        self._start_animation()

    def _update_result_fields(self, frame: SimulationFrame, time_s: float) -> None:
        if self.result is None:
            return
        evacuated = sum(
            1 for index in range(2, len(frame.people), 3) if frame.people[index] >= 0.5
        )
        self.evacuated_label.configure(
            text=f"{evacuated} / {self.result.total_people} people out "
                 f"({100 * evacuated / self.result.total_people:.1f}%)"
        )
        self.detail_values["simulation_time"].configure(text=f"{time_s:.2f} s ({time_s / 60:.2f} min)")
        usage = " · ".join(f"{exit_id}: {count}" for exit_id, count in self.result.exit_usage.items())
        self.detail_values["exit_usage"].configure(text=usage or "—")
        self.detail_values["largest_queue"].configure(
            text=f"{self.result.largest_queue} people · {self.result.bottleneck_exit_id or '—'}"
        )
        self.detail_values["assumptions"].configure(
            text=(f"{self.result.total_people} people, {self.variables['speed'].get()} ft/s, "
                  f"{'fixed validation' if self.validation_case else self.variables['placement'].get().lower()} placement, "
                  f"seed {self.variables['seed'].get()}, "
                  f"{sum(item.type == 'exit' for item in self.plan.items)} exterior exits")
        )
        self.metric_values["total"].configure(
            text=f"{self.result.elapsed_s:.2f} s\n({self.result.elapsed_s / 60:.2f} min)"
        )
        self.metric_values["t50"].configure(text=self._format_milestone(self.result.t50_s))
        self.metric_values["t90"].configure(text=self._format_milestone(self.result.t90_s))

    @staticmethod
    def _format_milestone(time_s: float | None) -> str:
        if time_s is None:
            return "—"
        return f"{time_s:.2f} s\n({time_s / 60:.2f} min)"

    def _start_animation(self) -> None:
        if self.result is None or not self.result.frames:
            return
        if self.animation_id is not None:
            self.after_cancel(self.animation_id)
        self.animation_started = time.perf_counter()
        self.last_animated_frame = -1
        self._animate()

    def _animate(self) -> None:
        if self.result is None or not self.result.frames:
            return
        target_time = min(
            self.result.elapsed_s,
            (time.perf_counter() - self.animation_started) * self.animation_speed,
        )
        frame_index = 0
        for index, frame in enumerate(self.result.frames):
            if frame.time_s > target_time:
                break
            frame_index = index
        frame = self.result.frames[frame_index]
        next_frame = self.result.frames[min(frame_index + 1, len(self.result.frames) - 1)]
        duration = next_frame.time_s - frame.time_s
        fraction = 0.0 if duration <= 0 else (target_time - frame.time_s) / duration
        fraction = max(0.0, min(1.0, fraction))
        interpolated = array("f")
        for offset in range(0, len(frame.people), 3):
            x1, y1, exited = frame.people[offset:offset + 3]
            x2, y2, next_exited = next_frame.people[offset:offset + 3]
            if exited:
                interpolated.extend((x1, y1, 1.0))
            else:
                interpolated.extend((
                    x1 + (x2 - x1) * fraction,
                    y1 + (y2 - y1) * fraction,
                    1.0 if next_exited and fraction >= 1.0 else 0.0,
                ))
        display_frame = SimulationFrame(target_time, interpolated)
        self.last_frame = display_frame
        self._draw_people()
        self._update_result_fields(display_frame, target_time)
        if target_time >= self.result.elapsed_s:
            self.status_label.configure(text="Complete", style="StatusReady.TLabel")
            self.live_status.configure(text=f"Complete in {self.result.elapsed_s:.2f} s")
            self.animation_id = None
            return
        self.animation_id = self.after(100, self._animate)

    def _replay(self) -> None:
        if self.result is None:
            return
        self.last_frame = self.result.frames[0]
        self._draw_plan()
        self._start_animation()
        self.status_label.configure(text="Running", style="StatusRunning.TLabel")

    def _export_csv(self) -> None:
        if self.result is None:
            return
        path = filedialog.asksaveasfilename(
            title="Export evacuation results",
            defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"),),
            initialfile="evacuation-results.csv",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="") as output:
                output.write("seconds,people_remaining\n")
                for time_s, remaining in self.result.remaining_history:
                    output.write(f"{time_s:.2f},{remaining}\n")
        except OSError as exc:
            messagebox.showerror("CSV export failed", str(exc))

    def _plan_settings(self) -> PlanSettings:
        try:
            people = int(self.variables["people"].get())
            speed = float(self.variables["speed"].get())
            doorway_width = float(self.variables["exit_width"].get())
            plan_width = float(self.variables["plan_width"].get())
            plan_length = float(self.variables["plan_length"].get())
            seed = int(self.variables["seed"].get())
            animation_speed = float(self.variables["animation_speed"].get())
        except ValueError as exc:
            raise PlanFileError("Enter valid scenario settings before saving.") from exc

        placement = self.variables["placement"].get()
        if placement == "Random":
            placement_mode = "Random"
        elif placement == "Draw a region":
            placement_mode = "Draw a region"
        else:
            raise PlanFileError("Choose Random or Draw a region for crowd placement.")

        return PlanSettings(
            population=people,
            walking_speed_ft_s=speed,
            placement=placement_mode,
            doorway_width_ft=doorway_width,
            plan_width_ft=plan_width,
            plan_length_ft=plan_length,
            seed=seed,
            animation_speed=animation_speed,
        )

    def _save_plan(self) -> None:
        if self.worker_active or self.validation_case is not None:
            return
        path = filedialog.asksaveasfilename(
            title="Save floor plan",
            defaultextension=".json",
            filetypes=(("Stadium evacuation plans", "*.json"),),
            initialfile="stadium-plan.json",
        )
        if not path:
            return
        try:
            contents = serialize_plan(
                self.plan,
                self._plan_settings(),
                self.display_units_per_foot,
            )
            Path(path).write_text(contents, encoding="utf-8")
        except (OSError, PlanFileError) as exc:
            messagebox.showerror("Could not save floor plan", str(exc))
            return
        self.live_status.configure(text=f"Saved floor plan: {Path(path).name}")

    def _open_plan(self) -> None:
        if self.worker_active or self.validation_case is not None:
            return
        path = filedialog.askopenfilename(
            title="Open floor plan",
            filetypes=(("Stadium evacuation plans", "*.json"), ("JSON files", "*.json")),
        )
        if not path:
            return
        try:
            document = deserialize_plan(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, PlanFileError) as exc:
            messagebox.showerror("Could not open floor plan", str(exc))
            return

        self._reset()
        self.plan = document.plan
        self.variables["people"].set(str(document.settings.population))
        self.variables["speed"].set(f"{document.settings.walking_speed_ft_s:g}")
        self.variables["placement"].set(document.settings.placement)
        self.variables["exit_width"].set(f"{document.settings.doorway_width_ft:g}")
        self.variables["plan_width"].set(f"{document.settings.plan_width_ft:g}")
        self.variables["plan_length"].set(f"{document.settings.plan_length_ft:g}")
        self.variables["seed"].set(str(document.settings.seed))
        self.variables["animation_speed"].set(f"{document.settings.animation_speed:g}")
        self.display_units_per_foot = document.display_units_per_foot
        self.animation_speed = document.settings.animation_speed
        self.next_id = max(
            (
                int(suffix)
                for item in self.plan.items
                if (suffix := item.id.rpartition("-")[2]).isdigit()
            ),
            default=0,
        ) + 1
        self._draw_plan()
        self.live_status.configure(text=f"Opened floor plan: {Path(path).name}")
        self._placement_changed()

    def _update_plan_file_buttons(self) -> None:
        state = (
            "disabled"
            if self.worker_active or self.validation_case is not None
            else "normal"
        )
        self.open_plan_button.configure(state=state)
        self.save_plan_button.configure(state=state)

    def _reset(self) -> None:
        if self.worker_active:
            return
        was_validation_case = self.validation_case is not None
        self.validation_case = None
        self.display_units_per_foot = MODEL_UNITS_PER_FOOT
        if self.animation_id is not None:
            self.after_cancel(self.animation_id)
            self.animation_id = None
        if was_validation_case:
            for control, state in zip(
                self.scenario_controls, self.scenario_control_states
            ):
                control.configure(state=state)
            for button in self.tool_buttons.values():
                button.configure(state="normal")
            self.snap_button.configure(state="normal")
            self.plan_canvas.configure(state="normal")
            self.scenario_note.configure(
                text="Approximate MSG preset; measurements beyond the stated exterior and roof sizes are assumptions."
            )
        self.plan = FloorPlan.msg_preset()
        self.variables["people"].set("500")
        self.variables["speed"].set("4")
        self.variables["placement"].set("Random")
        self.variables["exit_width"].set("6")
        self.variables["plan_width"].set("425")
        self.variables["plan_length"].set("425")
        self.variables["seed"].set("1")
        self.variables["animation_speed"].set("1")
        self.snap_enabled = True
        self.zoom = 1
        self.pan_x = self.pan_y = 0
        self.selected_id = None
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.result = None
        self.last_frame = None
        self.people_shapes.clear()
        self.status_label.configure(text="Ready", style="StatusReady.TLabel")
        self.live_status.configure(text="Ready")
        self.evacuated_label.configure(text="— / — people out")
        for value in self.metric_values.values():
            value.configure(text="—")
        for key in ("simulation_time", "exit_usage", "largest_queue", "assumptions"):
            self.detail_values[key].configure(text="—")
        self.export_button.configure(state="disabled")
        self.replay_button.configure(state="disabled")
        self.snap_button.configure(text="Grid snap: On")
        self._update_plan_file_buttons()
        self._set_tool("select")
        self._draw_plan()
        self._draw_plot()


if __name__ == "__main__":
    app = StadiumEvacuationApp()
    app.mainloop()
