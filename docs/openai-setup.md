# OpenAI account and API key

Do this once per account (steps 1 and 2) and once per computer (steps 3 to 5).

The API is billed **separately** from ChatGPT. A ChatGPT Plus subscription gives no API credits, but the login is the same.

## 1. Sign in to the platform

Sign in at <https://platform.openai.com> with your OpenAI account. The first time, the platform may ask you to create an organization (any name will do) and confirm your phone number.

## 2. Add credit (once per account)

1. Open **Settings → Billing** (<https://platform.openai.com/settings/organization/billing>).
2. Add a card and buy prepaid credits. The minimum is usually US$ 5.
3. Leave **auto recharge off**. That way spending never goes beyond what you put in.

Cost reference (`gpt-transcribe` list price in Oct 2026, US$ 0.0045/min): 1 h of audio costs ~US$ 0.27, and US$ 5 covers ~18 h.

## 3. Create an API key (one per computer)

1. Open **API keys** (<https://platform.openai.com/api-keys>) and click **Create new secret key**.
2. Give it a name that identifies the machine, such as `transcribe-home` or `transcribe-work`. With one key per machine, you can revoke just one if needed.
3. **The key is shown only once.** Copy it right away. It starts with `sk-proj-`.
4. Never paste the key into chats, commits or files in the repository.

## 4. Export the key

Add it to the end of your shell's startup file (`~/.bashrc` on Linux, `~/.zshrc` on macOS):

```bash
export OPENAI_API_KEY=sk-proj-...
```

Open a new terminal or `source` that file. On Windows, run `setx OPENAI_API_KEY sk-proj-...` and open a new terminal.

## 5. Check it without spending credits

Check that the variable is set (without printing the key):

```bash
echo ${OPENAI_API_KEY:+ok}
```

Then, in the repository folder, look up the model. The lookup is free and transcribes nothing:

```bash
uv run python -c "import openai; print(openai.OpenAI().models.retrieve('gpt-transcribe').id)"
```

- If it prints `gpt-transcribe`, the key works and the account has access to the model.
- `AuthenticationError` means a wrong or revoked key.
- `NotFoundError` means the account has no access to the model.

Note: Claude Code may run commands in a shell that does not read `~/.bashrc`. In that case, load the key with `eval "$(grep '^export OPENAI_API_KEY=' ~/.bashrc)"` (or `~/.zshrc`), without printing its value.
