# Scam Message Checker

A free, local web app with two modes:

1. **Check a Message** - copy a suspicious SMS from your phone, paste it into the page, and get a cautious, explained assessment.
2. **Know About Cyber Scams** - short lessons, a practice quiz, and a guide for what to do if you may have been scammed.

It is built with plain HTML, CSS and JavaScript on the front, and Python with FastAPI on the back. There is **no database, no login, no paid service, no external AI, and no hosting**. It runs on your own Windows computer.

It does **not** read your SMS automatically. You copy and paste messages yourself.

---

## What you need

- Windows 10 or 11
- Python **3.11 or newer** (free, from python.org)
- Chrome on Windows (and Chrome on Android if you want to test on your phone)

---

## Part 1 - Run it on your Windows computer

Open **PowerShell** (press the Windows key, type `PowerShell`, press Enter). Copy each command, paste it, and press Enter.

### Step 0 - Unzip the project and open its folder

Right-click the zip file, choose **Extract All**, then go into the folder in PowerShell. Change the path to match where you extracted it:

```powershell
cd C:\Users\YourName\Downloads\scam-checker
dir
```

You should see `README.md`, `requirements.txt`, and folders named `app`, `static` and `tests`.

### Step 1 - Check your Python version

```powershell
py --version
```

You need `Python 3.11` or higher (for example `Python 3.12.4`). If you get an error or an older number, install the latest Python from <https://www.python.org/downloads/>. On the first installer screen, tick **"Add python.exe to PATH"**, install, then close and reopen PowerShell.

### Step 2 - Create a virtual environment

A virtual environment is a private folder for this project's Python packages, so they do not mix with anything else on your computer.

```powershell
py -m venv .venv
```

### Step 3 - Activate the environment

```powershell
.\.venv\Scripts\Activate.ps1
```

When it works, your prompt starts with `(.venv)`.

If PowerShell says *"running scripts is disabled on this system"*, run this once, answer `Y`, and repeat the activate command:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

You need to activate the environment again every time you open a new PowerShell window.

### Step 4 - Install the dependencies

This installs the app's packages plus the tools for running tests. It downloads from the Python package index and is free:

```powershell
python -m pip install -r requirements-dev.txt
```

(`requirements.txt` has only what the app itself needs: FastAPI and Uvicorn. `requirements-dev.txt` adds `pytest` and `httpx` for the tests.)

### Step 5 - Start the app

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Leave this window open. You should see a line like `Uvicorn running on http://127.0.0.1:8000`.

`127.0.0.1` means "this computer only". Nothing else on your network can reach the app this way.

### Step 6 - Open it in Chrome

Open Chrome on the same computer and go to:

**http://localhost:8000**

Try Check a Message, load one of the made-up examples, and press **Check message**.

### Step 7 - Stop the server

Click the PowerShell window and press **Ctrl + C**. To leave the virtual environment, type `deactivate`.

### Step 8 - Run the tests

In a second PowerShell window (or after stopping the server), from the project folder:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
```

A good result ends with a line like `45 passed`. If you see `skipped` or `failed`, read the message above it. "skipped" usually means the test tools were not installed (repeat Step 4).

You can also run them without pytest: `python -m unittest discover -s tests -t .`

---

## Part 2 - Test on an Android phone (same Wi-Fi)

You only need this if you want to try the app from your phone. The computer is still the "server": the phone just opens the page.

**Before you start, understand what this does.** Starting the app so a phone can reach it also lets **any device on that Wi-Fi network** open it if they know your address. The connection uses plain `http` (not encrypted). So: use a home network you trust, use the **made-up examples** rather than real private messages, and stop the server when you are done.

1. **Stop** the server if it is running (Ctrl + C).
2. **Start it listening on the network:**

   ```powershell
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

3. **Find your computer's local IP address.** In a second PowerShell window:

   ```powershell
   ipconfig
   ```

   Find the section **Wireless LAN adapter Wi-Fi** (or "Ethernet adapter" if you use a cable) and read the **IPv4 Address**, for example `192.168.1.23`. Ignore addresses that start with `169.254` and adapters named `vEthernet` or `WSL`.

4. **Connect the phone to the same Wi-Fi network** as the computer. A guest network, mobile data, or a VPN on either device can stop this from working.
5. **Open Chrome on the phone** and go to `http://<computer-local-ip>:8000`, for example:

   `http://192.168.1.23:8000`

6. **Keep the computer awake and the server running** for the whole test. If the computer sleeps or you close PowerShell, the phone page stops working.

### If Windows Firewall interferes

The first time you start with `--host 0.0.0.0`, Windows may show a *"Windows Defender Firewall has blocked some features"* window. Tick **Private networks only** and click **Allow access**. Do not tick Public networks.

If the phone still cannot connect:

- In Windows Settings > Network & internet > Wi-Fi > your network, make sure the profile is **Private**.
- Some routers block devices from talking to each other ("AP isolation" or "client isolation"). Try a different network.
- Or, open PowerShell **as Administrator** and add a temporary rule, then remove it afterwards:

  ```powershell
  New-NetFirewallRule -DisplayName "Scam Checker (temporary)" -Direction Inbound -Protocol TCP -LocalPort 8000 -Profile Private -Action Allow
  Remove-NetFirewallRule -DisplayName "Scam Checker (temporary)"
  ```

  (Run the second command when you have finished testing.)

When you are done, stop the server and, in future, go back to the `--host 127.0.0.1` command from Step 5.

Note: the **Developer Tools** page deliberately refuses requests from other devices, so it will show a message on the phone. That is expected.

---

## Hosting and deployment

You do **not** need hosting, a domain, a cloud account or a credit card. The app runs on your own computer and, with the Step 5 command, can only be reached from that computer. Nothing is published to the internet.

## The risk score is a rough estimate

The score from 0 to 100 adds up warning signs the rules found. It is **not** a probability and **not** a guarantee:

- 0-24: few warning signs found
- 25-54: some warning signs
- 55-100: several warning signs that often appear together in scams

A low score does not mean a message is safe. A high score does not prove it is a scam. The checker cannot verify who sent a message, never opens links, works mainly on English text, and can miss new scam styles. Genuine messages sometimes have warning signs too.

---

## How the project is organized

```
scam-checker/
  README.md
  requirements.txt          app packages (FastAPI, Uvicorn)
  requirements-dev.txt      adds pytest and httpx for tests
  app/
    main.py                 web server: connects addresses to code, adds security headers
    checker.py              the rule-based checker and input validation (no web code)
    content.py              loads the JSON content files
    data/
      lessons.json          the 7 lessons
      quiz.json             the quiz questions (made-up messages)
      examples.json         made-up examples for the Check page and Developer Tools
  static/                   everything the browser loads
    index.html check.html learn.html lesson.html quiz.html
    safety.html about.html privacy.html help.html dev-tools.html 404.html
    safety/                   one focused page for each Safety Guide situation
    css/styles.css
    js/common.js check.js learn.js lesson.js quiz.js dev-tools.js
  tests/
    test_checker.py         detection results and input validation
    test_api.py             the web API (needs requirements-dev.txt)
    test_site.py            navigation links, page basics, safe-JavaScript rules
```

### How a check works

1. `static/js/check.js` sends your text as JSON to `POST /api/check`.
2. `app/main.py` passes the raw request to `checker.parse_check_request()`, which rejects empty, malformed or too-long input with a clear error (and never repeats your text back in an error).
3. `checker.check_message()` looks for **signals** (patterns with points), adds bonus points when risky signals appear together, and picks a category: `likely_phishing`, `possible_spam` or `no_strong_warning_signs`.
4. The result goes back as JSON. The page builds the result with `textContent`, never `innerHTML`, so pasted text cannot run as code.

### Changing a rule

Open `app/checker.py` and find the `RULES` list. Each rule has an id, a label, a group, points, an explanation and a pattern. For example, to make urgency count for more, raise the `12` on the `urgency` rule. Then restart the server, open **Developer Tools**, and press **Run built-in examples** to see what changed. Run `python -m pytest` afterwards: if a test fails, you changed a result the tests expect, and either the rule or the test needs updating.

### Adding a lesson or quiz question

Edit `app/data/lessons.json` or `app/data/quiz.json`, keeping the same structure, and restart the server. Use made-up messages only.

---

## Privacy: what the app does with your text

- The text goes from your browser to the app on your computer, is checked in memory, and the result is returned.
- It is **not** saved to a file or database, **not** logged, **not** counted, **not** put in a web address, and **not** sent to any outside service.
- There are no analytics, cookies, external fonts or remote files. The server sets a Content-Security-Policy that blocks loading anything from other sites.
- The server's normal log lists requests such as `POST /api/check 200`, never the message.
- Limits: the text stays in the browser box until you clear it or leave the page; phone testing is over unencrypted HTTP on your Wi-Fi; browser extensions can read pages.

## Troubleshooting

- **`py` is not recognized:** reinstall Python and tick "Add python.exe to PATH", or try `python` instead of `py`.
- **Port already in use:** use a different port, for example `--port 8001`, and open `http://localhost:8001`.
- **Page shows "Could not reach the checker":** the server stopped. Start it again.
- **Phone cannot connect:** see "If Windows Firewall interferes" above, and confirm you used `--host 0.0.0.0` and the right IP.
- **Developer Tools says "only work on the computer that runs the server":** open `http://localhost:8000` on the computer itself, not the network address.

---

## Before any future public deployment

This version is built for local, personal use. Putting it on the public internet is a different job and needs at least:

- **HTTPS** everywhere (usually through a reverse proxy or hosting platform).
- **Rate limiting and abuse protection**, plus a limit on request sizes at the proxy.
- **Removing or protecting Developer Tools** with real authentication. Its local-only check relies on the connecting address, which is wrong behind a proxy.
- **A logging review:** access logs record visitor IP addresses. Confirm nothing records message text, including proxies, error trackers and monitoring tools.
- **A privacy policy and legal review** for your country, including how you describe results and limits.
- **Security headers and CORS reviewed** for the final domain, and dependencies kept up to date.
- **Testing with real-world messages** (carefully, with consent) and in more languages, because these rules are simple and English-focused.
- **Capacity and monitoring plans,** and a way for people to report wrong results.
- **Accessibility testing** with a screen reader and on more devices.
- **Reporting information** in the Safety Guide re-checked for each country you support, since official services change.
