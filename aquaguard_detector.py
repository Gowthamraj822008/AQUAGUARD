
import wntr
import numpy as np
import pandas as pd

# ==========================================
# AQUAGUARD - STATISTICAL LEAK DETECTOR
# ==========================================

DURATION = 24 * 3600
TIME_STEP = 300

LEAK_START = 5 * 3600
PIPE_NAME = "20"

SENSOR_NODES = ["20", "15", "40", "60"]
LEAK_DIAMETERS_CM = [1, 2, 3, 5]

SENSOR_NOISE_STD = 0.005  # Assumed noise in metres
Z_THRESHOLD = 3.0

rng = np.random.default_rng(42)

print("=" * 65)
print("AQUAGUARD - STATISTICAL ANOMALY DETECTION")
print("=" * 65)


# ==========================================
# 1. SIMULATION FUNCTION
# ==========================================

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

    pressure = results.node["pressure"]

    return pressure[SENSOR_NODES]


# ==========================================
# 2. GENERATE NORMAL BASELINE
# ==========================================

print("\nRunning normal hydraulic simulation...")

baseline = run_simulation()

print("Normal baseline generated!")

print("Observation count:", len(baseline))
print("Monitoring junctions:", SENSOR_NODES)


# ==========================================
# 3. CALIBRATE ON NORMAL SENSOR NOISE
# ==========================================

print("\nCalibrating normal sensor behaviour...")

normal_noise = rng.normal(
    loc=0,
    scale=SENSOR_NOISE_STD,
    size=(20, len(baseline), len(SENSOR_NODES))
)

normal_z_scores = normal_noise / SENSOR_NOISE_STD

normal_false_positives = (
    np.abs(normal_z_scores) > Z_THRESHOLD
).sum()

normal_total = normal_z_scores.size

false_positive_rate = (
    normal_false_positives / normal_total
) * 100

print("Normal calibration completed!")
print("Normal false-positive rate:",
      round(false_positive_rate, 3), "%")


# ==========================================
# 4. TEST DIFFERENT LEAK SCENARIOS
# ==========================================

summary = []
detailed_results = []

for diameter_cm in LEAK_DIAMETERS_CM:

    print(f"\nTesting {diameter_cm} cm leak...")

    leak_pressure = run_simulation(diameter_cm)

    # Difference from expected normal pressure
    hydraulic_residual = leak_pressure - baseline

    # Generate independent synthetic sensor noise
    noise = rng.normal(
        loc=0,
        scale=SENSOR_NOISE_STD,
        size=hydraulic_residual.shape
    )

    observed_residual = hydraulic_residual + noise

    # Calculate Z-scores
    z_scores = observed_residual / SENSOR_NOISE_STD

    # Only evaluate after the leak starts
    after_leak = z_scores.index >= LEAK_START

    evaluation_scores = z_scores.loc[after_leak]

    anomaly_flags = (
        np.abs(evaluation_scores) > Z_THRESHOLD
    )

    total_readings = anomaly_flags.size
    detected_readings = anomaly_flags.to_numpy().sum()

    detection_rate = (
        detected_readings / total_readings
    ) * 100

    # Detect whether any sensor triggers at each time
    event_flags = anomaly_flags.any(axis=1)

    if event_flags.any():
        first_detection = (
            event_flags[event_flags].index[0] / 3600
        )
    else:
        first_detection = None

    # Maximum Z-score by sensor
    maximum_z = np.abs(evaluation_scores).max()

    print("Detection rate:",
          round(detection_rate, 2), "%")

    print("Maximum absolute Z-score:",
          round(maximum_z.max(), 2))

    print("First detection time:",
          first_detection if first_detection is not None
          else "No detection")

    summary.append({
        "Leak_Diameter_cm": diameter_cm,
        "Detection_Rate_Percent": detection_rate,
        "Maximum_Z_Score": maximum_z.max(),
        "First_Detection_Hour": first_detection
    })

    # Save detailed results
    for node in SENSOR_NODES:

        for timestamp in evaluation_scores.index:

            detailed_results.append({
                "Leak_Diameter_cm": diameter_cm,
                "Time_Hours": timestamp / 3600,
                "Sensor_Node": node,
                "Pressure_Residual_m":
                    observed_residual.loc[timestamp, node],
                "Z_Score":
                    z_scores.loc[timestamp, node],
                "Anomaly":
                    bool(anomaly_flags.loc[timestamp, node])
            })


# ==========================================
# 5. DISPLAY RESULTS
# ==========================================

summary_df = pd.DataFrame(summary)

print("\n" + "=" * 75)
print("AQUAGUARD DETECTION PERFORMANCE")
print("=" * 75)

print(summary_df.to_string(index=False))

# ==========================================
# 6. SAVE RESULTS
# ==========================================

summary_df.to_csv(
    "aquaguard_detection_summary.csv",
    index=False
)

details_df = pd.DataFrame(detailed_results)

details_df.to_csv(
    "aquaguard_detection_details.csv",
    index=False
)

print("\nSaved:")
print("1. aquaguard_detection_summary.csv")
print("2. aquaguard_detection_details.csv")

print("\nAQUAGUARD DETECTOR COMPLETED!")