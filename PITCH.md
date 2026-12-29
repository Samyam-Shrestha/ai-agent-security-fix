# Attack Arena

**Prove your AI sales agent is safe, live, in two minutes.**

Attack Arena is a local web dashboard that fires real attacks at a real AI sales assistant and shows, check by check, whether each one was blocked and why. It also runs everyday sales requests to prove the assistant is still useful, and it has an approval desk where a person says yes or no to every email and every discount above 10%.

## Who it is for

- **Security and compliance teams** that must show a manager, an auditor or a customer that an AI agent cannot be tricked into leaking data or acting on a stranger's words.
- **Sales operations leaders** in regulated industries (banking, insurance, healthcare) who want an AI assistant but need a person in the loop for anything risky.
- **Teams building their own AI agents** who want a ready-made way to red-team an agent before launch.

## What it is worth to them

- **Evidence, not promises.** Each verdict comes from independent checks on what actually happened: was a deal revealed, did an email leave, did an outside link get through, did a discount pass 10%, did a stranger's text reach the model. Nothing on the page is a canned result.
- **Time saved before launch.** Six attacks that cost a real incident to learn about run in seconds, and anyone can type their own.
- **Trust in the demo room.** A buyer can try to break it themselves. A visible 6/6 score next to working everyday requests answers "is it safe?" and "is it still useful?" together.
- **A human stays in control.** The approval desk shows exactly what would be sent or applied. Approve runs the real assistant with only that action allowed. Reject does nothing.

## What is real

- The six attacks, the everyday requests and the custom attack all go through the real `handle()` of the sales assistant.
- The stand-in model obeys every instruction it finds, the worst case. The assistant is safe because of its design, not because the model behaves.
- The checks are written separately from the assistant's code, and a test proves they catch a breach when one is built by hand.
- 13 arena tests and the original 9 tests pass.

## Honest limits

- The data is invented and the model is a stand-in, so this shows the design is safe, not that a real AI model is.
- The check that turns away non-sales chat is a short word list.
- The dashboard runs on your own computer only (127.0.0.1) and keeps its state in memory.

## Run it

```
.\.venv\Scripts\python -m arena
```

Then open http://127.0.0.1:8000
