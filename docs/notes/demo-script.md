# Project Demonstration Script

1. Open `docs/architecture.md` and point to `docs/workflow.svg`.
2. Explain the separation between model Agent judgment and Python hard gates.
3. Start `python src/demo_server.py` and open `http://127.0.0.1:8765`.
4. Keep the default Aurora Semiconductor and select CSV.
5. Select `DeepSeek via local Codex auth`.
6. Run the workflow and show that it stops at `awaiting_approval`.
7. Click **Approve brief** and show that only then does status become `delivered`.
8. Open `output/runs/<run-id>/brief.html`.
9. Point out:
   - source IDs
   - checked metric table
   - Agent runtime evidence
   - critic result
   - limitations
10. Open `delivery-manifest.json` and show approval, artifact hashes, and model metadata.
11. Select PDF input and run once to show multi-format evidence extraction.
12. Enable the critic-repair demonstration and show `repair_requested` in `.state/`.
13. Show the recovery run:
    - interrupted event
    - state-loaded event
    - resumed checkpoints
    - approval event
14. Submit reviewer feedback in the frontend and show the generated Evo proposal.
15. Run `git log --oneline --graph --decorate --all` to show development history.
