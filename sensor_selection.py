
import numpy as np
import pandas as pd
import localizer
from simulation import run_scenario


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

TARGET_PIPE = "151"
LEAK_SIZE_CM = 2
PIPE_LENGTH_METRES = 502.92

CANDIDATE_POSITIONS = [
    0.10, 0.15, 0.20, 0.25, 0.30, 0.35,
    0.45, 0.50, 0.55, 0.60, 0.65, 0.70,
    0.75, 0.80, 0.85, 0.90
]

TEST_POSITIONS = [0.40, 0.37, 0.42, 0.63, 0.78]

NOISE_LEVELS = [0.01, 0.05]
TRIALS = 30

SENSOR_CONFIGURATIONS = {
    "A_All_Five": [
        "P_20", "P_15", "P_40", "P_127", "P_143"
    ],
    "B_Endpoint_Two": [
        "P_15", "P_143"
    ],
    "C_Strongest_One": [
        "P_15"
    ]
}


# --------------------------------------------------
# POSITION ESTIMATION
# --------------------------------------------------

def estimate_position(candidate_fingerprints, unknown):

    positions = sorted(candidate_fingerprints.keys())

    matrix = np.array([
        candidate_fingerprints[p] for p in positions
    ])

    unknown = np.asarray(unknown)

    scales = np.std(matrix, axis=0)
    scales = np.clip(scales, 1e-15, None)

    matrix = matrix / scales
    unknown = unknown / scales

    best_error = float("inf")
    best_position = None

    for i in range(len(positions) - 1):

        start = matrix[i]
        end = matrix[i + 1]

        direction = end - start
        denominator = np.dot(direction, direction)

        if denominator == 0:
            continue

        t = np.dot(
            unknown - start,
            direction
        ) / denominator

        t = np.clip(t, 0, 1)

        projected = start + t * direction

        error = np.sqrt(
            np.mean((unknown - projected) ** 2)
        )

        position = (
            positions[i]
            + t * (positions[i + 1] - positions[i])
        )

        if error < best_error:
            best_error = error
            best_position = position

    return best_position, best_error


# --------------------------------------------------
# SENSOR NOISE
# --------------------------------------------------

def add_sensor_noise(data, sensors, noise_std, rng):

    noisy = data.copy()

    for sensor in sensors:

        noise = rng.normal(
            0,
            noise_std,
            len(noisy)
        )

        noisy[sensor] = (
            noisy[sensor].to_numpy() + noise
        )

    return noisy


# --------------------------------------------------
# BUILD FINGERPRINT LIBRARY
# --------------------------------------------------

def build_fingerprint_library(normal_data, sensors):

    # get_fingerprint reads this module-level sensor list.
    localizer.SENSORS = sensors

    library = {}

    for position in CANDIDATE_POSITIONS:

        observed = run_scenario(
            leak_diameter_cm=LEAK_SIZE_CM,
            leak_pipe=TARGET_PIPE,
            leak_position=position
        )

        fingerprint, valid_readings = localizer.get_fingerprint(
            normal_data,
            observed
        )

        library[position] = np.asarray(fingerprint)

    return library


# --------------------------------------------------
# RUN ONE CONFIGURATION
# --------------------------------------------------

def test_configuration(
    name,
    sensors,
    normal_data,
    test_data,
    noise_std
):

    print(f"\nConfiguration: {name}")
    print(f"Sensors: {sensors}")

    # Build clean candidate fingerprints for these sensors.
    library = build_fingerprint_library(
        normal_data,
        sensors
    )

    results = []

    for actual_position in TEST_POSITIONS:

        clean_observed = test_data[actual_position]

        errors = []

        for trial in range(TRIALS):

            rng = np.random.default_rng(
                seed=(
                    100000
                    + int(noise_std * 100000)
                    + int(actual_position * 1000)
                    + trial
                )
            )

            noisy_observed = add_sensor_noise(
                clean_observed,
                sensors,
                noise_std,
                rng
            )

            fingerprint, valid_readings = (
                localizer.get_fingerprint(
                    normal_data,
                    noisy_observed
                )
            )

            estimated_position, _ = estimate_position(
                library,
                fingerprint
            )

            position_error = abs(
                estimated_position - actual_position
            ) * 100

            errors.append(position_error)

        average_error = np.mean(errors)
        worst_error = np.max(errors)

        success_rate = (
            sum(error <= 1.0 for error in errors)
            / TRIALS
        ) * 100

        average_distance = (
            average_error / 100
        ) * PIPE_LENGTH_METRES

        results.append({
            "configuration": name,
            "noise_std_m": noise_std,
            "actual_position_percent": actual_position * 100,
            "average_error_pp": average_error,
            "worst_error_pp": worst_error,
            "average_distance_error_m": average_distance,
            "within_1_percent_success_rate": success_rate
        })

        print(
            f"Position {actual_position * 100:5.1f}% | "
            f"Avg error: {average_error:7.3f} pp | "
            f"Worst: {worst_error:7.3f} pp | "
            f"Within 1%: {success_rate:5.1f}%"
        )

    return results


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    print("\n======================================")
    print(" AQUAGUARD - SENSOR SELECTION")
    print("======================================")

    print("\nGenerating normal baseline...")

    normal_data = run_scenario(
        leak_diameter_cm=None
    )

    print("\nGenerating held-out test scenarios...")

    test_data = {}

    for position in TEST_POSITIONS:

        test_data[position] = run_scenario(
            leak_diameter_cm=LEAK_SIZE_CM,
            leak_pipe=TARGET_PIPE,
            leak_position=position
        )

    all_results = []

    for noise_std in NOISE_LEVELS:

        print("\n======================================")
        print(f" NOISE LEVEL: {noise_std:.3f} m")
        print("======================================")

        for name, sensors in SENSOR_CONFIGURATIONS.items():

            results = test_configuration(
                name,
                sensors,
                normal_data,
                test_data,
                noise_std
            )

            all_results.extend(results)

    results_df = pd.DataFrame(all_results)

    results_df.to_csv(
        "sensor_selection_results.csv",
        index=False
    )

    summary = (
        results_df
        .groupby(["configuration", "noise_std_m"])
        .agg(
            average_error=("average_error_pp", "mean"),
            worst_error=("worst_error_pp", "max"),
            average_distance=("average_distance_error_m", "mean"),
            success_rate=("within_1_percent_success_rate", "mean")
        )
        .reset_index()
    )

    print("\n======================================")
    print(" FINAL COMPARISON")
    print("======================================")

    print(summary.to_string(index=False))

    summary.to_csv(
        "sensor_selection_summary.csv",
        index=False
    )

    print("\nSaved:")
    print("- sensor_selection_results.csv")
    print("- sensor_selection_summary.csv")


if __name__ == "__main__":
    main()
