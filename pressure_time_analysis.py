
import wntr
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ==========================================
# AQUAGUARD: 24-HOUR PRESSURE ANALYSIS
# ==========================================

DURATION = 24 * 60 * 60
LEAK_START = 5 * 60 * 60

PIPE_NAME = "20"
LEAK_DIAMETER_CM = 1

# Junctions to monitor
SENSOR_NODES = ["20", "15", "40", "60"]

print("=" * 55)
print("AQUAGUARD - 24 HOUR PRESSURE ANALYSIS")
print("=" * 55)

# ==========================================
# 1. RUN NORMAL BASELINE SIMULATION
# ==========================================

print("\nRunning normal network simulation...")

wn_normal = wntr.network.WaterNetworkModel("Net3")
wn_normal.options.time.duration = DURATION

normal_sim = wntr.sim.WNTRSimulator(wn_normal)
normal_results = normal_sim.run_sim()

normal_pressure = normal_results.node["pressure"]

print("Normal simulation completed!")

# ==========================================
# 2. CREATE NETWORK WITH ARTIFICIAL LEAK
# ==========================================

print("\nCreating artificial leak...")

wn_leak = wntr.network.WaterNetworkModel("Net3")
wn_leak.options.time.duration = DURATION

diameter_m = LEAK_DIAMETER_CM / 100
leak_area = np.pi * (diameter_m / 2) ** 2

leak_node_name = PIPE_NAME + "_leak_node"
new_pipe_name = PIPE_NAME + "_B"

wn_leak = wntr.morph.split_pipe(
    wn_leak,
    PIPE_NAME,
    new_pipe_name,
    leak_node_name,
    split_at_point=0.5
)

leak_node = wn_leak.get_node(leak_node_name)

leak_node.add_leak(
    wn_leak,
    area=leak_area,
    start_time=LEAK_START,
    end_time=DURATION
)

print("Leak created at midpoint of pipe", PIPE_NAME)
print("Leak diameter:", LEAK_DIAMETER_CM, "cm")
print("Leak begins at hour 5")

# ==========================================
# 3. RUN LEAK SIMULATION
# ==========================================

print("\nRunning leak simulation...")

leak_sim = wntr.sim.WNTRSimulator(wn_leak)
leak_results = leak_sim.run_sim()

leak_pressure = leak_results.node["pressure"]

print("Leak simulation completed!")

# ==========================================
# 4. EXTRACT PRESSURE TIME SERIES
# ==========================================

# Keep only nodes present in both networks
sensor_nodes = [
    node for node in SENSOR_NODES
    if node in normal_pressure.columns
    and node in leak_pressure.columns
]

if not sensor_nodes:
    raise ValueError("None of the selected sensor nodes were found.")

# Build one combined dataset
data = pd.DataFrame(index=normal_pressure.index)

for node in sensor_nodes:
    data[f"{node}_normal"] = normal_pressure[node]
    data[f"{node}_leak"] = leak_pressure[node]
    data[f"{node}_change"] = (
        leak_pressure[node] - normal_pressure[node]
    )

data.index.name = "Time_seconds"

# Convert time to hours for plotting
time_hours = data.index / 3600

# ==========================================
# 5. DISPLAY PRESSURE CHANGES
# ==========================================

print("\nPRESSURE CHANGE AT EACH SENSOR")
print("=" * 55)

for node in sensor_nodes:
    change = data[f"{node}_change"]

    print(f"\nJunction {node}")
    print("Maximum pressure drop:",
          round(max(0, -change.min()), 5), "m")
    print("Average pressure change:",
          round(change.mean(), 5), "m")

# ==========================================
# 6. SAVE TIME SERIES DATA
# ==========================================

data.to_csv("pressure_time_series.csv")

print("\nSaved pressure_time_series.csv")

# ==========================================
# 7. PLOT PRESSURE THROUGHOUT THE DAY
# ==========================================

fig, axes = plt.subplots(
    len(sensor_nodes),
    1,
    figsize=(11, 3.5 * len(sensor_nodes)),
    sharex=True
)

if len(sensor_nodes) == 1:
    axes = [axes]

for ax, node in zip(axes, sensor_nodes):

    ax.plot(
        time_hours,
        data[f"{node}_normal"],
        label="Normal network"
    )

    ax.plot(
        time_hours,
        data[f"{node}_leak"],
        label="Network with leak",
        linestyle="--"
    )

    ax.axvline(
        x=5,
        linestyle=":",
        label="Leak starts"
    )

    ax.set_title(f"Junction {node} - Pressure over 24 hours")
    ax.set_ylabel("Pressure (m)")
    ax.grid(True, alpha=0.3)
    ax.legend()

axes[-1].set_xlabel("Time (hours)")

plt.tight_layout()
plt.savefig("pressure_time_analysis.png", dpi=150)

print("Saved pressure_time_analysis.png")

print("\nAQUAGUARD TIME ANALYSIS COMPLETED!")
