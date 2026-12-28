# After You Log Off

**Santa's apps throw a party and gossip about him behind a door. Open it and they freeze.**

Built for [Fly.io Hack-mas 2026](https://fly.io/hackmas). [Listen at the door](https://party-notion-caoq5.sprites.app), with the sound on.

If the live party is asleep for good, there is a [saved copy](https://jinishgupta.github.io/after-you-log-off/) with the same voices and pre-written answers.

## What it does

GitHub, Notion and Google Calendar each send a guest to a party. Each guest can read only its own app, so they have to gossip to work out what you are really up to: the deadline in your calendar, the last commit in your repo, the plan you never opened again.

You listen at the keyhole and walk in. The music dies, everyone freezes, and their eyes follow you. Then a till receipt lists what slipped, and you can ask them about it out loud.

**Then make it about you.** Type a GitHub username and the same three apps gossip about that account's public commits: the 4 am ones, the "finally done" ones, the project nobody has touched since spring. Then walk in and ask them about it.

Santa's accounts are staged and his data is made up, but the party reads it from a real calendar, real repos and real Notion pages.

## How it works

| Sprite | Runs | May use |
|---|---|---|
| `party-github` | GitHub guest | GitHub connector |
| `party-calendar` | Calendar guest | Custom API connector: one calendar, read-only |
| `party-notion` | Notion guest and the host | Notion, Gemini and Deepgram connectors |

1. The host asks each guest for short fact cards over Fly's private network.
2. Plain code compares them and finds contradictions (`host/checks.py`). The AI never decides what is true.
3. A scene is written. Santa's opening scene is hand-written; when the gossip changes, Gemini writes a new one. Either way, a validator rejects any number, quotation or source that is not in the evidence (`host/writer.py`).
4. Ask them something and one guest answers from the evidence while another undercuts it. The same validator checks both lines, and the page sends your last three questions along so they can follow the conversation.
5. Gemini acts the lines, following a note on how to deliver each one. Deepgram is the backup voice and turns spoken questions into text.
6. Every night at 11:30 pm the host checks the apps again, and throws a new party only if there is new gossip.

## Three apps, three Sprites, no keys inside

Every key lives in a Fly connector, and each connector is limited to one Sprite by label. Service grants let only the host call the guests. This is what the GitHub guest gets when it tries anything else:

```
may use: ['github']
  blocked from deepgram    403 sprite is missing required labels: uses-notion
  blocked from gemini      403 sprite is missing required labels: uses-notion
  blocked from notion      403 sprite is missing required labels: uses-notion
  blocked from custom_api  403 sprite is missing required labels: uses-calendar
  asks calendar for facts: connection reset
  asks notion for facts:   connection reset
```

The public page serves Santa only. Your own party (`PARTY=me`) is a separate, private service behind Fly's sign-in. Each Sprite also has a monthly spend limit.

### When a visitor types a username

- The GitHub guest reads up to 8 of that account's newest public repos. Private repos and forks are dropped, even if the connector could read them, and messages holding addresses, links or long keys are blanked.
- The findings go to Gemini to write the scene, and Deepgram voices it. If Gemini is busy, code writes a plainer scene from the same facts.
- Nothing is written to disk. Each party sits in memory under an unguessable name and is deleted after 30 minutes.
- Only GitHub has evidence at these parties. Calendar and Notion just react.
- Times use the visitor's own time zone, so someone else's "4 am" may really be their afternoon.
- Limits: 6 parties and 8 questions a day per visitor, and 40 parties a day in total.

## Privacy

- Questions you ask are sent to Google's Gemini to be answered. Spoken ones go to Deepgram first, to be turned into text. Deepgram or Gemini voices the reply. We do not keep recordings or questions: only your open page remembers the last three, and it sends them along with the next one.
- If you type a GitHub username, facts from its public repos, such as repo names, commit messages and times, go to Gemini and Deepgram to write and voice the party. We delete it after 30 minutes.
- This project uses Gemini's free tier, where Google may use what is sent to improve its products.
- One cookie counts your questions and parties for a day. It holds a random number and nothing else.

## Run it on your computer

You need Python 3.10 or later and Node 20 or later. No accounts needed.

```
cd web && npm install && npm run build && cd ..
python host/run_party.py --facts fixtures/facts.json --offline
python host/server.py
```

Open http://localhost:8080. Until voices are recorded, the browser's own stand in. To record them, run `python tools/record_voices.py` with a free Gemini key. Add `?flat` to the address for the version without 3D.

## Put it on Sprites

1. Install [flyctl](https://fly.io/docs/flyctl/install/) 0.5.34 or later and run `fly auth login`.
2. Copy `who.example.json` to `who.json` and fill in your repos and pages.
3. In Fly's dashboard, add the connectors and limit each one to its label: `uses-github` for GitHub, `uses-calendar` for the calendar, and `uses-notion` for Notion, Gemini and Deepgram.
4. For the calendar, add a Custom API connector with the base address `https://calendar.google.com/calendar/ical/YOUR-CALENDAR-ID`, the token in the URL path with the template `/{token}`, and the `private-…` part of the calendar's secret iCal address as the token.
5. Run `.\deploy.ps1 -Org your-org`. Everything is private until you add `-Public`.

## Tests

```
python tests/test_checks.py
python tests/test_calendar.py
python tests/test_validator.py
python tests/test_privacy.py
python tests/test_visit.py
```

Built with Claude Code. The tune is Jingle Bells (1857, public domain). GitHub, Notion and Google Calendar are trademarks of their owners, who are not involved in this project.
