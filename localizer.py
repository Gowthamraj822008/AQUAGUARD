
import numpy as np
import pandas as pd

from simulation import run_scenario, get_available_pipes
# Backward compatibility for the Streamlit dashboard.
# Pipe IDs are still discovered automatically from the network.
CANDIDATE_PIPES = get_available_pipes()


# =========================================================
# 1. CONFIGURATION
# =========================================================

# Five sensors for pipe-level fingerprint ranking
SENSORS = ["P_20", "P_15", "P_40", "P_127", "P_143"]

# Sensors used for within-pipe position estimation
POSITION_SENSORS = ["P_15", "P_143"]

POSITION_FRACTIONS = [
    0.10, 0.15, 0.20, 0.25, 0.30, 0.35,
    0.45, 0.50, 0.55, 0.60, 0.65, 0.70,
    0.75, 0.80, 0.85, 0.90
]

FLOW_COLUMNS = ["Q_PUMP_335", "Q_PIPE_330"]

LEAK_SIZE_CM = 2
FLOW_ACTIVITY_THRESHOLD = 0.01

START_HOUR = 5
END_HOUR = 20

UNKNOWN_LEAK_PIPE = "20"
UNKNOWN_LEAK_POSITION = 0.5


# =========================================================
# 2. FINGERPRINT EXTRACTION
# =========================================================

def get_fingerprint(normal, observed, sensors=None):
    """
    Calculate mean pressure-residual fingerprint
    during matching operating states.
    """

    selected_sensors = (
        SENSORS if sensors is None else list(sensors)
    )

    normal, observed = normal.align(
        observed,
        join="inner",
        axis=0
    )

    missing_pressure = [
        c for c in selected_sensors
        if c not in normal.columns or c not in observed.columns
    ]

    missing_flow = [
        c for c in FLOW_COLUMNS
        if c not in normal.columns or c not in observed.columns
    ]

    if missing_pressure or missing_flow:
        raise KeyError(
            f"Missing columns. "
            f"Pressure: {missing_pressure}; "
            f"flow: {missing_flow}"
        )

    # Pressure residuals
    residuals = (
        observed[selected_sensors]
        - normal[selected_sensors]
    )

    # Compare operating states
    normal_state = (
        normal[FLOW_COLUMNS].abs()
        > FLOW_ACTIVITY_THRESHOLD
    )

    observed_state = (
        observed[FLOW_COLUMNS].abs()
        > FLOW_ACTIVITY_THRESHOLD
    )

    matching_state = normal_state.eq(
        observed_state
    ).all(axis=1)

    # Restrict to the selected time window
    time_mask = (
        (normal.index >= START_HOUR)
        & (normal.index <= END_HOUR)
    )

    valid = matching_state & time_mask

    if int(valid.sum()) < 3:
        raise ValueError(
            "Not enough matching operating-state "
            "readings to create a reliable fingerprint."
        )

    fingerprint = residuals.loc[valid].mean()

    return fingerprint, int(valid.sum())


# =========================================================
# 3. AUTOMATIC PIPE FINGERPRINT GENERATION
# =========================================================

def generate_pipe_fingerprints(normal):
    """
    Automatically discover Net3 pipes and generate
    a hydraulic fingerprint for each valid pipe.
    """

    candidate_pipes = get_available_pipes()

    print("\n" + "=" * 65)
    print("       AUTOMATIC PIPE FINGERPRINT GENERATION")
    print("=" * 65)

    print(f"\nTotal pipes discovered: {len(candidate_pipes)}")

    fingerprints = {}
    skipped_pipes = {}

    for index, pipe in enumerate(candidate_pipes, start=1):

        print(
            f"\n[{index}/{len(candidate_pipes)}] "
            f"Simulating pipe {pipe}..."
        )

        try:

            candidate_data = run_scenario(
                leak_diameter_cm=LEAK_SIZE_CM,
                leak_pipe=pipe,
                leak_position=0.5
            )

            fingerprint, valid_count = get_fingerprint(
                normal,
                candidate_data
            )

            fingerprints[pipe] = fingerprint

            print(
                "Fingerprint:",
                fingerprint.round(6).to_dict()
            )

            print("Valid readings:", valid_count)

        except Exception as error:

            skipped_pipes[pipe] = str(error)

            print(
                f"Skipped pipe {pipe}: {error}"
            )

    print("\n" + "-" * 65)

    print(
        f"Successfully generated fingerprints: "
        f"{len(fingerprints)}"
    )

    print(
        f"Skipped pipes: {len(skipped_pipes)}"
    )

    return fingerprints, skipped_pipes


# =========================================================
# 4. PIPE RANKING
# =========================================================

def rank_candidate_pipes(
    fingerprints,
    unknown_fingerprint
):
    """
    Rank candidate pipes using normalized
    hydraulic fingerprint distance.
    """

    if not fingerprints:
        raise ValueError(
            "No valid fingerprints available for ranking."
        )

    matrix = pd.DataFrame(fingerprints).T

    sensor_scale = matrix.std(axis=0).clip(
        lower=0.0001
    )

    distances = {}

    for pipe, fingerprint in fingerprints.items():

        difference = (
            fingerprint - unknown_fingerprint
        ) / sensor_scale

        distance = np.sqrt(
            np.mean(difference ** 2)
        )

        distances[pipe] = distance

    ranking = pd.DataFrame({
        "Pipe": list(distances.keys()),
        "Fingerprint Distance": list(distances.values())
    })

    ranking = ranking.sort_values(
        "Fingerprint Distance"
    ).reset_index(drop=True)

    ranking["Rank"] = ranking.index + 1

    return ranking


# =========================================================
# 5. WITHIN-PIPE POSITION ESTIMATION
# =========================================================

def estimate_within_pipe_position(
    unknown_fingerprint,
    position_fingerprints
):
    """
    Estimate continuous leak position by projecting
    onto the calibrated two-sensor fingerprint curve.

    Calibration library maps each position fraction
    to a Series indexed by POSITION_SENSORS.
    """

    if len(position_fingerprints) < 2:
        raise ValueError(
            "At least two calibrated positions are required."
        )

    fractions = np.array(
        sorted(
            float(x)
            for x in position_fingerprints
        ),
        dtype=float
    )

    matrix = np.vstack([
        position_fingerprints[float(f)][
            POSITION_SENSORS
        ].to_numpy(dtype=float)
        for f in fractions
    ])

    target = unknown_fingerprint[
        POSITION_SENSORS
    ].to_numpy(dtype=float)

    # Scale both sensors
    scale = np.std(matrix, axis=0)
    scale = np.maximum(scale, 1e-6)

    scaled_matrix = matrix / scale
    scaled_target = target / scale

    best = None

    for i in range(len(fractions) - 1):

        start = scaled_matrix[i]
        end = scaled_matrix[i + 1]

        vector = end - start

        denom = float(
            np.dot(vector, vector)
        )

        t = (
            0.0
            if denom <= 1e-15
            else float(
                np.dot(
                    scaled_target - start,
                    vector
                ) / denom
            )
        )

        t = float(
            np.clip(t, 0.0, 1.0)
        )

        projection = start + t * vector

        distance = float(
            np.sqrt(
                np.mean(
                    (scaled_target - projection) ** 2
                )
            )
        )

        estimated_fraction = float(
            fractions[i]
            + t * (
                fractions[i + 1]
                - fractions[i]
            )
        )

        if best is None or distance < best[0]:

            best = (
                distance,
                estimated_fraction
            )

    return best[1], best[0]


# =========================================================
# 6. MAIN LOCALISATION PROGRAM
# =========================================================

def main():

    print("=" * 65)
    print("          AQUAGUARD - AUTOMATIC LEAK LOCALISATION")
    print("=" * 65)

    # -----------------------------------------------------
    # A. NORMAL BASELINE
    # -----------------------------------------------------

    print("\n[1/3] Generating normal baseline...")

    normal = run_scenario()

    # -----------------------------------------------------
    # B. UNKNOWN LEAK SCENARIO
    # -----------------------------------------------------

    print("\n[2/3] Generating unknown leak scenario...")

    observed = run_scenario(
        leak_diameter_cm=LEAK_SIZE_CM,
        leak_pipe=UNKNOWN_LEAK_PIPE,
        leak_position=UNKNOWN_LEAK_POSITION
    )

    unknown_fingerprint, unknown_readings = (
        get_fingerprint(normal, observed)
    )

    print("\nUnknown pressure fingerprint:")

    print(
        unknown_fingerprint.round(6)
    )

    print(
        "\nValid unknown-scenario readings:",
        unknown_readings
    )

    # -----------------------------------------------------
    # C. AUTOMATIC CANDIDATE GENERATION
    # -----------------------------------------------------

    print("\n[3/3] Generating candidate pipe fingerprints...")

    fingerprints, skipped_pipes = (
        generate_pipe_fingerprints(normal)
    )

    # -----------------------------------------------------
    # D. RANKING
    # -----------------------------------------------------

    print("\nRanking candidate pipes...")

    ranking = rank_candidate_pipes(
        fingerprints,
        unknown_fingerprint
    )

    # -----------------------------------------------------
    # E. DISPLAY RESULTS
    # -----------------------------------------------------

    print("\n" + "=" * 65)
    print("             LEAK LOCALISATION RESULTS")
    print("=" * 65)

    print(
        ranking[
            ["Rank", "Pipe", "Fingerprint Distance"]
        ].to_string(index=False)
    )

    best_pipe = str(
        ranking.iloc[0]["Pipe"]
    )

    print("\nMOST LIKELY LEAK PIPE:")

    print(f"Pipe {best_pipe}")

    print(
        "\nKnown simulated leak pipe:",
        UNKNOWN_LEAK_PIPE
    )

    print(
        "Unknown fingerprint readings:",
        unknown_readings
    )

    # -----------------------------------------------------
    # F. SAVE RESULTS
    # -----------------------------------------------------

    ranking.to_csv(
        "localisation_results.csv",
        index=False
    )

    if skipped_pipes:

        skipped_df = pd.DataFrame(
            list(skipped_pipes.items()),
            columns=["Pipe", "Reason"]
        )

        skipped_df.to_csv(
            "skipped_pipes.csv",
            index=False
        )

    print("\nSaved files:")

    print("- localisation_results.csv")

    if skipped_pipes:
        print("- skipped_pipes.csv")

    print("\nAquaGuard localisation experiment completed.")


# =========================================================
# 7. EXECUTION
# =========================================================

if __name__ == "__main__":
    main()
