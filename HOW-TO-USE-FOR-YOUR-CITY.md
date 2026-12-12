# How to make this page for your own city

This page lists clubs and upcoming events for one city and updates itself every night.
You can make your own copy for any city in about 15 minutes, free, with a GitHub account.
No coding is needed: every change is an edit to a plain text file on github.com.

## 1. Make your copy

1. Sign in to GitHub and open this repository.
2. Select **Fork** (top right), then **Create fork**.
3. In your fork, open the **Actions** tab and select the green button to enable workflows.
4. Open **Settings → Pages**. Under **Build and deployment**, set **Source** to **GitHub Actions**.
5. Your fork must be **public** for GitHub Pages and Actions to be free.

## 2. Set your city (one setting)

Open [`config/settings.yml`](config/settings.yml), select the pencil icon, and change:

```yaml
city: Calgary
timezone: America/Edmonton
```

`city` sets the page title, the starting city and the city for every source that doesn't name
its own. `timezone` is your city's time zone name, for example `America/Toronto` or `Europe/London`.
Select **Commit changes**. The page rebuilds in a few minutes at
`https://YOUR-GITHUB-NAME.github.io/clubs-and-events/`.

## 3. Replace the Calgary content

| What | File | What to do |
|---|---|---|
| Clubs | [`data/clubs.yml`](data/clubs.yml) | Delete the Calgary clubs and add your own. Each needs `id`, `city`, `activity`, `name`, `url` and `checked` (the date you checked it). |
| Hand-picked festivals | [`data/curated-events.yml`](data/curated-events.yml) | Delete the Calgary entries and add your city's big events. |
| Event calendars | [`config/sources.yml`](config/sources.yml) | Set the Calgary sources to `enabled: false` (or delete them) and add your city's calendars (step 4). |
| Interests | [`config/interests.yml`](config/interests.yml) | Set `mine: true` on what you want suggested, add keywords for new interests, and set which button (`group`) each sits under. A button with fewer than 5 events folds into a broader one automatically. |
| French text | [`config/i18n/fr.yml`](config/i18n/fr.yml) | The `clubs:` and `events:` parts translate the Calgary entries by `id`. Delete them and add your own, or delete the whole file if you want English only (the EN/FR toggle then disappears). |

If an edit has a mistake, the update stops, your live page stays as it was, and the **Actions** tab
shows the reason in plain words.

## 4. Add free event calendars

The most reliable events come straight from an organizer's own calendar. Look on your city's,
library's, university's, museums' and clubs' websites for any of these:

| You see | Add it as `type:` | Example `url:` |
|---|---|---|
| "Subscribe", "iCal", "Add to calendar" or a link ending in `.ics` | `ical` | `https://example.org/events.ics` |
| A WordPress site with an events calendar (try adding `/wp-json/tribe/events/v1/events` to the site address) | `events-calendar` | `https://example.org/wp-json/tribe/events/v1/events` |
| A university or college calendar run on LiveWhale (try `/live/ical/events`) | `ical` | `https://events.example.edu/live/ical/events` |
| An events page whose code contains `schema.org` Event data | `web-page` | `https://example.org/whats-on` |
| Your city's open data portal with an events dataset | copy how `calgary-open-data` is set up, or ask for help | |

Copy any source block in `sources.yml`, give it a new `id`, paste the address, set `enabled: true`
and commit. The **How events get here** section at the bottom of the page shows each calendar's
count and whether it responded last night.

Before adding a source, check its website's terms and its `robots.txt` (the site address plus
`/robots.txt`). The updater also checks `robots.txt` on every run and skips addresses that
disallow it. Google Calendar's public `.ics` addresses are blocked this way.

## 5. Official calendars vs AI-found events

Some people add an AI service such as Google Gemini to find more events. It can help with sites that
publish no calendar, but it is less reliable than an official calendar:

- **Official calendars** come straight from the organizer. Dates, times and cancellations match what
  they publish, and nothing is guessed.
- **AI output** is a summary written by a model. It can misread dates, merge two events, keep a
  cancelled event, or invent details. Always open the source link before you go.
- **Free AI tiers have data terms.** On Gemini's free tier, Google may use what you send and what it
  returns to improve its products, and people may review it
  ([Gemini API terms](https://ai.google.dev/gemini-api/terms)). Send only public information.
- **Search results have extra rules.** Gemini's "Grounding with Google Search" results may be shown
  only to the person who asked and may not be cached or republished, so they can't be used to fill a
  public page like this one.

Start with official calendars. Add AI help only for important sites that have no calendar at all.

### Optional: let Gemini read pages that have no calendar

Sources with `type: gemini-page` in [`config/sources.yml`](config/sources.yml) ask Google Gemini to read
one official events page (no Google Search) and list the dated events printed on it. They do nothing
until you add a key:

1. Go to [Google AI Studio](https://aistudio.google.com/), sign in, and select **Get API key → Create API key**.
   Leave billing off so the key stays on the free tier. You must be 18 or older.
2. In your repository: **Settings → Secrets and variables → Actions → New repository secret**.
   Name: `GEMINI_API_KEY`. Paste the key. Never put the key in a file or a message.
3. Open **Actions → Nightly update → Run workflow**, or wait for the night run.

Change each `url:` to an events page in your city, and check its `robots.txt` first. Only the page
address and the instructions are sent to Google. Events found this way show a **Found by AI** label,
link back to the page Gemini read, and can be hidden with **Filters → Hide events found by AI**.
If Gemini fails or the free limit is reached, the page keeps the last good copy.

## 6. Who pays for what

- **The nightly update uses no Claude and no AI.** It is a short script that runs on GitHub's servers
  under your own GitHub account. On a public repository the standard GitHub runners are free
  ([GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)).
  Each run takes under a minute.
- **Optional keys are yours.** If you add a Ticketmaster key, store it under **Settings → Secrets and
  variables → Actions**, never in a file.
- **Help from Claude uses your own plan.** If you ask Claude to find calendars for your city or
  change the page, that runs on your Claude plan, not the original owner's.
- GitHub pauses scheduled runs in public repositories after 60 days with no activity. If updates
  stop, open **Actions → Nightly update** and select **Enable workflow**.

## 7. Languages (EN/FR toggle)

The page has a small **EN | FR** toggle at the top. It starts in the language the visitor's phone or
browser is set to, and remembers the choice in that browser. You can also share a link that opens in
French by adding `?lang=fr` to the address.

**What gets translated**

| Part of the page | Translated? | Where the text lives |
|---|---|---|
| Buttons, filters, headings, details panel, calendar and email text, dates and times | Yes | `ui:` in [`config/i18n/fr.yml`](config/i18n/fr.yml) |
| Event categories and buttons | Yes, if the name is listed under `ui:` | same file |
| Clubs and hand-picked events | Yes, field by field, by `id` | `clubs:` and `events:` in the same file |
| Events read every night from public calendars | **No.** They stay in the organizer's language, and the page says so in French mode. Translating them would need a paid or AI service every night. | n/a |
| Calendar and organization names, the app name on the home screen | No | n/a |

Anything without a translation simply shows in English, so a half-finished file never breaks the page.

**Fix or improve the French:** open `config/i18n/fr.yml`, change the text on the right side, and commit.
Keep anything in `{curly brackets}` and any `id="..."` exactly as it is. The current French was written
by Claude (an AI) and has not been reviewed by a translator: have a French speaker check it.

**When you add a club or hand-picked event,** it shows in English in French mode until you add its
translation under `clubs:` or `events:` with the same `id`.

**Add another language** (for example Spanish):

1. Copy `config/i18n/fr.yml` to `config/i18n/es.yml` (the file name is the language code).
2. Change `name:` to `Español` and `locale:` to `es-CA` (or `es-MX`, and so on). Dates and times are
   then written the way that language writes them.
3. Replace the French on the right side with Spanish. Leave the English on the left side unchanged.
4. Commit. An **ES** button appears next to EN and FR on the next update.

Interests still match on English words in event titles, because the calendars are in English. To
match words in another language too, add them as extra `keywords` in `config/interests.yml`.

