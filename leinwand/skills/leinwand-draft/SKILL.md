---
name: leinwand-draft
description: Write a mail together with the user by voice, with the draft on the Leinwand, the page on all their screens. Use when the user says "write a mail to …", "answer her that …", "show me the draft", and while a draft is up "change point three", "make it shorter", "friendlier", "eleven, not ten", "take out the last sentence", "send it", "forget it". Shows numbered paragraphs and highlights what changed since the last time. It never sends by itself.
---

# A mail, drafted by voice

The user speaks and reads along on a screen across the room. You keep the draft in a text file, `leinwand draft` shows it
with numbered paragraphs and highlights the words that changed since they last saw it.

1. Write the file, then show it. One line per paragraph, an empty line between them:

   ```
   To: Robin Example <robin@example.com>
   Subject: Saturday
   Attachment: plan.pdf

   Hello Robin,

   Saturday at ten works for me.
   ```

   ```bash
   leinwand draft mail.txt      # --for 0 keeps it until closed, default 30 minutes
   ```

   `Cc:` and more `Attachment:` lines are possible. Use a new file for every mail and keep it until the mail is sent.
2. Say one short sentence: “The draft is up.” or “Changed, number two.” Do not read the mail out.
3. “Point three”, “number three” and “the third paragraph” mean the number on the screen. Change only what was asked for,
   in the same file, and run the same command again. “What was it before?” – put the old wording back.
4. “Forget it”: `leinwand close`, and nothing is sent.

## Heard, not typed

- The words come from speech recognition. Names, times, amounts and above all addresses are easily misheard. Take an
  address from the mail being answered or the contacts. If they dictate one, ask them to check it on the screen. Never
  make one up: without an address leave only the name in `To:`, and ask.
- Write what they mean, not the transcript: no “um”, no repetitions, in the language and tone of the conversation with
  that person. “New paragraph”, “comma” and “scratch that” are instructions.
- If a correction can be understood in two ways, do the likelier one. It is highlighted, so they will see it.

## Sending

`leinwand draft` only displays. Send with the user's mail tool, and only after they clearly said so for the version on the
screen: “send it”, “yes, send”. “Good”, “okay” or “better” can mean anything. Ask then: “Shall I send it to Robin?” Ask
too when you are not sure you heard it right. If anything changed after their yes, show it and ask again.

What you send is exactly the file: the same recipients, subject, text and attachments. Afterwards run `leinwand close` and
say in one sentence that it was sent, or that it failed. Without a mail tool, say that you cannot send it and where the
draft is.
