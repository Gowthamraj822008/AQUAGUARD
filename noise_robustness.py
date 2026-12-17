
import numpy as np
import pandas as pd

from simulation import run_scenario
from localizer import get_fingerprint, SENSORS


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


# --------------------------------------------------
# POSITION ESTIMATION
# --------------------------------------------------

def estimate_position(candidate_fingerprints, unknown_fingerprint):

    positions = sorted(candidate_fingerprints.keys())

    matrix = np.array([
        candidate_fingerprints[p] for p in positions
    ])

    unknown = np.array(unknown_fingerprint)

    # Scale each sensor using its variation across candidates.
    scales = np.std(matrix, axis=0)
    scales = np.clip(scales, 1e-15, None)

    scaled_matrix = matrix / scales
    scaled_unknown = unknown / scales

    best_error = float("inf")
    best_position = None

    for i in range(len(positions) - 1):

        start = scaled_matrix[i]
        end = scaled_matrix[i + 1]

        direction = end - start

        denominator = np.dot(direction, direction)

        if denominator == 0:
            continue

        t = np.dot(
            scaled_unknown - start,
            direction
        ) / denominator

        t = np.clip(t, 0, 1)

        estimated_vector = start + t * direction

        error = np.sqrt(
            np.mean((scaled_unknown - estimated_vector) ** 2)
        )

        estimated_position = (
            positions[i]
            + t * (positions[i + 1] - positions[i])
        )

        if error < best_error:
            best_error = error
            best_position = estimated_position

    return best_position, best_error


# --------------------------------------------------
# ADD SENSOR NOISE
# --------------------------------------------------

def add_sensor_noise(data, noise_std, rng):

    noisy_data = data.copy()

    for sensor in SENSORS:
        noise = rng.normal(
            loc=0,
            scale=noise_std,
            size=len(noisy_data)
        )

        noisy_data[sensor] = (
            noisy_data[sensor].to_numpy() + noise
        )

    return noisy_data


# --------------------------------------------------
# MAIN EXPERIMENT
# --------------------------------------------------

def main():

    print("\n======================================")
    print(" AQUAGUARD - SENSOR NOISE ROBUSTNESS")
    print("======================================")

    print("\nGenerating normal baseline...")
    normal_data = run_scenario(leak_diameter_cm=None)

    print("Building clean fingerprint library...")

    candidate_fingerprints = {}

    for position in CANDIDATE_POSITIONS:

        observed = run_scenario(
            leak_diameter_cm=LEAK_SIZE_CM,
            leak_pipe=TARGET_PIPE,
            leak_position=position
        )

        fingerprint, valid_readings = get_fingerprint(
            normal_data,
            observed
        )

        candidate_fingerprints[position] = np.asarray(
            fingerprint
        )

        print(
            f"Position {position * 100:5.1f}% | "
            f"Valid readings: {valid_readings}"
        )

    all_results = []

    # Test each noise level.
    for noise_std in NOISE_LEVELS:

        print("\n--------------------------------------")
        print(f"TESTING NOISE: {noise_std:.3f} m")
        print("--------------------------------------")

        for actual_position in TEST_POSITIONS:

            print(
                f"\nActual position: "
                f"{actual_position * 100:.1f}%"
            )

            # Generate the unseen test scenario once.
            clean_observed = run_scenario(
                leak_diameter_cm=LEAK_SIZE_CM,
                leak_pipe=TARGET_PIPE,
                leak_position=actual_position
            )

            trial_errors = []
            trial_distances = []

            for trial in range(TRIALS):

                # Reproducible, independent noise per trial.
                rng = np.random.default_rng(
                    seed=1000 + trial
                )

                noisy_observed = add_sensor_noise(
                    clean_observed,
                    noise_std,
                    rng
                )

                fingerprint, valid_readings = get_fingerprint(
                    normal_data,
                    noisy_observed
                )

                estimated_position, fingerprint_error = (
                    estimate_position(
                        candidate_fingerprints,
                        fingerprint
                    )
                )

                position_error = abs(
                    estimated_position - actual_position
                )

                distance_error = (
                    position_error * PIPE_LENGTH_METRES
                )

                trial_errors.append(position_error * 100)
                trial_distances.append(distance_error)

            average_error = np.mean(trial_errors)
            worst_error = np.max(trial_errors)
            average_distance = np.mean(trial_distances)

            within_one_percent = sum(
                error <= 1.0 for error in trial_errors
            )

            success_rate = (
                within_one_percent / TRIALS
            ) * 100

            print(f"Average position error: {average_error:.4f} percentage points")
            print(f"Worst position error:   {worst_error:.4f} percentage points")
            print(f"Average distance error: {average_distance:.4f} metres")
            print(f"Within 1% accuracy:     {success_rate:.1f}%")

            all_results.append({
                "noise_std_m": noise_std,
                "actual_position_percent": actual_position * 100,
                "average_error_percentage_points": average_error,
                "worst_error_percentage_points": worst_error,
                "average_distance_error_m": average_distance,
                "within_1_percent_success_rate": success_rate
            })

    results_df = pd.DataFrame(all_results)

    results_df.to_csv(
        "noise_robustness_results.csv",
        index=False
    )

    print("\n======================================")
    print(" EXPERIMENT COMPLETED")
    print("======================================")

    print("\nSummary:")
    print(results_df.to_string(index=False))

    print("\nResults saved to noise_robustness_results.csv")


if __name__ == "__main__":
    main()
