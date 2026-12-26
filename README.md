# Drone Security Analyst Agent

Reads drone telemetry and patrol frames of a warehouse, raises alerts for a human to confirm,
and stores every frame in a searchable index.

**Status: Stage 3.** Input is text frames, read by a simple keyword matcher. No AI model is
connected yet.

## Run it (Windows PowerShell, Python 3.13)

```powershell
python -m pip install -r requirements.txt
python -m drone_agent run
python -m streamlit run app.py
python -m drone_agent search --object person --from 22:00 --to 02:00
python -m pytest
```

## Files

| File | Job |
|---|---|
| `app.py` | Dashboard; reads saved results only |
| `drone_agent/gemini_vision.py` | The vision step done by Gemini |
| `drone_agent/answers.py` | Questions answered only from the index |
| `experiments/` | Experiment A (patrol routes) and Experiment B (context memory) |
| `drone_agent/config.py` | Zones, hours and limits |
| `drone_agent/models.py` | Data shapes and validation |
| `drone_agent/inputs.py` | Loads telemetry and frames, matches them by time |
| `drone_agent/vision.py` | Turns a frame into a list of objects |
| `drone_agent/rules.py` | Decides the alerts |
| `drone_agent/logbook.py` | Writes the readable log, with earlier visits |
| `drone_agent/index.py` | SQLite storage, alert merging and search |
| `drone_agent/pipeline.py` | Connects the steps |

## Deploy (Streamlit Community Cloud)

The deployed app shows the saved results in `results/index.db`. It needs no API key.

1. Update the saved results: `python -m drone_agent run`, then `python -m drone_agent save-demo`.
2. Commit and push to GitHub.
3. On share.streamlit.io choose **Create app**, then this repository, the branch and `app.py`.
4. In **Advanced settings** choose Python 3.13.
