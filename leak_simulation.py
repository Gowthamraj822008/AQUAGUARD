
import wntr
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ==========================================
# AQUAGUARD: FIRST ARTIFICIAL LEAK EXPERIMENT
# ==========================================

DURATION = 24 * 60 * 60
LEAK_START = 5 * 60 * 60
OBSERVATION_TIME = 6 * 60 * 60

# A circular leak with a diameter of 1 cm
LEAK_DIAMETER = 0.01
LEAK_AREA = np.pi * (LEAK_DIAMETER / 2) ** 2

print("AQUAGUARD - LEAK SIMULATION")
print("=" * 45)

# ==========================================
# 1. CREATE NORMAL BASELINE NETWORK
# ==========================================

print("\nLoading baseline network...")

wn_baseline = wntr.network.WaterNetworkModel("Net3")
wn_baseline.options.time.duration = DURATION

# Save original junction names for comparison
original_junctions = wn_baseline.junction_name_list

# Use WNTRSimulator for both scenarios
baseline_sim = wntr.sim.WNTRSimulator(wn_baseline)
baseline_results = baseline_sim.run_sim()

print("Baseline simulation completed!")

# ==========================================
# 2. CREATE NETWORK WITH A LEAK
# ==========================================

print("\nCreating artificial leak...")

wn_leak = wntr.network.WaterNetworkModel("Net3")
wn_leak.options.time.duration = DURATION

# Select the first pipe in the network
pipe_name = wn_leak.pipe_name_list[0]

# Split the selected pipe at its midpoint
leak_node_name = pipe_name + "_leak_node"
new_pipe_name = pipe_name + "_B"

wn_leak = wntr.morph.split_pipe(
    wn_leak,
    pipe_name,
    new_pipe_name,
    leak_node_name,
    split_at_point=0.5
)

# Add a leak to the newly created junction
leak_node = wn_leak.get_node(leak_node_name)

leak_node.add_leak(
    wn_leak,
    area=LEAK_AREA,
    start_time=LEAK_START,
    end_time=DURATION
)

print("Artificial leak created!")
print("Selected pipe:", pipe_name)
print("Leak node:", leak_node_name)
print("Leak diameter:", LEAK_DIAMETER * 100, "cm")

# ==========================================
# 3. RUN LEAK SIMULATION
# ==========================================

print("\nRunning leak simulation...")

leak_sim = wntr.sim.WNTRSimulator(wn_leak)
leak_results = leak_sim.run_sim()

print("Leak simulation completed!")

# ==========================================
# 4. COMPARE PRESSURE READINGS
# ==========================================

baseline_pressure = baseline_results.node["pressure"]
leak_pressure = leak_results.node["pressure"]

baseline_at_time = baseline_pressure.loc[OBSERVATION_TIME]
leak_at_time = leak_pressure.loc[OBSERVATION_TIME]

# Compare only the original junctions
comparison = pd.DataFrame({
    "Baseline_Pressure": baseline_at_time[original_junctions],
    "Leak_Pressure": leak_at_time[original_junctions]
})

comparison["Pressure_Change"] = (
    comparison["Leak_Pressure"]
    - comparison["Baseline_Pressure"]
)

comparison = comparison.sort_values("Pressure_Change")

print("\nTOP 10 JUNCTIONS WITH THE LARGEST PRESSURE DROPS")
print("=" * 55)
print(comparison.head(10).round(3))

# ==========================================
# 5. SAVE COMPARISON DATA
# ==========================================

comparison.to_csv("leak_pressure_comparison.csv")

print("\nComparison saved to leak_pressure_comparison.csv")

# ==========================================
# 6. PLOT PRESSURE CHANGES
# ==========================================

top_10 = comparison.head(10).sort_values("Pressure_Change")

plt.figure(figsize=(10, 6))

plt.barh(
    top_10.index.astype(str),
    top_10["Pressure_Change"]
)

plt.xlabel("Pressure Change (metres)")
plt.ylabel("Junction")
plt.title("AquaGuard - Pressure Drop After Artificial Leak")
plt.grid(axis="x", alpha=0.3)

plt.tight_layout()
plt.savefig("leak_pressure_plot.png", dpi=150)

print("Plot saved to leak_pressure_plot.png")

plt.show()

print("\nAQUAGUARD LEAK EXPERIMENT COMPLETED!")
