
import numpy as np
import pandas as pd
import wntr

from pathlib import Path

from simulation import run_scenario
from localizer import get_fingerprint


# =========================================================
# 1. CONFIGURATION
# =========================================================

TARGET_PIPE = "20"

LEAK_DIAMETER_CM = 2

CANDIDATE_POSITIONS = [
    0.1,
    0.3,
    0.5,
    0.7,
    0.9
]

TEST_POSITION = 0.4

SENSORS = [
    "P_20",
    "P_15",
    "P_40",
    "P_127"
]

NETWORK_FILE = (
    Path(wntr.__file__).parent
    / "library"
    / "networks"
    / "Net3.inp"
)


# =========================================================
# 2. GET PIPE INFORMATION
# =========================================================

def get_pipe_information(pipe_name):

    wn = wntr.network.WaterNetworkModel(
        str(NETWORK_FILE)
    )

    pipe = wn.get_link(pipe_name)

    return {
        "length": pipe.length,
        "start_node": pipe.start_node_name,
        "end_node": pipe.end_node_name
    }


# =========================================================
# 3. GENERATE POSITION FINGERPRINT LIBRARY
# =========================================================

def generate_position_library(normal):

    fingerprints = {}

    print("\nGENERATING POSITION FINGERPRINT LIBRARY")

    for position in CANDIDATE_POSITIONS:

        print(
            f"\nSimulating leak at {position * 100:.0f}%..."
        )

        observed = run_scenario(
            leak_diameter_cm=LEAK_DIAMETER_CM,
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

    # ---------------------------------------------
    # POSITION SENSITIVITY ANALYSIS
    # ---------------------------------------------

    matrix = pd.DataFrame(fingerprints).T

    print("\n" + "=" * 60)
    print("POSITION FINGERPRINT SENSITIVITY")
    print("=" * 60)

    print("\nFull precision fingerprint matrix:")

    print(
        matrix.to_string(
            float_format=lambda x: f"{x:.12f}"
        )
    )

    print("\nFingerprint variation across positions:")

    for sensor in matrix.columns:

        variation = (
            matrix[sensor].max()
            - matrix[sensor].min()
        )

        print(
            f"{sensor}: {variation:.12e} m"
        )

    print("\nFingerprint standard deviation:")

    print(
        matrix.std().to_string(
            float_format=lambda x: f"{x:.12e}"
        )
    )

    print("\nPairwise fingerprint differences:")

    positions = list(matrix.index)

    for i in range(len(positions)):

        for j in range(i + 1, len(positions)):

            p1 = positions[i]
            p2 = positions[j]

            difference = (
                matrix.loc[p1] - matrix.loc[p2]
            )

            distance = np.sqrt(
                np.mean(difference ** 2)
            )

            print(
                f"{p1*100:.0f}% vs {p2*100:.0f}%: "
                f"{distance:.12e}"
            )

    return fingerprints


# =========================================================
# 4. COMPARE FULL PRESSURE TIME SERIES
# =========================================================

def compare_pressure_time_series(normal):

    print("\n" + "=" * 65)
    print("TIME-SERIES PRESSURE RESPONSE COMPARISON")
    print("=" * 65)

    scenarios = {}

    for position in CANDIDATE_POSITIONS:

        print(
            f"\nSimulating position {position * 100:.0f}%"
        )

        observed = run_scenario(
            leak_diameter_cm=LEAK_DIAMETER_CM,
            leak_pipe=TARGET_PIPE,
            leak_position=position
        )

        normal_aligned, observed_aligned = normal.align(
            observed,
            join="inner",
            axis=0
        )

        residuals = (
            observed_aligned[SENSORS]
            - normal_aligned[SENSORS]
        )

        scenarios[position] = residuals

    # ---------------------------------------------
    # Compare every candidate against 10% position
    # ---------------------------------------------

    for sensor in SENSORS:

        print(f"\n{sensor}:")

        reference = scenarios[0.1][sensor]

        for position in CANDIDATE_POSITIONS[1:]:

            difference = (
                scenarios[position][sensor]
                - reference
            )

            print(
                f"10% vs {position * 100:.0f}% | "
                f"Maximum difference: "
                f"{difference.abs().max():.12e} m | "
                f"Mean difference: "
                f"{difference.mean():.12e} m"
            )

    # ---------------------------------------------
    # Save time-series comparison data
    # ---------------------------------------------

    records = []

    for position, residuals in scenarios.items():

        for timestamp, row in residuals.iterrows():

            record = {
                "Position (%)": position * 100,
                "Hour": timestamp
            }

            for sensor in SENSORS:

                record[sensor] = row[sensor]

            records.append(record)

    comparison_df = pd.DataFrame(records)

    comparison_df.to_csv(
        "position_time_series_comparison.csv",
        index=False
    )

    print(
        "\nSaved: position_time_series_comparison.csv"
    )


# =========================================================
# 5. LOCALISE UNKNOWN LEAK POSITION
# =========================================================

def locate_leak_position(
    normal,
    observed,
    position_library,
    pipe_length
):

    unknown_fingerprint, valid_count = get_fingerprint(
        normal,
        observed
    )

    matrix = pd.DataFrame(
        position_library
    ).T

    # Scale each sensor based on fingerprint variation
    sensor_scale = matrix.std(
        axis=0
    ).clip(lower=0.0001)

    distances = {}

    for position, fingerprint in position_library.items():

        difference = (
            fingerprint - unknown_fingerprint
        ) / sensor_scale

        distance = np.sqrt(
            np.mean(difference ** 2)
        )

        distances[position] = distance

    ranking = pd.DataFrame({

        "Position (%)": [
            position * 100
            for position in distances.keys()
        ],

        "Distance from Start (m)": [
            position * pipe_length
            for position in distances.keys()
        ],

        "Fingerprint Distance": list(
            distances.values()
        )

    })

    ranking = ranking.sort_values(
        "Fingerprint Distance"
    ).reset_index(drop=True)

    best_position = (
        ranking.iloc[0]["Position (%)"] / 100
    )

    estimated_distance = (
        best_position * pipe_length
    )

    return (
        ranking,
        best_position,
        estimated_distance,
        unknown_fingerprint,
        valid_count
    )


# =========================================================
# 6. MAIN PROGRAM
# =========================================================

def main():

    print("=" * 65)
    print("          AQUAGUARD - WITHIN-PIPE LOCALISATION")
    print("=" * 65)

    # ---------------------------------------------
    # A. Pipe information
    # ---------------------------------------------

    pipe_info = get_pipe_information(
        TARGET_PIPE
    )

    pipe_length = pipe_info["length"]

    print("\nPIPE INFORMATION")

    print("Pipe:", TARGET_PIPE)

    print("Starting junction:", pipe_info["start_node"])

    print("Ending junction:", pipe_info["end_node"])

    print(
        f"Pipe length: {pipe_length:.4f} metres"
    )

    # ---------------------------------------------
    # B. Normal baseline
    # ---------------------------------------------

    print("\nGENERATING NORMAL BASELINE")

    normal = run_scenario()

    # ---------------------------------------------
    # C. Full time-series comparison
    # ---------------------------------------------

    compare_pressure_time_series(normal)

    # ---------------------------------------------
    # D. Candidate fingerprints
    # ---------------------------------------------

    position_library = generate_position_library(
        normal
    )

    # ---------------------------------------------
    # E. Generate unseen test scenario
    # ---------------------------------------------

    print("\nGENERATING UNKNOWN TEST SCENARIO")

    print(
        f"Actual test position: {TEST_POSITION * 100:.1f}%"
    )

    actual_distance = (
        TEST_POSITION * pipe_length
    )

    print(
        f"Actual distance: {actual_distance:.3f} metres"
    )

    observed = run_scenario(
        leak_diameter_cm=LEAK_DIAMETER_CM,
        leak_pipe=TARGET_PIPE,
        leak_position=TEST_POSITION
    )

    # ---------------------------------------------
    # F. Estimate leak position
    # ---------------------------------------------

    (
        ranking,
        estimated_position,
        estimated_distance,
        unknown_fingerprint,
        valid_count
    ) = locate_leak_position(
        normal,
        observed,
        position_library,
        pipe_length
    )

    # ---------------------------------------------
    # G. Calculate localisation error
    # ---------------------------------------------

    error = abs(
        estimated_distance - actual_distance
    )

    # ---------------------------------------------
    # H. Display results
    # ---------------------------------------------

    print("\n" + "=" * 65)

    print("          POSITION LOCALISATION RESULTS")

    print("=" * 65)

    print("\nACTUAL LEAK LOCATION")

    print(
        f"Position: {TEST_POSITION * 100:.1f}%"
    )

    print(
        f"Distance: {actual_distance:.3f} metres"
    )

    print("\nESTIMATED LEAK LOCATION")

    print(
        f"Position: {estimated_position * 100:.1f}%"
    )

    print(
        f"Distance from {pipe_info['start_node']}: "
        f"{estimated_distance:.3f} metres"
    )

    print("\nLOCALISATION ERROR")

    print(
        f"Absolute error: {error:.3f} metres"
    )

    print(
        f"Valid fingerprint readings: {valid_count}"
    )

    print("\nCANDIDATE RANKING")

    print(
        ranking.to_string(index=False)
    )

    # ---------------------------------------------
    # I. Save results
    # ---------------------------------------------

    ranking.to_csv(
        "position_localisation_results.csv",
        index=False
    )

    print(
        "\nSaved: position_localisation_results.csv"
    )

    print(
        "\nAquaGuard position localisation completed."
    )


if __name__ == "__main__":

    main()
