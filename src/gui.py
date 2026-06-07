import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from NSGA import (
    INPUT_LIMITS, SELECTION_METHODS, generate_cloud_nodes,
    generate_fog_nodes, generate_tasks, objective_minima, validate_configuration,
)
from scheduler import ALGORITHMS, evolve_schedule
from random import Random

COMPARE_ALGORITHMS = 'Compare Algorithms'

class FogCloudSchedulerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Cloud resource allocation Group 5")
        self.root.geometry("1400x900")
        self.root.configure(bg='#f0f0f0')

        

        self.use_fog = tk.BooleanVar(value=True)
        self.use_cloud = tk.BooleanVar(value=True)
        self.num_fog = tk.IntVar(value=2)
        self.num_cloud = tk.IntVar(value=2)
        self.num_tasks = tk.IntVar(value=6)
        self.pop_size = tk.IntVar(value=40)
        self.generations = tk.IntVar(value=50)
        self.mutation_rate = tk.DoubleVar(value=0.1)
        self.variation_choice = tk.StringVar(value='1')
        self.algorithm_choice = tk.StringVar(value=ALGORITHMS['nsga2'])


        self.job = None
        self.create_widgets()

    def create_widgets(self):
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        left_panel = ttk.Frame(main_frame)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        config_frame = ttk.LabelFrame(
            left_panel, text="Configuration", padding="15")
        config_frame.pack(fill=tk.BOTH, expand=True)

        node_frame = ttk.LabelFrame(
            config_frame, text="Node Types", padding="10")
        node_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Checkbutton(node_frame, text="Enable Fog Nodes",
                        variable=self.use_fog).pack(anchor=tk.W)
        ttk.Checkbutton(node_frame, text="Enable Cloud Nodes",
                        variable=self.use_cloud).pack(anchor=tk.W)

        infra_frame = ttk.LabelFrame(
            config_frame, text="Infrastructure", padding="10")
        infra_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(infra_frame, text="Number of Fog Nodes:").grid(
            row=0, column=0, sticky=tk.W, pady=5)
        ttk.Spinbox(infra_frame, from_=2, to=10, textvariable=self.num_fog,
                    width=15).grid(row=0, column=1, padx=5)

        ttk.Label(infra_frame, text="Number of Cloud Nodes:").grid(
            row=1, column=0, sticky=tk.W, pady=5)
        ttk.Spinbox(infra_frame, from_=2, to=10, textvariable=self.num_cloud,
                    width=15).grid(row=1, column=1, padx=5)

        ttk.Label(infra_frame, text="Number of Tasks:").grid(
            row=2, column=0, sticky=tk.W, pady=5)
        ttk.Spinbox(infra_frame, from_=5, to=50, textvariable=self.num_tasks,
                    width=15).grid(row=2, column=1, padx=5)

        algo_frame = ttk.LabelFrame(
            config_frame, text="Optimizer", padding="10")
        algo_frame.pack(fill=tk.X, pady=(0, 10))

        algorithm_picker = ttk.Combobox(
            algo_frame, textvariable=self.algorithm_choice, state='readonly',
            values=(*ALGORITHMS.values(), COMPARE_ALGORITHMS), width=28,
        )
        algorithm_picker.grid(row=0, column=0, columnspan=2, sticky=tk.EW, pady=(0, 5))
        algorithm_picker.bind('<<ComboboxSelected>>', self.update_algorithm_controls)

        ttk.Label(algo_frame, text="Population Size:").grid(
            row=1, column=0, sticky=tk.W, pady=5)
        ttk.Spinbox(algo_frame, from_=20, to=100, textvariable=self.pop_size,
                    width=15).grid(row=1, column=1, padx=5)

        ttk.Label(algo_frame, text="Generations:").grid(
            row=2, column=0, sticky=tk.W, pady=5)
        ttk.Spinbox(algo_frame, from_=10, to=200, textvariable=self.generations,
                    width=15).grid(row=2, column=1, padx=5)

        ttk.Label(algo_frame, text="Mutation Rate:").grid(
            row=3, column=0, sticky=tk.W, pady=5)
        self.mutation_input = ttk.Spinbox(
            algo_frame, from_=0.0, to=1.0, increment=0.05,
            textvariable=self.mutation_rate, width=15)
        self.mutation_input.grid(row=3, column=1, padx=5)

        var_frame = ttk.LabelFrame(
            config_frame, text="NSGA-II Selection", padding="10")
        var_frame.pack(fill=tk.X, pady=(0, 10))

        self.selection_buttons = []
        for value, label in (*SELECTION_METHODS.items(), ('compare', 'Compare All Methods')):
            button = ttk.Radiobutton(
                var_frame, text=label, variable=self.variation_choice, value=value)
            button.pack(anchor=tk.W)
            self.selection_buttons.append(button)
        btn_frame = ttk.Frame(config_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        self.start_button = ttk.Button(btn_frame, text="Start Optimization", command=self.run_optimization)
        self.start_button.pack(fill=tk.X, pady=2)
        ttk.Button(btn_frame, text="Stop / Clear",
                   command=self.reset).pack(fill=tk.X, pady=2)

        right_panel = ttk.Frame(main_frame)
        right_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        top_section = ttk.Frame(right_panel)
        top_section.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        log_frame = ttk.LabelFrame(
            top_section, text="Optimization Progress", padding="10")
        log_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=15, width=40, wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        graph_frame = ttk.LabelFrame(
            top_section, text="Convergence Graph", padding="10")
        graph_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.fig = Figure(figsize=(6, 4), dpi=100)
        self.ax1 = self.fig.add_subplot(211)
        self.ax2 = self.fig.add_subplot(212)

        self.ax1.set_title('Best Delay per Generation')
        self.ax1.set_xlabel('Generation')
        self.ax1.set_ylabel('Delay')
        self.ax1.grid(True, alpha=0.3)

        self.ax2.set_title('Best Energy per Generation')
        self.ax2.set_xlabel('Generation')
        self.ax2.set_ylabel('Energy')
        self.ax2.grid(True, alpha=0.3)

        self.fig.tight_layout()

        self.canvas = FigureCanvasTkAgg(self.fig, master=graph_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        results_frame = ttk.LabelFrame(
            right_panel, text="Pareto-Optimal Solutions", padding="10")
        results_frame.pack(fill=tk.BOTH, expand=True)

        columns = ('Solution', 'Delay', 'Energy', 'Assignment')
        self.results_tree = ttk.Treeview(
            results_frame, columns=columns, show='headings', height=10)

        self.results_tree.heading('Solution', text='Solution #')
        self.results_tree.heading('Delay', text='Delay')
        self.results_tree.heading('Energy', text='Energy')
        self.results_tree.heading('Assignment', text='Task Assignment')

        self.results_tree.column('Solution', width=80)
        self.results_tree.column('Delay', width=100)
        self.results_tree.column('Energy', width=100)
        self.results_tree.column('Assignment', width=600)

        scrollbar = ttk.Scrollbar(
            results_frame, orient=tk.VERTICAL, command=self.results_tree.yview)
        self.results_tree.configure(yscroll=scrollbar.set)

        horizontal = ttk.Scrollbar(
            results_frame, orient=tk.HORIZONTAL, command=self.results_tree.xview)
        self.results_tree.configure(xscrollcommand=horizontal.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        horizontal.pack(side=tk.BOTTOM, fill=tk.X)
        self.results_tree.pack(fill=tk.BOTH, expand=True)

        self.status_var = tk.StringVar(value="Ready to start optimization")
        status_bar = ttk.Label(
            self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)


    def log_message(self, message):
        self.log_text.insert(tk.END, message + '\n')
        self.log_text.see(tk.END)

    def plot_histories(self, histories):
        for index, (axis, label) in enumerate(((self.ax1, 'Delay'), (self.ax2, 'Energy'))):
            axis.clear()
            for name, history in histories.items():
                axis.plot(range(1, len(history) + 1), [point[index] for point in history],
                          label=name)
            axis.set(title=f'Best feasible {label.lower()} per generation',
                     xlabel='Generation', ylabel=label)
            axis.grid(True, alpha=0.3)
            if len(histories) > 1:
                axis.legend()
        self.fig.tight_layout()
        self.canvas.draw_idle()

    def reset(self):
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None
        self.start_button.state(['!disabled'])
        self.results_tree.delete(*self.results_tree.get_children())
        self.log_text.delete(1.0, tk.END)
        self.plot_histories({})
        self.status_var.set("Ready to start optimization")

    def update_algorithm_controls(self, _event=None):
        choice = self.algorithm_choice.get()
        single_swarm = choice in (ALGORITHMS['aco'], ALGORITHMS['pso'])
        self.mutation_input.state(['disabled' if single_swarm else '!disabled'])
        for button in self.selection_buttons:
            button.state(['!disabled' if choice == ALGORITHMS['nsga2'] else 'disabled'])

    def run_optimization(self):
        config = {'use_fog': self.use_fog.get(), 'use_cloud': self.use_cloud.get()}
        choice = self.algorithm_choice.get()
        single_swarm = choice in (ALGORITHMS['aco'], ALGORITHMS['pso'])
        for field, (label, _, _) in INPUT_LIMITS.items():
            if field == 'num_fog' and not config['use_fog']:
                continue
            if field == 'num_cloud' and not config['use_cloud']:
                continue
            if field == 'mutation_rate' and single_swarm:
                config[field] = 0.1
                continue
            try:
                value = self.root.getvar(str(getattr(self, field)))
                config[field] = float(value) if field == 'mutation_rate' else int(value)
            except (ValueError, tk.TclError):
                messagebox.showerror("Invalid configuration", f"Enter a valid number for {label.lower()}.")
                return
        try:
            validate_configuration(config)
        except ValueError as error:
            messagebox.showerror("Invalid configuration", str(error))
            return

        self.reset()
        self.start_button.state(['disabled'])
        rng = Random()
        fog = generate_fog_nodes(config['num_fog'], rng) if config['use_fog'] else []
        cloud = generate_cloud_nodes(config['num_cloud'], rng) if config['use_cloud'] else []
        tasks = generate_tasks(config['num_tasks'], rng)
        seed = rng.getrandbits(64)
        selection = self.variation_choice.get()
        if choice == COMPARE_ALGORITHMS:
            runs = [(name, algorithm, '1') for algorithm, name in ALGORITHMS.items()]
        elif choice == ALGORITHMS['nsga2']:
            methods = list(SELECTION_METHODS) if selection == 'compare' else [selection]
            runs = [(SELECTION_METHODS[method], 'nsga2', method) for method in methods]
        else:
            algorithm = next(key for key, name in ALGORITHMS.items() if name == choice)
            runs = [(choice, algorithm, '1')]
        self.log_message(f"Generated {len(fog)} fog nodes, {len(cloud)} cloud nodes and {len(tasks)} tasks.")
        steps = self.optimization_steps(config, fog, cloud, tasks, seed, runs)
        self.job = self.root.after(1, self.advance_optimization, steps)

    def advance_optimization(self, steps):
        self.job = None
        try:
            next(steps)
        except StopIteration:
            self.start_button.state(['!disabled'])
        except Exception as error:
            self.start_button.state(['!disabled'])
            self.status_var.set("Optimization failed")
            messagebox.showerror("Optimization failed", str(error))
        else:
            self.job = self.root.after(1, self.advance_optimization, steps)

    def optimization_steps(self, config, fog, cloud, tasks, seed, runs):
        histories = {}
        found_feasible = False
        for name, algorithm, method in runs:
            self.log_message(f"Running {name}")
            history = histories[name] = []
            generations = evolve_schedule(
                algorithm, dict(config, selection=method), fog, cloud, tasks, seed=seed)
            for number, front in enumerate(generations, start=1):
                minima = objective_minima(front) if front else (float('nan'), float('nan'))
                history.append(minima)
                self.status_var.set(f"{name} · Generation {number}/{config['generations']}")
                if number == 1 or number % 10 == 0 or number == config['generations']:
                    detail = (f"Delay {minima[0]:.2f}, energy {minima[1]:.2f}"
                              if front else "No feasible schedule found")
                    self.log_message(f"Generation {number}: {detail}")
                    self.plot_histories(histories)
                yield

            if front:
                found_feasible = True
            if len(runs) == 1:
                for index, (solution, (delay, energy)) in enumerate(
                    sorted(front, key=lambda item: item[1]), start=1
                ):
                    assignments = []
                    for task, node in enumerate(solution, start=1):
                        label = f"F{node}" if node < len(fog) else f"C{node - len(fog)}"
                        assignments.append(f"T{task} → {label}")
                    self.results_tree.insert('', tk.END, values=(
                        index, f"{delay:.2f}", f"{energy:.2f}", ", ".join(assignments)))
            elif front:
                self.results_tree.insert('', tk.END, values=(
                    name, f"{minima[0]:.2f}", f"{minima[1]:.2f}", 'Separate objective minima'))
            else:
                self.results_tree.insert('', tk.END, values=(
                    name, '—', '—', 'No feasible schedule found'))

        if found_feasible:
            self.status_var.set("Optimization complete")
        else:
            self.status_var.set("No feasible schedule found. Try adding nodes or reducing tasks.")


if __name__ == "__main__":
    root = tk.Tk()
    app = FogCloudSchedulerGUI(root)
    root.mainloop()
