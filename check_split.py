
from pathlib import Path
import inspect
import wntr

network_file = (
    Path(wntr.__file__).parent
    / "library"
    / "networks"
    / "Net3.inp"
)

wn = wntr.network.WaterNetworkModel(str(network_file))

print("WNTR version:", wntr.__version__)
print("\nsplit_pipe signature:")
print(inspect.signature(wntr.morph.split_pipe))

print("\nBefore splitting:")
print("Pipe 20 exists:", "20" in wn.pipe_name_list)

result = wntr.morph.split_pipe(
    wn,
    "20",
    "20_leak_pipe",
    "20_leak_node",
    0.5
)

print("\nReturn value:", type(result))
print("\nAfter splitting:")
print("Original model nodes:", "20_leak_node" in wn.node_name_list)
print("Original model pipes:", "20_leak_pipe" in wn.pipe_name_list)

if result is not None:
    print("Returned model nodes:",
          "20_leak_node" in result.node_name_list)
    print("Returned model pipes:",
          "20_leak_pipe" in result.pipe_name_list)
