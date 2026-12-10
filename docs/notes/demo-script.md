# Two-Minute Project Demonstration

1. Open `docs/architecture.md` and point to the workflow diagram.
2. Explain the separation:
   - agent roles propose and write
   - Python calculates and blocks
   - the human owns scope and final use
3. Run `python src/run_workflow.py ... --run-id demo-baseline`.
4. Open `output/runs/demo-baseline/brief.html`.
5. Show the evidence table, source IDs, chart, critic result, and limitations.
6. Open `delivery-manifest.json` and show artifact hashes and checks.
7. Run the recovery commands from the README.
8. Open `.state/runs/recovery-demo/state.json` and show:
   - interruption event
   - state-loaded event
   - resumed checkpoints
   - delivered status
9. Run `python src/demo_server.py` and show the browser interface.
10. Show `git log --oneline --graph --decorate` to explain the development history.
