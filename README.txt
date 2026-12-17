AquaGuard integration update

Files:
- aquaguard_app.py: revised Streamlit dashboard with within-pipe position estimation.
- aquaguard_localizer.py: revised localizer module. Rename this to localizer.py in your project.

Installation in your existing project folder:
1. Back up your current app.py and localizer.py.
2. Replace app.py with aquaguard_app.py (rename it app.py).
3. Replace localizer.py with aquaguard_localizer.py (rename it localizer.py).
4. Keep simulation.py, detector.py, network_map.py and all other existing project files unchanged.
5. Run: streamlit run app.py

The existing five-sensor pipe ranking is preserved. Within-pipe estimation uses P_15 and P_143 and the calibrated position fractions from 10% through 90%. The app obtains pipe length and endpoint names from network_map.get_pipe_information when available.

Important: all results are simulation-based using the Net3 model; no live sensor measurements are used.
