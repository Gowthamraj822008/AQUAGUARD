
import wntr
import numpy as np
import pandas as pd

# ==========================================
# AQUAGUARD - HYDRAULIC VALIDATION
# ==========================================

DURATION = 24 * 3600
TIME_STEP = 300

LEAK_START = 5 * 3600
PIPE_NAME = "20"

SENSOR_NODES = ["20", "15", "40", "60"]
LEAK_DIAMETERS_CM = [1, 2, 3, 5]


def run_simulation(leak_diameter_cm=None):

    wn = wntr.network.WaterNetworkModel("Net3")

    wn.options.time.duration = DURATION
    wn.options.time.hydraulic_timestep = TIME_STEP
    wn.options.time.report_timestep = TIME_STEP

    if leak_diameter_cm is not None:

        diameter_m = leak_diameter_cm / 100
        leak_area = np.pi * (diameter_m / 2) ** 2

        leak_node_name = PIPE_NAME + "_leak_node"

        wn = wntr.morph.split_pipe(
            wn,
            PIPE_NAME,
            PIPE_NAME + "_B",
            leak_node_name,
            split_at_point=0.5
        )

        leak_node = wn.get_node(leak_node_name)

        leak_node.add_leak(
            wn,
            area=leak_area,
            start_time=LEAK_START,
            end_time=DURATION
        )

    simulator = wntr.sim.WNTRSimulator(wn)
    results = simulator.run_sim()

    return results.node["pressure"][SENSOR_NODES]


# ==========================================
# 1. NORMAL BASELINE
# ==========================================

print("Running normal simulation...")

baseline = run_simulation()

print("Baseline completed.")


# ==========================================
# 2. TEST LEAK SCENARIOS
# ==========================================

all_results = []

for diameter in LEAK_DIAMETERS_CM:

    print(f"\nTesting {diameter} cm leak...")

    leak_pressure = run_simulation(diameter)

    residual = leak_pressure - baseline

    for node in SENSOR_NODES:

        series = residual[node]

        max_drop_time = series.idxmin()
        max_rise_time = series.idxmax()

        all_results.append({

            "Leak_Diameter_cm": diameter,
            "Sensor_Node": node,

            "Minimum_Residual_m": series.min(),
            "Maximum_Residual_m": series.max(),

            "Maximum_Drop_Time_h":
                max_drop_time / 3600,

            "Maximum_Rise_Time_h":
                max_rise_time / 3600,

            "Mean_Absolute_Residual_m":
                series.abs().mean()

        })

        print(
            f"Node {node}: "
            f"Min={series.min():.4f} m, "
            f"Max={series.max():.4f} m"
        )


# ==========================================
# 3. SAVE VALIDATION RESULTS
# ==========================================

validation_df = pd.DataFrame(all_results)

validation_df.to_csv(
    "aquaguard_hydraulic_validation.csv",
    index=False
)

print("\n" + "=" * 65)
print("HYDRAULIC VALIDATION SUMMARY")
print("=" * 65)

print(validation_df.to_string(index=False))

print("\nSaved: aquaguard_hydraulic_validation.csv")
print("Hydraulic validation completed!")
