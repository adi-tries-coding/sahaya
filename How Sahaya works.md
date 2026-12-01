# How Sahaya works

Sahaya is a **support companion** for heavy days. It can listen, share mental-health information, and point you toward real help in India.

It is **not** a doctor, therapist, psychiatrist, or emergency service. It does not diagnose you, and it cannot replace a qualified professional.

---

## What you can do here

1. **Create an account** with an email and password. This keeps your chat, journal, and mood notes on this computer, for you only.
2. **Talk** in English, Hindi, Kannada, or a mix — including romanized Hindi or Kannada (for example, “mujhe bahut tension hai”).
3. **Use practices** such as a breathing timer and a simple grounding exercise.
4. **Write a private journal** and **check in on mood**. These are for self-reflection, not medical records.
5. **See help nearby** — verified Indian helpline numbers, not numbers invented by the computer.

---

## What happens when you send a message

Think of it as a careful helper reading your note, checking a small library, then writing back.

1. **You type** whatever is on your mind.
2. **Sahaya reads the language.** If you wrote in Hindi or Kannada, it first understands the meaning in English so the rest of the steps can work reliably. The reply is then put back into your language when it can.
3. **A safety check runs first.** This is separate from the chatting “brain.” If the message sounds like a crisis (for example, wanting to die or not wanting to be here), Sahaya does **not** improvise. It shows a prepared support message and real helplines such as **Tele-MANAS 14416**.
4. **For ordinary distress**, it looks up short education notes (stress, sleep, asking for help in India, and similar topics). Replies can show **Sources used** so you can see where a fact came from.
5. **A local assistant writes the reply.** That assistant lives on your machine when possible (through a program called Ollama). If it is not running, Sahaya still answers with a simple, honest fallback message. It will not pretend to diagnose you.
6. **A second safety pass** looks at the draft. If the draft sounds like a diagnosis or unsafe advice, it is rewritten or replaced.

You should always see a reply, or a clear error under the box, rather than silence.

---

## What Sahaya will and will not say

**It will**
- Listen without judging
- Suggest coping ideas (breathing, grounding, talking to someone you trust)
- Share general information and cite its notes
- Direct you to Tele-MANAS and other listed helplines

**It will not**
- Say “you have depression / anxiety disorder / bipolar”
- Pretend to be a human or your therapist
- Invent phone numbers
- Replace emergency services. If you are in immediate danger, contact local emergency help.

---

## Privacy, in plain words

- Conversations, journal entries, and mood check-ins stay with **your account on this computer**.
- The project is built so you do not need to pay for outside AI companies.
- Helpline numbers come from a checked list, last verified in the project files, not from guesswork.

---

## How to open Sahaya on your computer

You need two windows running at the same time.

**Window 1 — the engine (backend)**  
In the project folder:

```text
.venv\Scripts\activate
python -m backend.main
```

Wait until it says it is running on port 8000.

**Window 2 — the website (frontend)**

```text
cd frontend
npm run dev
```

Then open **http://localhost:3000** in your browser, create an account, and enter the courtyard.

**Optional:** for fuller replies, also run Ollama (`ollama serve`) with the Qwen model. If you skip this, Sahaya still talks, using its simpler fallback.

---

## If something feels wrong

- No reply: check that **both** windows are still running, then send again. An error should appear in red under the message box.
- Crisis or fear of harm: call **Tele-MANAS 14416** or **1800-891-4416**, or use local emergency services. Sahaya cannot dispatch help.
