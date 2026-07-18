# Issue tracker: GitHub

Issues and PRDs for this repository live as GitHub issues in `meabs/AgentFlight`. Use the `gh`
CLI for all operations and infer the repository from the configured remote.

## Conventions

- Create: `gh issue create --title "..." --body "..."`
- Read: `gh issue view <number> --comments`
- List: `gh issue list --state open`
- Comment: `gh issue comment <number> --body "..."`
- Label: `gh issue edit <number> --add-label "..."`
- Close: `gh issue close <number> --comment "..."`

When a skill says to publish to the issue tracker, create a GitHub issue. When it says to fetch
the relevant ticket, use `gh issue view <number> --comments` and include its labels.
