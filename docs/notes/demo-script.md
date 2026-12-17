# Project Demonstration Script

1. Open `docs/architecture.md` and point to `docs/workflow.svg`.
2. Explain the separation between model Agent judgment and Python hard gates.
3. Start `python src/demo_server.py` and open `http://127.0.0.1:8765`.
4. Keep the default Aurora Semiconductor and read the task contract aloud:
   only supplied evidence, no market data, no peer benchmark, no trading advice.
5. Keep CSV and the portable offline mode for a zero-setup run. If presenting
   the live-model version, select `DeepSeek API` and ensure `DEEPSEEK_API_KEY`
   is set in the current process.
6. Run the workflow and show the readable Agent progress and checked metric cards.
7. Show that the workflow stops at `技术检查完成，等待人工审批`.
8. Click **批准并正式交付** and show that only then does delivery unlock.
9. Open the generated HTML brief.
10. Point out:
   - source IDs
   - task contract
   - detailed fiscal-year performance and cash-flow tables
   - Agent runtime evidence
   - critic result
   - limitations
   - approved release badge
11. Open `delivery-manifest.json` and show approval, artifact hashes, and model metadata.
12. Select PDF input and run once to show multi-format evidence extraction.
13. Enable the critic-repair demonstration and show `repair_requested` in `.state/`.
14. Show the recovery run:
    - interrupted event
    - state-loaded event
    - resumed checkpoints
    - approval event
15. Submit reviewer feedback in the frontend and show the generated Evo proposal.
16. Run `git log --oneline --graph --decorate --all` to show development history.
