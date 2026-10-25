"""Change the AI API key from a terminal: exactly what the "API key" button of the app does.

    python set_api_key.py                     paste the key (hidden), it is tested, then saved
    python set_api_key.py xai-xxxxxxxx        the key as an argument
    python set_api_key.py --model grok-4.6    change only the model
    python set_api_key.py --show              what is configured now
    python set_api_key.py --remove            delete the key
    python set_api_key.py --local             no key: use the free model running on this computer (Ollama)
    python set_api_key.py --local --model qwen3-vl:4b-instruct   pick which local model
    python set_api_key.py --cloud             back to the saved API key
    python set_api_key.py --script            no AI at all: rules write the CVs and letters (instant, offline)

Options: --no-test (save without checking the key online), --yes (never ask a question).
Double-click set_api_key.bat to do the same without typing a command.

It uses the app's own code (backend/settings.py, backend/grok.py): the same provider detection
(xai- = Grok from x.ai, gsk_ = Groq from groq.com), the same key test (it lists the models your key
can use), the same .env file. The running Resumo server reads .env on every call, so the new key is
used at once: no restart needed.

Exit codes: 0 saved / shown, 1 cancelled or bad input, 2 the provider refused the key or the local
model is not reachable (nothing saved).
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import re
import sys

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from backend import grok, settings  # noqa: E402  (the app's own code)


def masked(key: str) -> str:
    return settings.masked(key) or "none"


def interactive(a) -> bool:
    return not a.yes and sys.stdin.isatty()


def show() -> None:
    key = settings.read_env().get("XAI_API_KEY", "")
    if grok.is_script():
        print("  Mode     : script, no AI model (rules write the CVs and letters, nothing leaves this computer)")
        print(f"  Saved key: {masked(key)} (not used while the script mode is on, --cloud to use it)")
    elif grok.is_local():
        print(f"  Mode     : local model, no key needed ({grok.PROVIDERS['ollama']['name']})")
        print(f"  Model    : {grok.model()}")
        print(f"  Saved key: {masked(key)} (not used while the local mode is on, --cloud to use it)")
    elif key:
        p = grok.provider(key)
        print("  Mode     : cloud API key")
        print(f"  Provider : {p['name']}")
        print(f"  Key      : {masked(key)}")
        print(f"  Model    : {grok.model(key)}")
    else:
        print("  No key in .env yet (or use --script for the rules, or --local for the free local model).")
    print(f"  File     : {settings.ENV_FILE}")


def warn_environment() -> None:
    if os.environ.get("XAI_API_KEY"):
        print("\n  Note: XAI_API_KEY is also set as an environment variable on this computer. Programs started\n"
              "  from that environment use it instead of .env. Remove that variable to rely on .env only.")


def choose_model(a, models: list[str], default: str, fallback: str, what: str = "to this key") -> str:
    """default: the saved model; fallback: the provider's default. Asks when interactive."""
    if models and default not in models:
        default = fallback if fallback in models else models[0]
    if not models or not interactive(a):
        return default
    shown = models[:15]
    print(f"\n  Models available {what}:")
    for i, m in enumerate(shown, 1):
        print(f"    {i:>2}. {m}{'   (default)' if m == default else ''}")
    if len(models) > len(shown):
        print(f"    … and {len(models) - len(shown)} more (type the name)")
    while True:
        answer = input(f"  Model number or name [Enter = {default}]: ").strip()
        if not answer:
            return default
        if answer.isdigit() and 1 <= int(answer) <= len(shown):
            return shown[int(answer) - 1]
        if answer in models:
            return answer
        print("  Not in the list, try again.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Change the AI used by Resumo: a Grok / Groq API key, the local model, "
                                             "or the script mode with no AI (same as the API key button).")
    ap.add_argument("key", nargs="?", help="the API key (xai-… or gsk_…); asked for if omitted")
    ap.add_argument("--model", help="model to use (default: keep the current one, or the provider's default)")
    ap.add_argument("--show", action="store_true", help="show the current settings and stop")
    ap.add_argument("--remove", action="store_true", help="delete the key from .env")
    ap.add_argument("--local", action="store_true", help="no key: use the model running on this computer (Ollama)")
    ap.add_argument("--cloud", action="store_true", help="use the saved API key again (leave the local or script mode)")
    ap.add_argument("--script", action="store_true", help="no AI model at all: rules write the documents (instant, offline)")
    ap.add_argument("--no-test", action="store_true", help="save without testing the key online")
    ap.add_argument("--yes", "-y", action="store_true", help="never ask a question")
    a = ap.parse_args(argv)

    print("Resumo · API key\n")
    if a.show:
        show()
        warn_environment()
        return 0

    if a.remove:
        if interactive(a) and input("  Remove the key from .env? [y/N] ").strip().lower() not in ("y", "yes", "o", "oui"):
            print("  Cancelled.")
            return 1
        settings.save(XAI_API_KEY="")
        if grok.is_local() or grok.is_script():
            print(f"  Key removed from .env. The app keeps using the {'local model' if grok.is_local() else 'script mode'}.")
        else:
            print("  Key removed from .env. The app stops calling the AI until a new key is added (or --local).")
        return 0

    if a.local:
        return use_local(a)

    if a.script:
        settings.save(AI_PROVIDER="script")
        print("  Script mode: no AI model and no key. The CVs, letters and feedback are made by rules from your")
        print("  own profile, in about a second, and nothing leaves this computer. The texts are more template-like")
        print("  than an AI's: they never reword your bullets. Switch back any time with --cloud or --local.")
        return 0

    if a.cloud and not a.key:
        key = settings.read_env().get("XAI_API_KEY", "")
        if key:
            settings.save(AI_PROVIDER="cloud")
            print(f"  Back to the API key: {grok.provider(key)['name']} · {grok.model(key)} · {masked(key)}")
            return 0
        print("  No key saved yet: paste one to use the cloud mode.")

    if a.model and not a.key and grok.is_local():  # change only the local model
        return use_local(a)

    if a.model and not a.key:  # change only the model
        key = settings.read_env().get("XAI_API_KEY", "")
        model = a.model.strip()
        if key and not a.no_test:
            try:
                models = asyncio.run(grok.list_models(key))
            except grok.GrokError as exc:
                print(f"  Could not check the model list ({exc}). Saving it anyway.")
                models = []
            if models and model not in models:
                print(f"  '{model}' is not available to this key. Available: {', '.join(models[:10])}")
                return 1
        settings.save(GROK_MODEL=model)
        print(f"  Model set to {model}. The running server uses it at once.")
        return 0

    print("  Current:")
    show()
    key = a.key
    if not key:
        if not interactive(a):
            print("\n  Give the key as an argument (or run without --yes to paste it).")
            return 1
        print("\n  Paste your key: Grok keys (console.x.ai) start with xai-, Groq keys (console.groq.com) with gsk_.")
        key = getpass.getpass("  API key (hidden while you paste): ")
    key = re.sub(r"\s+", "", key or "")
    if not key:
        print("  No key given: nothing changed.")
        return 1

    p = grok.provider(key)
    print(f"\n  Detected: {p['name']} key ({masked(key)})")
    if not key.startswith(("xai-", "gsk_")):
        print("  Warning: Grok keys start with xai- and Groq keys with gsk_. This one starts with neither.")

    models: list[str] = []
    if not a.no_test:
        print(f"  Testing it with {p['name']}…")
        try:
            models = asyncio.run(grok.list_models(key))
        except grok.GrokError as exc:
            print(f"  ✗ {exc}")
            print("  Nothing was saved. Check the key (or use --no-test to save it anyway).")
            return 2
        print(f"  ✓ {p['name']} accepted the key: {len(models)} model{'s' * (len(models) != 1)} available.")

    model = (a.model or "").strip() or choose_model(a, models, grok.model(key), p["default_model"])
    settings.save(XAI_API_KEY=key, GROK_MODEL=model, AI_PROVIDER="cloud")
    print(f"\n  Saved to {settings.ENV_FILE}")
    print(f"  {p['name']} · {model} · {masked(key)}")
    print("  The running Resumo server uses it at once: no restart needed.")
    warn_environment()
    return 0


def use_local(a) -> int:
    """AI_PROVIDER=local: no key, the app calls the model that Ollama runs on this computer."""
    local = grok.PROVIDERS["ollama"]
    models: list[str] = []
    if not a.no_test:
        print(f"  Checking {local['name']} on this computer…")
        try:
            models = asyncio.run(grok.local_models())
        except grok.GrokError as exc:
            print(f"  ✗ {exc}")
            print("  Nothing was saved.")
            return 2
        print(f"  ✓ Ollama runs: {len(models)} model{'s' * (len(models) != 1)} installed.")
    wanted = (a.model or "").strip()
    if wanted and models and wanted not in models:
        print(f"  '{wanted}' is not installed. Installed: {', '.join(models)}  (or run: ollama pull {wanted})")
        return 1
    saved = settings.read_env().get("LOCAL_MODEL") or local["default_model"]
    model = wanted or choose_model(a, models, saved, local["default_model"], "on this computer")
    settings.save(AI_PROVIDER="local", LOCAL_MODEL=model)
    print(f"\n  Saved to {settings.ENV_FILE}")
    print(f"  Local model · {model} · no API key needed")
    print("  Slower than a cloud API (a few minutes per application) and the writing is a bit weaker,")
    print("  but free and nothing leaves this computer. Switch back any time with --cloud.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\n  Cancelled: nothing changed.")
        sys.exit(1)
