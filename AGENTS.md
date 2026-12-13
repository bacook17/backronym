# Working on BACKRONYM

Ben Cook (`bacook17`) owns this repository. The following policy records his
standing instructions. Follow any narrower limits in the current task.

## Routine changes

Codex may merge internal pull requests for bug fixes, tests, documentation,
refactoring, incremental naming improvements and features within the agreed
roadmap. Before merging, verify all of the following.

1. Check the actual source, target and complete diff. An account name alone
   does not establish who contributed code. Check dependent branches too.
2. Have another agent independently review the changes. Resolve significant
   findings and have changes to the reviewed code checked again.
3. Confirm all CI jobs passed for the current revision, even when GitHub
   lists no required checks. Recheck the head revision before merging.
4. Use a pull request. Ben authorizes Codex acting as `bacook17` to use
   the `owner-only-merges` ruleset's **pull-request-only** exception for
   eligible internal changes after steps 1–3. GitHub may show `BLOCKED`
   for the update restriction even when this account can merge. Confirm
   the exception applies and all other protections are satisfied. Submit
   the ordinary merge request pinned to the reviewed head SHA.
5. Stop and report any other blocker or rejected merge. Never push directly
   to main, force push, bypass checks or required reviews, or change rules
   to enable a merge. An agent review does not count as a formal GitHub
   approval by another account.

## Decisions reserved for Ben

Obtain Ben's explicit approval before major architecture changes, model
selection or training decisions, spending or enabling paid services, public
releases or deployments, and repository permission changes. Review external
contributions and give Ben a recommendation. Wait for his approval before
merging them. If a pull request mixes routine work and a reserved decision,
the reserved decision takes precedence.
