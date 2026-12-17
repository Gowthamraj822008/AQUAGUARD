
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

ALL_SENSORS = [
    "P_20", "P_15", "P_40", "P_127", "P_143"
]

SENSOR_CONFIGURATIONS = {
    "P15_Only": ["P_15"],
    "P15_P143": ["P_15", "P_143"]
}

CANDIDATE_POSITIONS = [
    0.10, 0.15, 0.20, 0.25,
    0.30, 0.35, 0.45, 0.50,
    0.55, 0.60, 0.65, 0.70,
    0.75, 0.80, 0.85, 0.90
]

TEST_POSITIONS = [0.40, 0.37, 0.42, 0.63, 0.78]

NOISE_LEVELS = [0.01, 0.05]
TRIALS = 30


# --------------------------------------------------
# ADD MEASUREMENT NOISE
# --------------------------------------------------

def add_sensor_noise(data, noise_std, rng):

    noisy = data.copy()

    for sensor in ALL_SENSORS:

        noise = rng.normal(
            loc=0,
            scale=noise_std,
            size=len(noisy)
        )

        noisy[sensor] = (
            noisy[sensor].to_numpy() + noise
        )

    return noisy


# --------------------------------------------------
# POSITION ESTIMATION
# --------------------------------------------------

def estimate_position(library, unknown):

    positions = sorted(library.keys())

    matrix = np.array([
        library[position] for position in positions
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

    return best_position


# --------------------------------------------------
# GENERATE CLEAN HYDRAULIC SCENARIOS ONCE
# --------------------------------------------------

def generate_scenarios():

    print("\nGenerating normal baseline...")
    normal = run_scenario(leak_diameter_cm=None)

    print("\nGenerating candidate reference scenarios...")

    candidates = {}

    for position in CANDIDATE_POSITIONS:

        candidates[position] = run_scenario(
            leak_diameter_cm=LEAK_SIZE_CM,
            leak_pipe=TARGET_PIPE,
            leak_position=position
        )

        print(f"Candidate {position * 100:.1f}% ready")

    print("\nGenerating held-out test scenarios...")

    tests = {}

    for position in TEST_POSITIONS:

        tests[position] = run_scenario(
            leak_diameter_cm=LEAK_SIZE_CM,
            leak_pipe=TARGET_PIPE,
            leak_position=position
        )

        print(f"Test position {position * 100:.1f}% ready")

    return normal, candidates, tests


# --------------------------------------------------
# MAIN EXPERIMENT
# --------------------------------------------------

def main():

    print("\n======================================")
    print(" AQUAGUARD - CALIBRATION ROBUSTNESS")
    print("======================================")

    normal_clean, candidates_clean, tests_clean = (
        generate_scenarios()
    )

    all_results = []

    for noise_std in NOISE_LEVELS:

        print("\n======================================")
        print(f" NOISE LEVEL: {noise_std:.3f} m")
        print("======================================")

        for trial in range(TRIALS):

            rng = np.random.default_rng(
                seed=50000 + int(noise_std * 100000) + trial
            )

            # One noisy baseline calibration shared by
            # the reference and unknown measurements.
            normal_noisy = add_sensor_noise(
                normal_clean,
                noise_std,
                rng
            )

            # Add independent measurement noise to every
            # candidate and every held-out test scenario.
            candidates_noisy = {
                position: add_sensor_noise(
                    data,
                    noise_std,
                    rng
                )
                for position, data in candidates_clean.items()
            }

            tests_noisy = {
                position: add_sensor_noise(
                    data,
                    noise_std,
                    rng
                )
                for position, data in tests_clean.items()
            }

            # Compare both sensor configurations using
            # the same noisy scenario samples.
            for config_name, sensors in SENSOR_CONFIGURATIONS.items():

                localizer.SENSORS = sensors

                # Build this trial's noisy reference library.
                library = {}

                for position, observed in candidates_noisy.items():

                    fingerprint, valid_readings = (
                        localizer.get_fingerprint(
                            normal_noisy,
                            observed
                        )
                    )

                    library[position] = np.asarray(
                        fingerprint
                    )

                # Test all held-out positions.
                for actual_position, observed in tests_noisy.items():

                    fingerprint, valid_readings = (
                        localizer.get_fingerprint(
                            normal_noisy,
                            observed
                        )
                    )

                    estimated = estimate_position(
                        library,
                        fingerprint
                    )

                    error_pp = abs(
                        estimated - actual_position
                    ) * 100

                    distance_error = (
                        error_pp / 100
                    ) * PIPE_LENGTH_METRES

                    all_results.append({
                        "noise_std_m": noise_std,
                        "trial": trial + 1,
                        "configuration": config_name,
                        "actual_position_percent": actual_position * 100,
                        "estimated_position_percent": estimated * 100,
                        "error_percentage_points": error_pp,
                        "distance_error_m": distance_error,
                        "within_1_percent": error_pp <= 1.0
                    })

            if (trial + 1) % 5 == 0:
                print(f"Completed trial {trial + 1}/{TRIALS}")

    # --------------------------------------------------
    # SAVE AND SUMMARISE
    # --------------------------------------------------

    results = pd.DataFrame(all_results)

    results.to_csv(
        "calibration_robustness_results.csv",
        index=False
    )

    summary = (
        results
        .groupby(["configuration", "noise_std_m"])
        .agg(
            average_error=("error_percentage_points", "mean"),
            worst_error=("error_percentage_points", "max"),
            average_distance_error=("distance_error_m", "mean"),
            within_1_percent_rate=("within_1_percent", "mean")
        )
        .reset_index()
    )

    summary["within_1_percent_rate"] *= 100

    summary.to_csv(
        "calibration_robustness_summary.csv",
        index=False
    )

    print("\n======================================")
    print(" FINAL CALIBRATION COMPARISON")
    print("======================================")

    print(summary.to_string(index=False))

    print("\nSaved:")
    print("- calibration_robustness_results.csv")
    print("- calibration_robustness_summary.csv")


if __name__ == "__main__":
    main()
