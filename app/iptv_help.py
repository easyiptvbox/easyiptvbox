"""The EasyIPTVBox instructions & documentation page, served at /help.

Each section has an id that the Settings page headers link to
(e.g. /help#movies)."""

HELP_PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EasyIPTVBox - Instructions</title>
<style>
 :root{--bg:#12141c;--panel:#1e2130;--accent:#007acc;--accent2:#5ac878;--text:#e1e4eb;--dim:#8a90a0}
 body{margin:0;background:var(--bg);color:var(--text);
   font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;line-height:1.5}
 header{position:sticky;top:0;background:var(--panel);padding:.8rem 1rem;
   border-bottom:1px solid #2a2e40;z-index:2}
 header h1{margin:0;font-size:1.15rem}
 main{max-width:760px;margin:0 auto;padding:1rem}
 nav{background:var(--panel);border-radius:12px;padding:.8rem 1rem;margin-bottom:1rem}
 nav a{display:inline-block;margin:.15rem .7rem .15rem 0}
 section{background:var(--panel);border-radius:12px;padding:1rem 1.1rem;margin:0 0 1rem;
   scroll-margin-top:4rem}
 section:target{outline:2px solid var(--accent2)}
 h2{margin:0 0 .6rem;font-size:1.1rem}
 h3{margin:1rem 0 .3rem;font-size:.98rem}
 a{color:#5fb3ff}
 code,kbd{background:#2a2e40;border-radius:5px;padding:.05rem .35rem;font-size:.9em}
 table{border-collapse:collapse;width:100%;font-size:.92rem}
 td,th{border-bottom:1px solid #2a2e40;padding:.35rem .4rem;text-align:left;vertical-align:top}
 .tip{color:var(--dim);font-size:.9rem}
 .warn{border-left:3px solid #e8a33a;padding-left:.7rem;color:#e7d3b0}
</style></head><body>
<header><h1>EasyIPTVBox &ndash; Instructions</h1></header>
<main>
<nav>
 <a href="#remote">The remote</a>
 <a href="#tv">Using the TV</a>
 <a href="#search">Search and filter</a>
 <a href="#play">Play tab</a>
 <a href="#movies">Movies</a>
 <a href="#series">TV series</a>
 <a href="#live">Live categories</a>
 <a href="#epg">TV guide</a>
 <a href="#simple">Simple mode</a>
 <a href="#tcpmode">TCP mode</a>
 <a href="#profiles">Profiles</a>
 <a href="#appearance">Appearance</a>
 <a href="#playback">Playback</a>
 <a href="#remotes">Remotes</a>
 <a href="#wifi">Wi-Fi</a>
 <a href="#vpn">Remote access</a>
 <a href="#provider">IPTV provider</a>
 <a href="#updates">Software updates</a>
 <a href="#trouble">Troubleshooting</a>
</nav>

<section id="remote"><h2>The remote</h2>
<p>The recommended remote is the <b>G10S</b> USB remote: plug its dongle into the box and it works like a keyboard. The <b>Argon IR remote</b> and
other infrared remotes are supported too (see <a href="#remotes">Remotes</a>).</p>
<table>
<tr><th>Button</th><th>What it does</th></tr>
<tr><td>Arrows</td><td>Move around. Hold an arrow to scroll quickly (about 3 steps a second).</td></tr>
<tr><td>OK</td><td>Open / play. While watching live TV: pause and resume. While watching a movie or episode: open the movie menu.</td></tr>
<tr><td>BACK</td><td>Go back one step.</td></tr>
<tr><td>HOME</td><td>Back to the start page (focus on the left menu).</td></tr>
<tr><td>MENU</td><td>In the left menu: open the power/settings menu. In a live channel grid: refresh the channel pictures.</td></tr>
<tr><td>VOL + / &minus;</td><td>Volume (the number 0 to 10 is shown).</td></tr>
<tr><td>POWER</td><td>Switches the box off and on (handled by the Argon case).</td></tr>
</table>
<p class="tip">While the left menu (Movies / Live / Series) is selected, MENU, BACK or HOME open the menu: <b>Power off</b> (first, so
Power then OK turns the box off even without looking at the screen), Standby, Add a remote, Wi-Fi setup, Remote access,
Instructions.</p>
</section>

<section id="tv"><h2>Using the TV</h2>
<h3>Start page</h3>
<p>A thin menu on the left is always shown: <b>Movies</b>, <b>Live</b> and <b>Series</b>, with the
QR code at the bottom (it opens this web app on a phone). UP / DOWN in the menu changes the page;
OK or RIGHT moves into the page, LEFT or BACK moves back to the menu. The box remembers the
last section and starts there. <b>Live</b> shows your categories as picture tiles; open one to see its
channels as pictures. Upload your own pictures under Settings &gt; Live thumbnails; otherwise a
colored square is used.</p>
<p><b>Search and filter:</b> see <a href="#search">Search and filter</a>.</p>
<h3>Live TV</h3>
<ul>
 <li><b>UP / DOWN</b>: previous / next channel.</li>
 <li><b>LEFT / RIGHT</b>: jump 30 seconds back / forward (within what the box has buffered).</li>
 <li><b>OK</b>: pause and show the <b>TV guide</b> for the channel (the next hours, with the programme on now in green, when the
  guide has data for it). Press OK again to resume.</li>
 <li><b>MENU</b> in a channel list shows channel pictures; choose to refresh all or only old/missing ones.</li>
</ul>
<h3>Movies and series</h3>
<ul>
 <li>The box remembers where you stopped and asks to continue.</li>
 <li>New movies and series are added at the top of the list, and whatever you start watching moves to the top.</li>
 <li><b>OK</b> while watching opens the menu: Resume, Audio track, Subtitles, Stop. At the bottom is a <b>time line</b> with the time now and the end time: press Down to move onto it, then Left / Right to go back or forward and OK to jump there.</li>
 <li>The audio and subtitle languages you pick are remembered; the most recent available one is chosen automatically next time.</li>
 <li>Episodes you have watched more than 75% of are shown in green; a season turns green when all its episodes are.</li>
</ul>
<h3>Busy</h3>
<p>The provider allows only one stream at a time. While a phone or computer plays
something, the TV shows <i>&ldquo;Busy &ndash; playing on another device&rdquo;</i>.</p>
</section>

<section id="play"><h2>Play tab (phone / computer)</h2>
<p>Plays your live channels, movies and series episodes on the device you are using.
Pick something from a drop-down; a player appears at the top.</p>
<ul>
 <li><b>In the browser</b>: MP4 movies and episodes play directly. Live TV plays in Safari
  (iPhone, iPad, Mac), about 10&ndash;20 seconds behind the broadcast.</li>
 <li><b>Open in VLC</b>: plays almost every format. On iPhone it opens the VLC app; on a
  computer it downloads a small <code>.m3u</code> file &ndash; open it with VLC.</li>
 <li><b>Download to this device</b> (movies and episodes): saves the file with its name. On
  iPhone it ends up in Files &rsaquo; Downloads.</li>
</ul>
<p class="warn">Playing or downloading here stops the TV. Only one thing can play at a time.</p>
<h3>VLC on iPhone</h3>
<p>Settings &rsaquo; Privacy &amp; Security &rsaquo; <b>Local Network</b> &rsaquo; switch <b>VLC</b> on.
Without it VLC opens but shows an error. If VLC isn't listed, open the VLC app once and allow its question.</p>
</section>

<section id="movies"><h2>Movies</h2>
<ul>
 <li>At the bottom of the fact sheet you also see the <b>picture quality</b> (4K, 1080p, 720p or SD) and the <b>audio</b> and <b>subtitle</b> languages
  in the file. Only languages you have chosen before are listed; if none match, what the file has is shown instead. The card opens first and
  these lines appear a moment later, once the box has read the file. This only happens while nothing is playing, and it is remembered.</li>
 <li><b>Continue where you stopped</b>: the place is shared by the TV, the web player and VLC. In the web app a movie or episode
  offers &ldquo;Continue from &hellip;&rdquo; or &ldquo;Play from the start&rdquo;. VLC on a computer starts at the saved place; what VLC played is
  saved as an approximate position. VLC for iPhone cannot be told where to start.</li>
 <li>OK on a movie (TV), or a tap on it in the Play tab, opens its <b>fact sheet</b>: poster, year, length, genre, rating,
  description, director and cast, with a Play button. The details come from the provider (the rating is TMDB's, 0&ndash;10); if the
  provider has no description, a short summary from Wikipedia is shown. They are remembered after the first time.</li>
 <li>Type part of a title and press Search. All words must match, in any order
  (&ldquo;night summer&rdquo; finds &ldquo;Hot Summer Nights&rdquo;).</li>
 <li><b>Add</b> puts a movie in the Movies category on the TV. It is saved automatically.</li>
 <li><b>Add future results automatically</b> (top of the results) saves the search. When the
  provider lists are renewed, new matches are added to Movies and the saved search is removed.</li>
 <li>Searches use the box's copy of the provider list, renewed every
  &ldquo;Provider lists refresh every (hours)&rdquo; (see <a href="#provider">IPTV provider</a>).</li>
 <li>The <b>Play</b> tab in the web app shows the folders as well (first in the list). Open one to browse its movies page by page and search inside it.</li>
 <li><b>Movie folders</b> (Settings &gt; Movie folders): <b>Browse all movie categories</b> opens a page with every movie category
  of your provider. Tap <b>Add</b> to put a whole category in Movies as a <b>folder</b>. On the TV the folders come first
  (with a collage of their first pictures and the number of movies); OK opens a folder and shows all its movies, Back or Left
  returns. New movies the provider adds to the category show up by themselves. The first pictures of every folder are
  downloaded in the background, so they appear quickly; the rest are fetched as you scroll.</li>
</ul>
</section>

<section id="series"><h2>TV series</h2>
<p>Works like Movies: search, then <b>Add</b> (saved automatically). On the TV, open Series,
pick a series, a season and an episode. &ldquo;Add future results automatically&rdquo; works here too.</p>
<p>OK on a series (TV), or a tap on it in the Play tab, first shows a <b>fact sheet</b> (description, year, genre,
rating, cast). On the TV, OK on the sheet opens the seasons.</p>
</section>

<section id="search"><h2>Search and filter on the TV</h2>
<ul>
 <li><b>Filter</b>: on the Live, Movies and Series pages the first row is a <b>Filter</b> bar. Press UP from the
  first row of tiles, then OK to type; the page then shows only what matches. <b>Back</b> clears the filter.</li>
 <li><b>Search</b>: the <b>Search</b> row in the left menu (above the QR code), or the <b>Menu</b> button on the
  Live, Movies and Series pages, opens a search with an on-screen keyboard (with &aelig; &oslash; &aring;). It looks in
  the names of your live channels, in the <b>TV guide</b> (programmes on now and later, with the time and channel),
  and in your movies and series. Press <b>Right</b> or pick <b>Done</b> to move to the results, <b>OK</b> opens a
  result (a channel or programme starts that channel).</li>
 <li><b>Add a channel to a category</b>: on a channel or programme in the search results, press <b>Menu</b> and choose
  a category, or <b>New category</b> and type a name. If a category with that name already exists the channel is
  added to it, otherwise a new category is created. The channel then shows with the others on the Live page.</li>
</ul>
</section>

<section id="live"><h2>Live categories</h2>
<ul>
 <li>Search the provider's categories and add the ones you want on the start page.</li>
 <li>You can give a category a short name (alias) for the TV.</li>
 <li><b>Live thumbnails</b> (Settings): choose a live category and upload a picture for its tile on the TV. Channel pictures are made
  automatically by the picture scan; without a picture a coloured square is shown.</li>
 <li>Categories with the same name are merged into one, with duplicate channels removed.</li>
</ul>
</section>

<section id="epg"><h2>TV guide (EPG)</h2>
<p>The box shows what's on now next to live channels. Guide sources are matched to your
channels automatically and refreshed every 24 hours.</p>
<p>Extra guide addresses are fetched every 24 hours too. The provider lists have their own setting, see
<a href="#provider">IPTV provider</a>.</p>
</section>

<section id="simple"><h2>Simple mode</h2>
<p>For someone who just wants to watch TV. When <b>Simple mode</b> is on (Settings &gt; Simple mode), the box starts
straight on a channel, with no menus.</p>
<ul>
 <li>Choose the channels yourself: add them from your live categories and put them in the order you like (the arrows
  move a channel up or down). Channels from several categories can be mixed.</li>
 <li>Your changes in the card are <b>not used until you press Apply</b>. When you turn simple mode on, a warning explains
  what will change and how to get the normal menus back. <b>Discard changes</b> throws away what you have not applied.</li>
 <li>On the TV <b>every button switches channel</b>: <b>Left</b> goes to the previous channel, <b>all other buttons</b> go to the
  next one. Only <b>volume and mute</b> work as usual. A banner shows the number and name (and what is on now, if the TV guide
  has it). Press several times quickly and only the last channel opens.</li>
 <li>You can also add <b>movies</b> (from the ones saved under Movies) and whole <b>seasons</b> of series (Add channels, movies or
  seasons &gt; Series &gt; Seasons). They sit in the same list and the same buttons apply (no pause). A movie or episode
  <b>continues where you stopped</b> without asking, and only its title is shown for a moment. When it ends, <b>the next item in
  the list starts by itself</b>; after the last item the list starts over. All seasons of one series count as <b>one item</b>: the buttons jump to the next or previous channel / movie / series,
  while the episodes follow each other by themselves, and the next season starts only after the last episode of the previous one.
  A series continues with the episode you were on.</li>
 <li>After a restart the box continues on the channel (or movie / episode) that was playing last.</li>
 <li>The <b>power button</b> still opens the Standby / Power off prompt, Wi-Fi setup and so on.</li>
 <li>A channel that does not work is retried and then skipped, so the picture never stays black for long.</li>
 <li>To leave simple mode, untick it here in the web app and press <b>Apply</b> (it applies at once). It is a setting of the whole box,
  so it is changed in the Default profile and ignores other profiles. You can also set <code>simple_mode: enabled: false</code>
  in config.yaml.</li>
</ul>
</section>

<section id="tcpmode"><h2>TCP mode (if WireGuard is blocked)</h2>
<p>Some countries block WireGuard. <b>TCP mode</b> (Settings &gt; Remote access) uses an ordinary-looking secure TCP
connection (VLESS + Reality) instead. It can be on at the same time as WireGuard.</p>
<ol>
 <li>In the router, forward <b>TCP port 8443</b> (or the port you choose) to the box.</li>
 <li>Turn <b>TCP mode</b> on (the first time the box downloads a small program).</li>
 <li><b>Add device</b>: a QR code, a link and a profile file are shown once. Send it only to that person: it is their secret.</li>
 <li>On the phone install the free <b>sing-box</b> app (Android: SFA, iPhone: SFI) or Hiddify, import the profile file
  (or the link), and connect. Then open <b>http://192.0.2.1:8080</b> in the browser (inside TCP mode the box has this address).</li>
</ol>
<p>Some apps (Hiddify) show a red "Timeout" in their connection test even when it works, because the test visits a public
website and the box only allows its own web app. Judge by whether <b>http://192.0.2.1:8080</b> opens. In the app, turn <b>off</b> options such as "bypass LAN" if it still does not open.</p>
<p>Like WireGuard it only reaches this box, never the rest of your network. If the box's address changes, send a new
profile. Whether it works from inside a country that blocks traffic can change over time and cannot be guaranteed.</p>
</section>

<section id="profiles"><h2>Profiles</h2>
<p>Profiles let several people have their own Movies, Live and Series categories, theme, text size and
watch history. Provider login, TV guide, audio sync, remotes, Wi-Fi and updates are shared by the whole box.</p>
<ul>
 <li>The <b>Default</b> profile always exists. It can't be renamed, deleted or protected, and the TV always starts in it.</li>
 <li><b>Settings &gt; Profile</b> (top of the page) chooses which profile this browser shows and edits.
  A profile with a PIN (lock icon) asks for it first. A new browser session starts on Default again.</li>
 <li><b>Settings &gt; Manage profiles</b>: add a profile (name, optional PIN of 4 to 6 digits, and start empty or copy another
  profile: categories, theme and live pictures are copied, watch history is not), rename, change the PIN, add a picture, delete.</li>
 <li>On the TV, once you have created a profile, the left menu shows the <b>current profile</b> (picture and name) above the QR code.
  Select it and press OK to get a list of all profiles; pick one with the arrows and OK (Back returns). A protected profile
  asks for its PIN with the arrows and OK.</li>
 <li><b>Play on TV</b> from the web app switches the TV to the profile you are using in the web app.</li>
</ul>
<p class="tip">A protected profile cannot be opened, edited or played from the TV or from the web app without its PIN
(the box checks it, and 5 wrong tries lock the profile for 30 seconds). It is meant to keep family members out of each
other's profiles. It is not strong security: the PIN is only 4 to 6 digits, the data is not encrypted on the box, and
the provider login in the Default profile is shared by all profiles.</p>
</section>

<section id="appearance"><h2>Appearance</h2>
<p><b>Theme</b>: Dark, Light, Fireplace (warm colours, a faint flickering glow at the bottom of the TV menus), <b>Pink</b> (pink colours with glitter, stars, hearts, bows and lipsticks drifting by on the TV menus and in the web app) or, from 1 December to 6 January,
Christmas (green and red, faint snow on the TV menus). Christmas is selected automatically on 1 December; if you choose another theme it stays
that way until the next 1 December, and after 6 January it goes back to your earlier theme. It applies to both the web app and the TV, and is saved with
the other settings (changes are saved automatically).</p>
<p><b>Screensaver</b>: off by default. After the chosen time without a button press on a TV menu, the TV shows a plain black screen with a small clock that moves a little every minute. It never starts while something is playing and any button ends it.
It is a setting of the whole box.</p>
<p><b>Text size on the TV</b>: Small, Normal, Large or Extra large. Text that is still too
long is shrunk to fit, and shortened with &ldquo;&hellip;&rdquo; as a last resort.</p>
</section>

<section id="playback"><h2>Playback</h2>
<p><b>Audio sync for live TV</b> shifts the sound relative to the picture, in milliseconds:</p>
<ul>
 <li><b>0</b>: no change.</li>
 <li><b>Negative</b> (e.g. &minus;100): sound earlier &ndash; use when the sound lags behind the picture.</li>
 <li><b>Positive</b> (e.g. 100): sound later &ndash; use when the sound comes before the picture.</li>
</ul>
<p class="tip">Takes effect the next time a channel is opened.</p>
<p><b>Are you still there?</b> After 2 hours of live TV without a button press (you can choose 1 to 6 hours, or never) the TV asks
&ldquo;Are you still there?&rdquo;. Press any button to keep watching; if nobody does within two minutes the channel is closed and the TV
returns to the channel list. Any button press, or changing channel, starts the count again. It does not apply to movies or series, and it
is not used in simple mode. It is a setting of the whole box.</p>
</section>

<section id="remotes"><h2>Remotes</h2>
<ul>
 <li>Any ordinary <b>infrared</b> remote can be taught to the box. Test: point it at a phone
  camera and press a button &ndash; a visible flicker means infrared.</li>
 <li>Remotes marked &ldquo;Smart&rdquo;, with a microphone, or rechargeable (Samsung Smart Remote,
  Apple Siri Remote) are usually <b>Bluetooth</b> and can't be learned.</li>
 <li><b>Add a remote</b> (here, or Menu &rsaquo; Add a remote on the TV) opens a wizard on the TV: press
  each button it asks for. If the remote lacks a button, press the already-learned OK to skip it.</li>
 <li>All listed remotes work at the same time. Rename or delete them here.</li>
 <li>A <b>G10S</b> (or other USB) remote needs no learning: its dongle works as a keyboard. Its pointer is not used, and its power button
  can switch the box off but not on.</li>
 <li>POWER isn't learned: the Argon case handles it.</li>
</ul>
</section>

<section id="wifi"><h2>Wi-Fi</h2>
<ul>
 <li>Lists every saved Wi-Fi network, best first, with whether it's in range and its last speed test.
  <b style="color:var(--accent2)">Green</b> marks the connection used for playing.</li>
 <li><b>Re-test connections</b> measures each saved network in range (the Wi-Fi drops briefly while switching) and Ethernet.</li>
 <li>At start-up the box joins the best saved network in range.</li>
 <li><b>Add / change Wi-Fi (on TV)</b> opens the Wi-Fi screen on the TV: pick a network and type
  the password with the remote. Saved networks connect without retyping.</li>
 <li><b>New place without network?</b> The box opens remote setup and Wi-Fi setup automatically at start-up.</li>
</ul>
</section>

<section id="vpn"><h2>Remote access (VPN)</h2>
<p>Use the box from anywhere through an encrypted WireGuard VPN. Only the box is reachable over
it &ndash; not the rest of your home network &ndash; and only traffic to the box goes through the VPN.</p>
<h3>Set up (once, from home)</h3>
<ol>
 <li><b>Router &ndash; reserve the box's address</b>: the port forward points at the box's local
  address, so it must never change, and the router must never give it to another device. In the
  router's DHCP settings, add a <b>reservation</b> (also called &ldquo;static lease&rdquo; or
  &ldquo;fixed IP&rdquo;) for the box: its <b>MAC address</b> and its <b>IP address</b>, both shown in
  Settings &rsaquo; Remote access. On a Sagemcom HomeBox this is under <b>My HomeBox &rsaquo; LAN</b>
  (DHCP / static leases); the box's current entry is also visible under Device Info &rsaquo; DHCP Leases.</li>
 <li><b>Router &ndash; port forward</b>: forward <b>UDP 51821</b> to the box's address, port 51821.
  On a Sagemcom HomeBox: Access Control &rsaquo; Port Forwarding &rsaquo; Add Rules Manually;
  Protocol UDP; leave External host empty.</li>
 <li><b>DuckDNS</b> (a free name for your home, so the phone finds it even when your home's
  internet address changes):
  <ol type="a">
   <li>Go to <a href="https://www.duckdns.org" target="_blank" rel="noopener">https://www.duckdns.org</a>
    and sign in (with GitHub, Google, Reddit or X) &ndash; this creates your account.</li>
   <li>At the top of the page you see your <b>token</b> (a long code). Keep it private.</li>
   <li>Under <b>domains</b>, type a name and press <b>add domain</b>, e.g. <code>myhome</code>
    &rarr; <code>myhome.duckdns.org</code>.</li>
   <li>In Settings &rsaquo; Remote access, enter the domain and the token and press
    <b>Save DuckDNS</b>. The box keeps it updated every 5 minutes; the token is stored only on the box.</li>
  </ol></li>
 <li><b>iPhone</b>: install <b>WireGuard</b>, then <b>Add device</b> in Settings and scan the QR code
  (WireGuard &rsaquo; + &rsaquo; Create from QR code). The code is shown once, also on the TV.</li>
</ol>
<h3>Away from home</h3>
<p>Switch the VPN on in WireGuard and open <code>http://10.66.0.1:8080</code> (add it to the Home Screen).
WireGuard uses your DuckDNS name to find home; the browser always uses 10.66.0.1.</p>
<p class="tip">Each phone has its own VPN key: without one, nothing at home can be reached.
Remote-access settings can only be changed from home. Lost a phone? Remove it under Devices &ndash;
its key stops working at once.</p>
<p class="warn">Live TV over mobile data uses roughly 2&ndash;8 GB per hour.</p>
</section>

<section id="provider"><h2>IPTV provider</h2>
<p>Enter the provider address and login. You can paste the full <code>get.php?username=&hellip;&amp;password=&hellip;</code>
link instead; then the username and password fields can stay empty. It saves automatically.</p>
<p>The coloured dot at the top shows how the provider is doing: <b>green</b> = working, <b>orange</b> = the subscription ends within
14 days or the lists are old, <b>red</b> = expired, blocked or not reachable, grey = not checked yet. Next to it you see the expiry date, the
days left, and how long ago the channel, movie and series lists were updated. <b>Check now</b> asks the provider right away.</p>
<p><b>Provider lists refresh every (hours)</b> (at least 8, default 96) controls how often the channel, movie and
series lists are downloaded again. It only happens while nothing is playing (on the TV or streamed to a phone). Saved searches are
checked then.</p>
<p class="tip">The provider allows one connection at a time: the TV, the Play tab and downloads share it.</p>
</section>

<section id="updates"><h2>Software updates</h2>
<p>Settings &gt; Software updates shows the installed version and when the box last looked for updates.</p>
<ul>
 <li><b>Check for updates</b> lists the changes that are waiting. <b>Install update</b> installs them; the TV program restarts, so do it
  when nobody is watching.</li>
 <li>With <b>Check for updates by itself every Monday night</b> on, the box installs new updates by itself on Monday around 04:00 (the TV program restarts then).</li>
 <li><b>What's new</b> links to the list of changes on GitHub.</li>
</ul>
</section>

<section id="trouble"><h2>Troubleshooting</h2>
<table>
<tr><th>Problem</th><th>Try</th></tr>
<tr><td>The remote does nothing</td><td>Aim at the case's IR window from closer. Check the batteries. Learn it again (Remotes).</td></tr>
<tr><td>&ldquo;Busy &ndash; playing on another device&rdquo;</td><td>Stop playback on the phone/computer; the TV is free a few seconds later.</td></tr>
<tr><td>A channel won't start right after another device stopped</td><td>Wait up to a minute: the provider still counts the old connection.</td></tr>
<tr><td>VLC opens but plays nothing (iPhone)</td><td>Allow Local Network for VLC (see <a href="#play">Play tab</a>).</td></tr>
<tr><td>Can't connect over the VPN</td><td>Check the router port forward, DuckDNS (Settings &rsaquo; Check setup), and that the VPN is on in WireGuard.</td></tr>
<tr><td>Picture stutters or freezes</td><td>Make sure the box is cool and not covered. 4K channels need a good connection.</td></tr>
<tr><td>Can't find the web app</td><td>Make sure your phone or computer is on the <b>same network</b>
 (Wi-Fi) as the box &ndash; or, away from home, that the <b>VPN is switched on</b> in WireGuard and you
 use <code>http://10.66.0.1:8080</code>. Then scan the QR code on the TV's start page.</td></tr>
</table>
</section>
<p class="tip" style="text-align:center"><a href="/">&larr; Back to the web app</a></p>
</main></body></html>"""
