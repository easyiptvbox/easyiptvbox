# What's new

Changes and fixes per week, latest on top (last 10 weeks).

## Week of 21 December 2026

**New**
- **Channel banner when switching live channels**: zapping to a live channel now briefly shows the channel name and the current/next TV guide programmes for 3 seconds.
- **Volume bar**: changing the volume now shows a compact bar alongside the 0–10 number.
- **List scrollbar & item counts**: scrolling lists on the TV now show a slim scrollbar and your position (e.g. `12 / 140`), and poster grids show your item position alongside the page number.

**Improved**
- **Faster channel switching and lower playback latency**: switching between channels in the same mode now reuses the running player instead of restarting it, drops the extra 300 ms delay before launching, and reduces the audio buffer from 0.5 s to 0.2 s.
- **Faster live TV in the web app**: reduced ffmpeg stream probe settings and shortened HLS segments for quicker start.
- **Lower CPU use for animated themes**: Fireplace, Christmas, and Pink themes now cache the static menu layer so background animations do not redraw all menus and posters at 6 fps.
- **Faster & lighter TV guide updates**: the automatic TV guide downloads the source file once instead of twice, matches channels using an inverted token index, and streams the filtered guide with `iterparse`.
- **Safer caches & reliability**: atomic JSON writes for provider caches, URL-encoded stream credentials, thread-safe memoised caches, unique IPC `request_id`s in the player, bounded LRU image/item caches, a 1 GB cap on the movie prefix cache, proper ffmpeg cleanup on HLS restart, and VLC resume saving on uncached/episode streams.
- **Web app accessibility**: removed `maximum-scale=1, user-scalable=no` so pinch-to-zoom works on phones/tablets, and made the top tabs larger and easier to tap on narrow screens.

## Week of 14 December 2026

**New**
- **Pink theme**: Settings > Appearance > Theme now has **Pink**: light pink colours with dark text, so it is easy to read. Glitter, stars, hearts, ribbon bows and lipsticks float slowly by behind the TV menus (and a bit of glitter over the web app). The setting is per profile, like the other themes.
- **Provider status** (Settings > IPTV provider): a coloured dot shows if the provider works (green = working, orange = expires within 14 days or the lists are old, red = expired, blocked or not reachable), together with the **expiry date**, the days left, and how long ago the channel, movie and series lists were updated. **Check now** asks the provider right away.

**Fixed**
- **Series in the web app** (issue #33): tapping a series now opens its own page with the picture, description and the episode list, and a small back arrow to return to all series. Before, the episode list appeared far down the page and was easy to miss.
- **Back to the search results** (issue #32): after opening a channel, programme, movie or series from the search on the TV, Back now returns to the search results (with your text and the selected row) instead of the list.
- **Provider lists refresh on time**: the lists were refreshed a full interval after the program last started, so every restart or update pushed the refresh back (the lists could be older than the setting says). They are now refreshed when they are older than the setting, also right after a restart.
- **Help icons**: the Settings cards Profile, Movie folders, Live thumbnails, Manage profiles and Software updates now have a ? icon too, and there is a new help section about software updates. The help for the IPTV provider explains the status dot.
- **Open/close arrow on the left**: the small arrow on the Settings and Play cards is now on the left of the title, so it is no longer easy to hit the ? help icon by mistake when you open or close a card.
- **Time line in the movie menu**: the green bar, the marker and the play symbol were drawn too far to the right. They now sit where they should: the play symbol on the left, and the green bar and marker at the current position.
- **Finding provider categories**: searching for a live category in Settings now matches every word separately and ignores the provider's decorations, so "uk sport" finds "|UK| ✪ SPORTS" (before, the words had to follow each other exactly).
- **Jumping to a time in a movie**: a jump on the time line sometimes froze the picture for half a minute or more, because the provider answered slowly, and it looked as if OK did nothing. The TV now shows "Jumping to 1:23:45 … please wait" until the jump is done, and movies give up on a silent connection after 10 seconds (before 30) and ask again, so a stuck jump recovers much faster.
- **TV crash**: fixed a rare crash of the TV program (it restarted by itself) when the power menu was shown after the Remote or Help page.
- **Plain screensaver**: the animated screensavers (fireplace, Christmas tree, Pink bow) are gone. The screensaver is now a plain black screen with a small clock that moves a little every minute, for every theme. It uses almost no power, so the box stays cooler. The themes keep their own look on the TV menus.

## Week of 7 December 2026

**New**
- **Search on the TV** (issue #29 and #30): a **Search** row in the left menu (above the QR code), and the Menu button on the Live, Movies and Series pages, open a search with an on-screen keyboard (with æ ø å). It finds your live channels, **programmes in the TV guide** (on now and later, with time and channel), and your movies and series, and shows the results while you type. OK opens a result; for a channel or a programme it starts the channel.
- **Add a channel to a category** (issue #30): on a channel or programme in the search results, press Menu and pick a category, or make a new one by typing its name. If the category already exists the channel is added to it (also provider categories), otherwise it is created, and it shows on the Live page.
- **Filter the lists** (issue #29): the Live, Movies and Series pages have a Filter bar on top. Press UP from the first row, then OK to type; only matching categories, movies or series are shown. Back clears the filter.
- **Volume number** (issue #31): pressing VOL + or VOL - now shows the volume as a number from 0 to 10 (or "Mute"), also on top of the picture while something plays. Each press changes the volume by one step (before, by half a step).
- **Time line in the movie menu** (issue #24): when you press OK on a movie or episode, a time line now shows at the bottom of the screen: a play symbol, the time now, a bar and the end time. Press Down past Stop to move onto the bar, then Left / Right to go back or forward (about 2% of the film per press) and OK to jump there. This replaces the "Jump to time" entry.

**Fixed**
- **Help icon on the cards** (issue #28): in the web app, the "?" now sits at the far right of the card title line, and only the "?" opens the help. A tap on the title itself opens or closes the card, so help is no longer opened by accident.
- **Faster series search over a slow connection** (issue #27): the web app now sends its pages and search results compressed (the page is about 4 times smaller and a series search result about 6 times), the series list stays ready in memory so a search takes a fraction of a second, and an old search is cancelled when you start a new one. If the box does not answer, the search says so after a few seconds and gives up after a minute instead of waiting forever.
- **Episode progress** (issue #26): in the web app, the Episode list now shows a ✓ in front of watched episodes and ▶ with a percentage (for example ▶ 30%) for episodes you have started; they are green where the browser allows it. On the TV, an episode you have started has the first part of its title in green, as much as you have watched (30% watched: the first 30% of the letters). Watched episodes are green as before.

## Week of 30 November 2026

**Fixed**
- **Empty movie categories**: when the provider answered with an empty list (for example while its only connection was busy), the box saved that empty list for a day, so Movies > Browse all movie categories was empty. An empty answer is no longer saved, and an empty saved list is ignored and loaded again.

## Week of 9 November 2026

**New**
- **File details on the movie fact sheet** (issue #23): at the bottom of the card the TV and the web app now show the picture quality (4K, 1080p, 720p or SD with the codec), the audio languages and the subtitle languages in the file. Only languages you have chosen before are listed (most recent first); if none match, what the file has is shown with a note, and "Subtitles: none in the file" when there are none. The card opens at once and the details appear when the box has read the file (usually under a second, a few seconds for old AVI files). They are only read when nothing is playing, and remembered afterwards.
- **"Are you still there?" during live TV** (issue #22): after 2 hours of live TV without a button press the TV asks the question over the picture; press any button to keep watching, otherwise the channel closes after two minutes and the TV goes back to the channel list. On by default; choose 1 to 6 hours or Never under Settings > Playback. Not used for movies or in simple mode.
- **Recommended remote** (issue #21): the G10S USB remote is now the recommended remote in the README and the help; the Argon IR remote is listed as supported.
- **Christmas theme and screensaver** (issue #18): a green and red theme with a faint snowfall on the TV menus (off while playing). The Christmas screensaver shows a lit tree with twinkling lights and falling snow. The theme only exists from 1 December to 6 January and is **selected automatically on 1 December** (for every profile). If you pick another theme, it is not selected again until the next 1 December. When the season ends, profiles still on Christmas go back to the theme they had before.
- **Fireplace theme and screensaver** (issue #18, first theme): Settings > Appearance > Theme now has **Fireplace**: warm dark colours with amber highlights on the web app and the TV, and a faint, slowly flickering glow along the bottom of the TV menus (off while something plays). New **Screensaver** setting (off by default; 5 to 60 minutes without a button on a menu): with Fireplace it shows a calm fireplace with a small moving clock, with Dark and Light a dark screen with a moving clock. It never starts while playing, and any button ends it.
- **Continue from where you stopped, everywhere** (issue #17): a movie or episode opened in the web app now offers "Continue from 52:10" (and "Play from the start"), also when you stopped it on the TV. The web player saves its position, so the TV continues from it. "Open in VLC" on a computer starts at the saved place, and what VLC played is saved as an approximate position (VLC for iPhone cannot be told where to start).
- **Series fact sheet** (follow-up to issue #14): OK on a series (TV), or a tap on it in the Play tab, shows its description, year, genre, rating, creator and cast first; OK on the TV continues to the seasons.
- **Movie fact sheet** (issue #14): OK on a movie (TV) or a tap on it (Play tab in the web app) first opens a page with the poster, year, length, genre, rating, description, director and cast, with a Play button. The details come from the provider (TMDB data); when the provider has no description, a short summary from Wikipedia is used. Details are remembered, so each movie is looked up only once.
- **Update check** (issue #15): Settings > Software updates now has "Check for updates". It stays on the same place and says "No updates available. You are on the latest version." or lists what is new with an "Install update" button; after installing it shows the result.
- **Provider list refresh** (issue #16): the setting moved from the TV guide card to the IPTV provider card, can not be lower than 8 hours any more, and the refresh now waits until nothing is playing on the TV or streamed to a phone. The TV guide itself (and extra guide addresses) always refresh every 24 hours.
- **Simple mode with movies and series** (issue #9): the simple-mode list can now also hold saved movies and whole seasons of series. They continue where you stopped, with no question and no pause, and only the title is shown for a moment. When a movie or episode ends, the next item in the list starts by itself (after the last one the list starts over). The buttons work as for live channels, and all seasons of a series count as one item: the buttons jump to the next channel / movie / series, and the episodes (and the next season, after the last episode) play one after another by themselves.
- **Movie folders**: Settings > Movie folders > Browse all movie categories adds a whole provider movie category to Movies as a folder (issue #13). On the TV the folders come first, shown as a collage of their first posters with the number of movies; OK opens the folder and shows all the movies in that category. The first 150 posters of every folder are downloaded in the background (low priority, and from a smaller picture size), the pictures you scroll to are fetched first.
- **TV guide while paused** (issue #11): on a live channel, OK now pauses and shows the guide for the next hours (the programme on now in green); OK again resumes.

**Fixed**
- **Movie folders in the web app** (issue #19): the Play tab now shows your movie folders too, first in the Movies list like on the TV. Open a folder to see its movies in pages of 60 ("Show more"), search inside it, and open a movie's fact sheet to play it. "Back" returns to the folder with your search kept.
- Volume and mute are now remembered when you switch channel or start a movie, until the box restarts. Before, every new stream started at full volume (issue #12).
- The movie / episode menu (Resume, Audio track, Subtitles, Jump to time, Stop) is now kept on screen reliably: it is re-sent a few times right after OK and refreshed while it is open, and a failed command to the player is retried instead of lost (issue #10).

## Week of 26 October 2026

**New**
- Newly added movies and series (in the web app, or found by a saved search) now go to the top of their list, and a movie or an episode you start watching moves to the top too (issue #8).
- **Simple mode** (Settings > Simple mode): for someone who just wants to watch TV. The box boots straight onto a channel you picked (from several categories, in your order) and every remote button except volume and mute switches channel: Left goes to the previous one, all others to the next. Your changes only take effect after you press **Apply**, and turning it on shows a warning with how to switch it off again. It remembers the last channel, skips channels that don't work, and the power button still works.
- **TCP mode** for remote access (Settings > Remote access): a second way to reach the box from networks that block WireGuard. It uses VLESS + Reality (sing-box) on a TCP port you choose (default 8443), works with the sing-box, Hiddify and v2rayNG apps, only reaches the box, and is off until you turn it on.
- **Profiles**: several people can have their own Movies, Live and Series categories, theme, text size, watch history and live pictures. Settings > Profile switches the profile in the web app (the Default profile is always shown and the TV starts on it), and Settings > Manage profiles adds, renames, protects with an optional 4-6 digit PIN, gives a picture to, or deletes profiles; a new profile can start empty or as a copy. On the TV the profiles are listed above the QR code. Provider login, TV guide, audio sync, remotes and Wi-Fi stay shared.
- Settings in the web app now **save by themselves**: the Save & Apply and Cancel buttons are gone. A small "Saved" note appears when a change is stored. If you change a setting while watching TV, the picture is not interrupted; the TV applies the change when you leave the stream.
- **Play on TV** button in the web app's Play tab (above "Open in VLC"): starts the chosen channel, movie or episode on the TV. Movies and episodes continue from where you stopped.
- The Play tab now shows channel pictures for live categories. Opening a category there also starts the picture scan on the box, as long as nothing is playing on the TV; pictures appear as they are made.
- **Light theme** for the web app and the TV: Settings > Appearance > Theme (Dark or Light). One setting for both, saved with the other settings.
- The web app's **Play** tab now shows pictures too, in the same order as the TV (Movies, Live, Series): live categories and channels are tiles with your uploaded picture or a colored square.
- New TV start page: a thin menu on the left (Movies, Live, Series, with the QR code at the bottom) is always shown. The box remembers the last section and starts there (Live the first time).
- **Live** now shows picture tiles for categories and channels. Upload your own pictures in Settings > Live thumbnails; without one a colored square is used.
- Movies and Series now show **posters** instead of text lists, on the TV (poster grid) and in the web app's Play tab (with a filter box). Posters come from your provider and are cached on the box; items without a picture show their title.
- Software updates: the box now updates itself from GitHub (optional weekly check), with an **Update now** button and a version display in Settings.
- Fresh-install script (`deploy/bootstrap.sh`) to set up a new Raspberry Pi with one command.
- **Play** tab: watch live TV, movies and series episodes from your phone or computer, with "Open in VLC" and download.
- Remote access: WireGuard VPN with DuckDNS, so you can use the web app away from home (Settings > Remote access, TV Menu > Remote access).
- Help and instructions page (`/help`), linked from each Settings section.
- Series: watched episodes (over 75%) and fully watched seasons are shown in green.
- Movies can be streamed to your phone/computer (Safari player, VLC, download).

**Changed**
- The TV power menu now starts with **Power off** (then Standby), so pressing Power twice (Power, then OK) turns the box off without looking at the screen (issue #7).
- The cards in the web app's Play tab (Movies, Live TV, Series) now start collapsed: tap a title to open or close it, or use Open all / Close all. Your choices are remembered in the browser, and starting something from a card opens that card (issue #6).
- Settings: the note "Provider, TV guide and audio sync are shared by all profiles." now sits in the Manage profiles card instead of under the profile selector (issue #5).
- TV menu: the profiles are no longer listed above the QR code. Only the current profile's picture and name is shown there; select it and press OK to open a list of profiles to switch between.
- The cards on the web app's Settings page are now **collapsed by default**: tap a title to open or close it, or use Open all / Close all. Your choices are remembered in the browser. The Profile selector always stays open. (Thanks for the suggestion, issue #2.)
- The box now checks how many simultaneous connections your provider allows (at start and with every provider refresh) and uses it for the picture scan: with 1 connection it scans one channel at a time, with more it scans several in parallel (always leaving one connection free for watching).
- The picture scan starts each grab a little faster (smaller stream probe).
- In the dark theme the TV's QR code is now dark too (light squares on a dark background).
- The picture-scan text now shows which page is being scanned ("Scanning pictures on page 2/21") instead of a channel count.
- The picture-scan progress ("Scanning pictures 34/208") is now a small text at the bottom left instead of next to the category name.
- Opening a live category now automatically refreshes only old or missing channel pictures.
- Cleaner TV pages: no selected-title line, no caption under the QR code and no hint text at the bottom; only a small "1/3" page number with an arrow in the bottom right corner when there is more than one page.
- The TV pages no longer show a "Live/Movies/Series" heading (the left menu already shows it).
- *Live thumbnails* upload card moved up in Settings (right below Live categories).
- Remote access no longer uses a PIN; each device's VPN key is the access control.
- The web app now detects the box's own IP address instead of assuming a fixed one.
- README points to the QR code on the TV start page for opening the web app.

**Fixed**
- Remote setup: a USB remote or air mouse (2.4 GHz dongle) works as a keyboard and needs no learning. The setup wizard only listened for infrared, so it stalled on the second button; it now notices a USB remote, stops, and says it needs no setup. The menu key of such remotes now opens the menu too (issue #1).
- The stretched-picture fix sometimes did not apply right after a movie started (the player read the video's shape too early and skipped it). It now waits for the shape, checks that the player accepted the settings, and retries.
- Simple mode (and any settings change): the TV became very slow and the screen seemed to restart when pressing OK. Every save in the web app started another heavy TV-guide matching job, and a dozen of them ran at once. The guide is now rebuilt by one job at a time, and only when the list of live channels actually changed. In simple mode the boot splash is no longer shown again when the list opens.
- Quick, overlapping saves in Settings could garble `config.yaml` (two saves wrote to the same temporary file at once). Saves are now serialised and use their own temporary files.
- Movies and episodes whose file is tagged 16:9 but whose picture is wider (for example 3840x1754) no longer look stretched vertically: the player shows them at their real shape, with black bars above and below.
- Movies and episodes with a padded bottom edge no longer show a thin green line: the player trims up to 15 extra rows (to a multiple of 16) automatically, and keeps hardware decoding.
- The "Download the config / sing-box profile" buttons did nothing on many phones. They now make a real file, and there are new **Share / open in the app** and **Copy the text** buttons as alternatives (the profile or config can be pasted into the app).
- TCP mode: the box is now reached at **http://192.0.2.1:8080** instead of 10.66.0.1. Apps like Hiddify keep private addresses (10.x) outside the tunnel ("bypass LAN"), so the page never opened. The tunnel status in Settings now also shows when the last page request came through. Updating restarts the service.
- TCP mode: apps that multiplex their connections (Hiddify) connected but got no data, because the box did not accept multiplexing. It does now; updating restarts the service with the new setting.
- TCP mode: the service crashed at start on the Pi (its security settings blocked a socket type sing-box needs), so connections timed out. Fixed; updating also repairs an already-enabled TCP mode automatically.
- The TV guide is shared by all profiles: the automatic guide is now built from the channels of every profile, so switching to an empty profile no longer leaves it without guide data.
- Saved searches ("add future results automatically") now show the selected profile's own list; after switching profiles the web app kept showing the previous profile's searches.
- Settings autosave could overwrite your categories with an empty list if the page was hidden before it finished loading. It now waits until the settings are loaded, the box refuses a save that would remove all categories, and the last 10 versions of the config are kept as dated backups.
- "Play on TV" no longer says "Another device is streaming" because of the web page's own preview: it now stops the preview first and takes over.
- The picture scan no longer retries channels that gave no picture within the last hour, and an interrupted scan continues where it stopped.
- A live stream that fails to start or stops (black screen) is now retried automatically up to three times, then the box returns to the channel list with a message.
- After watching a live channel, going back to the picture grid continues the picture scan where it stopped.
- Starting a channel now stops the picture scan immediately, including a grab already in progress, so it no longer takes the provider's only connection.
- Desktop "Open in VLC" now downloads an `.m3u` file (the `vlc://` link only works on iOS).
- VLC/download links work over the VPN (signed token, since VLC has no browser cookie).
- Neater download-started message on the player page.

## Week of 19 October 2026

**New**
- First release of EasyIPTVBox: full-screen IPTV player for Raspberry Pi 5 with Argon IR remote and web remote.
- Boot and shutdown splash screen (Plymouth theme).
