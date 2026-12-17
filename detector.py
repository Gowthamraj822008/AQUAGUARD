
import pandas as pd

# =========================================================
# AQUAGUARD - LEAK DETECTION ENGINE
# =========================================================

SENSORS = ["P_20", "P_15", "P_40"]

FLOW_COLUMNS = ["Q_PUMP_335", "Q_PIPE_330"]

PRESSURE_DROP_THRESHOLD = 0.02  # metres
MINIMUM_SENSOR_AGREEMENT = 2
PERSISTENCE_READINGS = 3

FLOW_ACTIVITY_THRESHOLD = 0.01
LEAK_START_HOUR = 5


# =========================================================
# 1. LOAD SIMULATION DATA
# =========================================================

def load_data():

    """Load normal and observed hydraulic simulation data."""

    normal = pd.read_csv(
        "normal_scenario.csv",
        index_col="hour"
    )

    observed = pd.read_csv(
        "leak_scenario.csv",
        index_col="hour"
    )

    return normal, observed


# =========================================================
# 2. LEAK DETECTION FUNCTION
# =========================================================

def detect_leak(normal, observed):

    """
    Detect persistent pressure drops during matching
    hydraulic operating states.
    """

    # -----------------------------------------------------
    # A. Validate input columns
    # -----------------------------------------------------

    required_columns = SENSORS + FLOW_COLUMNS

    for column in required_columns:

        if column not in normal.columns:
            raise ValueError(
                f"Column {column} missing from normal data."
            )

        if column not in observed.columns:
            raise ValueError(
                f"Column {column} missing from observed data."
            )

    # -----------------------------------------------------
    # B. Align timestamps
    # -----------------------------------------------------

    normal, observed = normal.align(
        observed,
        join="inner",
        axis=0
    )

    if normal.empty:
        raise ValueError(
            "No matching timestamps between normal and observed data."
        )

    # -----------------------------------------------------
    # C. Calculate pressure residuals
    # -----------------------------------------------------

    residuals = observed[SENSORS] - normal[SENSORS]

    # -----------------------------------------------------
    # D. Determine hydraulic operating states
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # E. Select valid comparison periods
    # -----------------------------------------------------

    after_leak_start = (
        normal.index >= LEAK_START_HOUR
    )

    valid_period = (
        matching_state & after_leak_start
    )

    # -----------------------------------------------------
    # F. Identify pressure drops
    # -----------------------------------------------------

    pressure_drop = (
        residuals < -PRESSURE_DROP_THRESHOLD
    )

    # Number of sensors detecting pressure drops
    sensor_agreement = pressure_drop.sum(axis=1)

    # -----------------------------------------------------
    # G. Diagnostic information
    # -----------------------------------------------------

    print("\n========== DETECTOR DIAGNOSTICS ==========")

    print("\nMaximum pressure drop at each sensor:")

    for sensor in SENSORS:

        valid_residuals = residuals.loc[
            valid_period,
            sensor
        ]

        if valid_residuals.empty:

            print(f"{sensor}: No valid readings")

        else:

            maximum_drop = max(
                0.0,
                -valid_residuals.min()
            )

            print(
                f"{sensor}: {maximum_drop:.6f} m"
            )

    print(
        "\nTotal matching operating-state readings:",
        int(valid_period.sum())
    )

    print(
        "Readings with at least 1 sensor agreeing:",
        int(
            (
                valid_period
                & (sensor_agreement >= 1)
            ).sum()
        )
    )

    print(
        "Readings with at least 2 sensors agreeing:",
        int(
            (
                valid_period
                & (sensor_agreement >= 2)
            ).sum()
        )
    )

    print(
        "Readings with all 3 sensors agreeing:",
        int(
            (
                valid_period
                & (sensor_agreement >= 3)
            ).sum()
        )
    )

    # -----------------------------------------------------
    # H. Identify suspicious readings
    # -----------------------------------------------------

    suspicious = (
        valid_period
        & (
            sensor_agreement
            >= MINIMUM_SENSOR_AGREEMENT
        )
    )

    # -----------------------------------------------------
    # I. Persistence check
    # -----------------------------------------------------

    detected = (
        suspicious
        .rolling(
            window=PERSISTENCE_READINGS,
            min_periods=PERSISTENCE_READINGS
        )
        .sum()
        .ge(PERSISTENCE_READINGS)
    )

    # -----------------------------------------------------
    # J. Build detection report
    # -----------------------------------------------------

    report = pd.DataFrame(
        index=normal.index
    )

    report["valid_operating_state"] = valid_period

    report["P20_residual"] = residuals["P_20"]

    report["P15_residual"] = residuals["P_15"]

    report["P40_residual"] = residuals["P_40"]

    report["sensor_agreement"] = sensor_agreement

    report["suspicious"] = suspicious

    report["leak_detected"] = detected

    print("==========================================\n")

    return report, residuals


# =========================================================
# 3. MAIN PROGRAM
# =========================================================

def main():

    print("=" * 60)
    print("             AQUAGUARD LEAK DETECTION")
    print("=" * 60)

    # -----------------------------------------------------
    # A. Load data
    # -----------------------------------------------------

    print("\nLoading simulation data...")

    normal, observed = load_data()

    # -----------------------------------------------------
    # B. Run detector
    # -----------------------------------------------------

    print("\nRunning leak detection engine...")

    report, residuals = detect_leak(
        normal,
        observed
    )

    # -----------------------------------------------------
    # C. Save detection report
    # -----------------------------------------------------

    report.to_csv(
        "detection_results.csv"
    )

    # -----------------------------------------------------
    # D. Validation statistics
    # -----------------------------------------------------

    valid = report["valid_operating_state"]

    print("\nVALIDATION SUMMARY")
    print("-" * 45)

    print(
        "Total readings:",
        len(report)
    )

    print(
        "Matching operating-state readings:",
        int(valid.sum())
    )

    print(
        "Invalid/mismatched readings:",
        int((~valid).sum())
    )

    # -----------------------------------------------------
    # E. Pressure drop summary
    # -----------------------------------------------------

    print("\nPRESSURE DROP SUMMARY")
    print("-" * 45)

    for sensor in SENSORS:

        valid_residuals = residuals.loc[
            valid,
            sensor
        ]

        if valid_residuals.empty:

            print(
                f"{sensor}: No valid readings"
            )

        else:

            maximum_drop = max(
                0.0,
                -valid_residuals.min()
            )

            print(
                f"{sensor}: "
                f"{maximum_drop:.6f} m"
            )

    # -----------------------------------------------------
    # F. Detection result
    # -----------------------------------------------------

    alerts = report[
        report["leak_detected"]
    ]

    print("\nDETECTION RESULT")
    print("-" * 45)

    if not alerts.empty:

        first_alert = alerts.index[0]

        print("\nSTATUS: LEAK ANOMALY DETECTED")

        print(
            f"First detection time: {first_alert:.2f} hours"
        )

        print(
            "Sensors agreeing:",
            int(
                alerts.loc[
                    first_alert,
                    "sensor_agreement"
                ]
            )
        )

        print("\nAlert readings:")

        print(
            alerts.head(10).to_string()
        )

    else:

        print("\nSTATUS: NO LEAK DETECTED")

        print(
            "No persistent multi-sensor pressure drop "
            "was found under matching operating states."
        )

    # -----------------------------------------------------
    # G. Save and finish
    # -----------------------------------------------------

    print("\nSaved: detection_results.csv")

    print("\nAquaGuard detection completed.")

    print("=" * 60)


if __name__ == "__main__":

    main()
