
import numpy as np
import pandas as pd

from simulation import run_scenario
from localizer import get_fingerprint


# =========================================================
# CONFIGURATION
# =========================================================

PIPE = "20"

LEAK_SIZES = [2, 5, 10]

POSITIONS = [0.1, 0.3, 0.5, 0.7, 0.9]

SENSORS = [
    "P_20",
    "P_15",
    "P_40",
    "P_127"
]


# =========================================================
# MAIN EXPERIMENT
# =========================================================

def main():

    print("=" * 65)
    print("AQUAGUARD - LEAK SIZE SENSITIVITY EXPERIMENT")
    print("=" * 65)

    normal = run_scenario()

    all_results = []

    for leak_size in LEAK_SIZES:

        print("\n" + "=" * 60)
        print(f"TESTING LEAK SIZE: {leak_size} cm")
        print("=" * 60)

        fingerprints = {}

        for position in POSITIONS:

            print(
                f"\nSimulating position: {position * 100:.0f}%"
            )

            observed = run_scenario(
                leak_diameter_cm=leak_size,
                leak_pipe=PIPE,
                leak_position=position
            )

            fingerprint, valid_count = get_fingerprint(
                normal,
                observed
            )

            fingerprints[position] = fingerprint

            record = {
                "Leak Size (cm)": leak_size,
                "Position (%)": position * 100,
                "Valid Readings": valid_count
            }

            for sensor in SENSORS:
                record[sensor] = fingerprint[sensor]

            all_results.append(record)

        matrix = pd.DataFrame(fingerprints).T

        print("\nFingerprint variation:")

        for sensor in SENSORS:

            variation = (
                matrix[sensor].max()
                - matrix[sensor].min()
            )

            print(
                f"{sensor}: {variation:.12e} m"
            )

        combined_distance = np.sqrt(
            np.mean(
                (matrix.loc[0.9] - matrix.loc[0.1]) ** 2
            )
        )

        print(
            "\n10%-to-90% combined fingerprint difference:",
            f"{combined_distance:.12e}"
        )

    # =====================================================
    # SAVE RESULTS
    # =====================================================

    results = pd.DataFrame(all_results)

    results.to_csv(
        "leak_size_sensitivity_results.csv",
        index=False
    )

    print("\n" + "=" * 65)
    print("EXPERIMENT COMPLETED")
    print("=" * 65)

    print(results.to_string(index=False))

    print(
        "\nSaved: leak_size_sensitivity_results.csv"
    )


if __name__ == "__main__":
    main()
