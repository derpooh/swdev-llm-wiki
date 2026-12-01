# A Central Wiki for Several Repositories

Use a shared repository when people working in different checkouts need the same product-level answer. The shared page records the conclusion, the revisions it applies to, and how a reader can propose a correction. Component owners keep the code and verification evidence in their respective repositories.

## Set Up the Shared Repository

Create or clone the repository that the intended readers can access. From the template checkout, initialize that existing directory. For a sibling checkout named `shared-wiki`, run the following command.

```sh
./scripts/init.sh --mode template --target ../shared-wiki
```

In the shared checkout, create the first topic page, give it one row in its catalog and record the change in the journal. Use the shared checkout's `wiki/schema.md` for the catalog and journal commands.

In each participating repository, add a link to the shared page in the README, agent guide or release checklist where the question arises. Use the page URL on the default branch so readers reach the current answer. In the shared repository's README, name the maintainer and give the correction route for both contributors and read-only users, such as a pull request and a team issue queue they can access.

For a central repository hosted on GitLab, contributors can also read pages and propose changes from a component checkout through the [optional MCP server](wiki-mcp.md).

## Publish a Conclusion Across Access Boundaries

Write the observed outcome and its limits in terms the intended readers can use. Cite the tested revisions with permanent links when those references can be shared. Label evidence that requires additional access and identify who can verify it. If even the source location is restricted, keep the reference and raw evidence in the restricted review record and publish an approved summary with a contact.

Run `./scripts/lint.sh wiki` in the shared checkout to check its catalog, local links and journal. The linter skips remote URLs. Ask someone with source access to verify the cited revision and use the component's CI results to check the behavior. Wiki CI can then run with read access to the shared checkout alone.

If contributors want the same check in a local Git hook, inspect `git config --get core.hooksPath` before choosing its location. Use the team's existing hook installation and update process.

## Which Component Deploys First?

Suppose a producer starts adding an optional field to queue messages. A compatibility test shows that the deployed worker rejects those messages and the next worker release accepts both formats. The release operator needs the deployment order and can read the deployment repository and shared wiki. The worker test logs have a narrower audience.

1. **Find the answer.** The deployment checklist links to `wiki/components/queue-compatibility.md` in the shared repository. The page tells the operator to roll out the compatible worker before enabling the producer field and identifies the producer and worker revisions tested. The worker maintainer keeps the full compatibility test with the worker code.
2. **Propose a correction.** A worker update changes which releases accept the field. A developer opens a shared-page pull request with the new revision and result. A read-only operator can use the issue queue listed in the shared README and identify the release and page that need checking.
3. **Verify and publish.** The worker owner checks the compatibility test, and the producer owner confirms when the field is enabled. The wiki maintainer merges the revised release guidance with its journal entry. The deployment checklist link now takes the operator to the correction.

Try this path with someone who works from a different checkout. Starting in their usual repository, can they find the answer, identify the releases it covers and show where they would send a correction using the access they already have?
