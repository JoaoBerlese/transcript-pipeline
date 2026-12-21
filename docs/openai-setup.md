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

Do this in your own terminal, not in a chat with an AI assistant, so the key does not end up in the conversation.

- **Linux and macOS:** add the line below to the end of your shell's startup file (`~/.bashrc` on Linux, `~/.zshrc` on macOS), then open a new terminal or `source` that file:

  ```bash
  export OPENAI_API_KEY=sk-proj-...
  ```

- **Windows:** in PowerShell, save the variable for your user, then open a new terminal (`setx` only reaches terminals opened afterwards):

  ```powershell
  setx OPENAI_API_KEY sk-proj-...
  ```

## 5. Check it without spending credits

Check that the variable is set, without printing the key:

```bash
echo ${OPENAI_API_KEY:+ok}                 # Linux and macOS
```

```powershell
if ($env:OPENAI_API_KEY) { 'ok' }          # Windows (PowerShell)
```

Then, in the repository folder, look up the model. The lookup is free and transcribes nothing. The command is the same on every system:

```bash
uv run python -c "import openai; print(openai.OpenAI().models.retrieve('gpt-transcribe').id)"
```

- If it prints `gpt-transcribe`, the key works and the account has access to the model.
- `AuthenticationError` means a wrong or revoked key.
- `NotFoundError` means the account has no access to the model.

**Note for Claude Code:** it may run commands in a shell that does not see the key. Load it there without printing its value:

- **Linux and macOS:** the shell may not read `~/.bashrc`. Use `eval "$(grep '^export OPENAI_API_KEY=' ~/.bashrc)"` (or `~/.zshrc`).
- **Windows:** the shell keeps the variables it had when Claude Code started, so a key saved with `setx` afterwards is missing. Restart Claude Code, or read it from the user's variables with `$env:OPENAI_API_KEY = [Environment]::GetEnvironmentVariable('OPENAI_API_KEY', 'User')`.
