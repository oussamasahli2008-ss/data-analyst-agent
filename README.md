# data-analyst-agent

وكيل محادثي محلل بيانات لملفات CSV في Google Drive.

An agent built with the [Mistral Agents SDK](https://docs.mistral.ai/studio/agents/overview). It reads a CSV from your Google Drive and answers natural-language questions with real computed numbers — no arbitrary code execution, no sandbox.

## Tools

- `load_csv` — load CSV content into the analyzer; returns a `file_id` reused for the whole conversation
- `describe_columns` — column names, inferred types (numeric/text), non-empty counts and samples
- `filter_rows` — filter rows with `equals`, `contains`, `gt`, `gte`, `lt`, `lte`
- `sum_by_group` — sum a numeric column per group, sorted descending

The agent also uses the `google_drive_mcp` connector (on behalf of the session user) to find and read the file. It answers in the same language as the user's message (Arabic or English). Every reported number comes from a tool result, never from the model.

## Develop

```bash
uv run --env-file .env agents info     # show what the CLI loads
uv run --env-file .env agents chat     # chat with the agent in this process
uv run python -m unittest test_main    # run the tool-logic tests
```

Set `MISTRAL_API_KEY` in `.env` (from [Studio API keys](https://console.mistral.ai/api-keys)). `.env` is git-ignored: never commit it.

## Run locally on the Free plan

The default model is `mistral-small-latest`, which is available on the Free plan. Managed
deployment on Mistral Cloud (`agents deploy`) requires pay-as-you-go or a paid plan; to run
without paying, self-host on your own machine:

```bash
git clone <this-repository> && cd data-analyst-agent
mistral login          # browser sign-in, or set MISTRAL_API_KEY in .env
uv run agents chat     # chat in this process
uv run agents serve    # or run as a durable worker under your personal account
```

The session user must have connected `google_drive_mcp` in Studio to read Drive files.

## Deploy

The agent is deployed Mistral-managed from the pushed commit:

```bash
uv run --env-file .env agents deploy
uv run --env-file .env agents chat data-analyst-agent
```

Requires: pay-as-you-go or Enterprise plan, the GitHub connector enabled in Studio with the Mistral GitHub App installed on this repository, and the `google_drive_mcp` connector connected by each session user.
