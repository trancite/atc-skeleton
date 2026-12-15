# ATC Conflict Detection & Resolution

URV MAS practical work 2026-27. Task 2: coordination and preliminary implementation.

The project proposes a CrewAI flow for analysing an airspace, detecting losses of
separation and coordinating their resolution. This delivery includes the flow and
the four crew folders. The agent definitions, tasks and initial tools are also
included as work started for the next stage.

## Flow

![flow plot](docs/flow_plot.png)

The flow is defined in `src/atc_flow/main.py`. The plot generated with
`crewai flow plot` is included in `docs/flow_plot/crewai_flow.html`.

Data Management loads and validates the input. Surveillance then detects and
prioritises conflicts. The router has three possible outcomes:

- `no_conflicts`: go directly to Reporting.
- `conflicts_found`: run Tactical Resolution and return to Surveillance to check
  the amended plans.
- `max_iterations_reached`: go to Reporting with the remaining conflicts marked
  as unresolved. The default limit is three resolution passes.

For example, `multi_conflict` is intended to exercise the resolution and recheck
path, while `separated` exercises the direct path to Reporting.

## Crews and coordination

| Crew | Agents | Responsibility |
|---|---|---|
| Data Management | Data Integration, Data Validation | Load the scenario and identify invalid flight plans |
| Surveillance & Conflict | Conflict Detection, Conflict Assessment | Detect losses of separation and decide their priority |
| Tactical Resolution | Resolution Planning, Resolution Validation | Propose manoeuvres and check candidates before applying them |
| Reporting | Traffic Situation Analyst, ATC Report | Summarise the conflicts, decisions and final flight status |

Each crew runs its two tasks sequentially; the second task receives the first
task's result as context. Between crews, JSON files in `output/` hold the scenario,
validation summary, current plans, conflicts and resolutions. The shared models
are in `models.py` and the file handling is in `workspace.py`.

Candidate validation belongs to Tactical Resolution. Surveillance independently
checks the whole airspace again after the selected manoeuvres have been applied.
Aircraft still involved in unresolved conflicts must appear as **NOT CLEARED** in
the report.

The environment is continuous: time, position, speed and altitude are real-valued,
and the detector interpolates between waypoints. The route graph and the finite
set of candidate manoeuvres are simplifications used by our implementation.

## Work already started

`engine/` contains the data loader, conflict detector, severity indicators,
candidate manoeuvres and candidate validation. `tools/atc_tools.py` exposes these
functions to the agents. Separation is lost when aircraft are below both 5 NM
horizontally and 1,000 ft vertically at the same time.

`data/scenarios/` includes the three notebook examples (`sample_*`) and our
`multi_conflict`, `separated` and `invalid_data` scenarios. The latter three can be
regenerated with `python scripts/make_scenarios.py`.

## Setup

Requires Python 3.10-3.13. From the project root:

```bash
pip install -e .
cp .env.example .env
crewai flow plot
```

Plotting does not require a model or execute the crews. To try the flow, fill in
`ATC_MODEL`, `ATC_BASE_URL` and `ATC_API_KEY` in `.env`, then run `crewai run`.
The course Qwen endpoint requires the URV VPN. `llm.py` keeps the tool-schema
adjustment used with that endpoint.

The existing checks for loading, detection and candidate validation can be run
with `python -m unittest discover tests`. Full execution with the LLM remains to
be checked after this preliminary revision.
