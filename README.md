# AquaGuard 💧
### Simulation-Based Water Distribution Leak Detection and Localisation System

AquaGuard is a Python-based prototype designed to detect and localise potential leaks in water distribution networks using hydraulic simulation, pressure analysis, and hydraulic fingerprinting.

The project combines hydraulic modelling with an interactive dashboard and an AI-powered assistant to make water network analysis easier to understand.

## 🚀 Key Features

- **Hydraulic Simulation:** Simulates water distribution networks using EPANET and WNTR.
- **Leak Detection:** Identifies pressure anomalies using multi-sensor pressure residual analysis.
- **Leak Localisation:** Ranks candidate pipes using hydraulic fingerprints.
- **Within-Pipe Position Estimation:** Estimates leak position for calibrated pipe scenarios.
- **Interactive Dashboard:** Displays simulation results, sensor readings, detection results, and network information using Streamlit.
- **AI Water Network Assistant:** Explains current simulation and analysis results using OpenRouter.

## 🏗️ System Workflow

1. Load the EPANET Net3 water distribution network.
2. Generate normal and simulated leak scenarios.
3. Analyse pressure differences between normal and leak conditions.
4. Detect persistent pressure anomalies.
5. Compare hydraulic fingerprints to rank candidate pipes.
6. Estimate within-pipe leak position for supported calibrated scenarios.
7. Visualise the results through the AquaGuard dashboard.

## 🛠️ Technologies Used

- Python
- WNTR
- EPANET
- Pandas
- NumPy
- Streamlit
- Plotly
- OpenRouter API

## 📂 Project Structure

```text
AquaGuard/
├── app.py
├── simulation.py
├── detector.py
├── localizer.py
├── openrouter_assistant.py
├── network_map.py
├── Net3.inp
├── requirements.txt
└── README.md
```

*Note: The structure above is illustrative. Your actual repository may contain additional files.*

## ⚙️ Installation and Execution

### 1. Clone the repository

```bash
git clone https://github.com/Gowthamraj822008/AQUAGUARD.git
cd AQUAGUARD
```

### 2. Create a virtual environment

```bash
python -m venv env
source env/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure OpenRouter

Create a `.env` file in the project directory:

```env
OPENROUTER_API_KEY=your_api_key
OPENROUTER_MODEL=openrouter/free
```

Never upload your `.env` file or API key to GitHub.

### 5. Run AquaGuard

```bash
streamlit run app.py
```

## 🔬 Project Scope and Limitations

AquaGuard is currently a simulation-based prototype using the EPANET Net3 network.

- Results are based on simulated hydraulic conditions.
- Pipe ranking indicates similarity between hydraulic fingerprints, not confirmed leak locations.
- Within-pipe position estimation is limited to calibrated pipe scenarios.
- The prototype has not yet been validated using a physical water distribution network.

## 🔮 Future Enhancements

- Integration with real-time pressure and flow sensors.
- Expanded localisation calibration across multiple pipes.
- Improved robustness under changing hydraulic conditions.
- Exploration of distributed fibre-optic sensing technologies.
- Testing under multiple simultaneous leak scenarios.

## 👨‍💻 Project

**AquaGuard – Intelligent Water Distribution Leak Detection and Localisation**

Developed as an academic engineering project.

---

*Building smarter approaches to water network monitoring through simulation, data analysis, and AI.*
