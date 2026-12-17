
import wntr
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ==========================================
# AQUAGUARD: LEAK-SIZE SENSITIVITY ANALYSIS
# ==========================================

DURATION = 24 * 60 * 60
LEAK_START = 5 * 60 * 60
OBSERVATION_TIME = 6 * 60 * 60

LEAK_DIAMETERS_CM = [1, 2, 3, 5]

PIPE_NAME = "20"

print("=" * 55)
print("AQUAGUARD - LEAK SIZE SENSITIVITY ANALYSIS")
print("=" * 55)

# ==========================================
# 1. RUN NORMAL BASELINE SIMULATION
# ==========================================

print("\nRunning baseline simulation...")

wn_baseline = wntr.network.WaterNetworkModel("Net3")
wn_baseline.options.time.duration = DURATION

original_junctions = wn_baseline.junction_name_list

baseline_sim = wntr.sim.WNTRSimulator(wn_baseline)
baseline_results = baseline_sim.run_sim()

baseline_pressure = baseline_results.node["pressure"].loc[
    OBSERVATION_TIME, original_junctions
]

print("Baseline completed!")

# ==========================================
# 2. TEST DIFFERENT LEAK SIZES
# ==========================================

results_summary = []
all_comparisons = []

for diameter_cm in LEAK_DIAMETERS_CM:

    print(f"\nTesting leak diameter: {diameter_cm} cm")

    # Create a fresh network for every experiment
    wn = wntr.network.WaterNetworkModel("Net3")
    wn.options.time.duration = DURATION

    # Calculate circular leak area
    diameter_m = diameter_cm / 100
    leak_area = np.pi * (diameter_m / 2) ** 2

    # Split the same pipe at its midpoint
    leak_node_name = PIPE_NAME + "_leak_node"
    new_pipe_name = PIPE_NAME + "_B"

    wn = wntr.morph.split_pipe(
        wn,
        PIPE_NAME,
        new_pipe_name,
        leak_node_name,
        split_at_point=0.5
    )

    # Add artificial leak
    leak_node = wn.get_node(leak_node_name)

    leak_node.add_leak(
        wn,
        area=leak_area,
        start_time=LEAK_START,
        end_time=DURATION
    )

    # Run simulation
    sim = wntr.sim.WNTRSimulator(wn)
    leak_results = sim.run_sim()

    leak_pressure = leak_results.node["pressure"].loc[
        OBSERVATION_TIME, original_junctions
    ]

    # Compare pressure with baseline
    pressure_change = leak_pressure - baseline_pressure

    # Negative values indicate pressure reduction
    pressure_drop = -pressure_change

    maximum_drop = pressure_drop.max()
    average_drop = pressure_drop.mean()

    affected_nodes = (pressure_drop > 0.01).sum()

    most_affected_node = pressure_drop.idxmax()

    results_summary.append({
        "Leak_Diameter_cm": diameter_cm,
        "Leak_Area_m2": leak_area,
        "Maximum_Pressure_Drop_m": maximum_drop,
        "Average_Pressure_Drop_m": average_drop,
        "Nodes_Above_0.01m_Drop": affected_nodes,
        "Most_Affected_Junction": most_affected_node
    })

    all_comparisons.append({
        "Leak_Diameter_cm": diameter_cm,
        **pressure_change.to_dict()
    })

    print("Maximum pressure drop:", round(maximum_drop, 5), "m")
    print("Most affected junction:", most_affected_node)
    print("Affected junctions (>0.01 m):", affected_nodes)

# ==========================================
# 3. DISPLAY RESULTS
# ==========================================

summary_df = pd.DataFrame(results_summary)

print("\n" + "=" * 75)
print("LEAK SIZE ANALYSIS SUMMARY")
print("=" * 75)

print(summary_df.round(5).to_string(index=False))

# ==========================================
# 4. SAVE RESULTS
# ==========================================

summary_df.to_csv("leak_size_summary.csv", index=False)

comparison_df = pd.DataFrame(all_comparisons)
comparison_df.to_csv("leak_size_pressure_changes.csv", index=False)

print("\nSaved:")
print("1. leak_size_summary.csv")
print("2. leak_size_pressure_changes.csv")

# ==========================================
# 5. PLOT LEAK SIZE VS PRESSURE DROP
# ==========================================

plt.figure(figsize=(9, 5))

plt.plot(
    summary_df["Leak_Diameter_cm"],
    summary_df["Maximum_Pressure_Drop_m"],
    marker="o"
)

plt.xlabel("Leak Diameter (cm)")
plt.ylabel("Maximum Pressure Drop (m)")
plt.title("AquaGuard - Leak Size vs Maximum Pressure Drop")
plt.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig("leak_size_analysis.png", dpi=150)

print("3. leak_size_analysis.png")

print("\nLEAK SIZE ANALYSIS COMPLETED!")
