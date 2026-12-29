# Designing skill pages and presentations

The reference is [Lauren’s project presentation](https://x.com/poteto/status/2137749795133354178) and her [notes on principles, goals and empirical research](https://x.com/poteto/status/2137630422595231887). The diagrams here describe this project. The reference’s engineering statistics and team structure belong to that project.

## Decide what matters

Give each screen or slide one question. Put the answer in a short sentence next to a wide heading. Follow it with a diagram, an example or a measurement that helps someone decide what to do next.

| Surface | Question | Evidence | Next action |
| --- | --- | --- | --- |
| Library | Which skill fits my task? | Three routes with a distinct outcome for each | Open a working example |
| Skill page | What will the skill do with my input? | Editable preview with a clear sample label | Preview the install or copy a prompt |
| Results slide | What changed? | Same-unit comparison with source, scope, dates and baseline | Inspect the data or rerun the check |
| Skill instructions | Which decision requires judgment? | A short rule and a concrete failure case | Run a deterministic check before proceeding |

## Build the visual

Use the shared [stylesheet](https://github.com/mangeshraut712/mangeshs-merge-guide/blob/main/docs/site.css) and locally hosted [Unbounded](https://fonts.google.com/specimen/Unbounded) under the [SIL Open Font License](https://github.com/mangeshraut712/mangeshs-merge-guide/blob/main/docs/fonts/OFL.txt). Set titles in wide type, prose in a readable sans serif and measurements in monospace. Place white paths on near-black. Use blue for the selected path and orange to call out an exception. Pair color with text or a distinct shape.

For a 16∶9 slide, leave about 5% around the edges. Give the top quarter to the title and takeaway. Use the remaining space for a single labeled figure. On a phone, stack the text and simplify the drawing. Keep essential names, actions and numbers in readable text outside the artwork.

## Check the result

- A visitor should be able to pick a skill from the first screen and reach its example without installing anything. Try keyboard navigation at 340, 390 and 1280 pixels. Confirm that focus, copy feedback and all seven planner steps remain visible.
- For a comparison, write the expected outcome first. Hold inputs constant, record the revision, and show enough data to reproduce the result. Distinguish triage from a completed contribution and approval from a verified merge.
- Keep recurring checks in code. Run `node --test test/dashboard.test.js` to check the site's local assets, navigation, benchmark arithmetic and data fallback. Inspect the rendered result with and without network data before publishing.
- Keep this guidance out of the skill startup path. Load a supporting reference only for the decision it informs.
