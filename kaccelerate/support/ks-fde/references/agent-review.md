# Posting a review on a pull request: mark it as Claude's

This is the single source, kept in `ks-core`. The plugin build copies it into every plugin. The review-code, review-tests and review-work skills follow it when they post their findings on a pull request.

KAccelerate shows each lifecycle stage's review: who validated the work, an agent or a person, and what they said (LC-03). It reads the reviews on the project's pull requests. A review posted with `gh` is posted from the person's GitHub account, so the platform can only tell it is Claude's from a marker in its body. Without the marker, Claude's review is listed as the person's own.

## How to post

1. **Only on a yes.** Offer to post; post only when the person says so. Never post on your own, and never in a headless run.
2. **Write the review to a file.** Its first line is the marker, exactly as here, then the review:

   ```markdown
   <!-- ks:agent-review -->
   **Claude's <kind> review** (<skill name>): <one-line verdict>

   <the findings, as you reported them>
   ```

   GitHub hides the marker; people see the review from its second line.
3. **Post it as a comment:** `gh pr review <n> --comment --body-file <file>`. Never `--approve` or `--request-changes`: whether the change goes in is a person's call, and an approval in Claude's name would read as one.
4. **Say where it went:** the pull request's link, and that the project's lifecycle lists it under the stage's review as an agent review.

## Rules

- **One marker, first line, unchanged.** Not in a code block, not reworded: the platform matches it exactly.
- **Only on Claude's own review.** Never add the marker to text the person wrote or edited heavily; that is their review.
- **No secrets or customer data** in a posted review: it is visible to everyone who can read the repo.
