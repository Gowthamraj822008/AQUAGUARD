
import numpy as np
import pandas as pd
import wntr
from pathlib import Path


# =========================================================
# 1. CONFIGURATION
# =========================================================

NETWORK_FILE = (
    Path(wntr.__file__).parent
    / "library"
    / "networks"
    / "Net3.inp"
)

# Simulation settings
DURATION = 24 * 60 * 60
TIME_STEP = 300

# Leak configuration
DEFAULT_LEAK_PIPE = "20"
LEAK_START = 5 * 60 * 60
DEFAULT_LEAK_DIAMETER_CM = 2
DEFAULT_LEAK_POSITION = 0.5

# Monitoring sensors
SENSOR_NODES = ["20", "15", "40", "127", "143"]

# Operating-state indicators
PUMP_ID = "335"
CONTROL_PIPE_ID = "330"


# =========================================================
# 2. NETWORK UTILITIES
# =========================================================

def load_network():
    """Load a fresh copy of the Net3 network."""
    if not NETWORK_FILE.exists():
        raise FileNotFoundError(
            f"Net3 network file not found: {NETWORK_FILE}"
        )

    wn = wntr.network.WaterNetworkModel(str(NETWORK_FILE))

    wn.options.time.duration = DURATION
    wn.options.time.hydraulic_timestep = TIME_STEP
    wn.options.time.report_timestep = TIME_STEP

    return wn


def get_available_pipes():
    """
    Return all pipe IDs available in the Net3 network.

    Pumps and valves are not included in pipe_name_list.
    """
    wn = load_network()
    return list(wn.pipe_name_list)


# =========================================================
# 3. SIMULATION FUNCTION
# =========================================================

def run_scenario(
    leak_diameter_cm=None,
    leak_pipe=DEFAULT_LEAK_PIPE,
    leak_position=DEFAULT_LEAK_POSITION
):
    """
    Run a 24-hour hydraulic simulation.

    Parameters
    ----------
    leak_diameter_cm : float or None
        None = normal operation.
        Otherwise, specifies leak diameter in centimetres.

    leak_pipe : str
        Name of the pipe where the leak is introduced.

    leak_position : float
        Fractional position along the pipe (0 to 1).

    Returns
    -------
    pandas.DataFrame
        Pressure and flow data for all monitoring points.
    """

    print("\nLoading water distribution network...")

    # -----------------------------------------------------
    # A. LOAD FRESH NETWORK
    # -----------------------------------------------------

    wn = load_network()

    # -----------------------------------------------------
    # B. INTRODUCE LEAK
    # -----------------------------------------------------

    if leak_diameter_cm is not None:

        if leak_diameter_cm <= 0:
            raise ValueError(
                "Leak diameter must be greater than zero."
            )

        if not 0 < leak_position < 1:
            raise ValueError(
                "Leak position must be between 0 and 1."
            )

        if leak_pipe not in wn.pipe_name_list:
            raise ValueError(
                f"Pipe {leak_pipe} does not exist in Net3."
            )

        print(
            f"Introducing {leak_diameter_cm} cm leak "
            f"on pipe {leak_pipe}..."
        )

        print(
            f"Leak position: {leak_position * 100:.1f}% "
            "along the pipe."
        )

        leak_node = f"{leak_pipe}_leak_node"
        new_pipe = f"{leak_pipe}_leak_pipe"

        wntr.morph.split_pipe(
            wn,
            pipe_name_to_split=leak_pipe,
            new_pipe_name=new_pipe,
            new_junction_name=leak_node,
            split_at_point=leak_position,
            return_copy=False
        )

        if leak_node not in wn.node_name_list:
            raise RuntimeError(
                f"Failed to create leak junction: {leak_node}"
            )

        diameter_m = leak_diameter_cm / 100

        leak_area = np.pi * (diameter_m / 2) ** 2

        wn.get_node(leak_node).add_leak(
            wn,
            area=leak_area,
            discharge_coeff=0.75,
            start_time=LEAK_START,
            end_time=DURATION
        )

        print(
            f"Leak successfully configured at {leak_node}."
        )

    else:
        print("Running normal network operation...")

    # -----------------------------------------------------
    # C. RUN HYDRAULIC SIMULATION
    # -----------------------------------------------------

    print("Running WNTR hydraulic simulation...")

    results = wntr.sim.WNTRSimulator(wn).run_sim()

    # -----------------------------------------------------
    # D. EXTRACT PRESSURE DATA
    # -----------------------------------------------------

    pressure_results = results.node["pressure"]

    missing_nodes = [
        node for node in SENSOR_NODES
        if node not in pressure_results.columns
    ]

    if missing_nodes:
        raise RuntimeError(
            f"Missing pressure sensor nodes: {missing_nodes}"
        )

    pressure = pressure_results[SENSOR_NODES].copy()

    pressure.columns = [
        f"P_{node}" for node in SENSOR_NODES
    ]

    # -----------------------------------------------------
    # E. EXTRACT FLOW DATA
    # -----------------------------------------------------

    flow_results = results.link["flowrate"]

    required_links = [
        PUMP_ID,
        CONTROL_PIPE_ID
    ]

    missing_links = [
        link for link in required_links
        if link not in flow_results.columns
    ]

    if missing_links:
        raise RuntimeError(
            f"Missing monitoring links: {missing_links}"
        )

    flow = flow_results[required_links].copy()

    flow.columns = [
        "Q_PUMP_335",
        "Q_PIPE_330"
    ]

    # -----------------------------------------------------
    # F. COMBINE SENSOR DATA
    # -----------------------------------------------------

    data = pd.concat(
        [pressure, flow],
        axis=1
    )

    data.index = data.index / 3600
    data.index.name = "hour"

    return data


# =========================================================
# 4. MAIN PROGRAM
# =========================================================

if __name__ == "__main__":

    print("=" * 60)
    print("             AQUAGUARD SIMULATION")
    print("=" * 60)

    normal_data = run_scenario()

    leak_data = run_scenario(
        leak_diameter_cm=DEFAULT_LEAK_DIAMETER_CM,
        leak_pipe=DEFAULT_LEAK_PIPE,
        leak_position=DEFAULT_LEAK_POSITION
    )

    normal_data.to_csv("normal_scenario.csv")
    leak_data.to_csv("leak_scenario.csv")

    print("\nSIMULATION COMPLETED SUCCESSFULLY")

    print("\nNormal scenario:")
    print(normal_data.head())

    print("\nLeak scenario:")
    print(leak_data.head())

    print("\nTotal simulation records:", len(normal_data))

    print("\nGenerated files:")
    print("1. normal_scenario.csv")
    print("2. leak_scenario.csv")
