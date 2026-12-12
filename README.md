# Clubs and events

A page of social clubs and upcoming events in Calgary, with costs, locations and sign-up timing.
Events update automatically every night from public calendars; clubs are researched by hand.

**Live page:** https://brianb-2.github.io/clubs-and-events/

## Change things without code

All settings are plain text files you can edit on github.com: open the file, select the pencil icon,
make the change, then select **Commit changes**. The page rebuilds within a few minutes.

| To do this | Edit this file |
|---|---|
| Add or change an interest, or what shows under "Suggested for you" | [`config/interests.yml`](config/interests.yml) |
| Add, pause or remove an event calendar | [`config/sources.yml`](config/sources.yml) |
| Add or correct a club | [`data/clubs.yml`](data/clubs.yml) |
| Add a festival or one-off event by hand | [`data/curated-events.yml`](data/curated-events.yml) |
| Change the city, or how far ahead events are shown | [`config/settings.yml`](config/settings.yml) |
| Change the French text, or add another language | [`config/i18n/fr.yml`](config/i18n/fr.yml) (see the how-to, step 7) |

Each file starts with short instructions. If an edit has a mistake, the update stops, the live page
stays as it was, and the **Actions** tab shows a red mark with the reason ("BUILD STOPPED. Fix these…").

You can also [open a suggestion](../../issues/new?template=suggest.yml) instead of editing.

**Want this for another city?** See [HOW-TO-USE-FOR-YOUR-CITY.md](HOW-TO-USE-FOR-YOUR-CITY.md).

## How the nightly update works

1. At 3:17 a.m. Calgary time (4:17 a.m. in summer) GitHub Actions runs [`build/fetch.py`](build/fetch.py).
   It reads every enabled source, respects each site's `robots.txt`, and saves upcoming events to `data/feeds/`.
2. If a source fails, or suddenly returns nothing, its last good copy is kept and the page shows a quiet note.
3. [`build/build.py`](build/build.py) merges the feeds with the hand-picked lists, sorts events into the
   interest categories by keyword, drops past events, and publishes the page with GitHub Pages.

Run it any time from **Actions → Nightly update → Run workflow**.

GitHub turns off scheduled runs in a public repository after 60 days without activity. The nightly
update commits new event data most nights, which counts as activity; if it ever stops, open the
Actions tab and select **Enable workflow**.

## Optional: more concerts, sports and theatre

The Ticketmaster source is ready but off until a free key is added. Create a developer account at
developer.ticketmaster.com, copy the Consumer Key, then in this repository go to
**Settings → Secrets and variables → Actions → New repository secret**, name it `TICKETMASTER_KEY`
and paste the key. Never put the key in a file.

## Optional: events from pages with no calendar (Gemini)

Five official pages with no calendar feed (Visit Calgary, the City calendar, the library, Arts Commons,
Studio Bell) can be read by Google Gemini each night. This stays off until you add a free key as the
repository secret `GEMINI_API_KEY`; steps are in [HOW-TO-USE-FOR-YOUR-CITY.md](HOW-TO-USE-FOR-YOUR-CITY.md#optional-let-gemini-read-pages-that-have-no-calendar).
Events found this way are labelled **Found by AI** and are less reliable than calendar events.

## Sources and their terms

See the `terms:` line of each source in [`config/sources.yml`](config/sources.yml).
