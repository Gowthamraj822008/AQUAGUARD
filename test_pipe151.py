
import numpy as np
import pandas as pd

from simulation import run_scenario
from localizer import get_fingerprint


# =========================================================
# CONFIGURATION
# =========================================================

TARGET_PIPE = "151"

LEAK_SIZE_CM = 2

POSITIONS = [
    0.10, 0.15, 0.20, 0.25,
    0.30, 0.35, 0.45, 0.50,
    0.55, 0.60, 0.65, 0.70,
    0.75, 0.80, 0.85, 0.90
]

TEST_POSITION = 0.78

SENSORS = [
    "P_20",
    "P_15",
    "P_40",
    "P_127",
    "P_143"
]


# =========================================================
# CONTINUOUS POSITION ESTIMATION
# =========================================================

def estimate_position(
    fingerprints,
    unknown_fingerprint,
    sensor_scale
):

    positions = sorted(fingerprints.keys())

    # Convert unknown fingerprint into a scaled vector.
    unknown_vector = (
        unknown_fingerprint[SENSORS].to_numpy(dtype=float)
        / sensor_scale
    )

    segment_results = []

    # Examine every neighbouring pair of fingerprints.
    for i in range(len(positions) - 1):

        position_a = positions[i]
        position_b = positions[i + 1]

        fingerprint_a = fingerprints[position_a]
        fingerprint_b = fingerprints[position_b]

        vector_a = (
            fingerprint_a[SENSORS].to_numpy(dtype=float)
            / sensor_scale
        )

        vector_b = (
            fingerprint_b[SENSORS].to_numpy(dtype=float)
            / sensor_scale
        )

        # Direction of the fingerprint segment.
        direction = vector_b - vector_a

        # Project unknown fingerprint onto the segment.
        denominator = np.dot(direction, direction)

        if denominator < 1e-20:
            t = 0.0
        else:
            t = np.dot(
                unknown_vector - vector_a,
                direction
            ) / denominator

        # Keep projection inside the segment.
        t = np.clip(t, 0.0, 1.0)

        # Closest point on the segment.
        projected_vector = (
            vector_a + t * direction
        )

        # RMS fingerprint distance.
        distance = np.sqrt(
            np.mean(
                (unknown_vector - projected_vector) ** 2
            )
        )

        # Interpolate physical pipe position.
        estimated_position = (
            position_a
            + t * (position_b - position_a)
        )

        segment_results.append({

            "Segment": (
                f"{position_a * 100:.0f}% - "
                f"{position_b * 100:.0f}%"
            ),

            "Estimated Position (%)": (
                estimated_position * 100
            ),

            "Fingerprint Distance": distance,

            "Interpolation Factor": t

        })

    results = pd.DataFrame(segment_results)

    results = results.sort_values(
        "Fingerprint Distance"
    ).reset_index(drop=True)

    best_result = results.iloc[0]

    return (
        best_result["Estimated Position (%)"] / 100,
        results
    )


# =========================================================
# MAIN EXPERIMENT
# =========================================================

def main():

    print("=" * 65)
    print("AQUAGUARD - PIPE 151 POSITION SENSITIVITY")
    print("=" * 65)

    # -----------------------------------------------------
    # Generate normal baseline
    # -----------------------------------------------------

    print("\nGenerating normal baseline...")

    normal = run_scenario()

    fingerprints = {}

    # -----------------------------------------------------
    # Generate candidate fingerprints
    # -----------------------------------------------------

    for position in POSITIONS:

        print(
            f"\nSimulating leak at {position * 100:.0f}%"
        )

        observed = run_scenario(
            leak_diameter_cm=LEAK_SIZE_CM,
            leak_pipe=TARGET_PIPE,
            leak_position=position
        )

        fingerprint, valid_count = get_fingerprint(
            normal,
            observed
        )

        fingerprints[position] = fingerprint

        print(
            "Fingerprint:",
            fingerprint.to_dict()
        )

        print(
            "Valid readings:",
            valid_count
        )

    # -----------------------------------------------------
    # Sensitivity analysis
    # -----------------------------------------------------

    matrix = pd.DataFrame(
        fingerprints
    ).T[SENSORS]

    print("\n" + "=" * 65)
    print("FINGERPRINT SENSITIVITY")
    print("=" * 65)

    print(
        matrix.to_string(
            float_format=lambda x: f"{x:.12e}"
        )
    )

    print("\nVariation across positions:")

    for sensor in SENSORS:

        variation = (
            matrix[sensor].max()
            - matrix[sensor].min()
        )

        print(
            f"{sensor}: {variation:.12e} m"
        )

    difference = (
        matrix.loc[0.9] - matrix.loc[0.1]
    )

    combined_difference = np.sqrt(
        np.mean(difference ** 2)
    )

    print(
        "\nCombined 10%-to-90% difference:",
        f"{combined_difference:.12e}"
    )

    # -----------------------------------------------------
    # Unknown position test
    # -----------------------------------------------------

    print("\n" + "=" * 65)
    print("CONTINUOUS UNKNOWN POSITION TEST")
    print("=" * 65)

    print(
        f"Actual position: {TEST_POSITION * 100:.1f}%"
    )

    observed = run_scenario(
        leak_diameter_cm=LEAK_SIZE_CM,
        leak_pipe=TARGET_PIPE,
        leak_position=TEST_POSITION
    )

    unknown_fingerprint, valid_count = get_fingerprint(
        normal,
        observed
    )

    # Scale each sensor by its variation across
    # the candidate fingerprints.
    sensor_scale = (
        matrix.std(axis=0)
        .clip(lower=1e-15)
        .to_numpy(dtype=float)
    )

    # Continuous interpolation-based estimate.
    best_position, ranking = estimate_position(
        fingerprints,
        unknown_fingerprint,
        sensor_scale
    )

    print("\nSegment ranking:")

    print(
        ranking.to_string(
            index=False,
            float_format=lambda x: f"{x:.6f}"
        )
    )

    # -----------------------------------------------------
    # Results
    # -----------------------------------------------------

    position_error = abs(
        best_position - TEST_POSITION
    )

    # Pipe 151 length from Net3.
    PIPE_LENGTH_METRES = 502.92

    distance_error = (
        position_error * PIPE_LENGTH_METRES
    )

    print("\n" + "=" * 65)
    print("LOCALISATION RESULTS")
    print("=" * 65)

    print(
        f"Estimated position: {best_position * 100:.2f}%"
    )

    print(
        f"Actual position: {TEST_POSITION * 100:.2f}%"
    )

    print(
        f"Position error: {position_error * 100:.2f} percentage points"
    )

    print(
        f"Approximate distance error: {distance_error:.2f} metres"
    )

    print(
        f"Valid readings: {valid_count}"
    )

    # -----------------------------------------------------
    # Save results
    # -----------------------------------------------------

    matrix.to_csv(
        "pipe151_fingerprints.csv"
    )

    ranking.to_csv(
        "pipe151_interpolation_ranking.csv",
        index=False
    )

    print("\nSaved:")
    print("- pipe151_fingerprints.csv")
    print("- pipe151_interpolation_ranking.csv")

    print("\nExperiment completed.")


if __name__ == "__main__":

    main()
