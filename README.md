# How to run Sahaya

Sahaya is a support chatbot for heavy days. It is **not** a doctor.

If you are in crisis, call **Tele-MANAS 14416**.

Think of Sahaya as three pieces that must all be switched on:

1. **The brain** — Qwen, a talking model that lives on your computer (through a program called Ollama)
2. **The engine** — Python code that keeps accounts safe, checks for crisis language, and asks Qwen to reply
3. **The website** — the green pages you see in the browser

If the brain is off, the site still opens, but chat will not sound like a real conversation.

**Teacher demo on this laptop:** port 3000 is taken, so the site is **http://localhost:3001**. Steps: `docs/demo.md`. Paper numbers: `docs/paper.md`.

Do the steps **in order**. The first time takes a while. After that, only the short “every day” list at the bottom.

---

## Step 1 — Install the tools (once)

**Why:** Your computer needs three programs the way a kitchen needs a stove, a fridge, and plates. Without them, the commands later will say “not found”.

Install, then restart the PC if an installer asks you to.

| Install this | Why | Link |
| --- | --- | --- |
| **Python** | Runs the engine | https://www.python.org/downloads/ — tick **Add python.exe to PATH** |
| **Node.js** | Runs the website | https://nodejs.org/ (LTS is fine) |
| **Ollama** | Runs Qwen on this PC, for free, with no ChatGPT account | https://ollama.com/download |

Open **PowerShell** (search for it in Windows) and type these one by one. You should see version numbers, not errors.

```powershell
python --version
node --version
ollama --version
```

**Why we check:** If one of these fails, stop and finish that install. The later steps will not work until these three reply with a version.

---

## Step 2 — Go into the project folder

**Why:** Commands look for files *in the folder you are standing in*. If you are in the wrong folder, Python will say it cannot find the project.

```powershell
cd "C:\Users\Aditya\OneDrive\Desktop\chatbot 4th year"
```

Change the path if your folder is somewhere else.

---

## Step 3 — Make a private settings file

**Why:** Passwords and “which AI to use” should not be baked into the code. `.env` is a small private note the engine reads. `.env.example` is only a template. We copy it so you have your own file.

```powershell
copy .env.example .env
```

Open `.env` and set these lines (you can leave the rest):

```env
SECRET_KEY=type-a-long-mix-of-letters-and-numbers-here
LLM_PROVIDER=ollama
LLM_MODEL=qwen3:8b
LLM_FALLBACK_MODEL=qwen3:4b
OLLAMA_BASE_URL=http://127.0.0.1:11434
```

**Why `SECRET_KEY`:** It locks your login cookie. Do not leave the placeholder if other people use this PC.

**Why `LLM_MODEL=qwen3:8b`:** That is the name of the talking model. If the PC later runs out of memory, change it to `qwen3:4b` (a smaller Qwen).

Save the file.

---

## Step 4 — Create a Python “bubble” and install libraries (once)

**Why:** A **venv** (`.venv`) is a private bubble so Sahaya’s libraries do not mix with other Python projects on your PC.

```powershell
python -m venv .venv
```

**Why activate:** Activation means “use *this* bubble, not the system Python”.

```powershell
.venv\Scripts\activate
```

You should see `(.venv)` at the left of the prompt.

**Why pip install:** This downloads the engine’s tools (web server, database, safety code). It can take a few minutes the first time.

```powershell
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

Wait until it finishes with no red error at the end.

---

## Step 5 — Start the engine

**Why:** The website cannot think by itself. It sends your message to this engine. The engine must stay running, so **do not close this window**.

You should still see `(.venv)`. Then:

```powershell
python -m backend.main
```

Wait until it mentions **127.0.0.1:8000**. That means the engine is listening.

If you open a *new* PowerShell later, you must activate the bubble again before this command:

```powershell
cd "C:\Users\Aditya\OneDrive\Desktop\chatbot 4th year"
.venv\Scripts\activate
python -m backend.main
```

---

## Step 6 — Start the website (new window)

**Why:** Browsers cannot talk to Python directly in a friendly way. The website (Next.js) is the shop-front. It must run in a **second** window so the engine can keep running in the first.

Open a **new** PowerShell:

```powershell
cd "C:\Users\Aditya\OneDrive\Desktop\chatbot 4th year\frontend"
```

**First time only — why `npm install`:** This downloads the website’s libraries into `frontend\node_modules`.

```powershell
npm install
```

**Every time — why `npm run dev`:** This starts the local website.

```powershell
npm run dev
```

Wait until it says **Ready**. Leave the window open.

In Chrome or Edge go to:

**http://localhost:3000**

**Why localhost, not a random IP:** Sign-in saves a small cookie on that address. Mixing `localhost` and `127.0.0.1` can look like “sign in does not work”.

---

## Step 7 — Turn on Qwen (the actual chatbot)

**Why:** Steps 5 and 6 only start the shop and the cashier. Qwen is the person who talks. Ollama is the program that keeps Qwen on your machine so you do not pay OpenAI.

Open a **third** PowerShell.

### 7a. Start Ollama

```powershell
ollama serve
```

**Why:** This opens the door at port **11434** so the engine can ask Qwen questions.

If it says the address is already in use, Ollama is already on. That is OK. Continue.

Leave this window open if it stays in the foreground.

### 7b. Download Qwen (once)

**Why `pull`:** The model is a large file (billions of tiny numbers). It is not in the Sahaya folder. You download it once. After that it stays on the PC.

Bigger and better (if the PC can handle it):

```powershell
ollama pull qwen3:8b
```

Smaller and safer if the PC gets slow or the screen freezes:

```powershell
ollama pull qwen3:4b
```

If you use 4B, open `.env`, set `LLM_MODEL=qwen3:4b`, save, then in the **engine** window press Ctrl+C and start `python -m backend.main` again.

**Why restart the engine:** It reads `.env` at start. Changing the file while it is running does nothing.

### 7c. Check it worked

```powershell
ollama list
```

**Why:** You should see `qwen3:8b` or `qwen3:4b`. If the list is empty, the pull did not finish. Run pull again.

---

## Step 8 — Use Sahaya

1. Open **http://localhost:3000**
2. Click **Create account** (any email you will remember, password at least 8 characters)
3. You should reach the courtyard (chat)
4. Type something and press Send

**Why the first reply can take a minute:** Qwen is loading into memory, like opening a heavy app the first time. Later messages are faster.

**Why create account:** Chat, journal, and mood are saved under *your* login on this computer, not in the cloud.

If an old login fails, make a **new** account. An earlier sign-up may never have finished.

---

## Every day after this (short list)

You already installed everything. Now you only **start** the three pieces:

**Window A — brain**

```powershell
ollama serve
```

(Skip if Ollama is already running.)

**Window B — engine**

```powershell
cd "C:\Users\Aditya\OneDrive\Desktop\chatbot 4th year"
.venv\Scripts\activate
python -m backend.main
```

**Window C — website**

```powershell
cd "C:\Users\Aditya\OneDrive\Desktop\chatbot 4th year\frontend"
npm run dev
```

Then open http://localhost:3000 (this laptop: **http://localhost:3001**)

To stop a piece: click that window and press **Ctrl+C**.

---

## Where does the information come from?

You do **not** need a paid API for chat.

- **The words in the reply** come from **Qwen on your PC** (Ollama).
- **Background notes** (stress, sleep, asking for help) are files already in the project: `backend/data/kb`. Chat does not call the internet for these.
- **Helpline numbers** come from `config/crisis_resources.yaml`, not from Qwen guessing.
- **WHO / data.gov.in** are optional and only used if you later run a separate “ingestion” job. Normal chat does not need them.

---

## If it misbehaves

**Chat sounds like a fixed script, not a real talk**  
The brain is off. Do Step 7, then restart the engine (Window B).

**Page says the backend is not running**  
Window B is closed or was started from the wrong folder. Repeat Step 5.

**Sign in sends you back to login**  
Use http://localhost:3000 and create a new account. Restart Windows B and C.

**Computer runs out of memory**  
Use `qwen3:4b` as in Step 7b.

**“Port already in use”**  
That program is already running. Use the old window, or close it with Ctrl+C and start once.

---

## Safety

Sahaya will not invent helpline numbers. In a crisis: **14416** or **1800-891-4416**.

A gentler explanation of the product: [How Sahaya works.md](How%20Sahaya%20works.md)
