# Lessons from verified merged pull requests

## Dated evidence, not a merge forecast

On 7 December 2026, a read-only refresh verified all **178 distinct public upstream PRs across 65 repositories** in the contributor’s profile inventory. Each sampled PR was authored by `mangeshraut712`, merged, public and based in a non-fork repository. Scope excludes repositories owned by `mangeshraut712`, `dayx61`, `huggingface` and `Roojool`. This is the profile inventory, not an independent enumeration of every GitHub contribution or a success rate.

All 178 snapshots included paginated conversation comments, reviews, inline review comments, commits, exact-head check runs, commit statuses, workflow runs and changed files, with no reported collection errors. Every changed file had a REST patch. Collection coverage is not a line-by-line correctness review, CI log inspection, review-thread-resolution audit or evidence that merged work remains defect-free. Raw histories stay in the authorized private ledger; do not package them in this skill.

Opening-to-merge median was **0.844 days**, maximum **28.398 days**; **97** merged within one day, **143** within seven days and **178** within thirty days. There were **511 review/inline-comment records with nonempty text**, including author replies and automated review; this is not 511 independent maintainer findings. Merge-only selection cannot estimate the chance an open PR will merge.

The previous July–November snapshot contained 105 PRs across 47 repositories, with a 2.5-day median. Different scope dates and repository mix prevent attributing the new median to a better process. The old claim that four-week-old PRs are unlikely to merge is withdrawn: no closed/unmerged comparison established that prediction. The triage helper’s stale threshold is an attention marker, not a rejection or closure rule.

## Decisions supported by concrete examples

- **Test adjacent parser semantics, not just the reported string.** [Streamdown #786](https://github.com/vercel/streamdown/pull/786) received findings about an exclamation mark changing a link into an image and path/domain labels losing destinations. Author replies and subsequent automated resolution records identify commit `1550965`. Add behavioral cases for escaping and link classification rather than treating a bot’s initial pass as proof.
- **Preserve the upstream contract while fixing an execution path.** [Zana #725](https://github.com/salesforce/zana/pull/725) contains a review warning that hardcoding the `latest` package tag loses a detected `stable` update channel. Test channel/platform precedence and real consumer wiring; a review warning is evidence to investigate, not proof of an unresolved current defect.
- **Bounded evidence can make a change reviewable.** The approval on [PQC migration skill #24](https://github.com/sujalmallick/pqc-migration-skill/pull/24) explicitly cites positive/negative synthetic fixtures, bounded matching and CI checks. This supports supplying those relevant checks; it does not establish a universal recipe or guaranteed acceptance.
- **Verify the destination, not merely URL liveness.** After [Apple password resources #1784](https://github.com/apple/password-manager-resources/pull/1784) merged, a maintainer identified an incorrect password-change URL and specified direct form → settings with change action → login only as last resort. A reachable login page is insufficient. Exercise logged-out redirects and the authenticated destination when access permits; label inaccessible account testing unverified.
- **Assignment and original credit still matter when a fix merges.** The maintainer’s post-merge comment on [CUDA Python #3241](https://github.com/NVIDIA/cuda-python/pull/3241) asks contributors to wait for assignment and records another contributor’s original proposal/co-author credit. Check claims before coding and preserve provenance; acceptance does not excuse duplicate effort.
- **Test security effects, not just removal from a screen.** The post-merge feedback on [GAIA #9560](https://github.com/amd/gaia/pull/9560) explicitly says removing an approved attachment now revokes it. Include previously authorized state in the regression matrix when a UI operation promises revocation.
- **Acceptance and later correctness are separate.** [Docs search #35](https://github.com/metraflaxtech-png/mcp-server-docs-search/pull/35) merged; later work [#41](https://github.com/metraflaxtech-png/mcp-server-docs-search/pull/41) addresses quoted-fence and list parsing. Retain the original merge and separately verify the follow-up state before saying the behavior is repaired.

## Apply without expanding the task

Prefer current maintainer requests, reproducible behavior and a supported validation environment. Familiar repositories may reduce setup work, but neither a high historical count nor a short merge time overrides the user’s current allowlist, a pause, competing claims, project limits or AI policy. Historical read-only analysis of a paused project does not authorize new work there.

For live search statistics:

```bash
python3 <skill-root>/scripts/merge_stats.py --author LOGIN [--exclude-owner OWNER ...] [--json]
```

For a full retrospective, use the [coverage and refresh method](maintenance.md): reconcile immutable identities with the declared inventory, check scope from the actual base repository, paginate each evidence stream, and report missing patches/sections. Search statistics alone do not inspect diffs, logs or post-merge feedback. Keep descriptive counts, review findings, hypotheses and experiments separate.
