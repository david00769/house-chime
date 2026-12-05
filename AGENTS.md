# House Chime: agent rules

A Home Assistant custom integration for household audio announcements.

## Working on this repository

- The maintainer commits directly to `main`; outside contributions come as pull requests.
- Keep the repository publishable: no secrets, real addresses, exported Home Assistant
  storage, personal data, or paths from anyone's machine.
- If this checkout sits inside a private workspace, that workspace's own agent rules apply
  as well: look for an `AGENTS.md` in the directories above this repository.

## This project

- Checks: `uv run python scripts/check_hacs_structure.py` and `uv run pytest tests`
  (see `README.md`, "Development").
- Keep the HACS structure valid; the check above is the gate.
- Licensing: see `LICENSE`.
